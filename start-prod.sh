#!/bin/bash

WORKSPACE="/home/runner/workspace"
PYTHON="$WORKSPACE/.pythonlibs/bin/python3"

export PYTHONPATH="$WORKSPACE/.pythonlibs/lib/python3.11/site-packages:$PYTHONPATH"
export PYTHONUNBUFFERED=1

if [ -n "$WEBHOOK_HOST" ]; then
    echo "[start-prod] Webhook режим: WEBHOOK_HOST=$WEBHOOK_HOST"
    echo "[start-prod] Запускаю только Telegram-бот (он сам принимает запросы)"
    exec "$PYTHON" "$WORKSPACE/telegram-bot/bot.py"
else
    echo "[start-prod] Polling режим (WEBHOOK_HOST не задан)"
    echo "[start-prod] Запускаю Telegram-бот + API-сервер..."
    "$PYTHON" "$WORKSPACE/telegram-bot/bot.py" 2>&1 &
    BOT_PID=$!
    node --enable-source-maps "$WORKSPACE/artifacts/api-server/dist/index.mjs" &
    SERVER_PID=$!
    echo "[start-prod] BOT_PID=$BOT_PID SERVER_PID=$SERVER_PID"
    wait $BOT_PID $SERVER_PID
fi
