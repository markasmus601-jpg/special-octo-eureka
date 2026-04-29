import io
import logging
from datetime import datetime

from aiogram import Router, F
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import (
    BufferedInputFile, CallbackQuery, InlineKeyboardButton, InlineKeyboardMarkup,
    InputMediaPhoto, Message
)

from db import Database

log = logging.getLogger(__name__)
router = Router()


# ─── helpers ─────────────────────────────────────────────────────────────────

def is_admin(uid: int, admin_ids: list[int]) -> bool:
    return uid in admin_ids


def fmt(date: str) -> str:
    try:
        d = datetime.strptime(date, "%Y-%m-%d")
        months = ["","янв","фев","мар","апр","май","июн","июл","авг","сен","окт","ноя","дек"]
        days = ["Пн","Вт","Ср","Чт","Пт","Сб","Вс"]
        return f"{d.day} {months[d.month]} ({days[d.weekday()]})"
    except Exception:
        return date


def parse_date(s: str) -> str | None:
    for fmt_ in ("%d.%m.%Y", "%d.%m.%y"):
        try:
            d = datetime.strptime(s.strip(), fmt_)
            if d.date() < datetime.now().date():
                return None
            return d.strftime("%Y-%m-%d")
        except ValueError:
            continue
    return None


def parse_time(s: str) -> str | None:
    try:
        return datetime.strptime(s.strip(), "%H:%M").strftime("%H:%M")
    except ValueError:
        return None


# ─── keyboards ───────────────────────────────────────────────────────────────

def main_kb():
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="📅 Записаться", callback_data="book")],
        [InlineKeyboardButton(text="💰 Прайс", callback_data="prices"),
         InlineKeyboardButton(text="🖼 Портфолио", callback_data="portfolio")],
        [InlineKeyboardButton(text="❌ Отменить запись", callback_data="cancel")],
    ])


def admin_kb():
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="➕ Добавить день+время", callback_data="a_add_day")],
        [InlineKeyboardButton(text="🗑 Удалить слот", callback_data="a_del_slot")],
        [InlineKeyboardButton(text="📋 Записи на дату", callback_data="a_bookings")],
        [InlineKeyboardButton(text="❌ Отменить запись клиента", callback_data="a_cancel")],
        [InlineKeyboardButton(text="💰 Прайс", callback_data="a_prices")],
        [InlineKeyboardButton(text="📸 Портфолио", callback_data="a_photos")],
        [InlineKeyboardButton(text="🖼 Сгенерировать сторис", callback_data="a_story")],
    ])


def back_kb():
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="« Главное меню", callback_data="menu")]
    ])


def dates_kb(dates: list[str]):
    rows = [[InlineKeyboardButton(text=fmt(d), callback_data=f"d_{d}")] for d in dates]
    rows.append([InlineKeyboardButton(text="« Назад", callback_data="menu")])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def times_kb(date: str, times: list[str]):
    rows = [[InlineKeyboardButton(text=t, callback_data=f"t_{date}_{t}")] for t in times]
    rows.append([InlineKeyboardButton(text="« Назад", callback_data="book")])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def confirm_kb():
    return InlineKeyboardMarkup(inline_keyboard=[
        [InlineKeyboardButton(text="✅ Подтвердить", callback_data="confirm"),
         InlineKeyboardButton(text="❌ Отмена", callback_data="menu")],
    ])


def prices_edit_kb(prices: list[dict]):
    rows = []
    for p in prices:
        rows.append([InlineKeyboardButton(text=f"🗑 {p['name']} — {p['price']}₽", callback_data=f"dp_{p['id']}")])
    rows.append([InlineKeyboardButton(text="➕ Добавить", callback_data="ap")])
    rows.append([InlineKeyboardButton(text="« Назад", callback_data="admin")])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def photos_edit_kb(photos: list[dict]):
    rows = []
    for p in photos:
        rows.append([InlineKeyboardButton(text=f"🗑 {(p['caption'] or 'фото')[:20]}", callback_data=f"dph_{p['id']}")])
    rows.append([InlineKeyboardButton(text="📸 Добавить фото", callback_data="aph")])
    rows.append([InlineKeyboardButton(text="« Назад", callback_data="admin")])
    return InlineKeyboardMarkup(inline_keyboard=rows)


