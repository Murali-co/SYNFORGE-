"""SynForge automatic *technical* quality critic.

A technical accept is provisional, NOT an independently verified semantic claim.
Optional CLIP gives a heuristic image/prompt alignment score; CLIP cannot
reliably certify object counts, precise labels, or cropping.
"""
from __future__ import annotations

import csv
import hashlib
import json
import math
import struct
import wave
from pathlib import Path
from typing import Any

from PIL import Image, ImageFilter, ImageStat, UnidentifiedImageError

QUALITY_FIELDS = [
    "id", "modality", "path", "decision", "quality_score", "trust_tier",
    "semantic_status", "evaluation_prompt", "prompt_source", "prompt_similarity", "alignment_score", "combined_score", "checks", "reasons",
    "independent_content_verified",
]


def _safe_file(folder: Path, name: str) -> Path:
    if not isinstance(name, str) or not name.strip():
        raise ValueError("Missing file path")
    root = Path(folder).resolve()
    path = (root / name).resolve()
    if not path.is_relative_to(root):
        raise ValueError("File path escapes dataset directory")
    return path


def _image_check(path: Path) -> dict:
    with Image.open(path) as src:
        src.verify()
    with Image.open(path) as src:
        src.load()
        w, h = src.size
        grey = src.convert("L")
        small = grey.resize((8, 8), Image.Resampling.LANCZOS)
        pixels = list(small.get_flattened_data() if hasattr(small, "get_flattened_data") else small.getdata())
        avg = sum(pixels) / len(pixels)
        visual_hash = "".join("1" if p >= avg else "0" for p in pixels)
        thumbnail = grey.resize((128, 128))
        contrast = ImageStat.Stat(thumbnail).stddev[0]
        edges = thumbnail.filter(ImageFilter.FIND_EDGES)
        edges_sd = ImageStat.Stat(edges).stddev[0]
        return {"width": w, "height": h, "contrast": round(contrast, 2),
                "edge_spread": round(edges_sd, 2), "perceptual_hash": visual_hash}


