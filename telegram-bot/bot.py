import sys
import os
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import asyncio
import json
import logging

from aiohttp import web
from aiogram import Bot, Dispatcher
from aiogram.types import ErrorEvent

from db import Database
from handlers import router
from fsm_storage import SqliteStorage

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s"
)
log = logging.getLogger(__name__)

PORT = int(os.getenv("PORT", "0"))
_DIR = os.path.dirname(os.path.abspath(__file__))
DATA_DIR = os.getenv("DATA_DIR", os.path.join(_DIR, "data"))
os.makedirs(DATA_DIR, exist_ok=True)


def load_clients() -> list[dict]:
    path = os.path.join(_DIR, "clients.json")
    with open(path) as f:
        clients = json.load(f)

    result = []
    for c in clients:
        token = os.getenv(c["token_env"], "")
        if not token:
            log.warning(f"Клиент '{c['name']}': переменная {c['token_env']} не задана, пропускаю")
            continue

        admin_env = c.get("admin_env", "")
        admin_ids = []
        if admin_env:
            raw = os.getenv(admin_env, "")
            admin_ids = [int(x.strip()) for x in raw.split(",") if x.strip().isdigit()]

        result.append({
            "name": c["name"],
            "token": token,
            "admin_ids": admin_ids,
        })

    return result


async def run_bot(client: dict):
    name = client["name"]
    token = client["token"]
    admin_ids = client["admin_ids"]

    safe_name = name.replace("@", "").replace("/", "_")
    db_path = os.path.join(DATA_DIR, f"{safe_name}.db")
    fsm_path = os.path.join(DATA_DIR, f"{safe_name}_fsm.db")

    db = Database(db_path)
    await db.init()

    storage = SqliteStorage(fsm_path)
    bot = Bot(token=token)
    dp = Dispatcher(storage=storage)
    dp.include_router(router)

    @dp.errors()
    async def on_error(event: ErrorEvent):
        log.error(f"[{name}] Ошибка: {event.exception}", exc_info=event.exception)
        return True

    await bot.delete_webhook(drop_pending_updates=False)
    log.info(f"[{name}] Polling запущен, админы: {admin_ids}")

    try:
        while True:
            try:
                await dp.start_polling(
                    bot,
                    allowed_updates=["message", "callback_query"],
                    db=db,
                    admin_ids=admin_ids,
                )
                break
            except Exception as e:
                if "Conflict" in str(e) or "conflict" in str(e):
                    log.warning(f"[{name}] Конфликт, жду 30 сек...")
                    await asyncio.sleep(30)
                    await bot.delete_webhook(drop_pending_updates=False)
                else:
                    log.error(f"[{name}] Критическая ошибка: {e}")
                    await asyncio.sleep(10)
    finally:
        await bot.session.close()
        await storage.close()
        log.info(f"[{name}] Остановлен")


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
    clients = load_clients()
    if not clients:
        log.error("Нет активных клиентов! Проверьте clients.json и переменные окружения.")
        return

    log.info(f"Запускаю {len(clients)} бот(ов): {[c['name'] for c in clients]}")

    runner = None
    if PORT:
        runner = await healthz_server()

    tasks = [asyncio.create_task(run_bot(c)) for c in clients]

    try:
        await asyncio.gather(*tasks)
    finally:
        for t in tasks:
            t.cancel()
        if runner:
            await runner.cleanup()


if __name__ == "__main__":
    asyncio.run(main())