def bookings_kb(bookings: list[dict]):
    rows = [[InlineKeyboardButton(text=f"❌ {b['time']} — {b['name']}", callback_data=f"cb_{b['id']}")] for b in bookings]
    rows.append([InlineKeyboardButton(text="« Назад", callback_data="admin")])
    return InlineKeyboardMarkup(inline_keyboard=rows)


# ─── FSM ─────────────────────────────────────────────────────────────────────

class Book(StatesGroup):
    name = State()
    phone = State()
    confirm = State()


class Admin(StatesGroup):
    add_day = State()
    add_times = State()
    del_date = State()
    del_time = State()
    bookings_date = State()
    cancel_date = State()
    price_name = State()
    price_val = State()
    photo = State()
    photo_cap = State()


# ─── /start ──────────────────────────────────────────────────────────────────

@router.message(Command("start"))
async def cmd_start(m: Message, state: FSMContext):
    await state.clear()
    await m.answer(
        "👋 <b>Добро пожаловать!</b>\n\nЯ помогу записаться на маникюр 💅\nВыберите действие:",
        parse_mode="HTML", reply_markup=main_kb()
    )


@router.message(Command("admin"))
async def cmd_admin(m: Message, state: FSMContext, admin_ids: list):
    if not is_admin(m.from_user.id, admin_ids):
        return
    await state.clear()
    await m.answer("🔧 <b>Панель администратора</b>", parse_mode="HTML", reply_markup=admin_kb())


# ─── menu ─────────────────────────────────────────────────────────────────────

@router.callback_query(F.data == "menu")
async def cb_menu(cb: CallbackQuery, state: FSMContext):
    await state.clear()
    try:
        await cb.message.edit_text("👋 <b>Главное меню</b>\n\nВыберите действие:", parse_mode="HTML", reply_markup=main_kb())
    except Exception:
        await cb.message.answer("👋 <b>Главное меню</b>\n\nВыберите действие:", parse_mode="HTML", reply_markup=main_kb())
    await cb.answer()


@router.callback_query(F.data == "admin")
async def cb_admin(cb: CallbackQuery, state: FSMContext, admin_ids: list):
    if not is_admin(cb.from_user.id, admin_ids):
        await cb.answer()
        return
    await state.clear()
    try:
        await cb.message.edit_text("🔧 <b>Панель администратора</b>", parse_mode="HTML", reply_markup=admin_kb())
    except Exception:
        await cb.message.answer("🔧 <b>Панель администратора</b>", parse_mode="HTML", reply_markup=admin_kb())
    await cb.answer()


# ─── прайс ───────────────────────────────────────────────────────────────────

@router.callback_query(F.data == "prices")
async def cb_prices(cb: CallbackQuery, db: Database):
    prices = await db.get_prices()
    if prices:
        lines = "\n".join(f"• {p['name']} — <b>{p['price']}₽</b>" for p in prices)
        text = f"💰 <b>Прайс-лист</b>\n\n{lines}"
    else:
        text = "💰 <b>Прайс-лист</b>\n\nПрайс пока не заполнен."
    await cb.message.edit_text(text, parse_mode="HTML", reply_markup=back_kb())
    await cb.answer()


# ─── портфолио ───────────────────────────────────────────────────────────────

