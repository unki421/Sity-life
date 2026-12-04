from aiogram import Router, F
from aiogram.filters import CommandStart, Command
from aiogram.types import Message, CallbackQuery
from .database import (
    get_or_create_player, get_player, claim_work, claim_daily, buy_item,
    choose_profession, bank_operation, buy_business, collect_business, get_businesses, upgrade_business,
)
from .keyboards import (
    main_menu, back_menu, shop_menu, bank_menu, jobs_menu, business_menu,
)

router = Router()


def money(value: int) -> str:
    return f"{value:,}".replace(",", " ") + " $"


def profile_text(p: dict) -> str:
    return (
        f"👤 <b>{p.get('first_name') or 'Player'}</b>\n\n"
        f"💵 Наличные: <b>{money(p['balance'])}</b>\n"
        f"🏦 В банке: <b>{money(p['bank_balance'])}</b>\n"
        f"⭐ Уровень: <b>{p['level']}</b>\n"
        f"✨ Опыт: <b>{p['xp']}</b>\n"
        f"⚡ Энергия: <b>{p['energy']}/100</b>\n"
        f"👔 Профессия: <b>{p['profession']}</b>\n"
        f"🏠 Жильё: <b>{p['apartment']}</b>\n"
        f"🚘 Транспорт: <b>{p['car']}</b>\n"
        "🏢 Бизнес: <b>Смотри раздел «Бизнес»</b>"
    )


