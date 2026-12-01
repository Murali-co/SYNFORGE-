"""Trust tier and baseline comparison regression tests (no live model calls)."""
import csv
import json
from pathlib import Path
import pytest
pytest.importorskip('langgraph')
from pipeline.orchestrator import classify_trust, run_batch, Pipeline
from pipeline.schemas import Request
from experiments.compare import compare_and_export
from services.llm_client import LLMResult

REFERENCE = [dict(id='P0301',expected_phrase='cylinder 1 misfire',review_status='verified',source_url='https://example.org/manual')]

class FakeLLM:
    def __init__(self):
        self.n = 0
    def json_call(self, role, system, user):
        if role == 'critic':
            return LLMResult(dict(relevance=5,clarity=5,completeness=5,apparent_correctness=5,problems=[],suggestion=''),8,5,0.01,None)
        self.n += 1
        return LLMResult(dict(instruction=f'What does OBD-II code P0301 indicate? Example {self.n}',
                  response='It indicates a cylinder 1 misfire.',domain='automotive diagnostics',
                  difficulty='easy',reference_id='P0301',persona='technician'),8,5,0.01,None)

def test_trust_categories_cannot_be_falsely_verified():
    assert classify_trust({'decision':'accept','verification':{'status':'reference_supported'}}) == 'reference_supported_provisional'
    assert classify_trust({'decision':'accept','verification':{'status':'unverified'}}) == 'unverified'
    assert classify_trust({'decision':'reject','verification':{'status':'reference_supported'}}) == 'rejected_or_error'

def test_trust_exports_are_additive(tmp_path):
    records, metrics, folder = run_batch(Pipeline(FakeLLM(),REFERENCE),
        Request(count=1,mode='full',require_reference=True,max_candidates=1),output_root=tmp_path)
    assert metrics['accepted']==1
    assert metrics['independently_verified']==0
    assert metrics['reference_supported_provisional']==1
    assert records[0]['trust_tier']=='reference_supported_provisional'
    assert records[0]['independently_verified'] is False
    assert (folder/'verified.jsonl').read_text()==''
    assert len((folder/'provisional.jsonl').read_text().splitlines())==1
    with (folder/'accepted.csv').open(encoding='utf-8') as f:
        row = next(csv.DictReader(f))
    assert row['trust_tier']=='reference_supported_provisional'
    assert (folder/'accepted.jsonl').exists()

def test_baseline_evidence_files(tmp_path):
    runs, folder = compare_and_export(Request(count=1,max_candidates=1),REFERENCE,
                                    [{'id':'seed1'}], output_root=tmp_path, llm=FakeLLM())
    assert [r['mode'] for r in runs]==['single_prompt','generator_only','full']
    manifest=json.loads((folder/'baseline_manifest.json').read_text())
    assert manifest['request']['max_candidates']==1
    assert len(manifest['summary'])==3
    assert all(row['independently_verified']==0 for row in manifest['summary'])
    assert all(row['mean_critic_score'] is None for row in manifest['summary'][:2])
    assert (folder/'baseline_summary.csv').exists()
    assert (folder/'baseline_report.md').exists()
