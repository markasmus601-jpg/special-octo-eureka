import aiosqlite
from config import DB_PATH


async def init_db():
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute("""
            CREATE TABLE IF NOT EXISTS slots (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                date TEXT NOT NULL,
                time TEXT NOT NULL,
                is_available INTEGER DEFAULT 1,
                UNIQUE(date, time)
            )
        """)
        await db.execute("""
            CREATE TABLE IF NOT EXISTS bookings (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                username TEXT,
                name TEXT,
                phone TEXT,
                date TEXT NOT NULL,
                time TEXT NOT NULL,
                reminder_job_id TEXT,
                created_at TIMESTAMP DEFAULT CURRENT_TIMESTAMP
            )
        """)
        await db.execute("""
            CREATE TABLE IF NOT EXISTS closed_days (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                date TEXT NOT NULL UNIQUE
            )
        """)
        await db.execute("""
            CREATE TABLE IF NOT EXISTS prices (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                name TEXT NOT NULL,
                price TEXT NOT NULL
            )
        """)
        await db.execute("""
            CREATE TABLE IF NOT EXISTS portfolio_photos (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                file_id TEXT NOT NULL,
                caption TEXT DEFAULT ''
            )
        """)
        await db.commit()


# ─── Слоты ───────────────────────────────────────────────────────────────────

async def get_available_dates():
    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        async with db.execute("""
            SELECT DISTINCT date FROM slots
            WHERE is_available = 1
            AND date NOT IN (SELECT date FROM closed_days)
            ORDER BY date
        """) as cursor:
            rows = await cursor.fetchall()
            return [row["date"] for row in rows]


async def get_available_slots(date: str):
    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        async with db.execute("""
            SELECT time FROM slots
            WHERE date = ? AND is_available = 1
            ORDER BY time
        """, (date,)) as cursor:
            rows = await cursor.fetchall()
            return [row["time"] for row in rows]


async def get_all_slots_for_date(date: str):
    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        async with db.execute("""
            SELECT time, is_available FROM slots
            WHERE date = ?
            ORDER BY time
        """, (date,)) as cursor:
            rows = await cursor.fetchall()
            return [(row["time"], row["is_available"]) for row in rows]


async def add_slot(date: str, time: str):
    async with aiosqlite.connect(DB_PATH) as db:
        try:
            await db.execute(
                "INSERT OR IGNORE INTO slots (date, time) VALUES (?, ?)",
                (date, time)
            )
            await db.commit()
            return True
        except Exception:
            return False


async def remove_slot(date: str, time: str):
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute("DELETE FROM slots WHERE date = ? AND time = ?", (date, time))
        await db.commit()


# ─── Записи ──────────────────────────────────────────────────────────────────

async def book_slot(user_id: int, username: str, name: str, phone: str, date: str, time: str, job_id: str = None) -> bool:
    """Возвращает True если запись успешна, False если слот уже занят."""
    async with aiosqlite.connect(DB_PATH) as db:
        async with db.execute(
            "SELECT is_available FROM slots WHERE date = ? AND time = ?",
            (date, time)
        ) as cursor:
            row = await cursor.fetchone()
        if not row or row[0] != 1:
            return False
        await db.execute(
            "UPDATE slots SET is_available = 0 WHERE date = ? AND time = ?",
            (date, time)
        )
        await db.execute("""
            INSERT INTO bookings (user_id, username, name, phone, date, time, reminder_job_id)
            VALUES (?, ?, ?, ?, ?, ?, ?)
        """, (user_id, username, name, phone, date, time, job_id))
        await db.commit()
        return True


async def get_user_booking(user_id: int):
    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        async with db.execute("""
            SELECT * FROM bookings WHERE user_id = ? ORDER BY created_at DESC LIMIT 1
        """, (user_id,)) as cursor:
            row = await cursor.fetchone()
            return dict(row) if row else None


async def cancel_booking_by_user(user_id: int):
    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        async with db.execute(
            "SELECT * FROM bookings WHERE user_id = ? ORDER BY created_at DESC LIMIT 1",
            (user_id,)
        ) as cursor:
            booking = await cursor.fetchone()
        if not booking:
            return None
        booking = dict(booking)
        await db.execute(
            "UPDATE slots SET is_available = 1 WHERE date = ? AND time = ?",
            (booking["date"], booking["time"])
        )
        await db.execute("DELETE FROM bookings WHERE id = ?", (booking["id"],))
        await db.commit()
        return booking


async def cancel_booking_by_id(booking_id: int):
    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        async with db.execute("SELECT * FROM bookings WHERE id = ?", (booking_id,)) as cursor:
            booking = await cursor.fetchone()
        if not booking:
            return None
        booking = dict(booking)
        await db.execute(
            "UPDATE slots SET is_available = 1 WHERE date = ? AND time = ?",
            (booking["date"], booking["time"])
        )
        await db.execute("DELETE FROM bookings WHERE id = ?", (booking_id,))
        await db.commit()
        return booking


async def get_bookings_for_date(date: str):
    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        async with db.execute("""
            SELECT * FROM bookings WHERE date = ? ORDER BY time
        """, (date,)) as cursor:
            rows = await cursor.fetchall()
            return [dict(row) for row in rows]


async def get_all_bookings_for_reminder():
    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        async with db.execute("SELECT * FROM bookings") as cursor:
            rows = await cursor.fetchall()
            return [dict(row) for row in rows]


async def update_reminder_job_id(booking_id: int, job_id: str):
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute(
            "UPDATE bookings SET reminder_job_id = ? WHERE id = ?",
            (job_id, booking_id)
        )
        await db.commit()


async def get_last_booking_id(user_id: int):
    async with aiosqlite.connect(DB_PATH) as db:
        async with db.execute(
            "SELECT id FROM bookings WHERE user_id = ? ORDER BY created_at DESC LIMIT 1",
            (user_id,)
        ) as cursor:
            row = await cursor.fetchone()
            return row[0] if row else None


# ─── Закрытые дни ────────────────────────────────────────────────────────────

async def close_day(date: str):
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute("INSERT OR IGNORE INTO closed_days (date) VALUES (?)", (date,))
        await db.commit()


async def open_day(date: str):
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute("DELETE FROM closed_days WHERE date = ?", (date,))
        await db.commit()


async def is_day_closed(date: str):
    async with aiosqlite.connect(DB_PATH) as db:
        async with db.execute("SELECT 1 FROM closed_days WHERE date = ?", (date,)) as cursor:
            row = await cursor.fetchone()
            return row is not None


# ─── Прайс ───────────────────────────────────────────────────────────────────

async def get_prices():
    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        async with db.execute("SELECT * FROM prices ORDER BY id") as cursor:
            rows = await cursor.fetchall()
            return [dict(row) for row in rows]


async def add_price(name: str, price: str):
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute("INSERT INTO prices (name, price) VALUES (?, ?)", (name, price))
        await db.commit()


async def delete_price(price_id: int):
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute("DELETE FROM prices WHERE id = ?", (price_id,))
        await db.commit()


# ─── Фото портфолио ──────────────────────────────────────────────────────────

async def get_photos():
    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        async with db.execute("SELECT * FROM portfolio_photos ORDER BY id") as cursor:
            rows = await cursor.fetchall()
            return [dict(row) for row in rows]


async def add_photo(file_id: str, caption: str = ""):
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute(
            "INSERT INTO portfolio_photos (file_id, caption) VALUES (?, ?)",
            (file_id, caption)
        )
        await db.commit()


async def delete_photo(photo_id: int):
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute("DELETE FROM portfolio_photos WHERE id = ?", (photo_id,))
        await db.commit()
