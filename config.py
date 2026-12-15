from os import getenv
from dotenv import load_dotenv

load_dotenv()

BOT_TOKEN = getenv("BOT_TOKEN", "").strip()
TIMEZONE = getenv("TIMEZONE", "Asia/Yangon")

def _parse_admin_ids():
    raw = getenv("ADMIN_IDS", "")
    result = set()
    for item in raw.split(","):
        item = item.strip()
        try:
            result.add(int(item))
        except ValueError:
            continue
    return result

ADMIN_IDS = _parse_admin_ids()
