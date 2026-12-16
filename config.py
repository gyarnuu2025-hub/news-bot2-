from datetime import time
from os import getenv

from dotenv import load_dotenv

load_dotenv()

BOT_TOKEN = getenv("BOT_TOKEN", "").strip()
TIMEZONE = getenv("TIMEZONE", "Asia/Yangon").strip() or "Asia/Yangon"

# AI summary settings. AI_PROVIDER selects the automatic/default summary.
# Manual comparison commands can use both providers in the same deployment:
# /summary_groq, /summary_gemini, and /summary_compare.
AI_PROVIDER = getenv("AI_PROVIDER", "groq").strip().lower() or "groq"
AI_MODEL = getenv("AI_MODEL", "").strip()
GROQ_API_KEY = getenv("GROQ_API_KEY", "").strip()
GEMINI_API_KEY = (
    getenv("GEMINI_API_KEY", "").strip()
    or getenv("GOOGLE_API_KEY", "").strip()
)
# Provider-specific model overrides. AI_MODEL remains as a legacy override for
# whichever provider AI_PROVIDER selects, so it cannot accidentally send a
# Groq model name to Gemini (or the reverse) during comparison testing.
GROQ_MODEL = getenv("GROQ_MODEL", "").strip() or (
    AI_MODEL if AI_PROVIDER == "groq" else ""
)
GEMINI_MODEL = getenv("GEMINI_MODEL", "").strip() or (
    AI_MODEL if AI_PROVIDER == "gemini" else ""
)


def _parse_ids(raw):
    result = []
    seen = set()
    for item in (raw or "").split(","):
        item = item.strip()
        if not item:
            continue
        try:
            value = int(item)
        except ValueError:
            continue
        if value not in seen:
            seen.add(value)
            result.append(value)
    return result


ADMIN_IDS = set(_parse_ids(getenv("ADMIN_IDS", "")))

# Automatic summaries go only to these Telegram user IDs. If this variable is
# not set, they go to ADMIN_IDS. Set SUMMARY_RECIPIENT_IDS to one ID if only
# one person should receive the automatic summary.
SUMMARY_RECIPIENT_IDS = _parse_ids(getenv("SUMMARY_RECIPIENT_IDS", "")) or sorted(
    ADMIN_IDS
)


def _parse_summary_time():
    raw = getenv("SUMMARY_TIME", "16:00").strip()
    try:
        hour_text, minute_text = raw.split(":", 1)
        return time(hour=int(hour_text), minute=int(minute_text))
    except (TypeError, ValueError):
        return time(hour=16, minute=0)


SUMMARY_TIME = _parse_summary_time()


def _parse_timeout():
    try:
        value = int(getenv("AI_TIMEOUT_SECONDS", "90"))
    except ValueError:
        value = 90
    return max(10, min(value, 300))


AI_TIMEOUT_SECONDS = _parse_timeout()
