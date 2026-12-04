from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton


def main_menu(has_property: bool = False) -> InlineKeyboardMarkup:
    rows = [
        [InlineKeyboardButton(text="👤 Профиль", callback_data="profile"), InlineKeyboardButton(text="💼 Работа", callback_data="work")],
        [InlineKeyboardButton(text="🎁 Ежедневная награда", callback_data="daily")],
        [InlineKeyboardButton(text="🏦 Банк", callback_data="bank"), InlineKeyboardButton(text="🏢 Бизнес", callback_data="business")],
        [InlineKeyboardButton(text="👔 Профессии", callback_data="jobs")],
        [InlineKeyboardButton(text="🏠 Недвижимость", callback_data="homes"), InlineKeyboardButton(text="🚘 Транспорт", callback_data="cars")],
        [InlineKeyboardButton(text="👕 Одежда", callback_data="clothes"), InlineKeyboardButton(text="🎒 Инвентарь", callback_data="inventory")],
        [InlineKeyboardButton(text="🛒 Рынок", callback_data="market")],
        [InlineKeyboardButton(text="🏆 Рейтинг", callback_data="leaderboard")],
        [InlineKeyboardButton(text="🕹 Мини-игры", callback_data="arcade")],
        [InlineKeyboardButton(text="ℹ️ Помощь", callback_data="help")],
    ]
    if has_property:
        rows.insert(5, [InlineKeyboardButton(text="🏠 Моя недвижимость", callback_data="property")])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def back_menu() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[[InlineKeyboardButton(text="⬅️ Главное меню", callback_data="menu")]])


def shop_menu(kind: str) -> InlineKeyboardMarkup:
    if kind == "homes":
        rows = [
            [InlineKeyboardButton(text="🏢 Студия — 2 000 $", callback_data="buy:apartment:Студия:2000")],
            [InlineKeyboardButton(text="🏡 Квартира — 8 000 $", callback_data="buy:apartment:Квартира:8000")],
            [InlineKeyboardButton(text="🏰 Пентхаус — 30 000 $", callback_data="buy:apartment:Пентхаус:30000")],
        ]
    else:
        rows = [
            [InlineKeyboardButton(text="🚲 Велосипед — 1 000 $", callback_data="buy:car:Велосипед:1000")],
            [InlineKeyboardButton(text="🚗 Городской автомобиль — 12 000 $", callback_data="buy:car:Городской автомобиль:12000")],
            [InlineKeyboardButton(text="🏎 Спорткар — 45 000 $", callback_data="buy:car:Спорткар:45000")],
        ]
    rows.append([InlineKeyboardButton(text="⬅️ Главное меню", callback_data="menu")])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def bank_menu() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="⬅️ Главное меню", callback_data="menu")],
    ])


def jobs_menu() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="🚴 Курьер — 150 $/смена", callback_data="job:Курьер")],
        [InlineKeyboardButton(text="🛍 Продавец — 175 $/смена", callback_data="job:Продавец")],
        [InlineKeyboardButton(text="💻 Программист — 230 $/смена", callback_data="job:Программист")],
        [InlineKeyboardButton(text="📊 Менеджер — 250 $/смена", callback_data="job:Менеджер")],
        [InlineKeyboardButton(text="⬅️ Главное меню", callback_data="menu")],
    ])


def business_menu(owned: list[dict] | None = None) -> InlineKeyboardMarkup:
    owned = owned or []
    owned_keys = {item["business_key"] for item in owned}
    rows = []
    catalog = [
        ("coffee", "☕ Кофейня — 5 000 $"),
        ("shop", "🏪 Магазин — 15 000 $"),
        ("factory", "🏭 Завод — 50 000 $"),
    ]
    for key, label in catalog:
        if key not in owned_keys:
            rows.append([InlineKeyboardButton(text=label, callback_data=f"bizbuy:{key}")])
    for item in owned:
        level = item["level"]
        price = item["base_price"] * level
        label = f"⬆️ {item['name']} ур. {level} → {level + 1} ({price:,} $)".replace(",", " ")
        rows.append([InlineKeyboardButton(text=label, callback_data=f"bizupgrade:{item['business_key']}")])
    rows.append([InlineKeyboardButton(text="💵 Собрать доход со всех", callback_data="bizcollect")])
    rows.append([InlineKeyboardButton(text="⬅️ Главное меню", callback_data="menu")])
    return InlineKeyboardMarkup(inline_keyboard=rows)



def clothes_menu() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="🧢 Кепка — 800 $", callback_data="clothbuy:cap")],
        [InlineKeyboardButton(text="🧥 Худи — 1 500 $", callback_data="clothbuy:hoodie")],
        [InlineKeyboardButton(text="👟 Кроссовки — 1 200 $", callback_data="clothbuy:sneakers")],
        [InlineKeyboardButton(text="⌚ Часы — 2 500 $", callback_data="clothbuy:watch")],
        [InlineKeyboardButton(text="🎒 Инвентарь", callback_data="inventory")],
        [InlineKeyboardButton(text="⬅️ Главное меню", callback_data="menu")],
    ])


def inventory_menu(items: list[dict] | None = None) -> InlineKeyboardMarkup:
    rows = []
    for item in items or []:
        if not item["equipped"]:
            rows.append([InlineKeyboardButton(text=f"Надеть: {item['name']}", callback_data=f"equip:{item['item_key']}")])
    rows.append([InlineKeyboardButton(text="👕 Магазин одежды", callback_data="clothes")])
    rows.append([InlineKeyboardButton(text="⬅️ Главное меню", callback_data="menu")])
    return InlineKeyboardMarkup(inline_keyboard=rows)



def property_menu(info: dict) -> InlineKeyboardMarkup:
    rows = []
    if info["level"] < 10:
        rows.append([InlineKeyboardButton(text=f"⬆️ Улучшить до ур. {info['level'] + 1} — {info['next_upgrade_price']:,} $".replace(",", " "), callback_data="property:upgrade")])
    else:
        rows.append([InlineKeyboardButton(text="🏆 Максимальный уровень", callback_data="property")])
    rows.append([InlineKeyboardButton(text="💵 Собрать аренду", callback_data="property:collect")])
    rows.append([InlineKeyboardButton(text="⬅️ Главное меню", callback_data="menu")])
    return InlineKeyboardMarkup(inline_keyboard=rows)
