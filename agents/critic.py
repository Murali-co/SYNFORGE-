"""LLM quality rubric; critic scoring never constitutes factual verification."""
import json
from pydantic import ValidationError
from pipeline.schemas import Critique
from services.llm_client import LLMResult

SYSTEM = '''You are a critical dataset reviewer, not a source of independently verified facts.
Return ONE JSON object with EXACTLY these keys:
{"relevance":0,"clarity":0,"completeness":0,"apparent_correctness":0,"problems":[],"suggestion":""}
All four scores must be integers from 0 to 5. problems must be an array of strings.
suggestion must be a string. No extra keys, no markdown, no percentage fields.
Mark unsupported specific claims and unqualified vehicle diagnoses as problems.
A high apparent_correctness score does NOT prove correctness. Do not claim to have checked sources.'''

class CriticAgent:
    def __init__(self, llm, max_format_retries=1):
        self.llm = llm
        self.max_format_retries = max_format_retries

    def run(self, sample, topic):
        prompt = f'Topic: {topic}\nEvaluate strictly:\n{json.dumps(sample.model_dump(), ensure_ascii=False)}'
        in_tokens = out_tokens = 0
        latency = cost = 0.
        cost_known = True
        for attempt in range(self.max_format_retries + 1):
            result = self.llm.json_call('critic', SYSTEM, prompt)
            in_tokens += result.input_tokens
            out_tokens += result.output_tokens
            latency += result.latency_seconds
            cost += result.estimated_usd or 0
            cost_known &= result.estimated_usd is not None
            try:
                critique = Critique.model_validate(result.payload)
                aggregate = LLMResult(result.payload, in_tokens, out_tokens, round(latency, 3),
                                      round(cost, 8) if cost_known else None)
                return critique, aggregate
            except ValidationError as exc:
                if attempt >= self.max_format_retries:
                    raise ValueError(f'Critic output invalid after {attempt + 1} tries: {exc}') from exc
                prompt = (f'Topic: {topic}\nCandidate: {json.dumps(sample.model_dump(), ensure_ascii=False)}\n'
                          'The previous rubric JSON was invalid. Return valid six-field rubric JSON. '
                          f'Errors: {str(exc)[:800]}\n'
                          f'Previous JSON: {json.dumps(result.payload, ensure_ascii=False)[:2000]}')
        raise AssertionError('unreachable')
