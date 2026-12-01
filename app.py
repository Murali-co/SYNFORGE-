
"""SynForge — Multi-Agent Synthetic Data Studio."""

import io
import csv
import html
import zipfile
import json
import os

from datetime import datetime, timezone
from pathlib import Path

import pandas as pd
import plotly.express as px
import streamlit as st

from dotenv import load_dotenv

from pipeline.schemas import Request
from pipeline.orchestrator import (
    Pipeline,
    run_batch,
    load_references,
)
from services.llm_client import ModelClient
from experiments.compare import compare_and_export

from ui.theme import (
    apply_theme,
    hero,
    sidebar_brand,
    section,
    process_card,
    verification_card,
    footer,
)


# ================================================
# HUMAN-READABLE DATASET EXPORTS
# ================================================

READABLE_COLUMNS = [
    "candidate_id",
    "decision",
    "instruction",
    "response",
    "domain",
    "difficulty",
    "persona",
    "quality_score",
    "verification_status",
    "reference_url",
    "revisions",
    "review_notes",
    "error",
]


def _flat_record(record, number):
    sample = record.get("sample") or {}
    critique = record.get("critique") or {}
    verification = record.get("verification") or {}

    if not isinstance(sample, dict):
        sample = {}

    if not isinstance(critique, dict):
        critique = {}

    if not isinstance(verification, dict):
        verification = {}

    notes = record.get("notes") or []

    if isinstance(notes, list):
        notes = " | ".join(str(note) for note in notes)
    else:
        notes = str(notes)

    request_data = record.get("request") or {}

    if not isinstance(request_data, dict):
        request_data = {}

    return {
        "candidate_id": f"candidate_{number:04d}",
        "decision": str(record.get("decision") or ""),
        "instruction": str(sample.get("instruction") or ""),
        "response": str(sample.get("response") or ""),
        "domain": str(
            sample.get("domain")
            or request_data.get("domain")
            or ""
        ),
        "difficulty": str(
            sample.get("difficulty")
            or record.get("difficulty")
            or ""
        ),
        "persona": str(
            sample.get("persona")
            or record.get("persona")
            or ""
        ),
        "quality_score": critique.get("score", ""),
        "verification_status": str(
            verification.get("status") or "not_assessed"
        ),
        "reference_url": str(
            verification.get("reference_url") or ""
        ),
        "revisions": record.get("revisions", 0),
        "review_notes": notes,
        "error": str(record.get("error") or ""),
    }


def _read_jsonl_file(path):
    if not path.exists():
        return []

    rows = []

    with path.open("r", encoding="utf-8") as handle:
        for line in handle:
            if line.strip():
                rows.append(json.loads(line))

    return rows


