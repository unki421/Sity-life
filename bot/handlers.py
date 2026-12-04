from aiogram import Router, F
from aiogram.filters import CommandStart, Command
from aiogram.types import Message, CallbackQuery
from html import escape
from .database import (
    get_or_create_player, get_player, claim_work, claim_daily, buy_item, get_property_info, upgrade_property, collect_property_rent,
    choose_profession, bank_operation, buy_business, collect_business, get_businesses, upgrade_business, transfer_money, get_transfer_history, buy_clothing, get_inventory, equip_clothing, create_market_listing, get_market_listings, buy_market_listing, get_leaderboard, update_profile_field,
)
from .keyboards import (
    main_menu, back_menu, shop_menu, bank_menu, jobs_menu, business_menu, clothes_menu, inventory_menu, property_menu,
)

router = Router()


def money(value: int) -> str:
    return f"{value:,}".replace(",", " ") + " $"


def profile_text(p: dict) -> str:
    return (
        f"👤 <b>{escape(p.get('first_name') or 'Player')}</b>\n"
        + (f"💬 {escape(p.get('status'))}\n" if p.get("status") else "")
        + (f"📝 {escape(p.get('bio'))}\n" if p.get("bio") else "")
        + "\n"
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
    p = await get_player(message.from_user.id)
    await message.answer(
        "🏙 <b>CITY LIFE</b>\nДобро пожаловать в виртуальный город!\n\n"
        "Работай, развивай профессию, копи деньги в банке и открывай собственный бизнес.\n\n"
        "Выбери действие:",
        reply_markup=main_menu(bool(p and p['apartment'] != 'Комната')),
    )


@router.message(Command("menu"))
async def menu_command(message: Message):
    await get_or_create_player(message.from_user)
    p = await get_player(message.from_user.id)
    await message.answer("🏙 <b>Главное меню</b>", reply_markup=main_menu(bool(p and p["apartment"] != "Комната")))


@router.callback_query(F.data == "menu")
async def menu_callback(call: CallbackQuery):
    p = await get_player(call.from_user.id)
    await call.message.edit_text("🏙 <b>CITY LIFE</b>\nВыбери действие:", reply_markup=main_menu(bool(p and p["apartment"] != "Комната")))
    await call.answer()


@router.callback_query(F.data == "profile")
async def profile(call: CallbackQuery):
    p = await get_player(call.from_user.id)
    if not p:
        await call.answer("Сначала отправь /start", show_alert=True)
        return
    items = await get_inventory(call.from_user.id)
    equipped = [item["name"] for item in items if item["equipped"]]
    text = profile_text(p)
    if equipped:
        text += "\n👕 Одежда: <b>" + ", ".join(escape(name) for name in equipped) + "</b>"
    await call.message.edit_text(text, reply_markup=back_menu())
    await call.answer()


@router.callback_query(F.data == "work")
async def work(call: CallbackQuery):
    ok, result = await claim_work(call.from_user.id)
    if ok:
        p = await get_player(call.from_user.id)
        energy = p["energy"] if p else 0
        text = (
            f"💼 Смена завершена!\n\nПолучено: <b>{money(result)}</b>\n"
            f"⭐ Опыт: +25\n⚡ Энергия: {energy}/100"
        )
        if energy == 0:
            text += "\n\n⏳ Энергия полностью восстановится через 25 минут."
    else:
        text = f"💼 <b>Работа</b>\n\n{result}"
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
        "Чтобы положить деньги, напиши:\n<code>банк положить 500</code>\n\n" +
        "Чтобы снять деньги, напиши:\n<code>банк снять 200</code>\n\n" +
        "Можно указать любую положительную сумму."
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
    if ok and field == "apartment":
        info = await get_property_info(call.from_user.id)
        text = ("✅ " if ok else "❌ ") + result + suffix + "\n\nТеперь у тебя есть собственная недвижимость!"
        await call.message.edit_text(text, reply_markup=property_menu(info) if info else back_menu())
    else:
        await call.message.edit_text(("✅ " if ok else "❌ ") + result + suffix, reply_markup=back_menu())
    await call.answer()


@router.callback_query(F.data == "property")
async def property_screen(call: CallbackQuery):
    info = await get_property_info(call.from_user.id)
    if not info:
        await call.answer("Сначала купи недвижимость.", show_alert=True)
        return
    text = (
        f"🏠 <b>Твоя недвижимость: {info['name']}</b>\n\n"
        f"⭐ Уровень: <b>{info['level']}/10</b>\n"
        f"💵 Аренда: <b>{money(info['hourly_rent'])}/час</b>\n"
        f"🏦 Накопленная аренда: <b>{money(info['pending_rent'])}</b>\n"
        f"⬆️ Следующее улучшение: <b>{money(info['next_upgrade_price'])}</b>\n\n"
        "Улучшай недвижимость, чтобы повышать доход. Аренда копится максимум за 24 часа."
    )
    await call.message.edit_text(text, reply_markup=property_menu(info))
    await call.answer()


@router.callback_query(F.data == "property:upgrade")
async def property_upgrade_callback(call: CallbackQuery):
    ok, result = await upgrade_property(call.from_user.id)
    info = await get_property_info(call.from_user.id)
    text = ("✅ " if ok else "❌ ") + result
    if info:
        text += f"\n\n🏠 {info['name']} — уровень {info['level']}/10\n💵 Аренда: {money(info['hourly_rent'])}/час"
    await call.message.edit_text(text, reply_markup=property_menu(info) if info else back_menu())
    await call.answer()


@router.callback_query(F.data == "property:collect")
async def property_collect_callback(call: CallbackQuery):
    ok, result = await collect_property_rent(call.from_user.id)
    info = await get_property_info(call.from_user.id)
    text = f"💵 Получено арендной платы: <b>{money(result)}</b>" if ok else f"🏠 {result}"
    if info:
        text += f"\n\nНакоплено сейчас: {money(info['pending_rent'])}"
    await call.message.edit_text(text, reply_markup=property_menu(info) if info else back_menu())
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
        "Банк хранит отдельный баланс. Бизнес копит доход максимум за 24 часа.\n\n"
        "/pay @username сумма — перевод игроку\n"
        "/history — история переводов\n"
        "/sell ключ количество цена — выставить предмет\n"
        "/buy номер_лота — купить предмет\n"
        "/bio текст — описание профиля\n"
        "/status текст — статус профиля\n"
        "банк положить сумма — внести деньги\n"
        "банк снять сумма — снять деньги",
        reply_markup=back_menu(),
    )
    await call.answer()


