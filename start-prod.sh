#!/bin/bash
# Запускает Telegram-бот и API-сервер одновременно

echo "[start-prod] Запуск Telegram-бота..."
python3 telegram-bot/bot.py &
BOT_PID=$!

echo "[start-prod] Запуск API-сервера..."
node --enable-source-maps artifacts/api-server/dist/index.mjs &
SERVER_PID=$!

# Ждём пока оба процесса работают
wait $BOT_PID $SERVER_PID
