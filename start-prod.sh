#!/bin/bash

WORKSPACE="/home/runner/workspace"
PYTHON="$WORKSPACE/.pythonlibs/bin/python3"

export PYTHONPATH="$WORKSPACE/.pythonlibs/lib/python3.11/site-packages:$PYTHONPATH"
export PYTHONUNBUFFERED=1

echo "[start-prod] Запускаю Telegram-бот (polling + healthz на порту $PORT)"

while true; do
    "$PYTHON" "$WORKSPACE/telegram-bot/bot.py"
    EXIT_CODE=$?
    echo "[start-prod] Бот завершился с кодом $EXIT_CODE. Перезапуск через 5 секунд..."
    sleep 5
done
