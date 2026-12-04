import aiosqlite
from datetime import datetime, timezone, timedelta
from .config import DB_PATH


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


async def init_db() -> None:
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute("""
            CREATE TABLE IF NOT EXISTS players (
                user_id INTEGER PRIMARY KEY,
                username TEXT NOT NULL DEFAULT '',
                first_name TEXT NOT NULL DEFAULT 'Player',
                balance INTEGER NOT NULL DEFAULT 500,
                bank_balance INTEGER NOT NULL DEFAULT 0,
                level INTEGER NOT NULL DEFAULT 1,
                xp INTEGER NOT NULL DEFAULT 0,
                energy INTEGER NOT NULL DEFAULT 100,
                last_work TEXT,
                last_daily TEXT,
                apartment TEXT NOT NULL DEFAULT 'Комната',
                car TEXT NOT NULL DEFAULT 'Нет автомобиля',
                profession TEXT NOT NULL DEFAULT 'Безработный',
                business TEXT NOT NULL DEFAULT '',
                business_rate INTEGER NOT NULL DEFAULT 0,
                business_last_collect TEXT,
                created_at TEXT NOT NULL
            )
        """)
        # Safe migrations for databases created by earlier versions.
        cur = await db.execute("PRAGMA table_info(players)")
        columns = {row[1] for row in await cur.fetchall()}
        migrations = {
            "bank_balance": "INTEGER NOT NULL DEFAULT 0",
            "profession": "TEXT NOT NULL DEFAULT 'Безработный'",
            "business": "TEXT NOT NULL DEFAULT ''",
            "business_rate": "INTEGER NOT NULL DEFAULT 0",
            "business_last_collect": "TEXT",
            "energy_restore_at": "TEXT",
            "bio": "TEXT NOT NULL DEFAULT ''",
            "status": "TEXT NOT NULL DEFAULT ''",
            "apartment_level": "INTEGER NOT NULL DEFAULT 1",
            "apartment_last_collect": "TEXT",
        }
        for name, definition in migrations.items():
            if name not in columns:
                await db.execute(f"ALTER TABLE players ADD COLUMN {name} {definition}")
        await db.execute(
            "UPDATE players SET apartment_last_collect = ? WHERE apartment != 'Комната' AND apartment_last_collect IS NULL",
            (utc_now().isoformat(timespec="seconds"),),
        )
        await db.execute("""
            CREATE TABLE IF NOT EXISTS player_transfers (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                sender_id INTEGER NOT NULL,
                receiver_id INTEGER NOT NULL,
                amount INTEGER NOT NULL,
                created_at TEXT NOT NULL
            )
        """)
        await db.execute("""
            CREATE TABLE IF NOT EXISTS player_inventory (
                user_id INTEGER NOT NULL,
                item_key TEXT NOT NULL,
                name TEXT NOT NULL,
                quantity INTEGER NOT NULL DEFAULT 0,
                equipped INTEGER NOT NULL DEFAULT 0,
                PRIMARY KEY(user_id, item_key)
            )
        """)
        await db.execute("""
            CREATE TABLE IF NOT EXISTS market_listings (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                seller_id INTEGER NOT NULL,
                item_key TEXT NOT NULL,
                name TEXT NOT NULL,
                quantity INTEGER NOT NULL,
                price INTEGER NOT NULL,
                created_at TEXT NOT NULL
            )
        """)
        await db.execute("""
            CREATE TABLE IF NOT EXISTS player_businesses (
                id INTEGER PRIMARY KEY AUTOINCREMENT,
                user_id INTEGER NOT NULL,
                business_key TEXT NOT NULL,
                name TEXT NOT NULL,
                level INTEGER NOT NULL DEFAULT 1,
                base_price INTEGER NOT NULL,
                base_rate INTEGER NOT NULL,
                last_collect TEXT NOT NULL,
                UNIQUE(user_id, business_key),
                FOREIGN KEY(user_id) REFERENCES players(user_id)
            )
        """)
        cur = await db.execute("SELECT user_id, business, business_last_collect FROM players WHERE business != ''")
        for uid, legacy_name, last in await cur.fetchall():
            legacy = {"Кофейня": ("coffee", 5000, 30), "Магазин": ("shop", 15000, 100), "Завод": ("factory", 50000, 300)}.get(legacy_name)
            if legacy:
                key, price, rate = legacy
                await db.execute("""
                    INSERT OR IGNORE INTO player_businesses
                    (user_id, business_key, name, level, base_price, base_rate, last_collect)
                    VALUES (?, ?, ?, 1, ?, ?, ?)
                """, (uid, key, legacy_name, price, rate, last or utc_now().isoformat(timespec="seconds")))
        await db.commit()


