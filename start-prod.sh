#!/bin/bash

WORKSPACE="/home/runner/workspace"
PYTHON="$WORKSPACE/.pythonlibs/bin/python3"

export PYTHONPATH="$WORKSPACE/.pythonlibs/lib/python3.11/site-packages:$PYTHONPATH"
export PYTHONUNBUFFERED=1

echo "[start-prod] Python: $PYTHON"
echo "[start-prod] Запуск Telegram-бота..."
"$PYTHON" "$WORKSPACE/telegram-bot/bot.py" 2>&1 &
BOT_PID=$!

echo "[start-prod] Запуск API-сервера..."
node --enable-source-maps "$WORKSPACE/artifacts/api-server/dist/index.mjs" &
SERVER_PID=$!

echo "[start-prod] BOT_PID=$BOT_PID SERVER_PID=$SERVER_PID"
wait $BOT_PID $SERVER_PID
