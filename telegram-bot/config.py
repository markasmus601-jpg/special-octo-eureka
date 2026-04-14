import os

BOT_TOKEN = os.getenv("BOT_TOKEN", "")

def _parse_admin_ids() -> list[int]:
    raw = os.getenv("ADMIN_IDS", "")
    if raw:
        return [int(x.strip()) for x in raw.split(",") if x.strip().isdigit()]
    single = os.getenv("ADMIN_ID", "0")
    return [int(single)] if single.strip().isdigit() and single != "0" else []

ADMIN_IDS: list[int] = _parse_admin_ids()
ADMIN_ID = ADMIN_IDS[0] if ADMIN_IDS else 0

SCHEDULE_DAYS_AHEAD = 30

_BASE_DIR = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.path.join(_BASE_DIR, "data", "manicure.db")
