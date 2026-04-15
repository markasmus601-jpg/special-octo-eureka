import json
import aiosqlite
from typing import Any, Dict, Optional
from aiogram.fsm.storage.base import BaseStorage, StorageKey, StateType


class SqliteStorage(BaseStorage):
    def __init__(self, path: str):
        self._path = path
        self._db: Optional[aiosqlite.Connection] = None

    async def _conn(self) -> aiosqlite.Connection:
        if self._db is None:
            self._db = await aiosqlite.connect(self._path)
            await self._db.execute(
                "CREATE TABLE IF NOT EXISTS fsm "
                "(key TEXT PRIMARY KEY, state TEXT, data TEXT DEFAULT '{}')"
            )
            await self._db.commit()
        return self._db

    def _key(self, k: StorageKey) -> str:
        return f"{k.bot_id}:{k.chat_id}:{k.user_id}"

    async def set_state(self, key: StorageKey, state: StateType = None) -> None:
        db = await self._conn()
        k = self._key(key)
        s = state.state if hasattr(state, "state") else state
        await db.execute(
            "INSERT OR REPLACE INTO fsm (key, state, data) "
            "VALUES (?, ?, COALESCE((SELECT data FROM fsm WHERE key=?), '{}'))",
            (k, s, k)
        )
        await db.commit()

    async def get_state(self, key: StorageKey) -> Optional[str]:
        db = await self._conn()
        async with db.execute("SELECT state FROM fsm WHERE key=?", (self._key(key),)) as c:
            r = await c.fetchone()
            return r[0] if r else None

    async def set_data(self, key: StorageKey, data: Dict[str, Any]) -> None:
        db = await self._conn()
        k = self._key(key)
        await db.execute(
            "INSERT OR REPLACE INTO fsm (key, state, data) "
            "VALUES (?, COALESCE((SELECT state FROM fsm WHERE key=?), NULL), ?)",
            (k, k, json.dumps(data, ensure_ascii=False))
        )
        await db.commit()

    async def get_data(self, key: StorageKey) -> Dict[str, Any]:
        db = await self._conn()
        async with db.execute("SELECT data FROM fsm WHERE key=?", (self._key(key),)) as c:
            r = await c.fetchone()
            if r and r[0]:
                try:
                    return json.loads(r[0])
                except Exception:
                    return {}
            return {}

    async def close(self) -> None:
        if self._db:
            await self._db.close()
            self._db = None