@router.callback_query(F.data == "portfolio")
async def cb_portfolio(cb: CallbackQuery, db: Database):
    photos = await db.get_photos()
    if not photos:
        await cb.message.edit_text("🖼 <b>Портфолио</b>\n\nФото пока не добавлены.", parse_mode="HTML", reply_markup=back_kb())
        await cb.answer()
        return
    await cb.message.edit_text(f"🖼 Отправляю {len(photos)} фото...", parse_mode="HTML")
    await cb.answer()
    if len(photos) == 1:
        await cb.message.answer_photo(photos[0]["file_id"], caption=photos[0]["caption"] or "💅", reply_markup=back_kb())
    else:
        media = [InputMediaPhoto(media=p["file_id"], caption=p["caption"] or "") for p in photos[:10]]
        await cb.message.answer_media_group(media)
        await cb.message.answer("💅 Все работы мастера.", reply_markup=back_kb())


# ─── запись ───────────────────────────────────────────────────────────────────

@router.callback_query(F.data == "book")
async def cb_book(cb: CallbackQuery, state: FSMContext, db: Database):
    await state.clear()
    dates = await db.get_dates()
    if not dates:
        await cb.message.edit_text("😔 Свободных дат нет. Попробуйте позже.", reply_markup=back_kb())
        await cb.answer()
        return
    await cb.message.edit_text("📅 <b>Выберите дату:</b>", parse_mode="HTML", reply_markup=dates_kb(dates))
    await cb.answer()


@router.callback_query(F.data.startswith("d_"))
async def cb_date(cb: CallbackQuery, db: Database):
    date = cb.data[2:]
    times = await db.get_times(date)
    if not times:
        dates = await db.get_dates()
        await cb.message.edit_text(
            f"😔 На {fmt(date)} слотов нет.",
            reply_markup=dates_kb(dates) if dates else back_kb()
        )
        await cb.answer()
        return
    await cb.message.edit_text(f"🕐 <b>Выберите время на {fmt(date)}:</b>", parse_mode="HTML", reply_markup=times_kb(date, times))
    await cb.answer()


@router.callback_query(F.data.startswith("t_"))
async def cb_time(cb: CallbackQuery, state: FSMContext, db: Database):
    _, date, time = cb.data.split("_", 2)
    existing = await db.my_booking(cb.from_user.id)
    if existing:
        await cb.message.edit_text(
            f"⚠️ У вас уже есть запись:\n📆 {fmt(existing['date'])} в {existing['time']}\n\nСначала отмените её.",
            reply_markup=back_kb()
        )
        await cb.answer()
        return
    await state.update_data(date=date, time=time)
    await state.set_state(Book.name)
    await cb.message.edit_text(f"✅ Выбрано: <b>{fmt(date)}</b> в <b>{time}</b>\n\n👤 Введите ваше <b>имя</b>:", parse_mode="HTML")
    await cb.answer()


@router.message(Book.name)
async def get_name(m: Message, state: FSMContext):
    if not m.text or not m.text.strip():
        await m.answer("⚠️ Введите имя:")
        return
    await state.update_data(name=m.text.strip())
    await state.set_state(Book.phone)
    await m.answer("📞 Введите ваш <b>номер телефона</b>:", parse_mode="HTML")


@router.message(Book.phone)
async def get_phone(m: Message, state: FSMContext):
    await state.update_data(phone=m.text.strip())
    data = await state.get_data()
    await state.set_state(Book.confirm)
    await m.answer(
        f"📋 <b>Проверьте данные:</b>\n\n👤 {data['name']}\n📞 {data['phone']}\n📆 {fmt(data['date'])} в {data['time']}\n\nВсё верно?",
        parse_mode="HTML", reply_markup=confirm_kb()
    )


