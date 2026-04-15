import sys
import os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import asyncio
import logging

from aiohttp import web
from aiogram import Bot, Dispatcher
from aiogram.webhook.aiohttp_server import SimpleRequestHandler, setup_application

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


async def main():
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

    if IS_PRODUCTION and WEBHOOK_HOST:
        webhook_url = f"https://{WEBHOOK_HOST}{WEBHOOK_PATH}"
        logger.info(f"Продакшен: настраиваю webhook → {webhook_url}")

        await bot.set_webhook(
            url=webhook_url,
            allowed_updates=["message", "callback_query"],
            drop_pending_updates=False
        )
        logger.info("Webhook установлен")

        app = web.Application()

        async def healthz(request):
            return web.Response(text='{"status":"ok"}', content_type="application/json")

        app.router.add_get("/", healthz)
        app.router.add_get("/healthz", healthz)
        app.router.add_get("/api/healthz", healthz)

        webhook_handler = SimpleRequestHandler(dispatcher=dp, bot=bot)
        webhook_handler.register(app, path=WEBHOOK_PATH)

        runner = web.AppRunner(app)
        await runner.setup()
        site = web.TCPSite(runner, "0.0.0.0", PORT)
        await site.start()
        logger.info(f"Webhook сервер запущен на порту {PORT}")

        try:
            await asyncio.Event().wait()
        finally:
            scheduler.shutdown()
            await bot.session.close()
            await storage.close()
            await runner.cleanup()
    else:
        logger.info("Dev-режим: запускаю polling")
        await bot.delete_webhook(drop_pending_updates=False)

        try:
            await dp.start_polling(bot, allowed_updates=["message", "callback_query"])
        finally:
            scheduler.shutdown()
            await bot.session.close()
            await storage.close()


if __name__ == "__main__":
    asyncio.run(main())
