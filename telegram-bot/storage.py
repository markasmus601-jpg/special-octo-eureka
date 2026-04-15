import json
import aiosqlite
from typing import Any, Dict, Optional
from aiogram.fsm.storage.base import BaseStorage, StorageKey, StateType


class SQLiteStorage(BaseStorage):
    def __init__(self, db_path: str):
        self._db_path = db_path
        self._db: Optional[aiosqlite.Connection] = None

    async def _get_db(self) -> aiosqlite.Connection:
        if self._db is None:
            self._db = await aiosqlite.connect(self._db_path)
            await self._db.execute("""
                CREATE TABLE IF NOT EXISTS fsm_states (
                    key TEXT PRIMARY KEY,
                    state TEXT,
                    data TEXT DEFAULT '{}'
                )
            """)
            await self._db.commit()
        return self._db

    def _make_key(self, key: StorageKey) -> str:
        return f"{key.bot_id}:{key.chat_id}:{key.user_id}"

    async def set_state(self, key: StorageKey, state: StateType = None) -> None:
        db = await self._get_db()
        k = self._make_key(key)
        state_str = state.state if hasattr(state, 'state') else state
        await db.execute(
            "INSERT OR REPLACE INTO fsm_states (key, state, data) "
            "VALUES (?, ?, COALESCE((SELECT data FROM fsm_states WHERE key = ?), '{}'))",
            (k, state_str, k)
        )
        await db.commit()

    async def get_state(self, key: StorageKey) -> Optional[str]:
        db = await self._get_db()
        k = self._make_key(key)
        async with db.execute("SELECT state FROM fsm_states WHERE key = ?", (k,)) as cursor:
            row = await cursor.fetchone()
            return row[0] if row else None

    async def set_data(self, key: StorageKey, data: Dict[str, Any]) -> None:
        db = await self._get_db()
        k = self._make_key(key)
        await db.execute(
            "INSERT OR REPLACE INTO fsm_states (key, state, data) "
            "VALUES (?, COALESCE((SELECT state FROM fsm_states WHERE key = ?), NULL), ?)",
            (k, k, json.dumps(data, ensure_ascii=False))
        )
        await db.commit()

    async def get_data(self, key: StorageKey) -> Dict[str, Any]:
        db = await self._get_db()
        k = self._make_key(key)
        async with db.execute("SELECT data FROM fsm_states WHERE key = ?", (k,)) as cursor:
            row = await cursor.fetchone()
            if row and row[0]:
                try:
                    return json.loads(row[0])
                except json.JSONDecodeError:
                    return {}
            return {}

    async def close(self) -> None:
        if self._db:
            await self._db.close()
            self._db = None
