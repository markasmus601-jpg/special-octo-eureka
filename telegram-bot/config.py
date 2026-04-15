import os

BOT_TOKEN: str = os.getenv("BOT_TOKEN", "")

def _admin_ids() -> list[int]:
    raw = os.getenv("ADMIN_IDS", "")
    if raw:
        ids = [x.strip() for x in raw.split(",") if x.strip().isdigit()]
        return [int(x) for x in ids]
    single = os.getenv("ADMIN_ID", "")
    return [int(single)] if single.isdigit() else []

ADMIN_IDS: list[int] = _admin_ids()

_DIR = os.path.dirname(os.path.abspath(__file__))
DB_PATH = os.path.join(_DIR, "data", "bot.db")
FSM_PATH = os.path.join(_DIR, "data", "fsm.db")

os.makedirs(os.path.join(_DIR, "data"), exist_ok=True)