@router.callback_query(F.data == "clothes")
async def clothes(call: CallbackQuery):
    await call.message.edit_text("👕 <b>Магазин одежды</b>\nПокупай косметические предметы за игровую валюту.", reply_markup=clothes_menu())
    await call.answer()


@router.callback_query(F.data.startswith("clothbuy:"))
async def clothes_buy(call: CallbackQuery):
    key = call.data.split(":", 1)[1]
    ok, result = await buy_clothing(call.from_user.id, key)
    await call.message.edit_text(("✅ " if ok else "❌ ") + result, reply_markup=clothes_menu())
    await call.answer()


@router.callback_query(F.data == "inventory")
async def inventory(call: CallbackQuery):
    items = await get_inventory(call.from_user.id)
    if not items:
        text = "🎒 <b>Инвентарь пуст</b>\nЗагляни в магазин одежды."
    else:
        lines = ["🎒 <b>Твой инвентарь</b>", ""]
        for item in items:
            mark = " (надето)" if item["equipped"] else ""
            lines.append(f"• {item['name']} ×{item['quantity']}{mark}")
        text = "\n".join(lines)
    await call.message.edit_text(text, reply_markup=inventory_menu(items))
    await call.answer()


@router.callback_query(F.data.startswith("equip:"))
async def inventory_equip(call: CallbackQuery):
    key = call.data.split(":", 1)[1]
    ok, result = await equip_clothing(call.from_user.id, key)
    items = await get_inventory(call.from_user.id)
    await call.message.edit_text(("✅ " if ok else "❌ ") + result, reply_markup=inventory_menu(items))
    await call.answer()


@router.callback_query(F.data == "market")
async def market(call: CallbackQuery):
    listings = await get_market_listings(10)
    lines = ["🛒 <b>Городской рынок</b>", "", "Последние предложения:"]
    if listings:
        for lot in listings:
            lines.append(f"#{lot['id']} — {lot['name']} ×{lot['quantity']} — {money(lot['price'])} | {lot['seller_name']}")
    else:
        lines.append("Пока нет активных лотов.")
    lines.extend(["", "Команды:", "/sell предмет количество цена — выставить предмет", "/buy номер_лота — купить лот", "/pay @username сумма — перевод"])
    await call.message.edit_text("\n".join(lines), reply_markup=back_menu())
    await call.answer()


