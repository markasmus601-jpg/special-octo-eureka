import os

BOT_TOKEN = os.getenv("BOT_TOKEN", "")
ADMIN_ID = int(os.getenv("ADMIN_ID", "0"))

SCHEDULE_DAYS_AHEAD = 30

DB_PATH = "telegram-bot/data/manicure.db"
