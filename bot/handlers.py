from aiogram import Router, F
from aiogram.filters import CommandStart, Command
from aiogram.types import Message, CallbackQuery
from .database import get_or_create_player, get_player, claim_work, claim_daily, buy_item
from .keyboards import main_menu, back_menu, shop_menu

router = Router()


def profile_text(p: dict) -> str:
    name = p.get("first_name") or "Player"
    return (
        f"👤 <b>{name}</b>\n\n"
        f"💰 Баланс: <b>{p['balance']:,} $</b>\n"
        f"⭐ Уровень: <b>{p['level']}</b>\n"
        f"✨ Опыт: <b>{p['xp']}</b>\n"
        f"⚡ Энергия: <b>{p['energy']}/100</b>\n"
        f"🏠 Жильё: <b>{p['apartment']}</b>\n"
        f"🚘 Транспорт: <b>{p['car']}</b>"
    ).replace(",", " ")


@router.message(CommandStart())
async def start(message: Message):
    await get_or_create_player(message.from_user)
    await message.answer(
        "🏙 <b>CITY LIFE</b>\nДобро пожаловать в виртуальный город!\n\nЗарабатывай, развивай персонажа, покупай жильё и транспорт.\n\nВыбери действие:",
        reply_markup=main_menu(),
    )


@router.message(Command("menu"))
async def menu_command(message: Message):
    await get_or_create_player(message.from_user)
    await message.answer("🏙 <b>Главное меню</b>", reply_markup=main_menu())


@router.callback_query(F.data == "menu")
async def menu_callback(call: CallbackQuery):
    await call.message.edit_text("🏙 <b>CITY LIFE</b>\nВыбери действие:", reply_markup=main_menu())
    await call.answer()


@router.callback_query(F.data == "profile")
async def profile(call: CallbackQuery):
    p = await get_player(call.from_user.id)
    if not p:
        await call.answer("Сначала отправь /start", show_alert=True)
        return
    await call.message.edit_text(profile_text(p), reply_markup=back_menu())
    await call.answer()


@router.callback_query(F.data == "work")
async def work(call: CallbackQuery):
    ok, result = await claim_work(call.from_user.id)
    if ok:
        text = f"💼 Смена завершена!\n\nТы получил <b>{result} $</b> и 25 опыта.\nПотрачено 10 энергии."
    else:
        text = f"💼 <b>Работа</b>\n\n{result}"
    await call.message.edit_text(text, reply_markup=back_menu())
    await call.answer()


@router.callback_query(F.data == "daily")
async def daily(call: CallbackQuery):
    ok, result = await claim_daily(call.from_user.id)
    text = f"🎁 Ежедневная награда: <b>+{result} $</b>" if ok else f"🎁 {result}"
    await call.message.edit_text(text, reply_markup=back_menu())
    await call.answer()


@router.callback_query(F.data == "homes")
async def homes(call: CallbackQuery):
    await call.message.edit_text("🏠 <b>Недвижимость</b>\nВыбери жильё:", reply_markup=shop_menu("homes"))
    await call.answer()


@router.callback_query(F.data == "cars")
async def cars(call: CallbackQuery):
    await call.message.edit_text("🚘 <b>Транспорт</b>\nВыбери транспорт:", reply_markup=shop_menu("cars"))
    await call.answer()


@router.callback_query(F.data.startswith("buy:"))
async def buy(call: CallbackQuery):
    _, field, item, raw_price = call.data.split(":", 3)
    ok, result = await buy_item(call.from_user.id, item, int(raw_price), field)
    p = await get_player(call.from_user.id)
    suffix = f"\n\nТекущий баланс: <b>{p['balance']:,} $</b>".replace(",", " ") if p else ""
    await call.message.edit_text(("✅ " if ok else "❌ ") + result + suffix, reply_markup=back_menu())
    await call.answer()


@router.callback_query(F.data == "arcade")
async def arcade(call: CallbackQuery):
    await call.message.edit_text(
        "🕹 <b>Городская аркада</b>\n\nЗдесь будут викторины, задания на реакцию и соревнования за фиксированные награды. Вход бесплатный: без ставок и потери игровой валюты.",
        reply_markup=back_menu(),
    )
    await call.answer()


@router.callback_query(F.data == "help")
async def help_callback(call: CallbackQuery):
    await call.message.edit_text(
        "ℹ️ <b>Как играть</b>\n\n/start — создать персонажа и открыть меню\n/menu — открыть меню\n\nРабота доступна раз в час. Ежедневная награда — раз в сутки. Покупки списывают игровую валюту только после проверки баланса.",
        reply_markup=back_menu(),
    )
    await call.answer()
