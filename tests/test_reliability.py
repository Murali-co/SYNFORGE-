"""Regression tests for common small local LLM failures."""
from services.llm_client import LLMResult
from agents.generator import GeneratorAgent
from agents.critic import CriticAgent
from agents.verifier import VerifierAgent
from pipeline.schemas import Sample
from types import SimpleNamespace


class ScriptedLLM:
    def __init__(self, answers):
        self.answers = iter(answers)
        self.calls = 0
    def json_call(self, role, system, user):
        self.calls += 1
        return LLMResult(next(self.answers), 10, 5, 0.01, None)


def test_generator_repairs_schema_without_changing_answer():
    good = dict(instruction='What does code P0301 indicate for an engine?',
                response='P0301 indicates a cylinder 1 misfire.',
                domain='automotive diagnostics', difficulty='easy', reference_id='P0301', persona='technician')
    llm = ScriptedLLM([{'instruction':'?', 'response':'bad'},good])
    sample, usage = GeneratorAgent(llm).run('automotive diagnostics','OBD codes','easy','technician')
    assert sample.response == good['response']
    assert llm.calls == 2
    assert usage.input_tokens == 20
    assert usage.output_tokens == 10


def test_generator_normalizes_only_request_metadata():
    payload = dict(instruction='What does code P0301 indicate for an engine?',
                   response='P0301 indicates a cylinder 1 misfire.',
                   difficulty='intermediate', domain='other')
    sample, _ = GeneratorAgent(ScriptedLLM([payload])).run('automotive diagnostics','OBD codes','medium','technician')
    assert sample.difficulty == 'medium'
    assert sample.domain == 'automotive diagnostics'
    assert sample.reference_id == ''


def test_critic_repairs_invalid_rubric():
    llm = ScriptedLLM([
        {'relevance':'great', 'clarity':5},
        {'relevance':4, 'clarity':4, 'completeness':4, 'apparent_correctness':3, 'problems':[], 'suggestion':''}
    ])
    sample = Sample(instruction='What does diagnostic trouble code P0301 mean?', response='It indicates cylinder 1 misfire.', domain='automotive diagnostics',difficulty='easy')
    critique, usage = CriticAgent(llm).run(sample,'OBD codes')
    assert critique.score == 75
    assert usage.input_tokens == 20


def test_missing_expected_phrase_not_false_contradiction():
    reference = [{'id':'P0301','expected_phrase':'cylinder 1 misfire','review_status':'verified','source_url':'https://example.org/manual'}]
    sample = Sample(instruction='What does code P0301 indicate?', response='It is an engine misfire in the first cylinder.',domain='automotive diagnostics',difficulty='easy')
    assert VerifierAgent(reference).run(sample).status == 'unverified'


def test_invalid_json_retried_in_model_client(monkeypatch):
    from services.llm_client import ModelClient
    class Fake:
        def __init__(self): self.calls = 0
        def create(self, **kwargs):
            self.calls += 1
            text = 'this is not json' if self.calls == 1 else '{"valid":true}'
            return SimpleNamespace(choices=[SimpleNamespace(message=SimpleNamespace(content=text))], usage=SimpleNamespace(prompt_tokens=10,completion_tokens=5))
    fake=Fake()
    llm=ModelClient(SimpleNamespace(chat=SimpleNamespace(completions=fake)))
    result=llm.json_call('generator','system','request')
    assert fake.calls == 2
    assert result.input_tokens == 20
    assert result.payload == {'valid':True}
