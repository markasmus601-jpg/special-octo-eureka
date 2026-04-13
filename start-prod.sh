#!/bin/bash

WORKSPACE="/home/runner/workspace"
PYTHON="$WORKSPACE/.pythonlibs/bin/python3"

export PYTHONPATH="$WORKSPACE/.pythonlibs/lib/python3.11/site-packages:$PYTHONPATH"
export PYTHONUNBUFFERED=1

echo "[start-prod] Запускаю Telegram-бот (polling + healthz на порту $PORT)"
exec "$PYTHON" "$WORKSPACE/telegram-bot/bot.py"
