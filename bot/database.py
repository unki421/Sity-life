import aiosqlite
from datetime import datetime, timezone
from .config import DB_PATH


def utc_now() -> str:
    return datetime.now(timezone.utc).isoformat(timespec="seconds")


async def init_db() -> None:
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute("""
            CREATE TABLE IF NOT EXISTS players (
                user_id INTEGER PRIMARY KEY,
                username TEXT NOT NULL DEFAULT '',
                first_name TEXT NOT NULL DEFAULT 'Player',
                balance INTEGER NOT NULL DEFAULT 500,
                level INTEGER NOT NULL DEFAULT 1,
                xp INTEGER NOT NULL DEFAULT 0,
                energy INTEGER NOT NULL DEFAULT 100,
                last_work TEXT,
                last_daily TEXT,
                apartment TEXT NOT NULL DEFAULT 'Комната',
                car TEXT NOT NULL DEFAULT 'Нет автомобиля',
                created_at TEXT NOT NULL
            )
        """)
        await db.commit()


async def get_or_create_player(user) -> dict:
    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        await db.execute(
            "INSERT OR IGNORE INTO players (user_id, username, first_name, created_at) VALUES (?, ?, ?, ?)",
            (user.id, user.username or "", user.first_name or "Player", utc_now()),
        )
        await db.execute(
            "UPDATE players SET username = ?, first_name = ? WHERE user_id = ?",
            (user.username or "", user.first_name or "Player", user.id),
        )
        await db.commit()
        cur = await db.execute("SELECT * FROM players WHERE user_id = ?", (user.id,))
        row = await cur.fetchone()
        return dict(row)


async def get_player(user_id: int) -> dict | None:
    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        cur = await db.execute("SELECT * FROM players WHERE user_id = ?", (user_id,))
        row = await cur.fetchone()
        return dict(row) if row else None


async def claim_work(user_id: int) -> tuple[bool, int | str]:
    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        cur = await db.execute("SELECT balance, xp, energy, last_work FROM players WHERE user_id = ?", (user_id,))
        player = await cur.fetchone()
        if not player:
            return False, "Сначала нажми /start."
        now = datetime.now(timezone.utc)
        if player["last_work"]:
            previous = datetime.fromisoformat(player["last_work"])
            remaining = 3600 - int((now - previous).total_seconds())
            if remaining > 0:
                minutes, seconds = divmod(remaining, 60)
                return False, f"Работа будет доступна через {minutes} мин. {seconds} сек."
        if player["energy"] < 10:
            return False, "Недостаточно энергии. Она постепенно восстановится позже."
        reward = 120
        new_xp = player["xp"] + 25
        new_level = 1 + new_xp // 250
        await db.execute(
            "UPDATE players SET balance = balance + ?, xp = ?, level = ?, energy = energy - 10, last_work = ? WHERE user_id = ?",
            (reward, new_xp, new_level, now.isoformat(timespec="seconds"), user_id),
        )
        await db.commit()
        return True, reward


async def claim_daily(user_id: int) -> tuple[bool, int | str]:
    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        cur = await db.execute("SELECT last_daily FROM players WHERE user_id = ?", (user_id,))
        player = await cur.fetchone()
        if not player:
            return False, "Сначала нажми /start."
        now = datetime.now(timezone.utc)
        if player["last_daily"]:
            previous = datetime.fromisoformat(player["last_daily"])
            remaining = 86400 - int((now - previous).total_seconds())
            if remaining > 0:
                hours, rem = divmod(remaining, 3600)
                minutes = rem // 60
                return False, f"Следующая награда будет доступна через {hours} ч. {minutes} мин."
        reward = 300
        await db.execute(
            "UPDATE players SET balance = balance + ?, last_daily = ? WHERE user_id = ?",
            (reward, now.isoformat(timespec="seconds"), user_id),
        )
        await db.commit()
        return True, reward


async def buy_item(user_id: int, item: str, price: int, field: str) -> tuple[bool, str]:
    allowed = {"apartment", "car"}
    if field not in allowed:
        return False, "Неизвестный товар."
    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        cur = await db.execute(f"SELECT balance, {field} FROM players WHERE user_id = ?", (user_id,))
        player = await cur.fetchone()
        if not player:
            return False, "Сначала нажми /start."
        if player["balance"] < price:
            return False, "Недостаточно средств."
        if field == "apartment" and player[field] == item:
            return False, "У тебя уже есть это жильё."
        if field == "car" and player[field] == item:
            return False, "У тебя уже есть этот автомобиль."
        await db.execute(
            f"UPDATE players SET balance = balance - ?, {field} = ? WHERE user_id = ?",
            (price, item, user_id),
        )
        await db.commit()
        return True, f"Покупка завершена: {item}."
