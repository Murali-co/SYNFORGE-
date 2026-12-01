"""Deterministic checks and conservative reference matching; never LLM-as-proof."""
import re
from services.code_guard import definition_mismatch, CODE_ANCHORS
from dataclasses import dataclass, asdict

@dataclass
class Verification:
    status: str  # reference_supported | unverified | contradicted | invalid
    notes: list[str]
    reference_url: str = ''
    reference_id: str = ''

    def dict(self):
        return asdict(self)

class VerifierAgent:
    def __init__(self, references):
        self.references = {str(r.get('id', '')).strip(): r for r in references if r.get('id')}

    def run(self, sample):
        text = (sample.instruction + ' ' + sample.response).lower()
        if sample.instruction.casefold() == sample.response.casefold():
            return Verification('invalid', ['Question and answer must differ.'])
        if sample.domain.lower().startswith('automotive'):
            mismatch, reason = definition_mismatch(sample.instruction, sample.response)
            if mismatch:
                return Verification('invalid', [reason + '; provisional rule-based check, not independent source verification.'])
        matches = re.findall(r'\bP[0-9]{4}\b', sample.instruction.upper())
        if sample.domain.lower().startswith('automotive') and matches:
            unique = set(matches)
            if len(unique) > 1:
                return Verification('unverified', ['Multiple codes detected; manual review required.'])
            code = matches[0]
            ref = self.references.get(code)
            if ref is None:
                return Verification('unverified', [f'No reference entry found for {code}.'])
            expected = str(ref.get('expected_phrase', '')).strip().lower()
            if not expected:
                return Verification('unverified', ['Reference has no expected phrase.'])
            if expected not in sample.response.lower():
                return Verification('unverified', [f'Response does not contain reference wording for {code}: {expected}; this is insufficient evidence, not proof of contradiction.'], str(ref.get('source_url','')), code)
            if str(ref.get('review_status', '')).lower() != 'verified' or not str(ref.get('source_url', '')).startswith('https://'):
                return Verification('unverified', ['Matched provisional reference text, but reference was not independently reviewed.'], str(ref.get('source_url','')), code)
            return Verification('reference_supported', [f'Matched manually verified reference for {code}; this does not guarantee all other claims.'], str(ref.get('source_url','')), code)
        return Verification('unverified', ['No deterministic domain check for this sample. Human factual review required.'])
