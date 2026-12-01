# SynForge Baseline Evaluation

## Configuration

- Domain: automotive diagnostics
- Topic: OBD-II codes and diagnostic reasoning
- Difficulty: mixed
- Target: 5
- Maximum attempts per mode: 10
- Critic threshold (full mode): 70.0
- Reference enforcement: False

## Observed results

| Mode | Attempted | Accepted | Rejected | Errors | Acceptance | Independently verified |
|---|---:|---:|---:|---:|---:|---:|
| single_prompt | 6 | 5 | 1 | 0 | 83.3% | 0 |
| generator_only | 6 | 5 | 1 | 0 | 83.3% | 0 |
| full | 10 | 5 | 3 | 2 | 50.0% | 0 |

## Interpretation

Acceptance rate measures the pipeline acceptance policy, not factual correctness.
No independently reviewed accuracy score is claimed.
Baseline modes differ in quality checks; acceptance rates are not directly equivalent quality measures.

## Limitations

- Model sampling and retries may differ, so this is a controlled configuration comparison, not identical generated samples.
- Acceptance is not independent factual accuracy.
- Only full mode runs the AI critic; blank scores for other modes are not zeros.
- URL and reviewed reference metadata were not independently fetched or verified by this run.