def create_human_readable_outputs(run_dir):
    folder = Path(run_dir)

    accepted = _read_jsonl_file(
        folder / "accepted.jsonl"
    )

    rejected = _read_jsonl_file(
        folder / "rejected.jsonl"
    )

    metrics_file = folder / "metrics.json"

    metrics = (
        json.loads(
            metrics_file.read_text(encoding="utf-8")
        )
        if metrics_file.exists()
        else {}
    )

    accepted_rows = [
        _flat_record(record, i)
        for i, record in enumerate(accepted, 1)
    ]

    rejected_rows = [
        _flat_record(record, i)
        for i, record in enumerate(rejected, 1)
    ]

    for filename, rows in [
        ("accepted_readable.csv", accepted_rows),
        ("rejected_readable.csv", rejected_rows),
    ]:
        with (folder / filename).open(
            "w",
            newline="",
            encoding="utf-8-sig",
        ) as handle:

            writer = csv.DictWriter(
                handle,
                fieldnames=READABLE_COLUMNS,
            )

            writer.writeheader()
            writer.writerows(rows)

    attempted = metrics.get(
        "attempted",
        len(accepted) + len(rejected),
    )

    accepted_count = metrics.get(
        "accepted",
        len(accepted),
    )

    rejected_count = metrics.get("rejected", 0)
    errors = metrics.get("errors", 0)

    rate = (
        accepted_count / attempted * 100
        if attempted
        else 0
    )

    md = [
        "# SynForge — Human-Readable Dataset Report",
        "",
        "## Run Summary",
        "",
        f"- Pipeline Mode: **{metrics.get('mode', 'unknown')}**",
        f"- Requested: **{metrics.get('requested', 'unknown')}**",
        f"- Attempted: **{attempted}**",
        f"- Accepted: **{accepted_count}**",
        f"- Rejected: **{rejected_count}**",
        f"- Errors: **{errors}**",
        f"- Acceptance Rate: **{rate:.1f}%**",
        f"- Mean Critic Score: **{metrics.get('mean_critic_score', 'N/A')}**",
        f"- Distinct-2: **{metrics.get('distinct_2', 'N/A')}**",
        "",
        "Critic scores are not independent factual accuracy.",
        "",
        "## Accepted Records",
        "",
    ]

    def append_markdown(rows):
        if not rows:
            md.extend(["None.", ""])
            return

        for row in rows:
            md.extend([
                f"### {row['candidate_id']} — {row['decision']}",
                "",
                "**Question / Instruction:**",
                "",
                row["instruction"] or "Not available",
                "",
                "**Answer / Response:**",
                "",
                row["response"] or "Not available",
                "",
                f"- Domain: {row['domain']}",
                f"- Difficulty: {row['difficulty']}",
                f"- Quality Score: {row['quality_score']}",
                f"- Verification: {row['verification_status']}",
                f"- Reference: {row['reference_url']}",
                f"- Revisions: {row['revisions']}",
                f"- Notes: {row['review_notes']}",
                f"- Error: {row['error']}",
                "",
            ])

    append_markdown(accepted_rows)

    md.extend([
        "## Rejected and Errored Records",
        "",
    ])

    append_markdown(rejected_rows)

    (folder / "human_readable_report.md").write_text(
        "\n".join(md),
        encoding="utf-8",
    )

    def esc(value):
        return html.escape(str(value))

    html_lines = [
        "<!doctype html>",
        '<html lang="en">',
        "<head>",
        '<meta charset="utf-8">',
        '<meta name="viewport" content="width=device-width,initial-scale=1">',
        "<title>SynForge Dataset Report</title>",
        """
        <style>
        body {
            font: 16px/1.6 system-ui, Arial, sans-serif;
            max-width: 1000px;
            margin: 32px auto;
            padding: 0 18px;
            background: #f8fafc;
            color: #0f172a;
        }
        .card {
            background: white;
            border: 1px solid #e2e8f0;
            border-radius: 14px;
            padding: 20px;
            margin: 15px 0;
            box-shadow: 0 2px 6px #00000008;
        }
        .grid {
            display: grid;
            grid-template-columns:
                repeat(auto-fit, minmax(150px, 1fr));
            gap: 12px;
        }
        .num {
            font-size: 26px;
            font-weight: 750;
            color: #1d4ed8;
        }
        .small {
            color: #475569;
        }
        .answer {
            white-space: pre-wrap;
            overflow-wrap: anywhere;
        }
        </style>
        """,
        "</head>",
        "<body>",
        "<h1>SynForge — Dataset Report</h1>",
        "<p>Synthetic data generation audit</p>",
        "<h2>Run Summary</h2>",
        '<div class="grid">',
    ]

    summary_items = [
        ("Attempted", attempted),
        ("Accepted", accepted_count),
        ("Rejected", rejected_count),
        ("Errors", errors),
        ("Acceptance", f"{rate:.1f}%"),
        (
            "Critic Score",
            metrics.get("mean_critic_score", "N/A"),
        ),
    ]

    for label, value in summary_items:
        html_lines.append(
            f'<div class="card">'
            f'<div class="small">{esc(label)}</div>'
            f'<div class="num">{esc(value)}</div>'
            f"</div>"
        )

    html_lines.append("</div>")

    html_lines.append(
        "<p>Independent factual accuracy has not been "
        "measured unless separately verified.</p>"
    )

    for title, rows in [
        ("Accepted Records", accepted_rows),
        ("Rejected Records", rejected_rows),
    ]:
        html_lines.append(f"<h2>{esc(title)}</h2>")

        if not rows:
            html_lines.append("<p>None.</p>")

        for row in rows:
            html_lines.append('<div class="card">')

            html_lines.append(
                f"<h3>{esc(row['candidate_id'])}</h3>"
            )

            html_lines.append(
                "<b>Question</b>"
                f'<p class="answer">{esc(row["instruction"])}</p>'
            )

            html_lines.append(
                "<b>Answer</b>"
                f'<p class="answer">{esc(row["response"])}</p>'
            )

            for key in [
                "quality_score",
                "verification_status",
                "reference_url",
                "revisions",
                "review_notes",
                "error",
            ]:
                label = key.replace("_", " ").title()

                html_lines.append(
                    f"<p><b>{esc(label)}:</b> "
                    f"{esc(row.get(key) or 'N/A')}</p>"
                )

            html_lines.append("</div>")

    html_lines.extend(["</body>", "</html>"])

    (folder / "human_readable_report.html").write_text(
        "\n".join(html_lines),
        encoding="utf-8",
    )

    return folder


