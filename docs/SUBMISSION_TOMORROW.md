# SynForge — next-day submission checklist

## Run locally (Windows, Python 3.13)
1. Keep this project in a short path, e.g. `C:\SynForgeSubmission`.
2. `py -3.13 -m venv .venv` and `Set-ExecutionPolicy -Scope Process RemoteSigned` then `.\.venv\Scripts\Activate.ps1`.
3. `python -m pip install -r requirements.txt`.
4. `Copy-Item .env.example .env` and set `OPENAI_API_KEY=ollama`, `OPENAI_BASE_URL=http://127.0.0.1:11434/v1`, `GENERATOR_MODEL=llama3.2:3b`, `CRITIC_MODEL=llama3.2:3b`.
5. Start Ollama in a separate terminal: `ollama serve` (if not running), then verify with `ollama ps`.
6. `python -m pytest -v`; then `python -m streamlit run app.py`.
7. Run **one** record in `generator_only`, then **five** in `full`, with max attempts 10–15.
8. Image tab: produce 3 procedural PNGs and download the ZIP.
9. Audio tab: produce 3 WAVs via Windows TTS and download the ZIP. If Windows TTS fails, show error and use saved screenshots from a successful trial; don't misrepresent a failed run.
10. Download JSONL/CSV/metrics; generate human-review CSV and manually check 5+ accepted samples.

## Architecture and claims
- Llama 3.2 3B via local Ollama generates text; full mode adds model Critic.
- Deterministic Verifier uses provisional rules and reviewed references when supplied; provisional heuristics are *not* independent proof.
- Curator deduplicates and exports.
- Image mode produces **actual procedural synthetic images** (not diffusion/GenAI images). Optional diffusion backend requires separate compatible torch/diffusers/model download and may be unavailable on this hardware.
- Audio produces **actual locally synthesized WAV** from Windows TTS; its transcript is the input text, not independently speech-recognized.
- Quality score / acceptance rate ≠ factual accuracy. Do not report academic accuracy unless manually measured.

## Suggested demo sequence (5 minutes)
1. Problem + architecture (45s)
2. Run text full mode, show live stage updates (90s)
3. Show accept/reject/error and export (45s)
4. Show procedural image dataset + captions (40s)
5. Show audio dataset + WAV player (40s)
6. Limitations + future work: reviewed references, stronger diffusion images, ASR transcript checks, cross-modal alignment (40s)

## Submission deliverables
- Source code and requirements, no `.venv` or `.env` in GitHub
- README and this checklist
- 1 saved successful text run with JSONL, CSV and metrics
- Image PNGs/metadata and audio WAVs/metadata if produced
- Human audit CSV with verified source URLs and accuracy calculation, if available
- Test output screenshot, demo screenshots and original research slides
