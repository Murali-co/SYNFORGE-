"""Grounded synthetic-record generation with bounded model-output repair."""
import json
from pydantic import ValidationError
from pipeline.schemas import Sample
from services.llm_client import LLMResult

SYSTEM = '''You create instructional automotive diagnostic training examples, not real vehicle diagnoses.
Output ONE JSON object only (no markdown) with EXACTLY these six fields:
{"instruction":"question of at least 12 characters", "response":"answer of at least 8 characters", "domain":"automotive diagnostics", "difficulty":"easy", "reference_id":"P0301", "persona":"technician"}
All values must be strings. difficulty must be exactly easy, medium, or hard.
Only use a diagnostic code and its definition if explicitly present in the supplied reference fact.
The response should state what the code means and distinguish meaning from speculative root causes.
Never invent evidence, vehicle-specific diagnoses, definitive repair claims, citations, or another DTC code.
When a relevant reference fact is supplied, incorporate its code meaning faithfully; do not invent a source URL.
If no reference is supplied, ask a general process question that needs no invented facts.
Return fields even when reference_id is blank. Avoid extraneous keys and text.'''

class GeneratorAgent:
    def __init__(self, llm, max_format_retries=1):
        self.llm = llm
        self.max_format_retries = max_format_retries

    def run(self, domain, topic, difficulty, persona, seed=None, critique='', variation=0, baseline=False):
        # The requested metadata is authoritative, not model-generated. The answer is NEVER auto-repaired.
        base = (f'Domain: {domain}\nTopic: {topic}\nDifficulty: {difficulty}\nPersona: {persona}\n'
                f'Sample variation index: {variation}\n'
                f'Available grounding fact: {json.dumps(seed or {}, ensure_ascii=False)}\n'
                f'Previous critique: {critique or "none"}\n'
                'Produce a different, useful, self-contained question and precise answer. '
                'If a code is provided, prefer a question about that code and answer with its stated meaning. '
                'Respond with the exact JSON schema requested.')
        if baseline:
            base = (f'Generate one synthetic instruction and answer about {topic} in {domain} '
                    f'at {difficulty} difficulty. Return the six-field JSON object specified.')
        prompt = base
        in_tokens = out_tokens = 0
        latency = 0.
        cost = 0.
        cost_known = True
        for attempt in range(self.max_format_retries + 1):
            result = self.llm.json_call('generator', SYSTEM, prompt)
            in_tokens += result.input_tokens
            out_tokens += result.output_tokens
            latency += result.latency_seconds
            cost += result.estimated_usd or 0
            cost_known &= result.estimated_usd is not None
            payload = dict(result.payload)
            # Only externally supplied metadata is normalized. Do not change instruction/response facts.
            payload['domain'] = domain
            payload['difficulty'] = difficulty
            payload['persona'] = persona
            if payload.get('reference_id') is None:
                payload['reference_id'] = ''
            payload.setdefault('reference_id', '')
            try:
                sample = Sample.model_validate(payload)
                if sample.instruction.casefold() == sample.response.casefold():
                    raise ValueError('instruction and response must differ')
                combined = LLMResult(payload, in_tokens, out_tokens, round(latency, 3),
                                     round(cost, 8) if cost_known else None)
                return sample, combined
            except (ValidationError, ValueError) as exc:
                if attempt >= self.max_format_retries:
                    raise ValueError(f'Generator output invalid after {attempt + 1} tries: {exc}') from exc
                prompt = (base + '\nYour last JSON failed schema validation. Repair the FORMAT and '
                          'supply meaningful required fields without fabricating facts. '
                          f'Validation error: {str(exc)[:800]}\n'
                          f'Previous JSON: {json.dumps(payload, ensure_ascii=False)[:2500]}')
        raise AssertionError('unreachable')