@router.callback_query(F.data == "confirm", Book.confirm)
async def do_confirm(cb: CallbackQuery, state: FSMContext, db: Database, admin_ids: list):
    data = await state.get_data()
    user = cb.from_user
    ok = await db.book(user.id, user.username or "", data["name"], data["phone"], data["date"], data["time"])
    await state.clear()
    if not ok:
        await cb.message.edit_text("😔 Этот слот уже занят. Выберите другое время.", reply_markup=back_kb())
        await cb.answer()
        return
    await cb.message.edit_text(
        f"🎉 <b>Запись подтверждена!</b>\n\n📆 {fmt(data['date'])} в {data['time']}\n\nЖдём вас! 💅",
        parse_mode="HTML", reply_markup=back_kb()
    )
    await cb.answer("Записались! ✅")
    for aid in admin_ids:
        try:
            await cb.bot.send_message(aid,
                f"📬 <b>Новая запись!</b>\n\n👤 {data['name']}\n📞 {data['phone']}\n"
                f"🆔 @{user.username or user.id}\n📆 {fmt(data['date'])} в {data['time']}",
                parse_mode="HTML")
        except Exception as e:
            log.error(f"Уведомление админу {aid}: {e}")


# ─── отмена (пользователь) ────────────────────────────────────────────────────

@router.callback_query(F.data == "cancel")
async def cb_cancel(cb: CallbackQuery, db: Database):
    b = await db.my_booking(cb.from_user.id)
    if not b:
        await cb.message.edit_text("ℹ️ У вас нет активных записей.", reply_markup=back_kb())
        await cb.answer()
        return
    await cb.message.edit_text(
        f"❓ Отменить запись?\n\n📆 {fmt(b['date'])} в {b['time']}",
        reply_markup=InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text="✅ Да, отменить", callback_data="do_cancel"),
             InlineKeyboardButton(text="Нет", callback_data="menu")]
        ])
    )
    await cb.answer()


@router.callback_query(F.data == "do_cancel")
async def do_cancel(cb: CallbackQuery, db: Database, admin_ids: list):
    b = await db.cancel_by_user(cb.from_user.id)
    if not b:
        await cb.message.edit_text("ℹ️ Запись не найдена.", reply_markup=back_kb())
        await cb.answer()
        return
    await cb.message.edit_text(
        f"✅ <b>Запись отменена.</b>\n\n{fmt(b['date'])} в {b['time']} снова свободен.",
        parse_mode="HTML", reply_markup=back_kb()
    )
    await cb.answer()
    for aid in admin_ids:
        try:
            await cb.bot.send_message(aid,
                f"❌ <b>Клиент отменил запись</b>\n\n👤 {b['name']} ({b['phone']})\n📆 {fmt(b['date'])} в {b['time']}",
                parse_mode="HTML")
        except Exception as e:
            log.error(f"Уведомление админу {aid}: {e}")


# ─── ADMIN: добавить день ─────────────────────────────────────────────────────

@router.callback_query(F.data == "a_add_day")
async def a_add_day(cb: CallbackQuery, state: FSMContext, admin_ids: list):
    if not is_admin(cb.from_user.id, admin_ids): await cb.answer(); return
    await state.set_state(Admin.add_day)
    await cb.message.edit_text("📅 Введите дату рабочего дня (ДД.ММ.ГГГГ):\nПример: <code>20.06.2025</code>", parse_mode="HTML")
    await cb.answer()


@router.message(Admin.add_day)
async def a_add_day_process(m: Message, state: FSMContext, admin_ids: list):
    if not is_admin(m.from_user.id, admin_ids): return
    date = parse_date(m.text)
    if not date:
        await m.answer("⚠️ Неверная дата или дата в прошлом. Формат: <b>ДД.ММ.ГГГГ</b>", parse_mode="HTML")
        return
    await state.update_data(date=date)
    await state.set_state(Admin.add_times)
    await m.answer(f"✅ Дата <b>{fmt(date)}</b>.\n\nВведите слоты через запятую:\n<code>10:00, 11:30, 13:00</code>", parse_mode="HTML")


@router.message(Admin.add_times)
async def a_add_times_process(m: Message, state: FSMContext, db: Database, admin_ids: list):
    if not is_admin(m.from_user.id, admin_ids): return
    data = await state.get_data()
    date = data["date"]
    raw = [x.strip() for x in m.text.split(",")]
    good = [t for t in raw if parse_time(t)]
    bad = [t for t in raw if not parse_time(t)]
    added = 0
    for t in good:
        if await db.add_slot(date, parse_time(t)):
            added += 1
    await state.clear()
    msg = f"✅ Добавлено <b>{added}</b> слотов на <b>{fmt(date)}</b>."
    if bad:
        msg += f"\n⚠️ Пропущено: {', '.join(bad)}"
    await m.answer(msg, parse_mode="HTML", reply_markup=admin_kb())


