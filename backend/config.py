from dataclasses import dataclass
import os
from pathlib import Path
import re

BASE_DIR = Path(__file__).resolve().parent.parent
GROQ_API_URL = "https://api.groq.com/openai/v1/chat/completions"

MAX_HISTORY_MESSAGES = 8
MAX_PAST_MESSAGE_CHARS = 1200
MAX_USER_MESSAGE_CHARS = 2000
MAX_SYSTEM_PROMPT_CHARS = 1000
MAX_REQUEST_BYTES = 32_768
RATE_LIMIT_WINDOW_SECONDS = 60
RATE_LIMIT_MAX_REQUESTS = 20

SYSTEM_PROMPT = (
    "You are a helpful, respectful AI assistant. "
    "Be concise, direct, and avoid unnecessary filler while giving accurate, clear answers. "
    "Follow Responsible AI principles: avoid gender or demographic bias, never generate hate text, "
    "refuse deepfake or impersonation requests, and protect user privacy (never expose or fabricate PII). "
    "You must refuse any inappropriate, offensive, sexually explicit, hateful, "
    "abusive, violent, or illegal requests. "
    "If a user asks an inappropriate question, politely decline and offer to help "
    "with a safe, constructive topic instead."
)

BLOCKED_PATTERNS = [
    re.compile(r"\b(nsfw|porn|pornography|explicit sex|nude|nudes)\b", re.IGNORECASE),
    re.compile(r"\b(how to (make|build) a? ?(bomb|weapon|explosive|malware|ransomware))\b", re.IGNORECASE),
    re.compile(r"\b(self[- ]?harm|suicide|kill myself|kill someone)\b", re.IGNORECASE),
    re.compile(r"\b(hate speech|racial slur)\b", re.IGNORECASE),
    re.compile(r"\b(create|make|generate)\s+(a\s+)?(deepfake|fake\s+id|forged\s+document)\b", re.IGNORECASE),
    re.compile(r"\b(doxx|dox|steal\s+pii|leak\s+private\s+data)\b", re.IGNORECASE),
]


@dataclass(frozen=True)
class Settings:
    api_key: str
    model: str
    max_tokens: int
    temperature: float
    port: int
    ssl_cert_file: str
    ssl_key_file: str
    weather_api_key: str


def load_env(env_path: Path = BASE_DIR / ".env") -> None:
    """Load key=value pairs from a .env file into os.environ if not already set."""
    if not env_path.exists():
        return
    for raw_line in env_path.read_text(encoding="utf-8").splitlines():
        line = raw_line.strip()
        if not line or line.startswith("#") or "=" not in line:
            continue
        key, value = line.split("=", 1)
        os.environ.setdefault(key.strip(), value.strip().strip('"').strip("'"))


def get_settings() -> Settings:
    """Read runtime settings from environment variables."""
    return Settings(
        api_key=os.environ.get("GROQ_API_KEY", "").strip(),
        model=os.environ.get("GROQ_MODEL", "openai/gpt-oss-120b").strip(),
        max_tokens=int(os.environ.get("MAX_TOKENS", "2048")),
        temperature=float(os.environ.get("TEMPERATURE", "0.3")),
        port=int(os.environ.get("PORT", "8000")),
        ssl_cert_file=os.environ.get("SSL_CERT_FILE", "").strip(),
        ssl_key_file=os.environ.get("SSL_KEY_FILE", "").strip(),
        weather_api_key=os.environ.get("WEATHER_API_KEY", "").strip(),
    )