def create_multimodal_readable_report(
    folder,
    rows,
    modality,
):
    folder = Path(folder)

    lines = [
        f"# SynForge {modality.title()} Dataset",
        "",
        f"Generated Files: {len(rows)}",
        "",
    ]

    for i, row in enumerate(rows, 1):
        lines.append(
            f"## Sample {i}: {row.get('id', '')}"
        )

        for key, value in row.items():
            lines.append(
                f"- **{key.replace('_', ' ').title()}:** "
                f"{value}"
            )

        lines.append("")

    (folder / "human_readable_manifest.md").write_text(
        "\n".join(lines),
        encoding="utf-8",
    )


# ================================================
# STREAMLIT APPLICATION SETUP
# ================================================

load_dotenv()

st.set_page_config(
    page_title="SynForge | Multi-Agent Data Studio",
    page_icon="🧬",
    layout="wide",
)

apply_theme()
hero()

ROOT = Path(__file__).parent

load_dotenv(ROOT / ".env", override=True)

SEED_PATH = (
    ROOT / "data/seeds/automotive_seeds.json"
)

REF_PATH = (
    ROOT / "data/reference/automotive_reference.csv"
)


# ================================================
# SIDEBAR CONTROL PANEL
# ================================================

with st.sidebar:

    sidebar_brand()

    st.header("Generation Settings")

    domain = st.text_input(
        "Domain",
        "automotive diagnostics",
    )

    topic = st.text_input(
        "Topic",
        "OBD-II codes and diagnostic reasoning",
    )

    count = st.number_input(
        "Accepted samples target",
        1,
        500,
        5,
    )

    difficulty = st.selectbox(
        "Difficulty",
        ["mixed", "easy", "medium", "hard"],
    )

    mode = st.selectbox(
        "Pipeline mode",
        [
            "full",
            "generator_only",
            "single_prompt",
        ],
    )

    threshold = st.slider(
        "Critic minimum score",
        0,
        100,
        70,
    )

    revisions = st.slider(
        "Maximum revisions",
        0,
        2,
        2,
    )

    require_reference = st.toggle(
        "Require independently reviewed reference",
        value=False,
        help=(
            "Enable only when verified references "
            "and HTTPS source URLs are available."
        ),
    )

    semantic = st.toggle(
        "Use FAISS semantic deduplication",
        value=False,
        help=(
            "Requires sentence-transformers "
            "and FAISS."
        ),
    )

    max_candidates = st.number_input(
        "Maximum attempts (budget guard)",
        1,
        2000,
        max(5, int(count) * 2),
    )

    seed_upload = st.file_uploader(
        "Optional seed JSON list",
        type=["json"],
    )

    reference_upload = st.file_uploader(
        "Optional reference CSV",
        type=["csv"],
    )

    st.caption(
        "Models are configured through .env."
    )


# ================================================
# DATASET INPUT LOADING
# ================================================

seeds = json.loads(
    SEED_PATH.read_text(encoding="utf-8")
)

if seed_upload:
    try:
        value = json.load(seed_upload)

        if not isinstance(value, list):
            raise ValueError(
                "Expected a JSON list of objects."
            )

        if not all(
            isinstance(item, dict)
            for item in value
        ):
            raise ValueError(
                "Every seed must be a JSON object."
            )

        seeds = value

    except (ValueError, json.JSONDecodeError) as exc:
        st.error(f"Invalid seed file: {exc}")
        st.stop()


refs = load_references(REF_PATH)

if reference_upload:
    refs = list(
        csv.DictReader(
            io.StringIO(
                reference_upload.getvalue().decode(
                    "utf-8-sig"
                )
            )
        )
    )


req = Request(
    domain=domain,
    topic=topic,
    count=count,
    difficulty=difficulty,
    mode=mode,
    threshold=threshold,
    max_revisions=revisions,
    require_reference=require_reference,
    max_candidates=max_candidates,
)


# ================================================
# GENERATION PIPELINE
# ================================================

section(
    "Generation Pipeline",
    "Four-stage multi-agent orchestration",
    "01",
)

columns = st.columns(
    [1.618, 1],
    gap="medium",
)

with columns[0]:
    process_card()

with columns[1]:
    verification_card()


left, right = st.columns([1, 1])

with left:
    generate = st.button(
        "▶ Generate Dataset",
        type="primary",
        use_container_width=True,
    )

with right:
    benchmark = st.button(
        "Compare Three Baselines",
        use_container_width=True,
    )


