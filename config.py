"""Central configuration. Secrets come from environment variables or a .env file."""
import os
from pathlib import Path

BASE_DIR = Path(__file__).resolve().parent


def _load_dotenv():
    path = BASE_DIR / ".env"
    if not path.exists():
        return
    for line in path.read_text(encoding="utf-8").splitlines():
        line = line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        os.environ.setdefault(key.strip(), value.strip().strip('"').strip("'"))


_load_dotenv()

# --- AI brain (Ollama) ---
OLLAMA_URL = os.environ.get("OLLAMA_URL", "http://localhost:11434/api/chat")
OLLAMA_MODEL = os.environ.get("OLLAMA_MODEL", "qwen2.5:3b")
OLLAMA_TIMEOUT = int(os.environ.get("OLLAMA_TIMEOUT", "120"))

# --- News (key starting with "pub_" is auto-detected as NewsData.io) ---
NEWS_API_KEY = os.environ.get("NEWS_API_KEY", "")

# --- Voice ---
SPEECH_LANGUAGE = "en-IN"
WAKE_WORDS = ("jarvis", "friday", "wake up")

# --- WhatsApp ---
WHATSAPP_POLL_INTERVAL = float(os.environ.get("WHATSAPP_POLL_INTERVAL", "2"))
ANNOUNCE_MESSAGE_PREVIEW = os.environ.get("ANNOUNCE_MESSAGE_PREVIEW", "1") == "1"