def _audio_check(path: Path) -> dict:
    with wave.open(str(path), "rb") as wav:
        channels, sample_width = wav.getnchannels(), wav.getsampwidth()
        rate, frames = wav.getframerate(), wav.getnframes()
        if channels not in (1, 2) or sample_width not in (1, 2, 3, 4) or rate < 8000 or frames < 1 or wav.getcomptype() != "NONE":
            raise ValueError("Invalid/unsupported PCM WAV")
        chunk = wav.readframes(min(frames, rate * 10))
    if not chunk:
        raise ValueError("Empty audio")
    if sample_width == 1:
        samples = (v - 128 for v in chunk)
        peak = 127
    elif sample_width == 2:
        samples = (v[0] for v in struct.iter_unpack("<h", chunk[:len(chunk)//2*2]))
        peak = 32767
    elif sample_width == 3:
        samples = (int.from_bytes(chunk[i:i+3], "little", signed=True) for i in range(0, len(chunk)-2, 3))
        peak = 8388607
    else:
        samples = (v[0] for v in struct.iter_unpack("<i", chunk[:len(chunk)//4*4]))
        peak = 2147483647
    n, squares, clipped = 0, 0., 0
    for s in samples:
        n += 1
        v = s / peak
        squares += v*v
        clipped += abs(v) >= 0.995
    if not n:
        raise ValueError("No decodable samples")
    return {"duration_seconds": round(frames/rate, 3), "sample_rate": rate,
            "channels": channels, "rms": round(math.sqrt(squares/n), 5),
            "clipping_fraction": round(clipped/n, 5)}


def _clip_scorer():
    """Lazy-load only when explicitly requested; no silent model download."""
    try:
        import torch
        from transformers import CLIPModel, CLIPProcessor
    except ImportError as exc:
        raise RuntimeError("Optional CLIP requires: python -m pip install transformers") from exc
    model_id = "openai/clip-vit-base-patch32"
    try:
        model = CLIPModel.from_pretrained(model_id)
        processor = CLIPProcessor.from_pretrained(model_id)
    except Exception as exc:
        raise RuntimeError(f"Could not load CLIP model {model_id}: {exc}") from exc
    model.eval()  # CPU by default; frees RTX 3050 memory for diffusion.
    def score(path: Path, prompt: str) -> float:
        with Image.open(path) as im:
            img = im.convert("RGB")
        inputs = processor(text=[prompt], images=img, return_tensors="pt", padding=True)
        with torch.inference_mode():
            out = model(**inputs)
            image_features = out.image_embeds
            text_features = out.text_embeds
            image_features = image_features / image_features.norm(dim=-1, keepdim=True)
            text_features = text_features / text_features.norm(dim=-1, keepdim=True)
            return float((image_features * text_features).sum().item())
    return score


def critique_record(folder: str | Path, record: dict, seen_exact=None,
                    seen_visual=None, semantic_scorer=None, prompt_override: str | None = None) -> dict:
    folder = Path(folder)
    seen_exact = seen_exact if seen_exact is not None else set()
    seen_visual = seen_visual if seen_visual is not None else []
    modality = str(record.get("modality", "")).strip().lower()
    result = {"id": str(record.get("id", "")), "modality": modality,
              "path": str(record.get("path", "")), "decision": "reject",
              "quality_score": 0, "trust_tier": "rejected", "semantic_status": "not_checked",
              "evaluation_prompt": None, "prompt_source": "not_checked", "prompt_similarity": None,
              "alignment_score": None, "combined_score": None, "checks": {}, "reasons": [],
              "independent_content_verified": False}
    reasons = result["reasons"]
    try:
        if modality not in ("image", "audio"):
            raise ValueError("Unsupported modality")
        path = _safe_file(folder, record.get("path", ""))
        if not path.is_file():
            raise FileNotFoundError(path.name)
        if path.suffix.lower() not in ((".png", ".jpg", ".jpeg", ".webp") if modality == "image" else (".wav",)):
            raise ValueError("Unexpected file extension")
        digest = hashlib.sha256(path.read_bytes()).hexdigest()
        duplicate = digest in seen_exact
        seen_exact.add(digest)
        if modality == "image":
            checks = _image_check(path)
            score = 100
            if min(checks["width"], checks["height"]) < 256:
                score -= 55
                reasons.append("Resolution below 256 pixels")
            if checks["contrast"] < 12:
                score -= 20
                reasons.append("Low image contrast")
            if checks["edge_spread"] < 9:
                score -= 15
                reasons.append("Possible low detail/blur")
            if any(sum(a != b for a, b in zip(checks["perceptual_hash"], h)) <= 2 for h in seen_visual):
                score -= 20
                reasons.append("Possible near-duplicate image (aHash)")
            seen_visual.append(checks["perceptual_hash"])
        else:
            checks = _audio_check(path)
            score = 100
            if checks["duration_seconds"] < .25:
                score -= 55
                reasons.append("Audio too short")
            if checks["rms"] < .003:
                score -= 65
                reasons.append("Silent or nearly silent WAV")
            if checks["clipping_fraction"] > .02:
                score -= 30
                reasons.append("Audio clipping above 2%")
            if not str(record.get("transcript") or "").strip():
                score -= 20
                reasons.append("Missing transcript metadata")
        if duplicate:
            score -= 60
            reasons.append("Exact duplicate (SHA-256)")
        result["checks"] = checks
        result["quality_score"] = max(0, score)
        # Strict offline technical screening. Failures are rejected rather than
        # being automatically presented as good output.
        if score < 75 or duplicate or (modality == "image" and min(checks["width"], checks["height"]) < 256) or (modality == "audio" and checks["rms"] < .003):
            reasons.append("Failed automatic technical quality gate")
            return result
        result["decision"] = "accept"
        result["trust_tier"] = "provisional_technical_pass"
        if modality == "image" and semantic_scorer is not None:
            # Explicit prompt wins over metadata. Preserve the exact prompt
            # used for audit reproducibility; never silently fall back when
            # a user has supplied an override.
            prompt = (str(prompt_override).strip() if prompt_override is not None
                      else str(record.get("prompt") or record.get("caption") or "").strip())
            result["prompt_source"] = "user_override" if prompt_override is not None else "dataset_metadata"
            result["evaluation_prompt"] = prompt or None
            if prompt:
                try:
                    similarity = float(semantic_scorer(path, prompt))
                    if not math.isfinite(similarity):
                        raise ValueError("CLIP produced a non-finite similarity")
                    result["prompt_similarity"] = round(similarity, 4)
                    # A *display index*, NOT a calibrated probability or
                    # a statement that X% of the prompt is correct.
                    alignment_index = max(0.0, min(100.0, (similarity - 0.10) / 0.30 * 100))
                    result["alignment_score"] = round(alignment_index, 1)
                    result["combined_score"] = round(0.5 * result["quality_score"] + 0.5 * alignment_index, 1)
                    result["semantic_status"] = "clip_heuristic"
                    # Conservative signal only; a cosine score is NOT a
                    # calibrated probability or proof of correct content.
                    if similarity < 0.18:
                        result["decision"] = "reject"
                        result["trust_tier"] = "rejected"
                        reasons.append(f"Very weak CLIP prompt similarity ({similarity:.3f} < 0.18)")
                    elif similarity < 0.24:
                        result["decision"] = "needs_review"
                        result["trust_tier"] = "uncertain_alignment"
                        reasons.append(f"Borderline CLIP prompt similarity ({similarity:.3f})")
                    else:
                        reasons.append(f"CLIP alignment heuristic passed ({similarity:.3f}); precise objects/cropping unverified")
                except Exception as exc:
                    result["semantic_status"] = "failed"
                    result["decision"] = "needs_review"
                    result["trust_tier"] = "semantic_check_failed"
                    reasons.append(f"Optional CLIP scoring failed: {type(exc).__name__}: {exc}")
            else:
                result["semantic_status"] = "missing_prompt"
                result["decision"] = "needs_review"
                result["trust_tier"] = "missing_evaluation_prompt"
                reasons.append("No evaluation prompt available: CLIP alignment was not performed")
        else:
            if modality == "image":
                reasons.append("Technical checks passed; prompt/object/cropping accuracy not independently checked")
            else:
                reasons.append("Technical checks passed; spoken words not checked against transcript")
        return result
    except (OSError, ValueError, UnidentifiedImageError, EOFError, wave.Error, struct.error) as exc:
        reasons.append(f"Invalid file: {type(exc).__name__}: {exc}")
        return result


def audit_dataset(folder: str | Path, use_clip: bool = False, prompt_override: str | None = None) -> tuple[list[dict], dict]:
    folder = Path(folder)
    manifest = folder / "metadata.jsonl"
    if not manifest.is_file():
        raise FileNotFoundError(f"Missing metadata.jsonl: {manifest}")
    records = [json.loads(line) for line in manifest.read_text(encoding="utf-8").splitlines() if line.strip()]
    if prompt_override is not None and not str(prompt_override).strip():
        raise ValueError("Enter a non-empty evaluation prompt, or select dataset metadata.")
    scorer = _clip_scorer() if use_clip and any(str(r.get("modality", "")).lower() == "image" for r in records) else None
    exact, visual = set(), []
    results = [critique_record(folder, r, exact, visual, scorer, prompt_override) for r in records]
    metrics = {"evaluated": len(results),
               "accepted_technical": sum(r["decision"] == "accept" for r in results),
               "rejected": sum(r["decision"] == "reject" for r in results),
               "needs_review": sum(r["decision"] == "needs_review" for r in results),
               "independently_verified": 0,
               "mean_file_quality_score": round(sum(r["quality_score"] for r in results)/len(results), 2) if results else None,
               "clip_enabled": bool(scorer),
               "evaluation_mode": "custom_prompt" if prompt_override is not None else "metadata_prompt",
               "evaluation_prompt": prompt_override,
               "mean_alignment_score": round(sum(r["alignment_score"] for r in results if r["alignment_score"] is not None)/sum(r["alignment_score"] is not None for r in results), 2) if any(r["alignment_score"] is not None for r in results) else None,
               "mean_combined_score": round(sum(r["combined_score"] for r in results if r["combined_score"] is not None)/sum(r["combined_score"] is not None for r in results), 2) if any(r["combined_score"] is not None for r in results) else None,
               "limitations": "Technical accept is provisional. CLIP is an uncalibrated similarity heuristic, not object/crop/factual verification. Audio speech-to-transcript alignment not implemented."}
    with (folder / "critic_results.jsonl").open("w", encoding="utf-8") as dest:
        for r in results:
            dest.write(json.dumps(r, ensure_ascii=False) + "\n")
    with (folder / "critic_results.csv").open("w", encoding="utf-8-sig", newline="") as dest:
        writer = csv.DictWriter(dest, fieldnames=QUALITY_FIELDS)
        writer.writeheader()
        for r in results:
            writer.writerow({**r, "checks": json.dumps(r["checks"]), "reasons": " | ".join(r["reasons"])})
    (folder / "critic_metrics.json").write_text(json.dumps(metrics, indent=2), encoding="utf-8")
    lines = ["# SynForge — Automatic Quality Critic", "", f"- Evaluated: **{metrics['evaluated']}**",
             f"- Accepted (technical only): **{metrics['accepted_technical']}**",
             f"- Rejected: **{metrics['rejected']}**",
             f"- Uncertain alignment: **{metrics['needs_review']}**",
             f"- Evaluation prompt mode: **{metrics['evaluation_mode']}**",
             f"- Mean CLIP alignment index: **{metrics['mean_alignment_score'] if metrics['mean_alignment_score'] is not None else 'not checked'} / 100**",
             f"- Mean combined heuristic index: **{metrics['mean_combined_score'] if metrics['mean_combined_score'] is not None else 'not checked'} / 100**", "",
             "**CAUTION:** Technical acceptance does NOT establish prompt correctness, precise crop/object coverage, or factual verification.", ""]
    for r in results:
        lines.extend([f"## {r['id']} — {r['decision']}", "",
                      f"- File: `{r['path']}`", f"- Technical score: **{r['quality_score']} / 100**",
                      f"- Trust tier: `{r['trust_tier']}`", f"- Alignment: `{r['semantic_status']}`",
                      f"- Prompt used ({r['prompt_source']}): {r['evaluation_prompt'] or 'not provided'}",
                      f"- CLIP cosine similarity: {r['prompt_similarity'] if r['prompt_similarity'] is not None else 'not checked'}",
                      f"- CLIP alignment index: {r['alignment_score'] if r['alignment_score'] is not None else 'not checked'} / 100",
                      f"- Combined heuristic index (50% technical + 50% CLIP): {r['combined_score'] if r['combined_score'] is not None else 'not checked'} / 100",
                      "- Findings: " + "; ".join(r["reasons"]), ""])
    (folder / "critic_report.md").write_text("\n".join(lines), encoding="utf-8")
    return results, metrics
