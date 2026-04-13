import sys
import os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import asyncio
import logging

from aiogram import Bot, Dispatcher
from aiogram.fsm.storage.memory import MemoryStorage

from config import BOT_TOKEN
from database.db import init_db
from handlers.user import router as user_router
from handlers.admin import router as admin_router
from utils.scheduler import scheduler, restore_reminders

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s"
)
logger = logging.getLogger(__name__)

WEBHOOK_HOST = os.getenv("WEBHOOK_HOST", "")
PORT = int(os.getenv("PORT", "8080"))


async def run_polling(bot: Bot, dp: Dispatcher):
    logger.info("Режим: polling (разработка)")
    try:
        await dp.start_polling(bot, allowed_updates=["message", "callback_query"])
    finally:
        scheduler.shutdown()
        await bot.session.close()


async def run_webhook(bot: Bot, dp: Dispatcher):
    from aiohttp import web
    from aiogram.webhook.aiohttp_server import SimpleRequestHandler, setup_application

    webhook_url = f"https://{WEBHOOK_HOST}/api/webhook"
    logger.info(f"Режим: webhook → {webhook_url}")

    app = web.Application()

    async def healthz(request):
        return web.Response(
            text='{"status":"ok"}',
            content_type="application/json"
        )

    app.router.add_get("/api/healthz", healthz)
    app.router.add_get("/", healthz)

    SimpleRequestHandler(dispatcher=dp, bot=bot).register(app, path="/api/webhook")
    setup_application(app, dp, bot=bot)

    runner = web.AppRunner(app)
    await runner.setup()
    site = web.TCPSite(runner, "0.0.0.0", PORT)
    await site.start()
    logger.info(f"Webhook-сервер запущен на порту {PORT}")

    # Регистрируем webhook ПОСЛЕ запуска сервера
    await bot.delete_webhook()
    await bot.set_webhook(webhook_url)
    logger.info(f"Webhook зарегистрирован: {webhook_url}")

    try:
        await asyncio.sleep(float("inf"))
    finally:
        await bot.delete_webhook()
        scheduler.shutdown()
        await bot.session.close()
        await runner.cleanup()


async def main():
    if not BOT_TOKEN:
        logger.error("BOT_TOKEN не задан!")
        return

    await init_db()
    logger.info("База данных инициализирована")

    bot = Bot(token=BOT_TOKEN)
    dp = Dispatcher(storage=MemoryStorage())

    dp.include_router(admin_router)
    dp.include_router(user_router)

    scheduler.start()
    await restore_reminders(bot)
    logger.info("Планировщик запущен, напоминания восстановлены")

    logger.info("Бот запущен!")

    if WEBHOOK_HOST:
        await run_webhook(bot, dp)
    else:
        await run_polling(bot, dp)


if __name__ == "__main__":
    asyncio.run(main())