if generate or benchmark:

    try:
        llm = ModelClient()

        if benchmark:

            with st.spinner(
                "Running baseline experiments..."
            ):
                runs, baseline_folder = compare_and_export(
                    req,
                    refs,
                    seeds,
                    ROOT / "data/output",
                    llm,
                )

            st.session_state["benchmarks"] = runs
            st.session_state["baseline_folder"] = str(baseline_folder)

            st.success(
                "Baseline experiments completed."
            )

        else:

            pipeline = Pipeline(
                llm,
                refs,
                semantic=semantic,
            )

            progress_bar = st.progress(0)

            live = st.empty()
            stage_info = st.empty()

            def update(i, maximum, record, records):

                progress_bar.progress(
                    min(1.0, i / max(maximum, 1))
                )

                accepted = sum(
                    r.get("decision") == "accept"
                    for r in records
                )

                rejected = sum(
                    r.get("decision") == "reject"
                    for r in records
                )

                errors = sum(
                    r.get("decision") == "error"
                    for r in records
                )

                last_completed = (
                    records[-1].get("decision", "none")
                    if records
                    else "none yet"
                )

                if record.get("decision") == "working":

                    stage_info.info(
                        f"Candidate {i + 1}/{maximum} "
                        f"· Stage: {record.get('stage', 'starting')} "
                        f"· Revisions: {record.get('revisions', 0)}"
                    )

                else:
                    stage_info.empty()

                live.caption(
                    f"Completed: {len(records)} "
                    f"· Accepted: {accepted}/{req.count} "
                    f"· Rejected: {rejected} "
                    f"· Errors: {errors} "
                    f"· Last result: {last_completed}"
                )

            records, metrics, folder = run_batch(
                pipeline,
                req,
                seeds,
                ROOT / "data/output",
                update,
            )

            try:
                create_human_readable_outputs(folder)

            except Exception as exc:
                st.warning(
                    "Dataset generated, but readable "
                    f"report failed: {exc}"
                )

            st.session_state["latest_run"] = {
                "records": records,
                "metrics": metrics,
                "folder": str(folder),
            }

            progress_bar.progress(1.0)

            stage_info.success(
                "Generation completed successfully."
            )

            live.caption(
                f"Finished: {metrics['attempted']} attempts "
                f"· Accepted: {metrics['accepted']} "
                f"· Rejected: {metrics['rejected']} "
                f"· Errors: {metrics['errors']}"
            )

            if metrics["accepted"] < metrics["requested"]:
                st.warning(
                    "Target not reached. "
                    "Check rejected and errored samples."
                )

            else:
                st.success(
                    f"Dataset created in {folder}"
                )

    except Exception as exc:

        st.error(
            f"Execution failed: "
            f"{type(exc).__name__}: {exc}"
        )


# ================================================
# RUN ANALYTICS DASHBOARD
# ================================================

