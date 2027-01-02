# Architecture

- Backend: FastAPI + SQLAlchemy + SQLite.
- Frontend: React + Vite + Tailwind.
- LLM path: Groq -> Gemini -> OpenAI-compatible -> Ollama (with timeout, retry, backoff).
- Offline path: deterministic regex extractor (no model calls).
- Verifier: checks every quote against the source text.
- Rules engine: code decides risk; AI only explains.
- Human gate: high-risk items pause for approval.
- Demo mode: seeds 4 sample contracts on first start.
