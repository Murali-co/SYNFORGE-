from types import SimpleNamespace
import pytest
from services.llm_client import ModelClient

class FakeCompletions:
    def create(self, **kwargs):
        self.kwargs = kwargs
        return SimpleNamespace(choices=[SimpleNamespace(message=SimpleNamespace(content='{"ok": true}'))],
                               usage=SimpleNamespace(prompt_tokens=10,completion_tokens=5))

def test_real_adapter_contract_with_stub(monkeypatch):
    monkeypatch.setenv('GENERATOR_INPUT_USD_PER_M','1')
    monkeypatch.setenv('GENERATOR_OUTPUT_USD_PER_M','2')
    comp = FakeCompletions()
    client = ModelClient(SimpleNamespace(chat=SimpleNamespace(completions=comp)))
    output = client.json_call('generator','system','request')
    assert output.payload == {'ok': True}
    assert output.input_tokens == 10
    assert output.output_tokens == 5
    assert output.estimated_usd == 0.00002
    assert comp.kwargs['response_format']['type'] == 'json_object'
