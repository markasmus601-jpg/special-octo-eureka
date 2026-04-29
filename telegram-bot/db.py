import aiosqlite


class Database:
    def __init__(self, path: str):
        self.path = path

    async def init(self):
        async with aiosqlite.connect(self.path) as d:
            await d.executescript("""
                CREATE TABLE IF NOT EXISTS slots (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    date TEXT NOT NULL,
                    time TEXT NOT NULL,
                    free INTEGER DEFAULT 1,
                    UNIQUE(date, time)
                );
                CREATE TABLE IF NOT EXISTS bookings (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    user_id INTEGER NOT NULL,
                    username TEXT DEFAULT '',
                    name TEXT NOT NULL,
                    phone TEXT NOT NULL,
                    date TEXT NOT NULL,
                    time TEXT NOT NULL,
                    created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
                );
                CREATE TABLE IF NOT EXISTS prices (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    name TEXT NOT NULL,
                    price TEXT NOT NULL
                );
                CREATE TABLE IF NOT EXISTS photos (
                    id INTEGER PRIMARY KEY AUTOINCREMENT,
                    file_id TEXT NOT NULL,
                    caption TEXT DEFAULT ''
                );
                CREATE TABLE IF NOT EXISTS users (
                    id INTEGER PRIMARY KEY,
                    name TEXT DEFAULT '',
                    visits INTEGER DEFAULT 0,
                    last_date TEXT DEFAULT ''
                );
            """)
            await d.commit()

    async def get_dates(self) -> list[str]:
        async with aiosqlite.connect(self.path) as d:
            async with d.execute("SELECT DISTINCT date FROM slots WHERE free=1 ORDER BY date") as c:
                return [r[0] for r in await c.fetchall()]

    async def get_times(self, date: str) -> list[str]:
        async with aiosqlite.connect(self.path) as d:
            async with d.execute("SELECT time FROM slots WHERE date=? AND free=1 ORDER BY time", (date,)) as c:
                return [r[0] for r in await c.fetchall()]

    async def get_all_slots(self, date: str) -> list[tuple]:
        async with aiosqlite.connect(self.path) as d:
            async with d.execute("SELECT time, free FROM slots WHERE date=? ORDER BY time", (date,)) as c:
                return await c.fetchall()

    async def add_slot(self, date: str, time: str) -> bool:
        try:
            async with aiosqlite.connect(self.path) as d:
                await d.execute("INSERT OR IGNORE INTO slots (date,time) VALUES (?,?)", (date, time))
                await d.commit()
            return True
        except Exception:
            return False

    async def del_slot(self, date: str, time: str):
        async with aiosqlite.connect(self.path) as d:
            await d.execute("DELETE FROM slots WHERE date=? AND time=?", (date, time))
            await d.commit()

    async def book(self, user_id: int, username: str, name: str, phone: str, date: str, time: str) -> bool:
        async with aiosqlite.connect(self.path) as d:
            async with d.execute("SELECT free FROM slots WHERE date=? AND time=?", (date, time)) as c:
                row = await c.fetchone()
            if not row or row[0] != 1:
                return False
            await d.execute("UPDATE slots SET free=0 WHERE date=? AND time=?", (date, time))
            await d.execute(
                "INSERT INTO bookings (user_id,username,name,phone,date,time) VALUES (?,?,?,?,?,?)",
                (user_id, username, name, phone, date, time)
            )
            await d.commit()
            return True

    async def my_booking(self, user_id: int) -> dict | None:
        async with aiosqlite.connect(self.path) as d:
            d.row_factory = aiosqlite.Row
            async with d.execute("SELECT * FROM bookings WHERE user_id=? ORDER BY date,time LIMIT 1", (user_id,)) as c:
                r = await c.fetchone()
                return dict(r) if r else None

    async def cancel_by_user(self, user_id: int) -> dict | None:
        async with aiosqlite.connect(self.path) as d:
            d.row_factory = aiosqlite.Row
            async with d.execute("SELECT * FROM bookings WHERE user_id=? ORDER BY date,time LIMIT 1", (user_id,)) as c:
                r = await c.fetchone()
            if not r:
                return None
            b = dict(r)
            await d.execute("UPDATE slots SET free=1 WHERE date=? AND time=?", (b["date"], b["time"]))
            await d.execute("DELETE FROM bookings WHERE id=?", (b["id"],))
            await d.commit()
            return b

    async def cancel_by_id(self, bid: int) -> dict | None:
        async with aiosqlite.connect(self.path) as d:
            d.row_factory = aiosqlite.Row
            async with d.execute("SELECT * FROM bookings WHERE id=?", (bid,)) as c:
                r = await c.fetchone()
            if not r:
                return None
            b = dict(r)
            await d.execute("UPDATE slots SET free=1 WHERE date=? AND time=?", (b["date"], b["time"]))
            await d.execute("DELETE FROM bookings WHERE id=?", (bid,))
            await d.commit()
            return b

    async def bookings_for_date(self, date: str) -> list[dict]:
        async with aiosqlite.connect(self.path) as d:
            d.row_factory = aiosqlite.Row
            async with d.execute("SELECT * FROM bookings WHERE date=? ORDER BY time", (date,)) as c:
                return [dict(r) for r in await c.fetchall()]

    async def get_prices(self) -> list[dict]:
        async with aiosqlite.connect(self.path) as d:
            d.row_factory = aiosqlite.Row
            async with d.execute("SELECT * FROM prices ORDER BY id") as c:
                return [dict(r) for r in await c.fetchall()]

    async def add_price(self, name: str, price: str):
        async with aiosqlite.connect(self.path) as d:
            await d.execute("INSERT INTO prices (name,price) VALUES (?,?)", (name, price))
            await d.commit()

    async def del_price(self, pid: int):
        async with aiosqlite.connect(self.path) as d:
            await d.execute("DELETE FROM prices WHERE id=?", (pid,))
            await d.commit()

    async def get_photos(self) -> list[dict]:
        async with aiosqlite.connect(self.path) as d:
            d.row_factory = aiosqlite.Row
            async with d.execute("SELECT * FROM photos ORDER BY id") as c:
                return [dict(r) for r in await c.fetchall()]

    async def add_photo(self, file_id: str, caption: str = ""):
        async with aiosqlite.connect(self.path) as d:
            await d.execute("INSERT INTO photos (file_id,caption) VALUES (?,?)", (file_id, caption))
            await d.commit()

    async def del_photo(self, pid: int):
        async with aiosqlite.connect(self.path) as d:
            await d.execute("DELETE FROM photos WHERE id=?", (pid,))
            await d.commit()

    # ── users / bonus ──────────────────────────────────────────────────────────

    async def get_user(self, user_id: int) -> dict | None:
        async with aiosqlite.connect(self.path) as d:
            d.row_factory = aiosqlite.Row
            async with d.execute("SELECT * FROM users WHERE id=?", (user_id,)) as c:
                r = await c.fetchone()
                return dict(r) if r else None

    async def upsert_user(self, user_id: int, name: str) -> None:
        async with aiosqlite.connect(self.path) as d:
            await d.execute(
                "INSERT INTO users (id, name) VALUES (?, ?) "
                "ON CONFLICT(id) DO UPDATE SET name=excluded.name",
                (user_id, name)
            )
            await d.commit()

    async def increment_visits(self, user_id: int, date: str) -> int:
        """Increment visit counter and return the new total."""
        async with aiosqlite.connect(self.path) as d:
            await d.execute(
                "UPDATE users SET visits = visits + 1, last_date = ? WHERE id = ?",
                (date, user_id)
            )
            await d.commit()
            async with d.execute("SELECT visits FROM users WHERE id=?", (user_id,)) as c:
                r = await c.fetchone()
                return r[0] if r else 1

    async def get_free_slots(self) -> list[dict]:
        """Return all free slots ordered by date and time (for story generation)."""
        async with aiosqlite.connect(self.path) as d:
            d.row_factory = aiosqlite.Row
            async with d.execute(
                "SELECT date, time FROM slots WHERE free=1 ORDER BY date, time"
            ) as c:
                return [dict(r) for r in await c.fetchall()]
