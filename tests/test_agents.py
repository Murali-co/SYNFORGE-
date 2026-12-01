import pytest
from pydantic import ValidationError
from pipeline.schemas import Sample, Critique, Request
from agents.verifier import VerifierAgent
from agents.curator import CuratorAgent


def sample(instruction='What does OBD-II trouble code P0301 indicate?', response='It indicates a cylinder 1 misfire.'):
    return Sample(instruction=instruction, response=response, domain='automotive diagnostics', difficulty='easy')


def test_sample_schema_rejects_bad_records():
    with pytest.raises(ValidationError):
        Sample(instruction='?', response='short', domain='auto', difficulty='easy')
    with pytest.raises(ValidationError):
        Request(count=0)
    with pytest.raises(ValidationError):
        Request(max_revisions=3)


def test_reference_supported_only_after_review():
    row = {'id':'P0301','expected_phrase':'cylinder 1 misfire','source_url':'https://example.org/manual', 'review_status':'verified'}
    assert VerifierAgent([row]).run(sample()).status == 'reference_supported'
    row['review_status'] = 'provisional'
    assert VerifierAgent([row]).run(sample()).status == 'unverified'
    row['review_status'] = 'verified'
    assert VerifierAgent([row]).run(sample(response='P0301 means a flat tire.')).status == 'invalid'


def test_unknown_fact_is_not_verified():
    assert VerifierAgent([]).run(sample()).status == 'unverified'


def test_exact_and_lexical_duplicates():
    curator = CuratorAgent(semantic=False)
    assert curator.check_and_add(sample())[0] is True
    assert curator.check_and_add(sample())[0] is False
    assert curator.check_and_add(sample('What does diagnostic trouble code P0302 indicate?','It indicates a cylinder 2 misfire.'))[0]


def test_critic_scoring():
    c = Critique(relevance=5, clarity=4, completeness=3, apparent_correctness=2)
    assert c.score == 70
