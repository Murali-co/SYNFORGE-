"""One LangGraph execution per candidate, with bounded revisions and audited outcomes."""
from __future__ import annotations
import csv
import json
import random
import time
import uuid
from datetime import datetime, timezone
from pathlib import Path
from typing import TypedDict, Any
from langgraph.graph import StateGraph, START, END
from agents.generator import GeneratorAgent
from agents.critic import CriticAgent
from agents.verifier import VerifierAgent
from agents.curator import CuratorAgent
from pipeline.schemas import Request

PERSONAS = ['technician', 'vehicle owner', 'service advisor', 'apprentice mechanic']

class State(TypedDict, total=False):
    request: dict
    seed: dict
    persona: str
    difficulty: str
    variation: int
    revisions: int
    sample: dict
    critique: dict
    verification: dict
    notes: list[str]
    decision: str
    events: list[dict]
    input_tokens: int
    output_tokens: int
    model_seconds: float
    estimated_usd: float
    cost_complete: bool

class Pipeline:
    def __init__(self, llm, references=None, semantic=False):
        self.generator = GeneratorAgent(llm)
        self.critic = CriticAgent(llm)
        self.verifier = VerifierAgent(references or [])
        self.curator = CuratorAgent(semantic=semantic)
        self.graph = self._make_graph()

    def _make_graph(self):
        graph = StateGraph(State)
        graph.add_node('generator', self._generate)
        graph.add_node('critic', self._critique)
        graph.add_node('verifier', self._verify)
        graph.add_node('decide', self._decide)
        graph.add_node('curator', self._curate)
        graph.add_edge(START, 'generator')
        graph.add_conditional_edges('generator', lambda s: 'critic' if s['request']['mode'] == 'full' else 'verifier', {'critic': 'critic', 'verifier': 'verifier'})
        graph.add_edge('critic', 'verifier')
        graph.add_edge('verifier', 'decide')
        graph.add_conditional_edges('decide', lambda s: s['decision'], {'revise': 'generator', 'curate': 'curator', 'reject': END})
        graph.add_edge('curator', END)
        return graph.compile()

    @staticmethod
    def _log(s, stage, message):
        return [*s.get('events', []), {'stage': stage, 'message': message, 'revision': s.get('revisions', 0)}]

    @staticmethod
    def _usage(s, result):
        return dict(input_tokens=s.get('input_tokens', 0) + result.input_tokens,
                    output_tokens=s.get('output_tokens', 0) + result.output_tokens,
                    model_seconds=round(s.get('model_seconds', 0) + result.latency_seconds, 3),
                    estimated_usd=round(s.get('estimated_usd', 0) + (result.estimated_usd or 0), 8),
                    cost_complete=s.get('cost_complete', True) and result.estimated_usd is not None)

    def _generate(self, s):
        req = Request.model_validate(s['request'])
        seed = s.get('seed', {})
        candidate, result = self.generator.run(req.domain, req.topic, s['difficulty'], s['persona'], seed,
                        '\n'.join(s.get('notes', [])), s.get('variation', 0) + s.get('revisions', 0) * 100, baseline=req.mode == 'single_prompt')
        # Do not allow model to silently rewrite the requested dataset domain.
        candidate.domain = req.domain
        return {'sample': candidate.model_dump(), 'events': self._log(s, 'generator', 'Generated schema-valid candidate.'), **self._usage(s, result)}

    def _critique(self, s):
        from pipeline.schemas import Sample
        critique, result = self.critic.run(Sample.model_validate(s['sample']), s['request']['topic'])
        return {'critique': critique.model_dump() | {'score': critique.score},
                'events': self._log(s, 'critic', f'Rubric score: {critique.score} / 100.'), **self._usage(s, result)}

    def _verify(self, s):
        from pipeline.schemas import Sample
        verification = self.verifier.run(Sample.model_validate(s['sample']))
        return {'verification': verification.dict(),
                'events': self._log(s, 'verifier', f'{verification.status}: {"; ".join(verification.notes)}')}

    def _decide(self, s):
        req = Request.model_validate(s['request'])
        verdict = s['verification']['status']
        score = s.get('critique', {}).get('score', None)
        problematic = verdict in ('contradicted', 'invalid') or (req.require_reference and verdict != 'reference_supported')
        if req.mode == 'full' and score is not None and score < req.threshold:
            problematic = True
        notes = list(s['verification']['notes'])
        notes.extend(s.get('critique', {}).get('problems', []))
        suggestion = s.get('critique', {}).get('suggestion', '')
        if suggestion:
            notes.append(suggestion)
        if problematic and req.mode == 'full' and s.get('revisions', 0) < req.max_revisions:
            return {'decision': 'revise', 'revisions': s.get('revisions', 0) + 1,
                    'notes': notes, 'events': self._log(s, 'decision', 'Revise: ' + '; '.join(notes))}
        if problematic:
            return {'decision': 'reject', 'notes': notes,
                    'events': self._log(s, 'decision', 'Rejected: verification or quality policy failed.')}
        return {'decision': 'curate', 'notes': notes, 'events': self._log(s, 'decision', 'Eligible for curation.')}

    def _curate(self, s):
        from pipeline.schemas import Sample
        unique, note = self.curator.check_and_add(Sample.model_validate(s['sample']))
        return {'decision': 'accept' if unique else 'reject',
                'notes': list(s.get('notes', [])) + ([] if unique else [note]),
                'events': self._log(s, 'curator', note)}

    def run_candidate(self, req, seed=None, difficulty='easy', persona='technician', variation=0, stage_progress=None):
        request = req if isinstance(req, Request) else Request.model_validate(req)
        initial = dict(request=request.model_dump(), seed=seed or {}, persona=persona, difficulty=difficulty,
                       variation=variation, revisions=0, notes=[], events=[], input_tokens=0,
                       output_tokens=0, model_seconds=0., estimated_usd=0., cost_complete=True)
        if stage_progress is None:
            return self.graph.invoke(initial, config={'recursion_limit': 30})
        # LangGraph's values stream exposes completed stages without altering state.
        final = initial
        for snapshot in self.graph.stream(initial, config={'recursion_limit': 30}, stream_mode='values'):
            final = snapshot
            event = (snapshot.get('events') or [None])[-1]
            if event:
                stage_progress(event['stage'], snapshot)
        return final