async def get_or_create_player(user) -> dict:
    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        await db.execute(
            "INSERT OR IGNORE INTO players (user_id, username, first_name, created_at) VALUES (?, ?, ?, ?)",
            (user.id, user.username or "", user.first_name or "Player", utc_now().isoformat(timespec="seconds")),
        )
        await db.execute(
            "UPDATE players SET username = ?, first_name = ? WHERE user_id = ?",
            (user.username or "", user.first_name or "Player", user.id),
        )
        await db.commit()
        cur = await db.execute("SELECT * FROM players WHERE user_id = ?", (user.id,))
        return dict(await cur.fetchone())


async def get_player(user_id: int) -> dict | None:
    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        await db.execute("BEGIN IMMEDIATE")
        cur = await db.execute("SELECT * FROM players WHERE user_id = ?", (user_id,))
        row = await cur.fetchone()
        if not row:
            await db.rollback()
            return None
        player = dict(row)
        restore_at = player.get("energy_restore_at")
        if restore_at and utc_now() >= datetime.fromisoformat(restore_at):
            await db.execute(
                "UPDATE players SET energy = 100, energy_restore_at = NULL WHERE user_id = ?",
                (user_id,),
            )
            player["energy"] = 100
            player["energy_restore_at"] = None
        await db.commit()
        return player