if "latest_run" in st.session_state:

    last = st.session_state["latest_run"]

    records = last["records"]
    metrics = last["metrics"]
    folder = Path(last["folder"])

    st.divider()

    section(
        "Run Analytics",
        "Dataset metrics, quality scores and exports",
        "02",
    )

    a, b, c, d, e = st.columns(5)

    a.metric(
        "Accepted",
        metrics["accepted"],
    )

    b.metric(
        "Rejected",
        metrics["rejected"],
    )

    c.metric(
        "Errors",
        metrics["errors"],
    )

    d.metric(
        "Acceptance",
        f'{metrics["acceptance_rate"]:.0%}',
    )

    e.metric(
        "Total Tokens",
        metrics["input_tokens"]
        + metrics["output_tokens"],
    )

    st.caption(
        "Distinct-2: "
        f'{metrics.get("distinct_2", "N/A")} '
        "· Duplicate Rejections: "
        f'{metrics.get("duplicate_rejections", 0)}'
    )

    st.caption(
        f'Elapsed: {metrics.get("latency_seconds", 0)} s '
        "· Independent factual accuracy: not measured"
    )

    table_rows = []

    for record in records:

        sample = record.get("sample") or {}
        critique = record.get("critique") or {}
        verification = record.get("verification") or {}

        table_rows.append({
            "trust_tier": record.get("trust_tier", "unverified"),
            "decision": record.get("decision"),
            "instruction": sample.get(
                "instruction", ""
            ),
            "quality_score": critique.get("score"),
            "verification": verification.get(
                "status", ""
            ),
            "revisions": record.get(
                "revisions", 0
            ),
            "reasons": " | ".join(
                record.get("notes") or []
            ),
        })

    table = pd.DataFrame(table_rows)

    st.dataframe(
        table,
        use_container_width=True,
        hide_index=True,
    )

    if not table.empty:

        st.plotly_chart(
            px.histogram(
                table,
                x="decision",
                title="Outcome Distribution",
            ),
            use_container_width=True,
        )

    st.markdown("### Dataset Downloads")

    original_files = [
        ("accepted.jsonl", "application/x-ndjson"),
        ("provisional.jsonl", "application/x-ndjson"),
        ("verified.jsonl", "application/x-ndjson"),
        ("accepted.csv", "text/csv"),
        ("rejected.jsonl", "application/x-ndjson"),
        ("metrics.json", "application/json"),
    ]

    for name, mime in original_files:

        path = folder / name

        if path.exists():
            st.download_button(
                f"↓ Download {name}",
                data=path.read_bytes(),
                file_name=name,
                mime=mime,
                key=f"original_{name}",
            )

    section(
        "Dataset Gallery",
        "Explore accepted questions and answers",
        "03",
    )

    accepted_samples = [
        record
        for record in records
        if record.get("decision") == "accept"
    ]

    if accepted_samples:

        for index, item in enumerate(
            accepted_samples, 1
        ):

            sample = item.get("sample") or {}
            critique = item.get("critique") or {}
            verification = (
                item.get("verification") or {}
            )

            title = str(
                sample.get("instruction")
                or "Untitled"
            )[:100]

            with st.expander(
                f"Example {index}: {title}"
            ):

                st.markdown(
                    "**Question / Instruction**"
                )

                st.write(
                    sample.get("instruction")
                    or "Not available"
                )

                st.markdown(
                    "**Answer / Response**"
                )

                st.write(
                    sample.get("response")
                    or "Not available"
                )

                st.caption(
                    f"Critic Score: "
                    f'{critique.get("score", "N/A")} '
                    f"· Verification: "
                    f'{verification.get("status", "unverified")}'
                )

    else:
        st.info("No accepted records in this run.")

    st.markdown(
        "### Human-Readable Reports"
    )

    readable_files = [
        ("human_readable_report.md", "text/markdown"),
        ("human_readable_report.html", "text/html"),
        ("accepted_readable.csv", "text/csv"),
        ("rejected_readable.csv", "text/csv"),
    ]

    for name, mime in readable_files:

        path = folder / name

        if path.exists():
            st.download_button(
                f"↓ Download {name}",
                data=path.read_bytes(),
                file_name=name,
                mime=mime,
                key=f"readable_{name}",
            )

    with st.expander(
        "Agent Event Logs and Audit Records"
    ):
        for i, record in enumerate(records):

            st.markdown(
                f"**Candidate {i + 1} — "
                f"{record.get('decision')}**"
            )

            st.json(
                record.get("events", [])
            )


# ================================================
# BASELINE COMPARISON
# ================================================

if "benchmarks" in st.session_state:

    st.divider()

    section(
        "Baseline Comparison",
        "Compare multi-agent generation methods",
        "04",
    )

    df = pd.DataFrame(
        st.session_state["benchmarks"]
    )

    st.dataframe(
        df,
        use_container_width=True,
    )

    st.plotly_chart(
        px.bar(
            df,
            x="mode",
            y="acceptance_rate",
            title="Acceptance Rate by Mode",
        ),
        use_container_width=True,
    )

    st.caption(
        "Acceptance rate is not equivalent "
        "to independently verified accuracy. All reference-supported results remain provisional."
    )

    baseline_folder = Path(st.session_state.get("baseline_folder", ""))
    if baseline_folder.is_dir():
        st.markdown("### Download Baseline Evidence")
        for filename, mime in [
            ("baseline_summary.csv", "text/csv"),
            ("baseline_manifest.json", "application/json"),
            ("baseline_report.md", "text/markdown"),
        ]:
            report = baseline_folder / filename
            if report.exists():
                st.download_button(
                    f"Download {filename}",
                    data=report.read_bytes(),
                    file_name=filename,
                    mime=mime,
                    key=f"baseline_{filename}",
                )


# ================================================
# MULTIMODAL DATASET STUDIO
# ================================================

st.divider()

section(
    "Multimodal Creation Studio",
    "Generate and evaluate synthetic multimedia",
    "05",
)

st.caption(
    "Text: Llama 3.2 · "
    "Image: Stable Diffusion · "
    "Audio: Local speech synthesis"
)

image_tab, audio_tab, evaluate_tab, critic_tab = (
    st.tabs([
        "🖼️ Images",
        "🔊 Audio",
        "📋 Accuracy Audit",
        "🧪 Quality Critic",
    ])
)


