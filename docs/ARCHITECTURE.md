# Architecture and design decisions

## Pipeline

```mermaid
flowchart TD
 A[Domain seeds & reference CSV] --> B[Generator: LLM prompt]
 B --> C{Full mode?}
 C -->|Yes| D[Critic: independent rubric LLM]
 C -->|No| E[Verifier: schema & reference checks]
 D --> E
 E --> F{Decision}
 F -->|Low score / failed verification and revisions < 2| B
 F -->|Failed policy; no revisions| X[Reject with reasons]
 F -->|Eligible| G[Curator: exact, lexical/FAISS dedup]
 G -->|Duplicate| X
 G -->|Unique| H[Accepted JSONL/CSV and metrics]
```

The `LangGraph` StateGraph compiles a deterministic control-flow graph; the LLM roles are two separate API requests. A reference verifier operates in plain Python and does not ask a model to verify itself. Curator runs after the final acceptance decision. A single input seed may be retried; there is a maximum attempts budget independent of the target accepted record count.

## Exact behavior / limitations

- `Sample` and `Critique` are Pydantic models. Malformed model output fails validation and the candidate is logged as `error`.
- An error is not accepted or silently retried across the whole batch, except that the SDK may retry transient HTTP errors twice.
- Verification status is `reference_supported`, `unverified`, `contradicted`, or `invalid`; only the narrow matching-rule result can be `reference_supported`.
- By default `require_reference=False` so provisional/unverified samples may be accepted but **must carry the unverified label**. Choose `require_reference=True` to reject samples without a reviewed reference. The included demo references have no independently verified provenance and therefore produce **zero verified** samples until reviewed entries are supplied.
- Rejected samples and exception records are preserved in the rejected JSONL export. All records carry logs, attempts and model usage where available.
- Per sample correctness and safety are not guaranteed; even a reviewed reference match validates only the single matched phrase, not every explanation.
- FAISS `IndexFlatIP` compares normalized MiniLM question embeddings within a run only. It is a semantic *similarity heuristic*, not a mathematical guarantee of novelty.
- `single_prompt` baseline = short generic prompt, no critic. `generator_only` = persona/seed/difficulty prompt, no critic. `full` = conditioned generator + critic + revision. All modes use the same deterministic verifier and curator. Comparing them requires independent annotation and comparable budgets.
- The current pipeline uses sequential synchronous model calls, local JSONL files, and no real user login. Do not deploy publicly without secret protection, rate limits, content moderation, and cost controls.

## Proposed extensions

- External ground-truth verification using a trusted automotive service-manual corpus and retrieval citations
- Stratified manual checking across domain, difficulty, and agent mode
- Reproducible seeds, distinct model backbones, and experiment configurations
- Safety/content screening and provenance/licensing review
- Downstream small-model fine-tuning only after data quality checks
