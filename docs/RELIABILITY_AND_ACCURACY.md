# Reliability and accuracy improvements

## Actual defect observed

Initial local full-mode run (screenshot reported by user): **19 candidates, 10 accepted, 1 rejected, 8 errors, 10,129 tokens, 53% accepted**. Error rows displayed Pydantic `ValidationError`; individual full error details were not supplied. Therefore, the precise offending field cannot be established from that screenshot. The modifications target the common malformed-field modes, with specific unit tests.

## Changes

| Area | Previous | Revised |
|---|---|---|
| JSON parsing | One chance | Up to 3 calls for invalid JSON |
| Generator schema | Immediate `ValidationError` | Up to 3 attempts, targeted schema feedback |
| Critic schema | Immediate `ValidationError` | Up to 3 attempts, targeted rubric feedback |
| Metadata | Trust model to return domain/difficulty/persona | Use user's requested metadata; content still validated |
| Token reporting | Single successful call | Sum tokens for successful repair sequences |
| Reference missing phrase | `contradicted` | `unverified` (cannot conclude contradiction) |
| Grounding prompt | General | Specific: no invented codes, causes, citations or guaranteed fixes |

## Suggested next accuracy enhancements

- Prefer *reference-supported* subset for supervised training; segregate `unverified` data into a review queue.
- Review data independently by multiple reviewers or adjudicate disagreements; record the reviewer and reference document.
- Add domain-specific validators for code format and anchored code meaning, while taking care that wording variations don't become false contradictions.
- Test 50–100 records after collecting reviewed sources; measure human-reviewed precision and coverage for each difficulty.
- Use temperature controls, explicit schema, stable evaluation cases and fixed model tags to study variation.
- Consider a different Critic model if hardware permits, and compare its judgments to humans. Separate models reduce shared-bias risk but do not guarantee accuracy.

## Local test evidence

`python -m pytest -q`: 11 passed, 1 skipped in the local build container. LangGraph integration test was skipped because the package is unavailable in this environment; **it must run on the user's machine**. No live Ollama service or user's generated dataset was available in the build container.
