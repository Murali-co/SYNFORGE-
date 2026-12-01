from __future__ import annotations

import json
from pathlib import Path
from typing import List, Dict, Any
import pandas as pd


def _read_jsonl(path: Path) -> List[Dict[str, Any]]:
    rows = []
    if not path.exists():
        return rows
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line:
            continue
        rows.append(json.loads(line))
    return rows


def _safe_write(path: Path, content: str):
    path.write_text(content, encoding="utf-8")


def create_human_readable_outputs(run_dir: str | Path):
    run_dir = Path(run_dir)

    accepted_jsonl = run_dir / "accepted.jsonl"
    rejected_jsonl = run_dir / "rejected.jsonl"
    metrics_json = run_dir / "metrics.json"

    accepted = _read_jsonl(accepted_jsonl)
    rejected = _read_jsonl(rejected_jsonl)

    metrics = {}
    if metrics_json.exists():
        metrics = json.loads(metrics_json.read_text(encoding="utf-8"))

    accepted_df = pd.DataFrame(accepted)
    rejected_df = pd.DataFrame(rejected)

    # readable csv
    if not accepted_df.empty:
        accepted_df.to_csv(run_dir / "accepted_readable.csv", index=False)
    if not rejected_df.empty:
        rejected_df.to_csv(run_dir / "rejected_readable.csv", index=False)

    accepted_count = len(accepted)
    rejected_count = len(rejected)
    total = accepted_count + rejected_count
    acceptance_rate = (accepted_count / total * 100) if total else 0.0

    md_lines = []
    md_lines.append("# SynForge Human-Readable Report")
    md_lines.append("")
    md_lines.append("## Summary")
    md_lines.append("")
    md_lines.append(f"- Accepted: **{accepted_count}**")
    md_lines.append(f"- Rejected: **{rejected_count}**")
    md_lines.append(f"- Acceptance Rate: **{acceptance_rate:.2f}%**")
    md_lines.append(f"- Metrics File Present: **{'Yes' if metrics else 'No'}**")
    md_lines.append("")

    if metrics:
        md_lines.append("## Metrics")
        md_lines.append("")
        for k, v in metrics.items():
            md_lines.append(f"- **{k}**: {v}")
        md_lines.append("")

    md_lines.append("## Accepted Records")
    md_lines.append("")
    if accepted:
        for idx, row in enumerate(accepted, start=1):
            instruction = row.get("instruction", "N/A")
            response = row.get("response", row.get("answer", "N/A"))
            score = row.get("quality_score", "N/A")
            verification = row.get("verification", "N/A")
            reasons = row.get("reasons", "N/A")

            md_lines.append(f"### {idx}. {instruction}")
            md_lines.append(f"- **Response:** {response}")
            md_lines.append(f"- **Quality Score:** {score}")
            md_lines.append(f"- **Verification:** {verification}")
            md_lines.append(f"- **Reasons:** {reasons}")
            md_lines.append("")
    else:
        md_lines.append("No accepted records.")
        md_lines.append("")

    md_lines.append("## Rejected Records")
    md_lines.append("")
    if rejected:
        for idx, row in enumerate(rejected, start=1):
            instruction = row.get("instruction", "N/A")
            response = row.get("response", row.get("answer", "N/A"))
            score = row.get("quality_score", "N/A")
            verification = row.get("verification", "N/A")
            reasons = row.get("reasons", "N/A")

            md_lines.append(f"### {idx}. {instruction}")
            md_lines.append(f"- **Response:** {response}")
            md_lines.append(f"- **Quality Score:** {score}")
            md_lines.append(f"- **Verification:** {verification}")
            md_lines.append(f"- **Reasons:** {reasons}")
            md_lines.append("")
    else:
        md_lines.append("No rejected records.")
        md_lines.append("")

    md_report = "\n".join(md_lines)
    _safe_write(run_dir / "human_readable_report.md", md_report)

    html_parts = []
    html_parts.append("<html><head><meta charset='utf-8'><title>SynForge Report</title>")
    html_parts.append("""
    <style>
    body { font-family: Arial, sans-serif; margin: 30px; background: #111; color: #eee; }
    h1, h2, h3 { color: #7cc7ff; }
    .card { background: #1b1b1b; border: 1px solid #333; padding: 16px; margin-bottom: 16px; border-radius: 10px; }
    .small { color: #aaa; font-size: 0.95em; }
    </style>
    """)
    html_parts.append("</head><body>")
    html_parts.append("<h1>SynForge Human-Readable Report</h1>")

    html_parts.append("<div class='card'>")
    html_parts.append("<h2>Summary</h2>")
    html_parts.append(f"<p><b>Accepted:</b> {accepted_count}</p>")
    html_parts.append(f"<p><b>Rejected:</b> {rejected_count}</p>")
    html_parts.append(f"<p><b>Acceptance Rate:</b> {acceptance_rate:.2f}%</p>")
    html_parts.append("</div>")

    if metrics:
        html_parts.append("<div class='card'><h2>Metrics</h2>")
        for k, v in metrics.items():
            html_parts.append(f"<p><b>{k}</b>: {v}</p>")
        html_parts.append("</div>")

    html_parts.append("<div class='card'><h2>Accepted Records</h2>")
    if accepted:
        for idx, row in enumerate(accepted, start=1):
            instruction = row.get("instruction", "N/A")
            response = row.get("response", row.get("answer", "N/A"))
            score = row.get("quality_score", "N/A")
            verification = row.get("verification", "N/A")
            reasons = row.get("reasons", "N/A")

            html_parts.append(f"<h3>{idx}. {instruction}</h3>")
            html_parts.append(f"<p><b>Response:</b> {response}</p>")
            html_parts.append(f"<p><b>Quality Score:</b> {score}</p>")
            html_parts.append(f"<p><b>Verification:</b> {verification}</p>")
            html_parts.append(f"<p class='small'><b>Reasons:</b> {reasons}</p>")
    else:
        html_parts.append("<p>No accepted records.</p>")
    html_parts.append("</div>")

    html_parts.append("<div class='card'><h2>Rejected Records</h2>")
    if rejected:
        for idx, row in enumerate(rejected, start=1):
            instruction = row.get("instruction", "N/A")
            response = row.get("response", row.get("answer", "N/A"))
            score = row.get("quality_score", "N/A")
            verification = row.get("verification", "N/A")
            reasons = row.get("reasons", "N/A")

            html_parts.append(f"<h3>{idx}. {instruction}</h3>")
            html_parts.append(f"<p><b>Response:</b> {response}</p>")
            html_parts.append(f"<p><b>Quality Score:</b> {score}</p>")
            html_parts.append(f"<p><b>Verification:</b> {verification}</p>")
            html_parts.append(f"<p class='small'><b>Reasons:</b> {reasons}</p>")
    else:
        html_parts.append("<p>No rejected records.</p>")
    html_parts.append("</div>")

    html_parts.append("</body></html>")
    html_report = "\n".join(html_parts)
    _safe_write(run_dir / "human_readable_report.html", html_report)

    return {
        "markdown": str(run_dir / "human_readable_report.md"),
        "html": str(run_dir / "human_readable_report.html"),
        "accepted_csv": str(run_dir / "accepted_readable.csv"),
        "rejected_csv": str(run_dir / "rejected_readable.csv"),
    }