def dataset_zip(folder):

    memory = io.BytesIO()

    with zipfile.ZipFile(
        memory,
        "w",
        compression=zipfile.ZIP_DEFLATED,
    ) as archive:

        for path in folder.rglob("*"):

            if path.is_file():

                archive.write(
                    path,
                    arcname=path.relative_to(folder),
                )

    memory.seek(0)

    return memory.getvalue()


# ================================================
# IMAGE GENERATION TAB
# ================================================

with image_tab:

    st.markdown(
        "Generate synthetic images using "
        "**Stable Diffusion** or procedural rendering."
    )

    image_count = st.number_input(
        "Number of Images",
        1,
        50,
        5,
        key="image_count",
    )

    image_backend = st.radio(
        "Image Backend",
        [
            "Procedural (offline, reliable)",
            "Diffusion (optional AI model)",
        ],
        horizontal=True,
    )

    diffusion_prompt = ""

    if "Diffusion" in image_backend:

        diffusion_prompt = st.text_input(
            "Diffusion Prompt",
            (
                "Photorealistic modern sedan, "
                "full vehicle visible, natural daylight"
            ),
        )

    if st.button(
        "Generate Image Dataset",
        type="primary",
        key="image_generate",
    ):

        try:
            from multimodal.image_engine import (
                generate_procedural_images,
                generate_diffusion_images,
            )

            folder = (
                ROOT
                / "data/output"
                / (
                    "images_"
                    + datetime.now(
                        timezone.utc
                    ).strftime("%Y%m%dT%H%M%S")
                )
            )

            with st.spinner(
                "Creating images and metadata..."
            ):

                if image_backend.startswith(
                    "Procedural"
                ):

                    rows = generate_procedural_images(
                        folder,
                        int(image_count),
                    )

                else:

                    prompts = [
                        f"{diffusion_prompt}, variation {i + 1}"
                        for i in range(
                            int(image_count)
                        )
                    ]

                    rows = generate_diffusion_images(
                        folder,
                        prompts,
                    )

            create_multimodal_readable_report(
                folder,
                rows,
                "image",
            )

            st.session_state["last_images"] = str(
                folder
            )

            st.success(
                f"Generated {len(rows)} image files."
            )

        except Exception as exc:

            st.error(
                f"Image generation failed: "
                f"{type(exc).__name__}: {exc}"
            )

    if st.session_state.get("last_images"):

        folder = Path(
            st.session_state["last_images"]
        )

        metadata_file = folder / "metadata.jsonl"

        if folder.exists() and metadata_file.exists():

            rows = [
                json.loads(line)
                for line in metadata_file.read_text(
                    encoding="utf-8"
                ).splitlines()
                if line.strip()
            ]

            st.dataframe(
                pd.DataFrame(rows),
                hide_index=True,
                use_container_width=True,
            )

            preview_columns = st.columns(2)

            for i, row in enumerate(rows[:4]):

                with preview_columns[i % 2]:

                    st.image(
                        str(folder / row["path"]),
                        caption=row.get(
                            "caption",
                            "Generated image",
                        ),
                        use_container_width=True,
                    )

            manifest = (
                folder / "human_readable_manifest.md"
            )

            if manifest.exists():

                st.download_button(
                    "Download Image Manifest",
                    manifest.read_bytes(),
                    file_name="image_report.md",
                    mime="text/markdown",
                )

            st.download_button(
                "Download Image Dataset ZIP",
                dataset_zip(folder),
                file_name=folder.name + ".zip",
                mime="application/zip",
            )


# ================================================
# AUDIO GENERATION TAB
# ================================================

