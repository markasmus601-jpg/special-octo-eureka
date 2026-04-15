import sys
import os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import asyncio
import logging

from aiogram import Bot, Dispatcher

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

SELF_PING_INTERVAL = 4 * 60  # каждые 4 минуты держим под живым


async def start_healthz_server():
    from aiohttp import web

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


async def self_ping_loop():
    """Периодически пингует собственный healthz чтобы под не засыпал."""
    import aiohttp
    url = f"http://localhost:{PORT}/api/healthz"
    await asyncio.sleep(30)  # даём серверу время подняться
    while True:
        try:
            async with aiohttp.ClientSession() as session:
                async with session.get(url, timeout=aiohttp.ClientTimeout(total=10)) as resp:
                    if resp.status == 200:
                        logger.debug("Self-ping OK")
                    else:
                        logger.warning(f"Self-ping вернул статус {resp.status}")
        except Exception as e:
            logger.warning(f"Self-ping ошибка: {e}")
        await asyncio.sleep(SELF_PING_INTERVAL)


async def main():
    if not BOT_TOKEN:
        logger.error("BOT_TOKEN не задан!")
        return

    await init_db()
    logger.info("База данных инициализирована")

    from storage import SQLiteStorage
    import os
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

    runner = None
    if IS_PRODUCTION:
        runner = await start_healthz_server()
        asyncio.create_task(self_ping_loop())
        logger.info("Self-ping активирован")

    await bot.delete_webhook(drop_pending_updates=False)
    logger.info("Webhook удалён, запускаю polling")

    try:
        await dp.start_polling(bot, allowed_updates=["message", "callback_query"])
    finally:
        scheduler.shutdown()
        await bot.session.close()
        await storage.close()
        if runner:
            await runner.cleanup()


if __name__ == "__main__":
    asyncio.run(main())
