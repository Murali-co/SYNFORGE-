# SynForge — Automated Multi-Agent Framework for Generative AI Synthetic Dataset Creation

A research mini-project implementing the supplied Review 1 project's **Generator → Critic → Verifier → Curator** approach. It generates instruction/response samples, critiques them with a separate LLM role, applies conservative deterministic checks, deduplicates accepted records, and exports JSONL/CSV with audit traces. Includes a dashboard and real baseline comparisons.

## Important: implementation and verification status

- **Source code is included. It is not a hosted service.** You need Python, compatible dependencies, an internet connection and access to an LLM endpoint.
- OpenAI-compatible chat completions are called for generation and critique. No synthetic examples or benchmark scores are hard-coded as successful model outputs.
- The provided automotive seed/reference entries are *illustrative, provisional*; they are **not independently reviewed**. Do not relabel them `verified` without checking a primary reference, including its scope and license. Outputs matched only to provisional entries remain `unverified`.
- A `reference_supported` label requires a reviewed reference row with an HTTPS provenance URL and the prescribed matching phrase. This is a narrow textual check, not full fact checking, medical/vehicle guidance, or an accuracy guarantee.
- Scores from an LLM critic measure a rubric opinion, **not independently measured factual accuracy**. For factual accuracy, use blind human review with `data/human_review_template.csv` and `experiments/review_scores.py`.
- `single_prompt` and `generator_only` intentionally use different prompt conditioning. They omit the LLM critic; both still apply schema, deterministic verification and deduplication to keep exports valid. Their acceptance rates are therefore **not directly comparable as accuracy**.
- Pricing is **not inferred** from token usage. Populate the per-million token price variables or cost will show as unavailable. Some compatible endpoints may not return token usage.
- This prototype runs sequentially and saves outputs. It does not have distributed workers, a persistent job queue, model training, or production security controls.

## Setup — Windows PowerShell

```powershell
cd multi-agent-synthetic-data
py -3.11 -m venv .venv
.\.venv\Scripts\Activate.ps1
python -m pip install --upgrade pip
pip install -r requirements.txt
Copy-Item .env.example .env
notepad .env
```

Put a valid key in `.env`, set `GENERATOR_MODEL` and `CRITIC_MODEL` to models supported by your account, and optionally `OPENAI_BASE_URL` for an OpenAI-compatible endpoint. Models must support `response_format={"type":"json_object"}`. Prefer **different model families** for Generator and Critic when your provider and budget permit, as suggested in the research. **Never commit `.env`.**

Run:

```powershell
streamlit run app.py
```

Open the local URL printed by Streamlit. On first run, start with **count = 1**, full mode, require reference **off**, semantic deduplication **off**. Enable semantic deduplication later after the embedding model downloads; default lexical deduplication requires no download.

### Linux/macOS

```bash
python3 -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
cp .env.example .env
streamlit run app.py
```

### Experiments and tests

```bash
pytest -q
python -m experiments.compare
python -m experiments.review_scores data/human_review_template.csv
```

`review_scores` intentionally errors if no human labels exist. Open the three exported runs, annotate a balanced random sample by a reviewer who does not know the mode (include run folder, row index, mode and binary correctness), and rerun on the populated CSV.

## How to use

1. Enter a domain/topic, difficulty, target accepted count, and maximum attempt budget.
2. Optionally upload a JSON array of seed objects or a CSV reference table. The supplied five examples are only teaching seeds, not a public benchmark.
3. Select `full`, `generator_only`, or `single_prompt`, and configure a 0–100 rubric threshold.
4. Generate. The graph does: generator → optional critic → verifier → decision; on failed full-mode checks, regenerate at most twice; curator filters duplicates; structured files are written to `data/output/<runid>/`.
5. Download `accepted.jsonl`, `accepted.csv`, `rejected.jsonl`, and `metrics.json`. Accepted records contain full agent logs and verification metadata.
6. Run three baselines and compare acceptance, tokens, time and cost **separately from correctness**.
7. To establish accuracy, perform independent human spot checks and aggregate the annotations.

## Reference CSV schema

`id, expected_phrase, source_url, review_status, notes`.

`review_status=verified` is a statement **you** make only after verifying the specific claim with a reputable licensed source. The verifier does not browse external URLs; it only applies the configured reference string/metadata tests. A reference being labelled verified does not make incorrect evidence authentic. For stronger verification, integrate licensed document retrieval and independent evaluation before formal publication.

## Quality measures

The dashboard shows attempts, acceptance, rejections, errors, token counts, latency and optional configured cost estimates. The critic's score is recorded if `full` mode is selected. `accuracy` remains `null` in machine-generated metrics. Semantic dedup is optional FAISS + Sentence Transformers, with lexical fallback when disabled. No numerical benchmark outcome is claimed without actual runs.

## Research reviews and deliverables

Review 1: problem definition, literature survey and identified research gap.
Review 2: this architectural design, seed provenance, prompt roles, one-sample graph demonstration, reference-check policy.
Review 3: complete run, real exported datasets, tests, three-mode comparison, independently reviewed accuracy, documented limitations.

Detailed design: `docs/ARCHITECTURE.md`. Source material: two uploaded research reports and two uploaded presentations, especially the Review 1 generator–critic loop with an automotive domain.

