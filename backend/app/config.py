"""Application configuration. Reads backend/.env (if present) into os.environ."""
import os
from pathlib import Path

BACKEND_DIR = Path(__file__).resolve().parent.parent


def _load_env_file():
    env_path = BACKEND_DIR / ".env"
    if not env_path.exists():
        return
    for line in env_path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        key = key.strip()
        value = value.strip().strip('"').strip("'")
        if key and key not in os.environ:
            os.environ[key] = value


_load_env_file()


def env(key, default=""):
    return (os.environ.get(key) or default).strip()


DATA_DIR = Path(env("CONTRACTLENS_DATA_DIR", str(BACKEND_DIR / "data")))
UPLOAD_DIR = Path(env("CONTRACTLENS_UPLOAD_DIR", str(DATA_DIR / "uploads")))
DB_PATH = Path(env("CONTRACTLENS_DB", str(DATA_DIR / "contractlens.db")))
SAMPLES_DIR = BACKEND_DIR / "samples"
SAMPLE_PDF_DIR = SAMPLES_DIR / "pdf"
EVAL_DIR = BACKEND_DIR / "evaluation"
EVAL_RESULTS = EVAL_DIR / "results.json"


def ensure_dirs():
    for folder in (DATA_DIR, UPLOAD_DIR, SAMPLE_PDF_DIR):
        folder.mkdir(parents=True, exist_ok=True)


def demo_mode():
    return env("DEMO_MODE", "0").lower() in ("1", "true", "yes", "on")


def llm_timeout():
    try:
        return float(env("LLM_TIMEOUT", "45"))
    except ValueError:
        return 45.0


def provider_config():
    """Return LLM provider settings. Keys stay on the server."""
    return {
        "groq": {"key": env("GROQ_API_KEY"), "model": env("GROQ_MODEL", "llama-3.3-70b-versatile")},
        "gemini": {"key": env("GEMINI_API_KEY"), "model": env("GEMINI_MODEL", "gemini-2.0-flash")},
        "openai": {
            "key": env("OPENAI_API_KEY"),
            "model": env("OPENAI_MODEL", "gpt-4o-mini"),
            "base_url": env("OPENAI_BASE_URL", "https://api.openai.com/v1").rstrip("/"),
        },
        "ollama": {"key": "local", "model": env("OLLAMA_MODEL", "llama3.1"), "base_url": env("OLLAMA_BASE_URL").rstrip("/")},
    }


def available_providers():
    cfg = provider_config()
    names = []
    if cfg["groq"]["key"]:
        names.append("groq")
    if cfg["gemini"]["key"]:
        names.append("gemini")
    if cfg["openai"]["key"]:
        names.append("openai")
    if cfg["ollama"]["base_url"]:
        names.append("ollama")
    return names
