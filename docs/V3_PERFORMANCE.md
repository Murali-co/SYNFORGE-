# SynForge v3 responsiveness patch

The reliability upgrade increased response-format retries without live stage updates. v3 retains schema repair but defaults to one JSON retry (two total calls) and one schema retry (two total calls) per role. It disables hidden SDK retries and uses a configurable 90-second model request timeout. This prevents stacked automatic retries and surfaces each completed LangGraph stage in Streamlit. A slow model can still take time before returning its first stage. The UI is synchronous; the browser Stop control will interrupt a running Streamlit script but cannot guarantee immediate cancellation of an in-flight model request.

Set `SYNFORGE_MODEL_TIMEOUT=90` in `.env` if needed. All results remain genuine; accuracy still requires independently reviewed sources. Run `python -m pytest -v` and a 1-sample `generator_only` followed by a 1-sample `full` run against Ollama.