def load_references(path):
    path = Path(path)
    if not path.exists():
        return []
    with path.open(encoding='utf-8-sig', newline='') as file:
        return list(csv.DictReader(file))



def classify_trust(record):
    """Explicit trust tier; acceptance and reference phrase matches are NOT proof.

    Verified tier is deliberately unavailable unless a separate independent
    fact-checking workflow is implemented. Never infer it from a URL string,
    critic score, or manually labelled reference metadata.
    """
    if record.get('decision') != 'accept':
        return 'rejected_or_error'
    verification = record.get('verification') or {}
    if verification.get('status') == 'reference_supported':
        return 'reference_supported_provisional'
    return 'unverified'


def annotate_trust(records):
    for record in records:
        record['trust_tier'] = classify_trust(record)
        record['independently_verified'] = False
        record['trust_note'] = (
            'Reference wording and metadata matched; source content was not independently checked.'
            if record['trust_tier'] == 'reference_supported_provisional'
            else 'No independent factual verification performed.'
        )
    return records


def persist_run(folder, records, meta):
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    annotate_trust(records)
    accepted = [r for r in records if r.get('decision') == 'accept']
    rejected = [r for r in records if r.get('decision') != 'accept']
    # Existing files retained for backwards compatibility; trust-specific outputs are additive.
    for filename, rows in [('accepted.jsonl', accepted), ('rejected.jsonl', rejected),
                           ('provisional.jsonl', accepted), ('verified.jsonl', [])]:
        with (folder / filename).open('w', encoding='utf-8') as f:
            for r in rows:
                f.write(json.dumps(r, ensure_ascii=False, default=str) + '\n')
    flat = [{**r.get('sample', {}), 'verification_status': r.get('verification',{}).get('status', ''),
             'quality_score': r.get('critique', {}).get('score'), 'decision': r.get('decision'),
             'trust_tier': r.get('trust_tier', 'unverified'),
             'independently_verified': False,
             'rejection_reasons': ' | '.join(r.get('notes', [])) if r.get('decision') != 'accept' else ''}
            for r in accepted]
    with (folder / 'accepted.csv').open('w', newline='', encoding='utf-8') as f:
        columns = ['instruction','response','domain','difficulty','reference_id','persona','verification_status','quality_score','decision','trust_tier','independently_verified','rejection_reasons']
        writer = csv.DictWriter(f, fieldnames=columns, extrasaction='ignore')
        writer.writeheader()
        writer.writerows(flat)
    (folder / 'metrics.json').write_text(json.dumps(meta, indent=2), encoding='utf-8')
    return folder

