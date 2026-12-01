"""Real model calls; OpenAI-compatible chat API; usage and error reporting."""
import json
import os
import re
import time
from dataclasses import dataclass

@dataclass
class LLMResult:
    payload: dict
    input_tokens: int
    output_tokens: int
    latency_seconds: float
    estimated_usd: float | None

class ModelClient:
    def __init__(self, client=None):
        if client is None:
            key = os.getenv('OPENAI_API_KEY', '').strip()
            if not key or key == 'your-api-key-here':
                raise RuntimeError('Set OPENAI_API_KEY in .env before running generation. No fake data is returned.')
            kwargs = {'api_key': key, 'timeout': float(os.getenv('SYNFORGE_MODEL_TIMEOUT', '90')), 'max_retries': 0}
            if os.getenv('OPENAI_BASE_URL', '').strip():
                kwargs['base_url'] = os.getenv('OPENAI_BASE_URL').strip()
            from openai import OpenAI
            client = OpenAI(**kwargs)
        self.client = client

    def json_call(self, role: str, system: str, user: str) -> LLMResult:
        """Request strict JSON with two bounded retry prompts for invalid JSON.

        Schema-level repair is independently handled by Generator/Critic agents.
        """
        model = os.getenv('CRITIC_MODEL' if role == 'critic' else 'GENERATOR_MODEL', 'gpt-4.1-mini')
        started = time.perf_counter()
        ins = outs = 0
        prompt = user
        for attempt in range(2):
            result = self.client.chat.completions.create(
                model=model,
                messages=[{'role': 'system', 'content': system}, {'role': 'user', 'content': prompt}],
                response_format={'type': 'json_object'},
                temperature=0.2 if role == 'critic' else 0.55,
            )
            usage = getattr(result, 'usage', None)
            ins += int(getattr(usage, 'prompt_tokens', 0) or 0)
            outs += int(getattr(usage, 'completion_tokens', 0) or 0)
            raw = result.choices[0].message.content or ''
            try:
                payload = json.loads(raw)
                if not isinstance(payload, dict):
                    raise ValueError('expected a JSON object')
                break
            except (json.JSONDecodeError, ValueError) as exc:
                if attempt == 1:
                    raise ValueError(f'{role} returned invalid JSON after 2 tries: {raw[:220]}') from exc
                prompt = (user + '\nThe previous response was invalid JSON. Retry using exactly '
                          'one JSON object, no markdown, no text outside braces. '
                          f'Invalid output excerpt: {raw[:500]}')
        prefix = role.upper()
        per_in = float(os.getenv(f'{prefix}_INPUT_USD_PER_M', '0') or 0)
        per_out = float(os.getenv(f'{prefix}_OUTPUT_USD_PER_M', '0') or 0)
        estimate = round((ins * per_in + outs * per_out) / 1_000_000, 8) if per_in or per_out else None
        return LLMResult(payload, ins, outs, round(time.perf_counter() - started, 3), estimate)
