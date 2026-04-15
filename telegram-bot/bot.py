import sys
import os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import asyncio
import logging

from aiohttp import web
from aiogram import Bot, Dispatcher
from aiogram.types import ErrorEvent

from config import BOT_TOKEN, FSM_PATH
from db import init
from handlers import router
from fsm_storage import SqliteStorage

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s"
)
log = logging.getLogger(__name__)

PORT = int(os.getenv("PORT", "0"))


async def healthz_server():
    app = web.Application()

    async def ok(r):
        return web.Response(text="ok")

    app.router.add_get("/", ok)
    app.router.add_get("/healthz", ok)
    app.router.add_get("/api/healthz", ok)
    runner = web.AppRunner(app)
    await runner.setup()
    await web.TCPSite(runner, "0.0.0.0", PORT).start()
    log.info(f"Health check на порту {PORT}")
    return runner


async def main():
    if not BOT_TOKEN:
        log.error("BOT_TOKEN не задан!")
        return

    await init()
    log.info("БД готова")

    storage = SqliteStorage(FSM_PATH)
    bot = Bot(token=BOT_TOKEN)
    dp = Dispatcher(storage=storage)
    dp.include_router(router)

    @dp.errors()
    async def on_error(event: ErrorEvent):
        log.error(f"Ошибка: {event.exception}", exc_info=event.exception)
        return True

    runner = None
    if PORT:
        runner = await healthz_server()

    await bot.delete_webhook(drop_pending_updates=False)
    log.info("Бот запущен, polling...")

    try:
        while True:
            try:
                await dp.start_polling(bot, allowed_updates=["message", "callback_query"])
                break
            except Exception as e:
                if "Conflict" in str(e) or "conflict" in str(e):
                    log.warning("Конфликт: другой экземпляр бота работает. Жду 30 сек...")
                    await asyncio.sleep(30)
                    await bot.delete_webhook(drop_pending_updates=False)
                else:
                    raise
    finally:
        await bot.session.close()
        await storage.close()
        if runner:
            await runner.cleanup()


if __name__ == "__main__":
    asyncio.run(main())
