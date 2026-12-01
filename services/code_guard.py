"""Conservative automotive mismatch guard; not an independent factual verifier.

Rules are provisional, reviewed *before deployment* from source material, never
presented as externally verified. Restricts a narrow common OBD-II definition task.
"""
import re

# Anchors are required *together* for a definition question, so no speculative
# fault interpretation is accepted in lieu of an actual trouble-code definition.
CODE_ANCHORS = {
    'P0301': (('misfire',), ('cylinder 1', 'cylinder one', 'first cylinder')),
    'P0302': (('misfire',), ('cylinder 2', 'cylinder two', 'second cylinder')),
    'P0420': (('catalyst', 'catalytic converter'), ('efficiency', 'below threshold')),
    'P0171': (('lean',), ('bank 1', 'bank one', 'fuel mixture', 'air-fuel')),
    'P0442': (('evap', 'evaporative emission'), ('leak',)),
    'P0138': (('oxygen', 'o2', 'o₂'), ('high voltage', 'high signal', 'circuit high'), ('bank 1 sensor 2', 'downstream')),
    'P0135': (('oxygen', 'o2', 'o₂'), ('heater', 'heating'), ('bank 1 sensor 1', 'upstream')),
    'P0100': (('mass air', 'mass airflow', 'mass or volume air', 'maf'), ('circuit', 'malfunction')),
}

def definition_mismatch(instruction: str, response: str):
    """Return (mismatch, reason) for exactly one known code question.

    Conservative guard: applies only if question asks what a DTC *means*.
    Does not assert that a passing answer is true or source-verified.
    """
    codes = set(re.findall(r'\bP\d{4}\b', instruction.upper()))
    if len(codes) != 1:
        return False, 'No single-code definition guard applicable'
    code = next(iter(codes))
    if code not in CODE_ANCHORS:
        return False, f'{code} not in provisional guard catalog'
    question = instruction.lower()
    if not any(w in question for w in ('what does', 'what is', 'indicate', 'meaning', 'mean', 'interpret', 'typically associated', 'generally indicate')):
        return False, 'Not a direct definition question'
    answer = response.casefold()
    absent = [group for group in CODE_ANCHORS[code] if not any(term in answer for term in group)]
    if absent:
        return True, f'Provisional DTC definition mismatch for {code}: missing required diagnostic concepts'
    other_codes = set(re.findall(r'\bP\d{4}\b', response.upper())) - {code}
    if other_codes:
        return True, f'Unexpected diagnostic code(s) in definition response: {sorted(other_codes)}'
    return False, 'Provisional code concept checks passed; still unverified without independent source'
