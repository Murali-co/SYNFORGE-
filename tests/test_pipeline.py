import pytest
pytest.importorskip('langgraph')
from pipeline.orchestrator import Pipeline, run_batch
from pipeline.schemas import Request
from services.llm_client import LLMResult

class FakeLLM:
    calls = 0
    def json_call(self, role, system, user):
        self.calls += 1
        if role == 'critic':
            payload = dict(relevance=5,clarity=5,completeness=5,apparent_correctness=5,problems=[],suggestion='')
        else:
            code = 'P0301'
            payload = dict(instruction=f'What does automotive OBD-II code {code} indicate? Example {self.calls}',
                           response='It indicates a cylinder 1 misfire.',domain='automotive diagnostics',
                           difficulty='easy',reference_id=code,persona='technician')
        return LLMResult(payload,8,5,0.01,0.00001)

REFERENCE = [dict(id='P0301', expected_phrase='cylinder 1 misfire', source_url='https://example.org/manual',review_status='verified')]

def test_end_to_end_one_sample(tmp_path):
    llm = FakeLLM()
    pipeline = Pipeline(llm, REFERENCE)
    records, meta, folder = run_batch(pipeline, Request(count=1, mode='full', max_candidates=1, require_reference=True),output_root=tmp_path)
    assert meta['accepted'] == 1
    assert records[0]['verification']['status'] == 'reference_supported'
    assert (folder/'accepted.jsonl').exists()
    assert (folder/'accepted.csv').exists()
    assert (folder/'metrics.json').exists()
    assert meta['accuracy'] is None


def test_duplicate_rejected(tmp_path):
    llm = FakeLLM()
    pipeline = Pipeline(llm, REFERENCE)
    req = Request(count=2,mode='generator_only',max_candidates=2)
    # The fake makes distinct instructions; change its implementation to duplicate them.
    from types import MethodType
    def same(self, role, system, user):
        if role == 'critic':
            return LLMResult(dict(relevance=5,clarity=5,completeness=5,apparent_correctness=5),1,1,0,0)
        return LLMResult(dict(instruction='What does automotive OBD-II code P0301 indicate?',
             response='It indicates a cylinder 1 misfire.', domain='automotive diagnostics',difficulty='easy',reference_id='P0301',persona='technician'),1,1,0,0)
    llm.json_call = MethodType(same, llm)
    results, metrics, _ = run_batch(pipeline, req, output_root=tmp_path)
    assert metrics['accepted'] == 1
    assert metrics['rejected'] == 1
    assert results[1]['decision']=='reject'
