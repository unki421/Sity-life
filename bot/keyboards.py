from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton


def main_menu() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="👤 Профиль", callback_data="profile"), InlineKeyboardButton(text="💼 Работа", callback_data="work")],
        [InlineKeyboardButton(text="🎁 Ежедневная награда", callback_data="daily")],
        [InlineKeyboardButton(text="🏦 Банк", callback_data="bank"), InlineKeyboardButton(text="🏢 Бизнес", callback_data="business")],
        [InlineKeyboardButton(text="👔 Профессии", callback_data="jobs")],
        [InlineKeyboardButton(text="🏠 Недвижимость", callback_data="homes"), InlineKeyboardButton(text="🚘 Транспорт", callback_data="cars")],
        [InlineKeyboardButton(text="🕹 Мини-игры", callback_data="arcade")],
        [InlineKeyboardButton(text="ℹ️ Помощь", callback_data="help")],
    ])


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
    rows = []
    for amount in (100, 500, 1000):
        rows.append([
            InlineKeyboardButton(text=f"➕ Внести {amount} $", callback_data=f"bank:deposit:{amount}"),
            InlineKeyboardButton(text=f"➖ Снять {amount} $", callback_data=f"bank:withdraw:{amount}"),
        ])
    rows.append([InlineKeyboardButton(text="⬅️ Главное меню", callback_data="menu")])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def jobs_menu() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="🚴 Курьер — 150 $/смена", callback_data="job:Курьер")],
        [InlineKeyboardButton(text="🛍 Продавец — 175 $/смена", callback_data="job:Продавец")],
        [InlineKeyboardButton(text="💻 Программист — 230 $/смена", callback_data="job:Программист")],
        [InlineKeyboardButton(text="📊 Менеджер — 250 $/смена", callback_data="job:Менеджер")],
        [InlineKeyboardButton(text="⬅️ Главное меню", callback_data="menu")],
    ])


def business_menu() -> InlineKeyboardMarkup:
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="☕ Кофейня — 5 000 $", callback_data="bizbuy:Кофейня:5000:30")],
        [InlineKeyboardButton(text="🏪 Магазин — 15 000 $", callback_data="bizbuy:Магазин:15000:100")],
        [InlineKeyboardButton(text="🏭 Завод — 50 000 $", callback_data="bizbuy:Завод:50000:300")],
        [InlineKeyboardButton(text="💵 Собрать доход", callback_data="bizcollect")],
        [InlineKeyboardButton(text="⬅️ Главное меню", callback_data="menu")],
    ])