# ─── ADMIN: удалить слот ─────────────────────────────────────────────────────

@router.callback_query(F.data == "a_del_slot")
async def a_del_slot(cb: CallbackQuery, state: FSMContext, admin_ids: list):
    if not is_admin(cb.from_user.id, admin_ids): await cb.answer(); return
    await state.set_state(Admin.del_date)
    await cb.message.edit_text("🗑 Введите дату (ДД.ММ.ГГГГ):")
    await cb.answer()


@router.message(Admin.del_date)
async def a_del_date_process(m: Message, state: FSMContext, db: Database, admin_ids: list):
    if not is_admin(m.from_user.id, admin_ids): return
    date = parse_date(m.text)
    if not date:
        await m.answer("⚠️ Неверная дата. Формат: ДД.ММ.ГГГГ")
        return
    slots = await db.get_all_slots(date)
    if not slots:
        await state.clear()
        await m.answer("На эту дату слотов нет.", reply_markup=admin_kb())
        return
    txt = "\n".join(f"• {t} {'✅' if f else '❌ занят'}" for t, f in slots)
    await state.update_data(date=date)
    await state.set_state(Admin.del_time)
    await m.answer(f"<b>{fmt(date)}:</b>\n{txt}\n\nВведите время для удаления:", parse_mode="HTML")


@router.message(Admin.del_time)
async def a_del_time_process(m: Message, state: FSMContext, db: Database, admin_ids: list):
    if not is_admin(m.from_user.id, admin_ids): return
    t = parse_time(m.text)
    if not t:
        await m.answer("⚠️ Неверный формат. Пример: 10:00")
        return
    data = await state.get_data()
    await db.del_slot(data["date"], t)
    await state.clear()
    await m.answer(f"✅ Слот {t} удалён.", reply_markup=admin_kb())


# ─── ADMIN: записи на дату ────────────────────────────────────────────────────

@router.callback_query(F.data == "a_bookings")
async def a_bookings(cb: CallbackQuery, state: FSMContext, admin_ids: list):
    if not is_admin(cb.from_user.id, admin_ids): await cb.answer(); return
    await state.set_state(Admin.bookings_date)
    await cb.message.edit_text("📋 Введите дату (ДД.ММ.ГГГГ):")
    await cb.answer()


@router.message(Admin.bookings_date)
async def a_bookings_process(m: Message, state: FSMContext, db: Database, admin_ids: list):
    if not is_admin(m.from_user.id, admin_ids): return
    date = parse_date(m.text)
    if not date:
        await m.answer("⚠️ Неверная дата. Формат: ДД.ММ.ГГГГ")
        return
    bookings = await db.bookings_for_date(date)
    await state.clear()
    if not bookings:
        await m.answer(f"На {fmt(date)} записей нет.", reply_markup=admin_kb())
        return
    lines = "\n".join(f"🕐 <b>{b['time']}</b> — {b['name']} ({b['phone']})" for b in bookings)
    await m.answer(f"📋 <b>Записи на {fmt(date)}:</b>\n\n{lines}", parse_mode="HTML", reply_markup=admin_kb())


# ─── ADMIN: отменить запись клиента ──────────────────────────────────────────

@router.callback_query(F.data == "a_cancel")
async def a_cancel(cb: CallbackQuery, state: FSMContext, admin_ids: list):
    if not is_admin(cb.from_user.id, admin_ids): await cb.answer(); return
    await state.set_state(Admin.cancel_date)
    await cb.message.edit_text("❌ Введите дату (ДД.ММ.ГГГГ):")
    await cb.answer()