## Reliability update (November 2026): Ollama + schema repair

This revision addresses the malformed structured responses observed with `llama3.2:3b` in the first successful SynForge run (10 accepted, 8 errors, 1 rejected out of 19 candidates). It **does not claim those historical errors are fixed in a new live run**; you must rerun locally to measure improvement.

- The JSON client retries invalid JSON **at most two more times** with targeted correction instructions.
- The Generator and Critic independently retry schema-invalid **JSON objects** at most two more times. They use the exact Pydantic validation error to ask the model to correct its output.
- The Generator treats the requested `domain`, `difficulty`, and `persona` as application metadata rather than trusting the model to repeat them. It does **not** rewrite the generated question/answer, and still rejects missing or too-short text.
- Token usage is aggregated across successful repair attempts. **Limitation:** if all attempts fail, the candidate's exception path does not currently retain partial token usage. Tokens are therefore a minimum estimate on unsuccessful candidates.
- Missing reference wording now yields `unverified`, **not** `contradicted`. Phrase matching is a limited check; a high Critic score is not proof of truth.
- Automotive reference CSV entries shipped with the project are **provisional and have no independently vetted source URL**. Accepted data can be `unverified`. To produce a factually supported dataset, replace them with independently reviewed reference rows containing legitimate HTTPS provenance URLs, and enable **Require independently reviewed reference**. Do not mark sources verified without examining them.

### Local Ollama configuration

In `multi-agent-synthetic-data/.env` (not in the outer directory):

```dotenv
OPENAI_API_KEY=ollama
OPENAI_BASE_URL=http://127.0.0.1:11434/v1
GENERATOR_MODEL=llama3.2:3b
CRITIC_MODEL=llama3.2:3b
USE_EMBEDDINGS=false
```

Keep `ollama serve` running in another terminal; then run `python -m pytest -v` and `python -m streamlit run app.py` from this folder. Begin with 1 accepted sample and a 2- or 3-candidate attempt limit. After success, run 10–30 records and measure `errors` rather than assuming they disappear.

### Accuracy improvement protocol

1. **Curate sources first.** Use one reliable source per specific OBD-II definition (for example, OEM documentation or documented standards used with appropriate permission). Record its exact URL and date reviewed. The bundled `automotive_reference.csv` is an illustrative placeholder, not a verified ground-truth dataset.
2. **Use grounded questions.** Supply only reviewed seed facts (or explicitly label output unverified). The revised Generator prompt discourages inventing DTC definitions, causes, and guaranteed repair outcomes.
3. **Do not conflate metrics.** Rubric/LLM apparent-correctness scores, format-validity, phrase match, and human-confirmed factual correctness are four different measurements. Track them separately.
4. **Audit a stratified sample.** Evaluate easy/medium/hard samples using an independent reviewer and a held-out reference set. Use `data/human_review_template.csv` and `experiments/review_scores.py`; do not fill in fabricated labels.
5. **Compare fairly.** Run single-prompt, Generator-only and full modes using the same local model, topic, seed list, attempt budget and separate human review; report time and accepted count alongside accuracy. A stricter pipeline can reject more examples while improving accepted-example quality.
6. **Model improvement (optional).** Given the reported RTX 3050 6 GB GPU / 16 GB RAM, start with `llama3.2:3b` and consider a different locally available Critic model if memory allows. Model selection should be based on your measured validation and human-reviewed accuracy, not a presumed gain.

### Further limitations

- There is no independent, automatic proof of factual accuracy from LLM judgments or exact phrase matching.
- Plain-text reference matching cannot fully validate multi-fact answers, synonyms, negative claims, or specific vehicle repairs.
- Ollama may produce different records across runs; record model version, prompt changes and generation settings for reproducibility.
- A format-retry increases total latency and token use. Review `rejected.jsonl` for persistent failures and the `metrics.json` summary for measured results.

---

## Submission Sprint Edition — Nov 16, 2026

This edition builds on v3.1, preserving the existing LangGraph/Ollama text pipeline and status display. It adds a **provisional DTC concept mismatch guard**, image/audio synthetic dataset generators, and independent-human-review export.

- **Text**: local Ollama; full mode is Generator → Critic → Verifier → Curator. Common obviously mismatched code descriptions are rejected by provisional deterministic rules. **No rule-based result is automatically considered independently fact-verified.**
- **Images**: offline procedural labeled automotive dashboard PNGs plus CSV/JSONL. Optional Diffusers path requires separate installation, model weights, and a compatible GPU. Procedural images are not presented as diffusion outputs.
- **Audio**: offline Windows voice synthesis via pyttsx3 to WAV plus transcript metadata. Transcript correctness is not evaluated by ASR.
- **Human audit**: downloadable spreadsheet template to record independently verified accuracy after generation.

Please read [docs/SUBMISSION_TOMORROW.md](docs/SUBMISSION_TOMORROW.md) for quick commands and suggested live demo. All generated artifacts live under `data/output`.

### Optional diffusion setup (not required for next-day submission)
Install compatible CUDA/PyTorch and `diffusers transformers accelerate safetensors` in an isolated environment, ensure model license/access is valid, then use the Diffusion option. Do not install the diffusion stack just before a deadline unless the reliable demo is already complete.