def distinct_n(records, n=2):
    """Fraction of unique word n-grams across accepted response text (not a truth metric)."""
    tokens = ' '.join(r.get('sample', {}).get('response', '') for r in records if r.get('decision') == 'accept').lower().split()
    grams = [tuple(tokens[i:i+n]) for i in range(max(0, len(tokens)-n+1))]
    return round(len(set(grams)) / len(grams), 4) if grams else None

def run_batch(pipeline, request, seeds=None, output_root='data/output', progress=None):
    req = request if isinstance(request, Request) else Request.model_validate(request)
    seeds = seeds or []
    results = []
    start = time.perf_counter()
    max_candidates = req.max_candidates or min(2000, req.count * 3)
    for i in range(max_candidates):
        if sum(r['decision'] == 'accept' for r in results) >= req.count:
            break
        difficulty = ['easy', 'medium', 'hard'][i % 3] if req.difficulty == 'mixed' else req.difficulty
        seed = seeds[i % len(seeds)] if seeds else {}
        try:
            if progress:
                progress(i, max_candidates, {'decision': 'working', 'stage': 'generator'}, results)
            def stage_progress(stage, snapshot):
                if progress:
                    progress(i, max_candidates, {'decision': 'working', 'stage': stage,
                                                 'revisions': snapshot.get('revisions', 0)}, results)
            record = pipeline.run_candidate(req, seed=seed, difficulty=difficulty,
                                            persona=PERSONAS[i % len(PERSONAS)], variation=i,
                                            stage_progress=stage_progress if progress else None)
        except Exception as exc:
            record = {'decision': 'error', 'sample': {}, 'notes': [f'{type(exc).__name__}: {exc}'],
                      'events': [{'stage': 'error', 'message': str(exc)}], 'input_tokens': 0,
                      'output_tokens': 0, 'model_seconds': 0., 'estimated_usd': 0., 'cost_complete': False}
        results.append(record)
        if progress:
            progress(i+1, max_candidates, results[-1], results)
        # Credential/authentication errors are not transient; fail fast instead of silently burning attempts.
        if record['decision'] == 'error' and any(x in ' '.join(record['notes']).lower() for x in ['authenticationerror', 'invalid_api_key', 'set openai_api_key']):
            break
    accepted = sum(r['decision'] == 'accept' for r in results)
    total = len(results)
    token_in = sum(r.get('input_tokens', 0) for r in results)
    token_out = sum(r.get('output_tokens', 0) for r in results)
    cost_complete = all(r.get('cost_complete', False) for r in results)
    meta = {'mode': req.mode, 'requested': req.count, 'accepted': accepted, 'attempted': total,
            'rejected': sum(r['decision'] == 'reject' for r in results),
            'errors': sum(r['decision'] == 'error' for r in results),
            'acceptance_rate': round(accepted / total, 4) if total else 0.,
            'input_tokens': token_in, 'output_tokens': token_out,
            'estimated_usd': round(sum(r.get('estimated_usd', 0.) for r in results), 6) if cost_complete else None,
            'latency_seconds': round(time.perf_counter()-start, 3),
            'mean_critic_score': round(sum(r.get('critique', {}).get('score', 0) for r in results if 'critique' in r) / max(1,sum('critique' in r for r in results)), 2) if any('critique' in r for r in results) else None,
            'reference_supported': sum(r.get('verification', {}).get('status') == 'reference_supported' for r in results if r.get('decision') == 'accept'),
            'distinct_2': distinct_n(results, n=2),
            'duplicate_rejections': sum(r.get('decision') == 'reject' and any('duplicate' in note.lower() for note in r.get('notes', [])) for r in results),
            'cost_per_accepted_usd': round(sum(r.get('estimated_usd', 0.) for r in results) / accepted, 8) if cost_complete and accepted else None,
            'run_utc': datetime.now(timezone.utc).isoformat(), 'accuracy': None,
            'accuracy_note': 'Independent human or ground-truth review required; AI critic scores are not accuracy.'}
    annotate_trust(results)
    meta.update({
        'provisional_accepted': accepted,
        'independently_verified': 0,
        'unverified_accepted': sum(r['trust_tier'] == 'unverified' for r in results),
        'reference_supported_provisional': sum(r['trust_tier'] == 'reference_supported_provisional' for r in results),
        'verification_policy': 'Reference wording/URL metadata is not independent fact checking.',
        'verified_only_export': 'verified.jsonl is empty until independent verification is implemented',
    })
    folder = persist_run(Path(output_root) / f'{datetime.now(timezone.utc):%Y%m%dT%H%M%S}_{req.mode}_{uuid.uuid4().hex[:6]}', results, meta)
    return results, meta, folder