async def claim_work(user_id: int) -> tuple[bool, int | str]:
    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        await db.execute("BEGIN IMMEDIATE")
        cur = await db.execute(
            "SELECT balance, xp, energy, energy_restore_at, profession FROM players WHERE user_id = ?",
            (user_id,),
        )
        player = await cur.fetchone()
        if not player:
            await db.rollback()
            return False, "Сначала нажми /start."
        now = utc_now()
        energy = player["energy"]
        restore_at = player["energy_restore_at"]
        if energy <= 0:
            if not restore_at:
                restore_at = (now + timedelta(minutes=25)).isoformat(timespec="seconds")
                await db.execute(
                    "UPDATE players SET energy_restore_at = ? WHERE user_id = ?",
                    (restore_at, user_id),
                )
                await db.commit()
                return False, "Энергия восстановится до 100 через 25 минут."
            restore_time = datetime.fromisoformat(restore_at)
            if now < restore_time:
                remaining = max(1, int((restore_time - now).total_seconds()))
                minutes, seconds = divmod(remaining, 60)
                await db.rollback()
                return False, f"Энергия восстановится через {minutes} мин. {seconds} сек."
            energy = 100
        if energy < 10:
            await db.rollback()
            return False, "Недостаточно энергии: нужно 10 единиц."
        base_rewards = {
            "Безработный": 120,
            "Курьер": 150,
            "Продавец": 175,
            "Программист": 230,
            "Менеджер": 250,
        }
        reward = base_rewards.get(player["profession"], 120)
        new_energy = energy - 10
        new_xp = player["xp"] + 25
        new_level = 1 + new_xp // 250
        energy_restore_at = (
            (now + timedelta(minutes=25)).isoformat(timespec="seconds")
            if new_energy == 0 else None
        )
        await db.execute(
            """UPDATE players SET balance = balance + ?, xp = ?, level = ?,
               energy = ?, energy_restore_at = ? WHERE user_id = ?""",
            (reward, new_xp, new_level, new_energy, energy_restore_at, user_id),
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
        now = utc_now()
        if player["last_daily"]:
            remaining = 86400 - int((now - datetime.fromisoformat(player["last_daily"])).total_seconds())
            if remaining > 0:
                hours, rem = divmod(remaining, 3600)
                return False, f"Новая награда через {hours} ч. {rem // 60} мин."
        reward = 300
        await db.execute(
            "UPDATE players SET balance = balance + ?, last_daily = ? WHERE user_id = ?",
            (reward, now.isoformat(timespec="seconds"), user_id),
        )
        await db.commit()
        return True, reward


async def buy_item(user_id: int, item: str, price: int, field: str) -> tuple[bool, str]:
    if field not in {"apartment", "car"} or price <= 0:
        return False, "Неизвестный товар."
    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        await db.execute("BEGIN IMMEDIATE")
        cur = await db.execute(f"SELECT balance, {field} FROM players WHERE user_id = ?", (user_id,))
        player = await cur.fetchone()
        if not player:
            await db.rollback()
            return False, "Сначала нажми /start."
        if player["balance"] < price:
            await db.rollback()
            return False, "Недостаточно средств."
        if player[field] == item:
            await db.rollback()
            return False, "У тебя уже есть этот предмет."
        if field == "apartment":
            await db.execute(
                "UPDATE players SET balance = balance - ?, apartment = ?, apartment_level = 1, apartment_last_collect = ? WHERE user_id = ?",
                (price, item, utc_now().isoformat(timespec="seconds"), user_id),
            )
        else:
            await db.execute(
                f"UPDATE players SET balance = balance - ?, {field} = ? WHERE user_id = ?",
                (price, item, user_id),
            )
        await db.commit()
        return True, f"Покупка завершена: {item}."


async def choose_profession(user_id: int, profession: str) -> tuple[bool, str]:
    rewards = {"Курьер", "Продавец", "Программист", "Менеджер"}
    if profession not in rewards:
        return False, "Такой профессии нет."
    async with aiosqlite.connect(DB_PATH) as db:
        cur = await db.execute("SELECT profession FROM players WHERE user_id = ?", (user_id,))
        player = await cur.fetchone()
        if not player:
            return False, "Сначала нажми /start."
        if player[0] == profession:
            return False, "Эта профессия уже выбрана."
        await db.execute("UPDATE players SET profession = ? WHERE user_id = ?", (profession, user_id))
        await db.commit()
        return True, f"Теперь твоя профессия — {profession}. Зарплата за смену будет выше."


async def bank_operation(user_id: int, action: str, amount: int) -> tuple[bool, str]:
    if action not in {"deposit", "withdraw"} or not isinstance(amount, int) or amount <= 0 or amount > 1000000000:
        return False, "Укажи корректную банковскую операцию и сумму от 1 до 1 000 000 000 $."
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute("BEGIN IMMEDIATE")
        cur = await db.execute("SELECT balance, bank_balance FROM players WHERE user_id = ?", (user_id,))
        player = await cur.fetchone()
        if not player:
            await db.rollback()
            return False, "Сначала нажми /start."
        cash, bank = player
        if action == "deposit":
            if cash < amount:
                await db.rollback()
                return False, "На руках недостаточно денег."
            await db.execute(
                "UPDATE players SET balance = balance - ?, bank_balance = bank_balance + ? WHERE user_id = ?",
                (amount, amount, user_id),
            )
            message = f"Внесено в банк: {amount:,} $."
        else:
            if bank < amount:
                await db.rollback()
                return False, "На банковском счёте недостаточно денег."
            await db.execute(
                "UPDATE players SET balance = balance + ?, bank_balance = bank_balance - ? WHERE user_id = ?",
                (amount, amount, user_id),
            )
            message = f"Снято со счёта: {amount:,} $."
        await db.commit()
        return True, message.replace(",", " ")


BUSINESS_CATALOG = {
    "coffee": ("Кофейня", 5000, 30),
    "shop": ("Магазин", 15000, 100),
    "factory": ("Завод", 50000, 300),
}


async def get_businesses(user_id: int) -> list[dict]:
    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        cur = await db.execute("SELECT * FROM player_businesses WHERE user_id = ? ORDER BY id", (user_id,))
        return [dict(row) for row in await cur.fetchall()]


async def buy_business(user_id: int, key: str) -> tuple[bool, str]:
    item = BUSINESS_CATALOG.get(key)
    if not item:
        return False, "Неизвестный бизнес."
    name, price, rate = item
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute("BEGIN IMMEDIATE")
        cur = await db.execute("SELECT balance FROM players WHERE user_id = ?", (user_id,))
        player = await cur.fetchone()
        if not player:
            await db.rollback()
            return False, "Сначала нажми /start."
        cur = await db.execute("SELECT 1 FROM player_businesses WHERE user_id = ? AND business_key = ?", (user_id, key))
        if await cur.fetchone():
            await db.rollback()
            return False, "У тебя уже есть это предприятие. Его можно улучшать."
        if player[0] < price:
            await db.rollback()
            return False, "Недостаточно средств."
        now = utc_now().isoformat(timespec="seconds")
        await db.execute("UPDATE players SET balance = balance - ? WHERE user_id = ?", (price, user_id))
        await db.execute("""
            INSERT INTO player_businesses (user_id, business_key, name, level, base_price, base_rate, last_collect)
            VALUES (?, ?, ?, 1, ?, ?, ?)
        """, (user_id, key, name, price, rate, now))
        await db.commit()
        return True, f"Открыто предприятие «{name}»! Базовый доход: {rate} $/ч."


async def upgrade_business(user_id: int, key: str) -> tuple[bool, str]:
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute("BEGIN IMMEDIATE")
        cur = await db.execute("SELECT level, base_price, name FROM player_businesses WHERE user_id = ? AND business_key = ?", (user_id, key))
        business = await cur.fetchone()
        if not business:
            await db.rollback()
            return False, "Сначала купи это предприятие."
        level, base_price, name = business
        price = base_price * level
        cur = await db.execute("SELECT balance FROM players WHERE user_id = ?", (user_id,))
        player = await cur.fetchone()
        if not player or player[0] < price:
            await db.rollback()
            return False, f"Для улучшения нужно {price:,} $.".replace(",", " ")
        cur = await db.execute("SELECT base_rate, last_collect FROM player_businesses WHERE user_id = ? AND business_key = ?", (user_id, key))
        base_rate, last = await cur.fetchone()
        now = utc_now()
        elapsed = max(0, int((now - datetime.fromisoformat(last)).total_seconds()))
        hours = min(24, elapsed // 3600)
        gross_rate = int(base_rate * (1 + (level - 1) * 0.5))
        upkeep_rate = max(1, int(gross_rate * 0.10))
        pending_income = max(0, gross_rate - upkeep_rate) * hours
        await db.execute(
            "UPDATE players SET balance = balance - ? + ? WHERE user_id = ?",
            (price, pending_income, user_id),
        )
        await db.execute(
            "UPDATE player_businesses SET level = level + 1, last_collect = ? WHERE user_id = ? AND business_key = ?",
            (now.isoformat(timespec="seconds"), user_id, key),
        )
        await db.commit()
        return True, f"«{name}» улучшен до {level + 1} уровня. Накопленный доход до улучшения: {pending_income:,} $.".replace(",", " ")


async def collect_business(user_id: int) -> tuple[bool, int | str]:
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute("BEGIN IMMEDIATE")
        cur = await db.execute("SELECT business_key, name, level, base_rate, last_collect FROM player_businesses WHERE user_id = ?", (user_id,))
        businesses = await cur.fetchall()
        if not businesses:
            await db.rollback()
            return False, "У тебя пока нет бизнеса."
        now = utc_now()
        total = 0
        for key, name, level, base_rate, last in businesses:
            elapsed = max(0, int((now - datetime.fromisoformat(last)).total_seconds()))
            hours = min(24, elapsed // 3600)
            if hours < 1:
                continue
            gross_rate = int(base_rate * (1 + (level - 1) * 0.5))
            upkeep_rate = max(1, int(gross_rate * 0.10))
            total += max(0, gross_rate - upkeep_rate) * hours
            if elapsed >= 24 * 3600:
                new_last = now.isoformat(timespec="seconds")
            else:
                new_last = (datetime.fromisoformat(last) + timedelta(hours=hours)).isoformat(timespec="seconds")
            await db.execute("UPDATE player_businesses SET last_collect = ? WHERE user_id = ? AND business_key = ?", (new_last, user_id, key))
        if total <= 0:
            await db.rollback()
            return False, "Доход ещё копится. Сбор доступен после полного часа работы."
        await db.execute("UPDATE players SET balance = balance + ? WHERE user_id = ?", (total, user_id))
        await db.commit()
        return True, total


CLOTHING_CATALOG = {
    "cap": ("Городская кепка", 800),
    "hoodie": ("Худи City Life", 1500),
    "sneakers": ("Кроссовки", 1200),
    "watch": ("Наручные часы", 2500),
}


async def transfer_money(sender_id: int, target: str, amount: int) -> tuple[bool, str]:
    if amount <= 0 or amount > 1000000000:
        return False, "Укажи корректную сумму."
    lookup = target.strip().lstrip("@")
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute("BEGIN IMMEDIATE")
        if lookup.isdigit():
            cur = await db.execute("SELECT user_id, first_name FROM players WHERE user_id = ?", (int(lookup),))
        else:
            cur = await db.execute("SELECT user_id, first_name FROM players WHERE lower(username) = lower(?)", (lookup,))
        receiver = await cur.fetchone()
        if not receiver:
            await db.rollback()
            return False, "Игрок не найден. Он должен хотя бы раз запустить бота."
        receiver_id, receiver_name = receiver
        if receiver_id == sender_id:
            await db.rollback()
            return False, "Нельзя переводить деньги самому себе."
        cur = await db.execute("SELECT balance FROM players WHERE user_id = ?", (sender_id,))
        sender = await cur.fetchone()
        if not sender or sender[0] < amount:
            await db.rollback()
            return False, "Недостаточно наличных для перевода."
        await db.execute("UPDATE players SET balance = balance - ? WHERE user_id = ?", (amount, sender_id))
        await db.execute("UPDATE players SET balance = balance + ? WHERE user_id = ?", (amount, receiver_id))
        await db.execute("INSERT INTO player_transfers(sender_id, receiver_id, amount, created_at) VALUES (?, ?, ?, ?)",
                         (sender_id, receiver_id, amount, utc_now().isoformat(timespec="seconds")))
        await db.commit()
        return True, f"Переведено {amount:,} $ игроку {receiver_name}.".replace(",", " ")


async def get_transfer_history(user_id: int, limit: int = 10) -> list[dict]:
    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        cur = await db.execute("""
            SELECT t.*, s.first_name AS sender_name, r.first_name AS receiver_name
            FROM player_transfers t
            LEFT JOIN players s ON s.user_id = t.sender_id
            LEFT JOIN players r ON r.user_id = t.receiver_id
            WHERE t.sender_id = ? OR t.receiver_id = ? ORDER BY t.id DESC LIMIT ?
        """, (user_id, user_id, limit))
        return [dict(row) for row in await cur.fetchall()]


async def buy_clothing(user_id: int, item_key: str) -> tuple[bool, str]:
    item = CLOTHING_CATALOG.get(item_key)
    if not item:
        return False, "Такого предмета нет в магазине."
    name, price = item
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute("BEGIN IMMEDIATE")
        cur = await db.execute("SELECT balance FROM players WHERE user_id = ?", (user_id,))
        player = await cur.fetchone()
        if not player or player[0] < price:
            await db.rollback()
            return False, "Недостаточно наличных."
        await db.execute("UPDATE players SET balance = balance - ? WHERE user_id = ?", (price, user_id))
        await db.execute("""
            INSERT INTO player_inventory(user_id, item_key, name, quantity, equipped)
            VALUES (?, ?, ?, 1, 0)
            ON CONFLICT(user_id, item_key) DO UPDATE SET quantity = quantity + 1
        """, (user_id, item_key, name))
        await db.commit()
        return True, f"Куплено: {name}."


async def get_inventory(user_id: int) -> list[dict]:
    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        cur = await db.execute("SELECT * FROM player_inventory WHERE user_id = ? AND quantity > 0 ORDER BY name", (user_id,))
        return [dict(row) for row in await cur.fetchall()]


async def equip_clothing(user_id: int, item_key: str) -> tuple[bool, str]:
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute("BEGIN IMMEDIATE")
        cur = await db.execute("SELECT name, quantity FROM player_inventory WHERE user_id = ? AND item_key = ?", (user_id, item_key))
        item = await cur.fetchone()
        if not item or item[1] <= 0:
            await db.rollback()
            return False, "Этого предмета нет в инвентаре."
        await db.execute("UPDATE player_inventory SET equipped = 1 WHERE user_id = ? AND item_key = ?", (user_id, item_key))
        await db.commit()
        return True, f"Надето: {item[0]}."


async def create_market_listing(user_id: int, item_key: str, quantity: int, price: int) -> tuple[bool, str]:
    if quantity <= 0 or price <= 0 or quantity > 10000 or price > 1000000000:
        return False, "Количество и цена должны быть положительными."
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute("BEGIN IMMEDIATE")
        cur = await db.execute("SELECT name, quantity FROM player_inventory WHERE user_id = ? AND item_key = ?", (user_id, item_key))
        item = await cur.fetchone()
        if not item or item[1] < quantity:
            await db.rollback()
            return False, "В инвентаре недостаточно предметов."
        await db.execute("UPDATE player_inventory SET quantity = quantity - ? WHERE user_id = ? AND item_key = ?", (quantity, user_id, item_key))
        await db.execute("DELETE FROM player_inventory WHERE user_id = ? AND item_key = ? AND quantity <= 0", (user_id, item_key))
        await db.execute("INSERT INTO market_listings(seller_id, item_key, name, quantity, price, created_at) VALUES (?, ?, ?, ?, ?, ?)",
                         (user_id, item_key, item[0], quantity, price, utc_now().isoformat(timespec="seconds")))
        await db.commit()
        return True, "Лот выставлен на рынок."


async def get_market_listings(limit: int = 10) -> list[dict]:
    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        cur = await db.execute("""
            SELECT m.*, p.first_name AS seller_name FROM market_listings m
            JOIN players p ON p.user_id = m.seller_id ORDER BY m.id DESC LIMIT ?
        """, (limit,))
        return [dict(row) for row in await cur.fetchall()]


async def buy_market_listing(buyer_id: int, listing_id: int) -> tuple[bool, str]:
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute("BEGIN IMMEDIATE")
        cur = await db.execute("SELECT seller_id, item_key, name, quantity, price FROM market_listings WHERE id = ?", (listing_id,))
        lot = await cur.fetchone()
        if not lot:
            await db.rollback()
            return False, "Лот уже продан или удалён."
        seller_id, item_key, name, quantity, price = lot
        if seller_id == buyer_id:
            await db.rollback()
            return False, "Нельзя купить собственный лот."
        cur = await db.execute("SELECT balance FROM players WHERE user_id = ?", (buyer_id,))
        buyer = await cur.fetchone()
        if not buyer or buyer[0] < price:
            await db.rollback()
            return False, "Недостаточно наличных."
        await db.execute("UPDATE players SET balance = balance - ? WHERE user_id = ?", (price, buyer_id))
        await db.execute("UPDATE players SET balance = balance + ? WHERE user_id = ?", (price, seller_id))
        await db.execute("""
            INSERT INTO player_inventory(user_id, item_key, name, quantity, equipped)
            VALUES (?, ?, ?, ?, 0)
            ON CONFLICT(user_id, item_key) DO UPDATE SET quantity = quantity + excluded.quantity
        """, (buyer_id, item_key, name, quantity))
        await db.execute("DELETE FROM market_listings WHERE id = ?", (listing_id,))
        await db.commit()
        return True, f"Куплено: {name} ×{quantity} за {price:,} $.".replace(",", " ")


async def get_leaderboard(limit: int = 10) -> list[dict]:
    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        cur = await db.execute("""
            SELECT p.user_id, p.first_name, p.level, p.balance, p.bank_balance,
                   p.balance + p.bank_balance
                   + CASE p.apartment WHEN 'Студия' THEN 2000 WHEN 'Квартира' THEN 8000 WHEN 'Пентхаус' THEN 30000 ELSE 0 END
                   + CASE p.car WHEN 'Велосипед' THEN 1000 WHEN 'Городской автомобиль' THEN 12000 WHEN 'Спорткар' THEN 45000 ELSE 0 END
                   + COALESCE((SELECT SUM(b.base_price * b.level) FROM player_businesses b WHERE b.user_id = p.user_id), 0)
                   AS wealth
            FROM players p ORDER BY wealth DESC, p.level DESC, p.user_id ASC LIMIT ?
        """, (limit,))
        return [dict(row) for row in await cur.fetchall()]


async def update_profile_field(user_id: int, field: str, value: str) -> tuple[bool, str]:
    limits = {"bio": 120, "status": 32}
    if field not in limits:
        return False, "Неизвестное поле."
    value = value.strip()
    if len(value) > limits[field]:
        return False, f"Максимальная длина: {limits[field]} символов."
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute(f"UPDATE players SET {field} = ? WHERE user_id = ?", (value, user_id))
        await db.commit()
    return True, "Настройки профиля обновлены."


PROPERTY_CATALOG = {
    "Студия": {"price": 2000, "rent": 20},
    "Квартира": {"price": 8000, "rent": 80},
    "Пентхаус": {"price": 30000, "rent": 300},
}


async def get_property_info(user_id: int) -> dict | None:
    async with aiosqlite.connect(DB_PATH) as db:
        db.row_factory = aiosqlite.Row
        cur = await db.execute("SELECT apartment, apartment_level, apartment_last_collect FROM players WHERE user_id = ?", (user_id,))
        row = await cur.fetchone()
        if not row or row["apartment"] == "Комната":
            return None
        catalog = PROPERTY_CATALOG.get(row["apartment"])
        if not catalog:
            return None
        level = max(1, int(row["apartment_level"] or 1))
        hourly = int(catalog["rent"] * (1 + (level - 1) * 0.25))
        last = row["apartment_last_collect"] or utc_now().isoformat(timespec="seconds")
        elapsed = max(0, int((utc_now() - datetime.fromisoformat(last)).total_seconds()))
        hours = min(24, elapsed // 3600)
        return {
            "name": row["apartment"], "level": level,
            "next_upgrade_price": catalog["price"] * level,
            "hourly_rent": hourly, "pending_rent": hourly * hours,
        }


async def upgrade_property(user_id: int) -> tuple[bool, str]:
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute("BEGIN IMMEDIATE")
        cur = await db.execute("SELECT balance, apartment, apartment_level, apartment_last_collect FROM players WHERE user_id = ?", (user_id,))
        p = await cur.fetchone()
        if not p or p[1] == "Комната":
            await db.rollback()
            return False, "Сначала купи недвижимость."
        catalog = PROPERTY_CATALOG.get(p[1])
        if not catalog:
            await db.rollback()
            return False, "Неизвестный тип недвижимости."
        level = max(1, int(p[2] or 1))
        if level >= 10:
            await db.rollback()
            return False, "Достигнут максимальный уровень недвижимости (10)."
        price = catalog["price"] * level
        if p[0] < price:
            await db.rollback()
            return False, f"Для улучшения нужно {price:,} $.".replace(",", " ")
        last = p[3] or utc_now().isoformat(timespec="seconds")
        now = utc_now()
        elapsed = max(0, int((now - datetime.fromisoformat(last)).total_seconds()))
        hours = min(24, elapsed // 3600)
        old_hourly = int(catalog["rent"] * (1 + (level - 1) * 0.25))
        pending = old_hourly * hours
        new_last = (datetime.fromisoformat(last) + timedelta(hours=hours)).isoformat(timespec="seconds")
        await db.execute(
            "UPDATE players SET balance = balance - ? + ?, apartment_level = apartment_level + 1, apartment_last_collect = ? WHERE user_id = ?",
            (price, pending, new_last, user_id),
        )
        await db.commit()
        return True, f"Недвижимость улучшена до {level + 1} уровня. Начислена накопленная аренда: {pending:,} $.".replace(",", " ")


async def collect_property_rent(user_id: int) -> tuple[bool, int | str]:
    async with aiosqlite.connect(DB_PATH) as db:
        await db.execute("BEGIN IMMEDIATE")
        cur = await db.execute("SELECT apartment, apartment_level, apartment_last_collect FROM players WHERE user_id = ?", (user_id,))
        p = await cur.fetchone()
        if not p or p[0] == "Комната":
            await db.rollback()
            return False, "У тебя пока нет собственной недвижимости."
        catalog = PROPERTY_CATALOG.get(p[0])
        if not catalog:
            await db.rollback()
            return False, "Неизвестный тип недвижимости."
        last = p[2] or utc_now().isoformat(timespec="seconds")
        now = utc_now()
        elapsed = max(0, int((now - datetime.fromisoformat(last)).total_seconds()))
        hours = min(24, elapsed // 3600)
        if hours < 1:
            await db.rollback()
            return False, "Аренда накопится после полного часа."
        level = max(1, int(p[1] or 1))
        hourly = int(catalog["rent"] * (1 + (level - 1) * 0.25))
        amount = hourly * hours
        new_last = (datetime.fromisoformat(last) + timedelta(hours=hours)).isoformat(timespec="seconds")
        await db.execute("UPDATE players SET balance = balance + ?, apartment_last_collect = ? WHERE user_id = ?", (amount, new_last, user_id))
        await db.commit()
        return True, amount
