"""Settings. Secrets come from the environment or .env; everything about the business from business.json."""

import json
import os
import re
from pathlib import Path

from dotenv import load_dotenv

ROOT = Path(__file__).resolve().parent.parent
load_dotenv(ROOT / ".env")

DOCS_DIR = ROOT / "documents"
DATA_DIR = ROOT / "data"
INDEX_DIR = DATA_DIR / "index"
PROMPTS = ROOT / "prompts"
REPORT_FILE = DATA_DIR / "test-results.json"

BUSINESS = json.loads((ROOT / "business.json").read_text(encoding="utf-8"))

# Any provider with an OpenAI-compatible endpoint works. Add one here to support it by name.
PROVIDERS = {
    "groq": {
        "base_url": "https://api.groq.com/openai/v1",
        "key_env": "GROQ_API_KEY",
        "model": "openai/gpt-oss-120b",
        # Small talk needs less. On Groq the smaller model also has its own daily allowance.
        "chat_model": "openai/gpt-oss-20b",
    },
    "gemini": {
        "base_url": "https://generativelanguage.googleapis.com/v1beta/openai/",
        "key_env": "GEMINI_API_KEY",
        "model": "gemini-3.6-flash",
        "chat_model": "gemini-3.6-flash",
    },
}


def _pick_provider() -> str | None:
    wanted = os.getenv("LLM_PROVIDER", "").strip().lower()
    if wanted == "none":
        return None
    if wanted and wanted not in PROVIDERS:
        raise SystemExit(f"LLM_PROVIDER must be one of: {', '.join(PROVIDERS)}, none")
    names = [wanted] if wanted else list(PROVIDERS)
    return next((n for n in names if os.getenv(PROVIDERS[n]["key_env"], "").strip()), None)


PROVIDER = _pick_provider()
LLM = (
    {
        "base_url": PROVIDERS[PROVIDER]["base_url"],
        "api_key": os.environ[PROVIDERS[PROVIDER]["key_env"]].strip(),
        "model": os.getenv("LLM_MODEL", "").strip() or PROVIDERS[PROVIDER]["model"],
        "chat_model": os.getenv("LLM_CHAT_MODEL", "").strip() or PROVIDERS[PROVIDER]["chat_model"],
    }
    if PROVIDER
    else None
)
LLM_TIMEOUT = float(os.getenv("LLM_TIMEOUT_SECONDS", "8"))

# Hard stop on paid or free usage. Above it the bot quotes documents instead of calling the API.
MONTHLY_QUESTION_CAP = int(os.getenv("MONTHLY_QUESTION_CAP", "3000"))

ADMIN_TOKEN = os.getenv("ADMIN_TOKEN", "").strip()

# Websites allowed to show the chat widget, separated by spaces: https://www.example.com
ALLOWED_SITES = " ".join(
    s for s in os.getenv("ALLOWED_SITES", "").split() if re.fullmatch(r"https?://[\w.\-*]+(:\d+)?", s))

EMBED_MODEL = "BAAI/bge-small-en-v1.5"
RERANK_MODEL = "Xenova/ms-marco-MiniLM-L-6-v2"
MODEL_CACHE = DATA_DIR / "models"
# Empty: one thread per processor core. A container sees all cores of its host but may use only a
# fraction of them, and then many threads are about ten times slower than one.
SEARCH_THREADS = int(os.getenv("SEARCH_THREADS") or 0) or None

TOP_K = 4
# Reranker scores, calibrated on tests/calibration.json (never on the acceptance test).
# Below RELEVANT_MIN nothing in the documents is close enough to bother the model with.
RELEVANT_MIN = float(os.getenv("RELEVANT_MIN", "-10.5"))
# Without a model to judge relevance, only quote a passage that scores above this.
QUOTE_MIN = float(os.getenv("QUOTE_MIN", "-2.0"))
# Topics scoring above this are offered as "related" next to an answer.
RELATED_MIN = -8.0