@router.callback_query(F.data == "leaderboard")
async def leaderboard(call: CallbackQuery):
    rows = await get_leaderboard(10)
    lines = ["🏆 <b>Топ богатейших игроков</b>", ""]
    for index, row in enumerate(rows, 1):
        lines.append(f"{index}. {row['first_name']} — {money(row['wealth'])} | ур. {row['level']}")
    if not rows:
        lines.append("Пока игроков нет.")
    await call.message.edit_text("\n".join(lines), reply_markup=back_menu())
    await call.answer()


@router.message(Command("pay"))
async def pay_command(message: Message):
    parts = (message.text or "").split()
    if len(parts) != 3 or not parts[2].isdigit():
        await message.answer("Формат: /pay @username сумма (перевод наличных).")
        return
    ok, result = await transfer_money(message.from_user.id, parts[1], int(parts[2]))
    await message.answer(("✅ " if ok else "❌ ") + result)


@router.message(Command("sell"))
async def sell_command(message: Message):
    parts = (message.text or "").split()
    if len(parts) != 4 or not parts[2].isdigit() or not parts[3].isdigit():
        await message.answer("Формат: /sell предмет количество цена\nПример: /sell hoodie 1 900")
        return
    ok, result = await create_market_listing(message.from_user.id, parts[1].lower(), int(parts[2]), int(parts[3]))
    await message.answer(("✅ " if ok else "❌ ") + result)


@router.message(Command("buy"))
async def market_buy_command(message: Message):
    parts = (message.text or "").split()
    if len(parts) != 2 or not parts[1].isdigit():
        await message.answer("Формат: /buy номер_лота. Номер смотри в разделе «Рынок».")
        return
    ok, result = await buy_market_listing(message.from_user.id, int(parts[1]))
    await message.answer(("✅ " if ok else "❌ ") + result)


@router.message(Command("bio"))
async def bio_command(message: Message):
    value = (message.text or "").partition(" ")[2]
    ok, result = await update_profile_field(message.from_user.id, "bio", value)
    await message.answer(("✅ " if ok else "❌ ") + result)


@router.message(Command("status"))
async def status_command(message: Message):
    value = (message.text or "").partition(" ")[2]
    ok, result = await update_profile_field(message.from_user.id, "status", value)
    await message.answer(("✅ " if ok else "❌ ") + result)


@router.message(Command("history"))
async def history_command(message: Message):
    rows = await get_transfer_history(message.from_user.id)
    if not rows:
        await message.answer("История переводов пока пуста.")
        return
    lines = ["📜 <b>Последние переводы</b>"]
    for row in rows:
        if row["sender_id"] == message.from_user.id:
            lines.append(f"Исходящий → {row['receiver_name']}: {money(row['amount'])}")
        else:
            lines.append(f"Входящий ← {row['sender_name']}: {money(row['amount'])}")
    await message.answer("\n".join(lines))


@router.message(F.text)
async def bank_text_command(message: Message):
    parts = (message.text or "").strip().split()
    if len(parts) != 3 or parts[0].lower() not in {"банк", "bank"}:
        return
    actions = {
        "положить": "deposit", "положи": "deposit", "внести": "deposit", "deposit": "deposit",
        "снять": "withdraw", "вывести": "withdraw", "withdraw": "withdraw",
    }
    action = actions.get(parts[1].lower())
    amount_text = parts[2].replace(",", "")
    if action is None or not amount_text.isdigit():
        await message.answer("Формат: <code>банк положить 500</code> или <code>банк снять 200</code>")
        return
    amount = int(amount_text)
    if amount <= 0 or amount > 1000000000:
        await message.answer("Укажи сумму от 1 до 1 000 000 000 $.")
        return
    ok, result = await bank_operation(message.from_user.id, action, amount)
    p = await get_player(message.from_user.id)
    suffix = (f"\n\n💵 Наличные: <b>{money(p['balance'])}</b>" + f"\n🏦 В банке: <b>{money(p['bank_balance'])}</b>") if p else ""
    await message.answer(("✅ " if ok else "❌ ") + result + suffix)