with audio_tab:

    st.markdown(
        "Generate speech datasets with "
        "WAV audio and matching transcript metadata."
    )

    audio_text = st.text_area(
        "Scripts — one script per line",
        height=100,
        key="audio_text",
    )

    speech_rate = st.slider(
        "Speech Rate",
        120,
        210,
        165,
    )

    if st.button(
        "Generate Audio Dataset",
        type="primary",
        key="audio_generate",
    ):

        try:
            from multimodal.audio_engine import (
                generate_audio
            )

            scripts = [
                line.strip()
                for line in audio_text.splitlines()
                if line.strip()
            ] or None

            folder = (
                ROOT
                / "data/output"
                / (
                    "audio_"
                    + datetime.now(
                        timezone.utc
                    ).strftime("%Y%m%dT%H%M%S")
                )
            )

            with st.spinner(
                "Rendering synthetic speech..."
            ):

                rows = generate_audio(
                    folder,
                    scripts,
                    speech_rate,
                )

            create_multimodal_readable_report(
                folder,
                rows,
                "audio",
            )

            st.session_state["last_audio"] = str(
                folder
            )

            st.success(
                f"Generated {len(rows)} audio clips."
            )

        except Exception as exc:

            st.error(
                f"Audio generation failed: "
                f"{type(exc).__name__}: {exc}"
            )

    if st.session_state.get("last_audio"):

        folder = Path(
            st.session_state["last_audio"]
        )

        metadata_file = folder / "metadata.jsonl"

        if folder.exists() and metadata_file.exists():

            rows = [
                json.loads(line)
                for line in metadata_file.read_text(
                    encoding="utf-8"
                ).splitlines()
                if line.strip()
            ]

            st.dataframe(
                pd.DataFrame(rows),
                hide_index=True,
                use_container_width=True,
            )

            for row in rows[:3]:

                st.write(
                    row.get("transcript", "")
                )

                st.audio(
                    str(folder / row["path"])
                )

            manifest = (
                folder / "human_readable_manifest.md"
            )

            if manifest.exists():

                st.download_button(
                    "Download Audio Manifest",
                    manifest.read_bytes(),
                    file_name="audio_report.md",
                    mime="text/markdown",
                )

            st.download_button(
                "Download Audio Dataset ZIP",
                dataset_zip(folder),
                file_name=folder.name + ".zip",
                mime="application/zip",
            )


# ================================================
# ACCURACY AUDIT TAB
# ================================================

with evaluate_tab:

    st.markdown(
        "**Independent accuracy validation**"
    )

    st.info(
        "A high model Critic score does not prove "
        "factual correctness. Reference-supported "
        "claims need separate validation."
    )

    if "latest_run" in st.session_state:

        records = (
            st.session_state["latest_run"]["records"]
        )

        rows = []

        for i, record in enumerate(records):

            if record.get("decision") != "accept":
                continue

            sample = record.get("sample") or {}

            verification = (
                record.get("verification") or {}
            )

            rows.append({
                "id": f"candidate_{i + 1:04d}",
                "instruction": sample.get(
                    "instruction", ""
                ),
                "response": sample.get(
                    "response", ""
                ),
                "verification": verification.get(
                    "status", ""
                ),
                "human_correct": "",
                "source_url": "",
                "reviewer_notes": "",
            })

        if rows:

            st.download_button(
                "Download Accuracy Audit CSV",
                pd.DataFrame(rows).to_csv(
                    index=False
                ).encode("utf-8"),
                file_name="human_accuracy_review.csv",
                mime="text/csv",
            )

        else:
            st.info(
                "No accepted text samples available."
            )

    else:
        st.info(
            "Generate a text dataset first."
        )


# ================================================
# MULTIMODAL QUALITY CRITIC TAB
# ================================================