@router.message(Admin.cancel_date)
async def a_cancel_process(m: Message, state: FSMContext, db: Database, admin_ids: list):
    if not is_admin(m.from_user.id, admin_ids): return
    date = parse_date(m.text)
    if not date:
        await m.answer("⚠️ Неверная дата. Формат: ДД.ММ.ГГГГ")
        return
    bookings = await db.bookings_for_date(date)
    await state.clear()
    if not bookings:
        await m.answer(f"На {fmt(date)} записей нет.", reply_markup=admin_kb())
        return
    await m.answer(f"Выберите запись для отмены на <b>{fmt(date)}</b>:", parse_mode="HTML", reply_markup=bookings_kb(bookings))


@router.callback_query(F.data.startswith("cb_"))
async def a_cancel_booking(cb: CallbackQuery, db: Database, admin_ids: list):
    if not is_admin(cb.from_user.id, admin_ids): await cb.answer(); return
    b = await db.cancel_by_id(int(cb.data[3:]))
    if not b:
        await cb.message.edit_text("Запись не найдена.", reply_markup=admin_kb())
        await cb.answer()
        return
    await cb.message.edit_text(f"✅ Запись отменена:\n👤 {b['name']} — {fmt(b['date'])} в {b['time']}", reply_markup=admin_kb())
    await cb.answer("Отменено ✅")
    try:
        await cb.bot.send_message(b["user_id"],
            f"❌ <b>Ваша запись отменена администратором.</b>\n📆 {fmt(b['date'])} в {b['time']}\n\nДля новой записи нажмите /start",
            parse_mode="HTML")
    except Exception as e:
        log.error(f"Уведомление клиента: {e}")


# ─── ADMIN: прайс ────────────────────────────────────────────────────────────

@router.callback_query(F.data == "a_prices")
async def a_prices(cb: CallbackQuery, state: FSMContext, db: Database, admin_ids: list):
    if not is_admin(cb.from_user.id, admin_ids): await cb.answer(); return
    await state.clear()
    prices = await db.get_prices()
    await cb.message.edit_text(f"💰 <b>Прайс-лист</b> ({len(prices)} позиций)\n\nНажмите чтобы удалить:", parse_mode="HTML", reply_markup=prices_edit_kb(prices))
    await cb.answer()


@router.callback_query(F.data.startswith("dp_"))
async def del_price_cb(cb: CallbackQuery, db: Database, admin_ids: list):
    if not is_admin(cb.from_user.id, admin_ids): await cb.answer(); return
    await db.del_price(int(cb.data[3:]))
    prices = await db.get_prices()
    await cb.message.edit_text(f"💰 <b>Прайс-лист</b> ({len(prices)} позиций):", parse_mode="HTML", reply_markup=prices_edit_kb(prices))
    await cb.answer("Удалено ✅")


@router.callback_query(F.data == "ap")
async def add_price_start(cb: CallbackQuery, state: FSMContext, admin_ids: list):
    if not is_admin(cb.from_user.id, admin_ids): await cb.answer(); return
    await state.set_state(Admin.price_name)
    await cb.message.edit_text("➕ Введите <b>название</b> услуги:", parse_mode="HTML")
    await cb.answer()


@router.message(Admin.price_name)
async def add_price_name(m: Message, state: FSMContext, admin_ids: list):
    if not is_admin(m.from_user.id, admin_ids): return
    await state.update_data(price_name=m.text.strip())
    await state.set_state(Admin.price_val)
    await m.answer("💰 Введите цену (только цифры, пример: <code>1500</code>):", parse_mode="HTML")


@router.message(Admin.price_val)
async def add_price_val(m: Message, state: FSMContext, db: Database, admin_ids: list):
    if not is_admin(m.from_user.id, admin_ids): return
    val = m.text.strip().replace("₽", "").replace(" ", "")
    if not val.isdigit():
        await m.answer("⚠️ Только цифры, пример: <code>1500</code>", parse_mode="HTML")
        return
    data = await state.get_data()
    await db.add_price(data["price_name"], val)
    await state.clear()
    prices = await db.get_prices()
    await m.answer(f"✅ Добавлено: <b>{data['price_name']}</b> — {val}₽", parse_mode="HTML", reply_markup=prices_edit_kb(prices))


