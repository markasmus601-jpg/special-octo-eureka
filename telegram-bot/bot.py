import sys
import os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import asyncio
import signal
import logging
import json

from aiohttp import web
from aiogram import Bot, Dispatcher
from aiogram.types import Update

from config import BOT_TOKEN, DB_PATH
from database.db import init_db
from handlers.user import router as user_router
from handlers.admin import router as admin_router
from utils.scheduler import scheduler, restore_reminders

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s"
)
logger = logging.getLogger(__name__)

PORT = int(os.getenv("PORT", "0"))
IS_PRODUCTION = "PORT" in os.environ
WEBHOOK_HOST = os.getenv("WEBHOOK_HOST", "")
WEBHOOK_PATH = "/api/webhook"

bot: Bot = None
dp: Dispatcher = None
storage = None


async def handle_webhook(request: web.Request) -> web.Response:
    try:
        body = await request.read()
        data = json.loads(body)
        update = Update.model_validate(data, context={"bot": bot})
        await dp.feed_update(bot=bot, update=update)
        return web.Response(text="ok", status=200)
    except Exception as e:
        logger.error(f"Ошибка обработки webhook: {e}", exc_info=True)
        return web.Response(text="error", status=200)


async def healthz(request: web.Request) -> web.Response:
    return web.Response(
        text='{"status":"ok","mode":"webhook"}',
        content_type="application/json"
    )


async def catch_all(request: web.Request) -> web.Response:
    logger.warning(f"Неизвестный запрос: {request.method} {request.path}")
    return web.Response(text="not found", status=404)


async def on_startup(app: web.Application):
    webhook_url = f"https://{WEBHOOK_HOST}{WEBHOOK_PATH}"
    logger.info(f"Устанавливаю webhook: {webhook_url}")
    await bot.set_webhook(
        url=webhook_url,
        allowed_updates=["message", "callback_query"],
        drop_pending_updates=False
    )
    info = await bot.get_webhook_info()
    logger.info(
        f"Webhook статус: url={info.url}, "
        f"pending={info.pending_update_count}, "
        f"error={info.last_error_message or 'нет'}"
    )


async def on_shutdown(app: web.Application):
    logger.info("Завершение работы...")
    scheduler.shutdown(wait=False)
    if storage:
        await storage.close()
    await bot.session.close()
    logger.info("Бот остановлен корректно")


def create_app() -> web.Application:
    app = web.Application()
    app.on_startup.append(on_startup)
    app.on_shutdown.append(on_shutdown)

    app.router.add_post(WEBHOOK_PATH, handle_webhook)

    app.router.add_get("/", healthz)
    app.router.add_get("/healthz", healthz)
    app.router.add_get("/api/healthz", healthz)

    app.router.add_route("*", "/{path:.*}", catch_all)

    return app


async def run_polling():
    logger.info("Dev-режим: запускаю polling")
    await bot.delete_webhook(drop_pending_updates=False)
    logger.info("Webhook удалён, запускаю polling")

    try:
        await dp.start_polling(bot, allowed_updates=["message", "callback_query"])
    finally:
        scheduler.shutdown(wait=False)
        await bot.session.close()
        if storage:
            await storage.close()


async def main():
    global bot, dp, storage

    if not BOT_TOKEN:
        logger.error("BOT_TOKEN не задан!")
        return

    await init_db()
    logger.info("База данных инициализирована")

    from storage import SQLiteStorage
    fsm_db_path = os.path.join(os.path.dirname(DB_PATH), "fsm_states.db")
    storage = SQLiteStorage(fsm_db_path)

    bot = Bot(token=BOT_TOKEN)
    dp = Dispatcher(storage=storage)

    dp.include_router(admin_router)
    dp.include_router(user_router)

    scheduler.start()
    await restore_reminders(bot)
    logger.info("Планировщик запущен, напоминания восстановлены")
    logger.info("Бот запущен!")

    if IS_PRODUCTION and WEBHOOK_HOST:
        logger.info(f"Продакшен-режим: webhook на порту {PORT}")
        app = create_app()
        runner = web.AppRunner(app)
        await runner.setup()
        site = web.TCPSite(runner, "0.0.0.0", PORT)
        await site.start()
        logger.info(f"Сервер запущен на порту {PORT}")

        stop_event = asyncio.Event()

        def _signal_handler():
            logger.info("Получен сигнал завершения")
            stop_event.set()

        loop = asyncio.get_event_loop()
        for sig in (signal.SIGTERM, signal.SIGINT):
            loop.add_signal_handler(sig, _signal_handler)

        await stop_event.wait()
        await runner.cleanup()
    else:
        await run_polling()


if __name__ == "__main__":
    asyncio.run(main())
