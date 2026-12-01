"""Run fair(ish) prompt baselines; all outputs remain raw for independent checking."""
import csv
import json
from datetime import datetime, timezone
from uuid import uuid4
from pathlib import Path
from pipeline.schemas import Request
from pipeline.orchestrator import Pipeline, run_batch
from services.llm_client import ModelClient


def compare(base_request: Request, references, seeds, output_root='data/output', llm=None):
    llm = llm or ModelClient()
    runs = []
    for mode in ('single_prompt', 'generator_only', 'full'):
        req = base_request.model_copy(update={'mode': mode})
        _, metrics, folder = run_batch(Pipeline(llm, references, semantic=False), req, seeds,
                                       output_root=output_root)
        runs.append({'mode': mode, 'folder': str(folder), **metrics})
    return runs

if __name__ == '__main__':
    from dotenv import load_dotenv
    from pipeline.orchestrator import load_references
    load_dotenv()
    root = Path(__file__).resolve().parents[1]
    import os
    os.chdir(root)
    seeds = json.loads(Path('data/seeds/automotive_seeds.json').read_text())
    runs = compare(Request(count=6), load_references('data/reference/automotive_reference.csv'), seeds)
    print(json.dumps(runs, indent=2))


def compare_and_export(base_request: Request, references, seeds, output_root='data/output', llm=None):
    """Run the existing three baseline modes and export a reproducible summary.

    No scores are invented. Only the full mode invokes the AI critic, so
    critic-score cells for other modes are blank. This is not a blinded
    factual-accuracy experiment, and model sampling can be stochastic.
    """
    base = base_request.model_copy(update={'max_candidates': (
        base_request.max_candidates or min(2000, base_request.count * 3)
    )})
    runs = compare(base, references, seeds, output_root=output_root, llm=llm)
    root = Path(output_root)
    folder = root / ('baseline_comparison_' + datetime.now(timezone.utc).strftime('%Y%m%dT%H%M%S') + '_' + uuid4().hex[:6])
    folder.mkdir(parents=True, exist_ok=False)

    summary = []
    for run in runs:
        summary.append({
            'mode': run['mode'],
            'requested': run.get('requested'),
            'attempted': run.get('attempted'),
            'accepted': run.get('accepted'),
            'rejected': run.get('rejected'),
            'errors': run.get('errors'),
            'acceptance_rate': run.get('acceptance_rate'),
            'reference_supported_provisional': run.get('reference_supported_provisional', 0),
            'unverified_accepted': run.get('unverified_accepted', 0),
            'independently_verified': 0,
            'duplicate_rejections': run.get('duplicate_rejections'),
            'distinct_2': run.get('distinct_2'),
            'mean_critic_score': run.get('mean_critic_score') if run['mode'] == 'full' else None,
            'input_tokens': run.get('input_tokens'),
            'output_tokens': run.get('output_tokens'),
            'latency_seconds': run.get('latency_seconds'),
            'folder': run['folder'],
        })

    with (folder / 'baseline_summary.csv').open('w', encoding='utf-8-sig', newline='') as file:
        writer = csv.DictWriter(file, fieldnames=list(summary[0].keys()))
        writer.writeheader()
        writer.writerows(summary)

    manifest = {
        'created_utc': datetime.now(timezone.utc).isoformat(),
        'request': base.model_dump(),
        'seed_count': len(seeds or []),
        'reference_count': len(references or []),
        'modes': ['single_prompt', 'generator_only', 'full'],
        'method_note': 'Same domain, topic, target, attempt budget, seed ordering and reference list. Pipeline behavior changes by mode.',
        'limitations': [
            'Model sampling and retries may differ, so this is a controlled configuration comparison, not identical generated samples.',
            'Acceptance is not independent factual accuracy.',
            'Only full mode runs the AI critic; blank scores for other modes are not zeros.',
            'URL and reviewed reference metadata were not independently fetched or verified by this run.',
        ],
        'summary': summary,
    }
    (folder / 'baseline_manifest.json').write_text(json.dumps(manifest, indent=2), encoding='utf-8')
    lines = ['# SynForge Baseline Evaluation', '', '## Configuration', '',
             f"- Domain: {base.domain}", f"- Topic: {base.topic}",
             f"- Difficulty: {base.difficulty}", f"- Target: {base.count}",
             f"- Maximum attempts per mode: {base.max_candidates}",
             f"- Critic threshold (full mode): {base.threshold}",
             f"- Reference enforcement: {base.require_reference}", '',
             '## Observed results', '',
             '| Mode | Attempted | Accepted | Rejected | Errors | Acceptance | Independently verified |',
             '|---|---:|---:|---:|---:|---:|---:|']
    for row in summary:
        lines.append(f"| {row['mode']} | {row['attempted']} | {row['accepted']} | {row['rejected']} | {row['errors']} | {row['acceptance_rate']:.1%} | 0 |")
    lines += ['', '## Interpretation', '',
              'Acceptance rate measures the pipeline acceptance policy, not factual correctness.',
              'No independently reviewed accuracy score is claimed.',
              'Baseline modes differ in quality checks; acceptance rates are not directly equivalent quality measures.',
              '', '## Limitations', '']
    lines += ['- '+note for note in manifest['limitations']]
    (folder / 'baseline_report.md').write_text('\n'.join(lines)+'\n', encoding='utf-8')
    return runs, folder