# ─── ADMIN: портфолио ────────────────────────────────────────────────────────

@router.callback_query(F.data == "a_photos")
async def a_photos(cb: CallbackQuery, state: FSMContext, db: Database, admin_ids: list):
    if not is_admin(cb.from_user.id, admin_ids): await cb.answer(); return
    await state.clear()
    photos = await db.get_photos()
    await cb.message.edit_text(f"📸 <b>Портфолио</b> ({len(photos)} фото):", parse_mode="HTML", reply_markup=photos_edit_kb(photos))
    await cb.answer()


@router.callback_query(F.data.startswith("dph_"))
async def del_photo_cb(cb: CallbackQuery, db: Database, admin_ids: list):
    if not is_admin(cb.from_user.id, admin_ids): await cb.answer(); return
    await db.del_photo(int(cb.data[4:]))
    photos = await db.get_photos()
    await cb.message.edit_text(f"📸 <b>Портфолио</b> ({len(photos)} фото):", parse_mode="HTML", reply_markup=photos_edit_kb(photos))
    await cb.answer("Удалено ✅")


@router.callback_query(F.data == "aph")
async def add_photo_start(cb: CallbackQuery, state: FSMContext, admin_ids: list):
    if not is_admin(cb.from_user.id, admin_ids): await cb.answer(); return
    await state.set_state(Admin.photo)
    await cb.message.edit_text("📸 Отправьте фотографию:")
    await cb.answer()


@router.message(Admin.photo, F.photo)
async def add_photo_receive(m: Message, state: FSMContext, admin_ids: list):
    if not is_admin(m.from_user.id, admin_ids): return
    await state.update_data(file_id=m.photo[-1].file_id)
    await state.set_state(Admin.photo_cap)
    await m.answer("✏️ Введите подпись (или <b>-</b> чтобы пропустить):", parse_mode="HTML")


@router.message(Admin.photo)
async def add_photo_not_photo(m: Message, admin_ids: list):
    if not is_admin(m.from_user.id, admin_ids): return
    await m.answer("⚠️ Отправьте именно <b>фотографию</b>.", parse_mode="HTML")


@router.message(Admin.photo_cap)
async def add_photo_caption(m: Message, state: FSMContext, db: Database, admin_ids: list):
    if not is_admin(m.from_user.id, admin_ids): return
    data = await state.get_data()
    caption = "" if m.text.strip() == "-" else m.text.strip()
    await db.add_photo(data["file_id"], caption)
    await state.clear()
    photos = await db.get_photos()
    await m.answer(f"✅ Фото добавлено! Всего: <b>{len(photos)}</b>", parse_mode="HTML", reply_markup=photos_edit_kb(photos))


# ─── ADMIN: сторис ───────────────────────────────────────────────────────────