@router.message(CommandStart())
async def start(message: Message):
    await get_or_create_player(message.from_user)
    await message.answer(
        "🏙 <b>CITY LIFE</b>\nДобро пожаловать в виртуальный город!\n\n"
        "Работай, развивай профессию, копи деньги в банке и открывай собственный бизнес.\n\n"
        "Выбери действие:",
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
        p = await get_player(call.from_user.id)
        energy = p["energy"] if p else 0
        text = (
            f"💼 Смена завершена!\\n\\nПолучено: <b>{money(result)}</b>\\n"
            f"⭐ Опыт: +25\\n⚡ Энергия: {energy}/100"
        )
        if energy == 0:
            text += "\\n\\n⏳ Энергия полностью восстановится через 25 минут."
    else:
        text = f"💼 <b>Работа</b>\\n\\n{result}"
    await call.message.edit_text(text, reply_markup=back_menu())
    await call.answer()


@router.callback_query(F.data == "daily")
async def daily(call: CallbackQuery):
    ok, result = await claim_daily(call.from_user.id)
    text = f"🎁 Ежедневная награда: <b>+{money(result)}</b>" if ok else f"🎁 {result}"
    await call.message.edit_text(text, reply_markup=back_menu())
    await call.answer()


@router.callback_query(F.data == "bank")
async def bank(call: CallbackQuery):
    p = await get_player(call.from_user.id)
    if not p:
        await call.answer("Сначала отправь /start", show_alert=True)
        return
    text = (
        "🏦 <b>Городской банк</b>\n\n"
        f"💵 Наличные: <b>{money(p['balance'])}</b>\n"
        f"🏦 На счёте: <b>{money(p['bank_balance'])}</b>\n\n"
        "Выбери сумму для внесения или снятия."
    )
    await call.message.edit_text(text, reply_markup=bank_menu())
    await call.answer()


@router.callback_query(F.data.startswith("bank:"))
async def bank_action(call: CallbackQuery):
    _, action, raw_amount = call.data.split(":")
    ok, result = await bank_operation(call.from_user.id, action, int(raw_amount))
    p = await get_player(call.from_user.id)
    suffix = f"\n\nНаличные: <b>{money(p['balance'])}</b>\nВ банке: <b>{money(p['bank_balance'])}</b>" if p else ""
    await call.message.edit_text(("✅ " if ok else "❌ ") + result + suffix, reply_markup=bank_menu())
    await call.answer()


@router.callback_query(F.data == "jobs")
async def jobs(call: CallbackQuery):
    p = await get_player(call.from_user.id)
    current = p["profession"] if p else "Безработный"
    await call.message.edit_text(
        f"👔 <b>Центр занятости</b>\n\nТекущая профессия: <b>{current}</b>\n"
        "Выбери профессию. Она определяет выплату за рабочую смену:",
        reply_markup=jobs_menu(),
    )
    await call.answer()


@router.callback_query(F.data.startswith("job:"))
async def job_select(call: CallbackQuery):
    profession = call.data.split(":", 1)[1]
    ok, result = await choose_profession(call.from_user.id, profession)
    await call.message.edit_text(("✅ " if ok else "ℹ️ ") + result, reply_markup=back_menu())
    await call.answer()


@router.callback_query(F.data == "business")
async def business(call: CallbackQuery):
    if not await get_player(call.from_user.id):
        await call.answer("Сначала отправь /start", show_alert=True)
        return
    owned = await get_businesses(call.from_user.id)
    if owned:
        lines = ["🏢 <b>Твои предприятия</b>", ""]
        for item in owned:
            gross = int(item["base_rate"] * (1 + (item["level"] - 1) * 0.5))
            upkeep = max(1, int(gross * 0.10))
            lines.append(
                f"• <b>{item['name']}</b> — уровень {item['level']}\n"
                f"  Доход: {money(gross)}/ч\n"
                f"  Содержание: {money(upkeep)}/ч\n"
                f"  Чистый доход: {money(gross - upkeep)}/ч"
            )
        lines.extend(["", "Сбор после полного часа, накопление максимум 24 часа."])
        text = "\n".join(lines)
    else:
        text = "🏢 <b>Бизнес</b>\n\nПокупай несколько предприятий и развивай каждое отдельно."
    await call.message.edit_text(text, reply_markup=business_menu(owned))
    await call.answer()


@router.callback_query(F.data.startswith("bizbuy:"))
async def business_buy(call: CallbackQuery):
    key = call.data.split(":", 1)[1]
    ok, result = await buy_business(call.from_user.id, key)
    await call.message.edit_text(("✅ " if ok else "❌ ") + result, reply_markup=business_menu(await get_businesses(call.from_user.id)))
    await call.answer()


@router.callback_query(F.data.startswith("bizupgrade:"))
async def business_upgrade(call: CallbackQuery):
    key = call.data.split(":", 1)[1]
    ok, result = await upgrade_business(call.from_user.id, key)
    await call.message.edit_text(("✅ " if ok else "❌ ") + result, reply_markup=business_menu(await get_businesses(call.from_user.id)))
    await call.answer()


@router.callback_query(F.data == "bizcollect")
async def business_collect(call: CallbackQuery):
    ok, result = await collect_business(call.from_user.id)
    text = f"💵 Собран чистый доход: <b>{money(result)}</b>" if ok else f"🏢 {result}"
    await call.message.edit_text(text, reply_markup=business_menu(await get_businesses(call.from_user.id)))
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
    suffix = f"\n\nТекущий баланс: <b>{money(p['balance'])}</b>" if p else ""
    await call.message.edit_text(("✅ " if ok else "❌ ") + result + suffix, reply_markup=back_menu())
    await call.answer()


@router.callback_query(F.data == "arcade")
async def arcade(call: CallbackQuery):
    await call.message.edit_text(
        "🕹 <b>Городская аркада</b>\n\n"
        "Здесь будут викторины, задания на реакцию и соревнования за фиксированные награды. "
        "Вход бесплатный: без ставок и потери игровой валюты.",
        reply_markup=back_menu(),
    )
    await call.answer()


@router.callback_query(F.data == "help")
async def help_callback(call: CallbackQuery):
    await call.message.edit_text(
        "ℹ️ <b>Как играть</b>\n\n"
        "/start — создать персонажа и открыть меню\n"
        "/menu — открыть меню\n\n"
        "Каждая смена расходует 10 энергии. После полного истощения энергия восстанавливается до 100 за 25 минут. Ежедневная награда — раз в сутки. "
        "Банк хранит отдельный баланс. Бизнес копит доход максимум за 24 часа.",
        reply_markup=back_menu(),
    )
    await call.answer()
