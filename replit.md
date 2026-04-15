# Telegram Booking Bot — Маникюр

## Архитектура

Telegram-бот для записи на маникюр. Python 3.11, aiogram 3.13.1, SQLite.

### Ключевые файлы

- `telegram-bot/bot.py` — точка входа, polling + healthz сервер
- `telegram-bot/config.py` — BOT_TOKEN, ADMIN_IDS, DB_PATH
- `telegram-bot/storage.py` — SQLite FSM storage (состояние диалогов переживает перезапуски)
- `telegram-bot/database/db.py` — все SQL-операции (aiosqlite)
- `telegram-bot/handlers/user.py` — обработчики пользователя (запись, прайс, портфолио, отмена)
- `telegram-bot/handlers/admin.py` — обработчики админа (расписание, цены, портфолио, просмотр записей)
- `telegram-bot/keyboards/keyboards.py` — inline-клавиатуры
- `telegram-bot/utils/helpers.py` — валидация дат/времени, форматирование
- `telegram-bot/utils/scheduler.py` — APScheduler напоминания за 24ч до визита
- `start-prod.sh` — скрипт запуска для продакшена (restart loop)

### База данных

SQLite: `telegram-bot/data/manicure.db` (путь абсолютный через `__file__`)
FSM states: `telegram-bot/data/fsm_states.db`

Таблицы: slots, bookings, prices, photos, fsm_states

### Продакшен

- **Режим**: polling (бот сам опрашивает Telegram)
- **Деплой**: autoscale с healthz сервером на порту 8080
- **Health check**: GET /api/healthz
- **Авторестарт**: start-prod.sh перезапускает бот при падении через 5 сек
- **FSM**: SQLiteStorage — состояние диалогов сохраняется при перезапусках
- **Catch-all**: любое непонятное сообщение → главное меню

### Секреты

- `BOT_TOKEN` — токен бота от @BotFather
- `ADMIN_ID` — Telegram ID администратора (или ADMIN_IDS через запятую)

### Для продажи клиенту

1. Fork проект
2. Сменить BOT_TOKEN на новый (от @BotFather)
3. Сменить ADMIN_ID на Telegram ID клиента
4. Publish

## Monorepo

pnpm workspace. Основные артефакты:
- `artifacts/api-server` — Express API + запуск Python-бота в продакшене
- `artifacts/bot-status` — статический дашборд
- `artifacts/mockup-sandbox` — dev-only, дизайн-песочница