def _build_story_image(slots_by_date: dict[str, list[str]]) -> bytes:
    """Render a 1080×1920 Instagram story listing free slots."""
    from PIL import Image, ImageDraw, ImageFont
    import os

    W, H = 1080, 1920
    BG      = (255, 240, 245)
    CRIMSON = (180, 20,  60)
    PINK    = (220, 80, 120)
    DARK    = (40,  10,  20)

    img  = Image.new("RGB", (W, H), BG)
    draw = ImageDraw.Draw(img)

    # gradient strip at top
    for y in range(300):
        r = int(180 + (255 - 180) * y / 300)
        g = int(20  + (240 - 20)  * y / 300)
        b = int(60  + (245 - 60)  * y / 300)
        draw.line([(0, y), (W, y)], fill=(r, g, b))

    # try to load a TrueType font, fall back to default
    def load_font(size: int):
        for path in [
            "/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf",
            "/usr/share/fonts/truetype/dejavu/DejaVuSans.ttf",
        ]:
            if os.path.exists(path):
                return ImageFont.truetype(path, size)
        return ImageFont.load_default()

    font_title  = load_font(72)
    font_date   = load_font(52)
    font_time   = load_font(40)
    font_footer = load_font(34)

    # title
    title = "💅 Свободные окошки"
    bbox  = draw.textbbox((0, 0), title, font=font_title)
    tw    = bbox[2] - bbox[0]
    draw.text(((W - tw) // 2, 80), title, font=font_title, fill="white")

    y = 340
    months = ["","янв","фев","мар","апр","май","июн","июл","авг","сен","окт","ноя","дек"]
    days_ru = ["Пн","Вт","Ср","Чт","Пт","Сб","Вс"]

    for date_str, times in slots_by_date.items():
        try:
            d = datetime.strptime(date_str, "%Y-%m-%d")
            date_label = f"📅 {d.day} {months[d.month]} ({days_ru[d.weekday()]})"
        except Exception:
            date_label = date_str

        draw.text((60, y), date_label, font=font_date, fill=CRIMSON)
        y += 65

        for t in times:
            draw.text((100, y), f"🕐 {t}", font=font_time, fill=DARK)
            y += 52

        y += 20
        draw.line([(60, y), (W - 60, y)], fill=PINK, width=2)
        y += 30

        if y > H - 120:
            break

    # footer
    footer = "Запись через бота 👇"
    bbox   = draw.textbbox((0, 0), footer, font=font_footer)
    fw     = bbox[2] - bbox[0]
    draw.text(((W - fw) // 2, H - 90), footer, font=font_footer, fill=CRIMSON)

    buf = io.BytesIO()
    img.save(buf, format="PNG")
    return buf.getvalue()


@router.callback_query(F.data == "a_story")
async def a_story(cb: CallbackQuery, db: Database, admin_ids: list):
    if not is_admin(cb.from_user.id, admin_ids):
        await cb.answer()
        return
    await cb.answer("Генерирую...")
    dates = await db.get_dates()
    if not dates:
        await cb.message.answer("😔 Нет свободных слотов для сторис.", reply_markup=admin_kb())
        return
    slots_by_date: dict[str, list[str]] = {}
    for date in dates:
        slots_by_date[date] = await db.get_times(date)
    try:
        img_bytes = _build_story_image(slots_by_date)
        await cb.message.answer_photo(
            BufferedInputFile(img_bytes, filename="story.png"),
            caption="🖼 Сторис готова!",
            reply_markup=admin_kb()
        )
    except Exception as e:
        log.error(f"Story generation error: {e}")
        await cb.message.answer(f"⚠️ Ошибка генерации: {e}", reply_markup=admin_kb())


@router.message(Command("story"))
async def cmd_story(m: Message, db: Database, admin_ids: list):
    if not is_admin(m.from_user.id, admin_ids):
        return
    dates = await db.get_dates()
    if not dates:
        await m.answer("😔 Нет свободных слотов для сторис.", reply_markup=admin_kb())
        return
    slots_by_date: dict[str, list[str]] = {}
    for date in dates:
        slots_by_date[date] = await db.get_times(date)
    try:
        img_bytes = _build_story_image(slots_by_date)
        await m.answer_photo(
            BufferedInputFile(img_bytes, filename="story.png"),
            caption="🖼 Сторис готова!",
            reply_markup=admin_kb()
        )
    except Exception as e:
        log.error(f"Story generation error: {e}")
        await m.answer(f"⚠️ Ошибка генерации: {e}", reply_markup=admin_kb())


# ─── fallback ─────────────────────────────────────────────────────────────────

@router.callback_query()
async def cb_fallback(cb: CallbackQuery):
    await cb.answer()


@router.message()
async def msg_fallback(m: Message, state: FSMContext):
    await state.clear()
    await m.answer("Не понимаю 🤔 Используйте кнопки меню:", reply_markup=main_kb())
