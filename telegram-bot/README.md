# Telegram Bot

Aiogram-based Telegram bot for manicure appointment booking.

## Environment Variables

| Variable    | Required | Description |
|-------------|----------|-------------|
| `BOT_TOKEN` | ✅ Yes   | Telegram bot token from @BotFather |
| `ADMIN_ID`  | ✅ Yes   | Comma-separated list of admin Telegram user IDs |
| `PORT`      | No       | Port for the health-check HTTP server (default: disabled) |
| `DATA_DIR`  | No       | Directory for SQLite database files (default: `./data`) |

### Multiple Admins

`ADMIN_ID` supports one or more Telegram user IDs separated by commas. All listed admins receive booking notifications and have access to the admin panel.

```
# Single admin
ADMIN_ID=123456789

# Multiple admins
ADMIN_ID=123456789,8615346168
```

## Configuration

Bots are configured in `clients.json`. Each entry maps a bot name to its token and admin env var:

```json
[
  {
    "name": "Zapicnamanikure_bot",
    "token_env": "BOT_TOKEN",
    "admin_env": "ADMIN_ID"
  }
]
```

`token_env` and `admin_env` are the names of the Railway environment variables that hold the bot token and admin IDs respectively.

## Running

```bash
pip install aiogram aiohttp aiosqlite
python bot.py
```
