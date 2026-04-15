import sys
import os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import asyncio
import logging

import aiohttp
from aiohttp import web
from aiogram import Bot, Dispatcher
from aiogram.types import ErrorEvent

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


async def start_healthz_server():
    app = web.Application()

    async def healthz(request):
        return web.Response(text='{"status":"ok"}', content_type="application/json")

    app.router.add_get("/", healthz)
    app.router.add_get("/healthz", healthz)
    app.router.add_get("/api/healthz", healthz)

    runner = web.AppRunner(app)
    await runner.setup()
    site = web.TCPSite(runner, "0.0.0.0", PORT)
    await site.start()
    logger.info(f"Health check сервер запущен на порту {PORT}")
    return runner


async def self_ping():
    await asyncio.sleep(10)
    url = f"http://127.0.0.1:{PORT}/healthz"
    logger.info(f"Self-ping запущен: {url} каждые 45 сек")
    async with aiohttp.ClientSession() as session:
        while True:
            try:
                async with session.get(url, timeout=aiohttp.ClientTimeout(total=5)) as resp:
                    pass
            except Exception:
                pass
            await asyncio.sleep(45)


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

    @dp.errors()
    async def global_error_handler(event: ErrorEvent):
        logger.error(f"Ошибка при обработке update: {event.exception}", exc_info=event.exception)
        return True

    scheduler.start()
    await restore_reminders(bot)
    logger.info("Планировщик запущен, напоминания восстановлены")
    logger.info("Бот запущен!")

    runner = None
    ping_task = None
    if IS_PRODUCTION:
        runner = await start_healthz_server()
        ping_task = asyncio.create_task(self_ping())

    await bot.delete_webhook(drop_pending_updates=False)
    logger.info("Webhook удалён, запускаю polling")

    try:
        await dp.start_polling(bot, allowed_updates=["message", "callback_query"])
    finally:
        if ping_task:
            ping_task.cancel()
        scheduler.shutdown(wait=False)
        await bot.session.close()
        await storage.close()
        if runner:
            await runner.cleanup()


if __name__ == "__main__":
    asyncio.run(main())