with critic_tab:

    st.markdown(
        "### Automated Multimodal Quality Critic"
    )

    st.write(
        "Evaluate existing image and audio datasets "
        "for integrity, technical quality and duplication."
    )

    # st.info(
    #     "Technical quality scores do not measure "
    #     "full prompt alignment or transcription accuracy."
    # )

    dataset_choices = {}

    output_root = (
        ROOT / "data" / "output"
    )

    if output_root.exists():

        for candidate in sorted(
            output_root.iterdir(),
            reverse=True,
        ):

            metadata = (
                candidate / "metadata.jsonl"
            )

            if (
                candidate.is_dir()
                and metadata.is_file()
            ):

                dataset_choices[
                    candidate.name
                ] = candidate

    if not dataset_choices:

        st.warning(
            "No image or audio datasets found. "
            "Generate a dataset first."
        )

    else:

        selected_dataset = st.selectbox(
            "Select Dataset",
            list(dataset_choices.keys()),
        )

        target = dataset_choices[
            selected_dataset
        ]

        use_clip_critic = st.checkbox(
            "Enable CLIP image-prompt alignment (optional model download)",
            value=False,
            key="use_clip_critic",
            help="Uses an additional local vision model; scores are heuristic, not verified accuracy.",
        )

        evaluation_mode = st.radio(
            "Image alignment prompt source",
            ["Use prompt saved with each image", "Use one custom prompt for all images"],
            horizontal=True,
            key="critic_prompt_mode",
            disabled=not use_clip_critic,
            help="Enable CLIP first, then choose the saved generation prompt for each image or test every image against a new prompt.",
        )
        custom_evaluation_prompt = None
        if evaluation_mode == "Use one custom prompt for all images":
            custom_evaluation_prompt = st.text_area(
                "Prompt to evaluate against",
                placeholder="One modern red sedan, full vehicle visible, parked on a road in daylight",
                height=95,
                key="critic_custom_prompt",
            )
            st.caption("All image samples in this dataset will be compared with exactly this prompt.")
        if use_clip_critic:
            st.caption("CLIP returns a cosine similarity. The displayed 0–100 alignment index is a heuristic, not an accuracy percentage.")

        if st.button(
            "Run Quality Critic",
            type="primary",
            key="run_multimodal_critic",
        ):

            try:
                from multimodal.quality_critic import (
                    audit_dataset
                )

                with st.spinner(
                    "Evaluating dataset..."
                ):

                    critic_rows, critic_stats = (
                        audit_dataset(
                            target,
                            use_clip=use_clip_critic,
                            prompt_override=custom_evaluation_prompt if use_clip_critic else None,
                        )
                    )

                st.session_state[
                    "last_critic_dir"
                ] = str(target)

                st.success(
                    "Quality evaluation completed!"
                )

            except Exception as exc:

                st.error(
                    f"Critic failed: "
                    f"{type(exc).__name__}: {exc}"
                )

        last_critic_dir = st.session_state.get(
            "last_critic_dir"
        )

        critic_file = (
            target / "critic_results.jsonl"
        )

        if (
            last_critic_dir == str(target)
            and critic_file.exists()
        ):

            critic_rows = [
                json.loads(line)
                for line in critic_file.read_text(
                    encoding="utf-8"
                ).splitlines()
                if line.strip()
            ]

            metrics_file = (
                target / "critic_metrics.json"
            )

            critic_stats = {}

            if metrics_file.exists():

                critic_stats = json.loads(
                    metrics_file.read_text(
                        encoding="utf-8"
                    )
                )

            if critic_stats.get("clip_enabled"):
                align_mean = critic_stats.get("mean_alignment_score")
                combined_mean = critic_stats.get("mean_combined_score")
                a_col, b_col = st.columns(2)
                a_col.metric("Avg. CLIP alignment index", f"{align_mean:.1f}/100" if align_mean is not None else "N/A")
                b_col.metric("Avg. combined heuristic index", f"{combined_mean:.1f}/100" if combined_mean is not None else "N/A")
                st.caption("Combined index = 50% technical score + 50% CLIP index. Neither metric is a calibrated accuracy percentage.")

            col1, col2, col3, col4 = st.columns(4)

            col1.metric(
                "Evaluated",
                critic_stats.get(
                    "evaluated", 0
                ),
            )

            col2.metric(
                "Accepted (technical)",
                critic_stats.get("accepted_technical", 0),
            )

            col3.metric(
                "Rejected",
                critic_stats.get(
                    "rejected", 0
                ),
            )

            col4.metric(
                "Needs Review",
                critic_stats.get(
                    "needs_review", 0
                ),
            )

            if critic_rows:

                display_rows = []

                for result in critic_rows:

                    display_rows.append({
                        "ID": result.get("id", ""),
                        "Modality": result.get(
                            "modality", ""
                        ),
                        "Decision": result.get(
                            "decision", ""
                        ),
                        "Quality Score": result.get(
                            "quality_score", 0
                        ),
                        "Trust Tier": result.get("trust_tier", "unknown"),
                        "Prompt Evaluated": result.get("evaluation_prompt"),
                        "CLIP Similarity": result.get("prompt_similarity"),
                        "Alignment Index /100": result.get("alignment_score"),
                        "Combined Index /100": result.get("combined_score"),
                        "Reasons": "; ".join(
                            result.get(
                                "reasons", []
                            )
                        ),
                    })

                st.dataframe(
                    pd.DataFrame(display_rows),
                    use_container_width=True,
                    hide_index=True,
                )

            st.markdown(
                "### Download Critic Reports"
            )

            report_files = [
                (
                    "critic_report.md",
                    "text/markdown",
                ),
                (
                    "critic_results.csv",
                    "text/csv",
                ),
                (
                    "critic_results.jsonl",
                    "application/x-ndjson",
                ),
                (
                    "critic_metrics.json",
                    "application/json",
                ),
            ]

            for name, mime in report_files:

                report_path = (
                    target / name
                )

                if report_path.exists():

                    st.download_button(
                        f"Download {name}",
                        data=report_path.read_bytes(),
                        file_name=name,
                        mime=mime,
                        key=f"critic_{name}",
                    )

            st.caption(
                "File-quality evaluation does not "
                "establish independent factual accuracy."
            )


# ================================================
# FOOTER
# ================================================

footer()
