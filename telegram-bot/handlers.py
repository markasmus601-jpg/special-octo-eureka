import logging
from datetime import datetime

from aiogram import Router, F
from aiogram.filters import Command
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.types import (
    CallbackQuery, InlineKeyboardButton, InlineKeyboardMarkup,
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
    name = m.from_user.first_name or "друг"
    await m.answer(
        f"👋 <b>Привет, {name}!</b>\n"
        "━━━━━━━━━━━━━━━━━\n"
        "💅 Добро пожаловать в студию маникюра!\n\n"
        "✨ Здесь вы можете:\n"
        "  • Записаться на удобное время\n"
        "  • Посмотреть наши работы\n"
        "  • Узнать цены на услуги\n\n"
        "👇 Выберите действие:",
        parse_mode="HTML", reply_markup=main_kb()
    )


@router.message(Command("admin"))
async def cmd_admin(m: Message, state: FSMContext, admin_ids: list):
    if not is_admin(m.from_user.id, admin_ids):
        return
    await state.clear()
    await m.answer(
        "🔧 <b>Панель администратора</b>\n"
        "━━━━━━━━━━━━━━━━━\n"
        "👇 Выберите действие:",
        parse_mode="HTML", reply_markup=admin_kb()
    )


# ─── menu ─────────────────────────────────────────────────────────────────────

@router.callback_query(F.data == "menu")
async def cb_menu(cb: CallbackQuery, state: FSMContext):
    await state.clear()
    menu_text = (
        "👋 <b>Главное меню</b>\n"
        "━━━━━━━━━━━━━━━━━\n"
        "👇 Выберите действие:"
    )
    try:
        await cb.message.edit_text(menu_text, parse_mode="HTML", reply_markup=main_kb())
    except Exception:
        await cb.message.answer(menu_text, parse_mode="HTML", reply_markup=main_kb())
    await cb.answer()


@router.callback_query(F.data == "admin")
async def cb_admin(cb: CallbackQuery, state: FSMContext, admin_ids: list):
    if not is_admin(cb.from_user.id, admin_ids):
        await cb.answer()
        return
    await state.clear()
    admin_text = (
        "🔧 <b>Панель администратора</b>\n"
        "━━━━━━━━━━━━━━━━━\n"
        "👇 Выберите действие:"
    )
    try:
        await cb.message.edit_text(admin_text, parse_mode="HTML", reply_markup=admin_kb())
    except Exception:
        await cb.message.answer(admin_text, parse_mode="HTML", reply_markup=admin_kb())
    await cb.answer()


# ─── прайс ───────────────────────────────────────────────────────────────────

@router.callback_query(F.data == "prices")
async def cb_prices(cb: CallbackQuery, db: Database):
    prices = await db.get_prices()
    if prices:
        lines = "\n".join(f"  💎 {p['name']}\n      <b>{p['price']}₽</b>" for p in prices)
        text = (
            "💰 <b>Прайс-лист</b>\n"
            "━━━━━━━━━━━━━━━━━\n\n"
            f"{lines}\n\n"
            "━━━━━━━━━━━━━━━━━\n"
            "✨ Запишитесь прямо сейчас!"
        )
    else:
        text = (
            "💰 <b>Прайс-лист</b>\n"
            "━━━━━━━━━━━━━━━━━\n\n"
            "ℹ️ Прайс пока не заполнен.\n"
            "Свяжитесь с мастером для уточнения цен."
        )
    await cb.message.edit_text(text, parse_mode="HTML", reply_markup=back_kb())
    await cb.answer()


# ─── портфолио ───────────────────────────────────────────────────────────────

@router.callback_query(F.data == "portfolio")
async def cb_portfolio(cb: CallbackQuery, db: Database):
    photos = await db.get_photos()
    if not photos:
        await cb.message.edit_text(
            "🖼 <b>Портфолио</b>\n"
            "━━━━━━━━━━━━━━━━━\n\n"
            "📭 Фото пока не добавлены.\n"
            "Загляните позже — скоро здесь появятся наши работы!",
            parse_mode="HTML", reply_markup=back_kb()
        )
        await cb.answer()
        return
    await cb.message.edit_text(
        f"🖼 <b>Портфолио</b>\n"
        "━━━━━━━━━━━━━━━━━\n\n"
        f"✨ Отправляю {len(photos)} фото наших работ...",
        parse_mode="HTML"
    )
    await cb.answer()
    if len(photos) == 1:
        await cb.message.answer_photo(
            photos[0]["file_id"],
            caption=f"💅 {photos[0]['caption']}" if photos[0]["caption"] else "💅 Работа мастера",
            reply_markup=back_kb()
        )
    else:
        media = [InputMediaPhoto(media=p["file_id"], caption=p["caption"] or "") for p in photos[:10]]
        await cb.message.answer_media_group(media)
        await cb.message.answer(
            "💅 <b>Все работы мастера</b>\n"
            "━━━━━━━━━━━━━━━━━\n"
            "✨ Хотите записаться? Нажмите кнопку ниже!",
            parse_mode="HTML", reply_markup=back_kb()
        )


# ─── запись ───────────────────────────────────────────────────────────────────

@router.callback_query(F.data == "book")
async def cb_book(cb: CallbackQuery, state: FSMContext, db: Database):
    await state.clear()
    dates = await db.get_dates()
    if not dates:
        await cb.message.edit_text(
            "😔 <b>Нет свободных дат</b>\n"
            "━━━━━━━━━━━━━━━━━\n\n"
            "К сожалению, сейчас нет доступных слотов.\n"
            "Попробуйте зайти позже — расписание обновляется регулярно! 🗓",
            parse_mode="HTML", reply_markup=back_kb()
        )
        await cb.answer()
        return
    await cb.message.edit_text(
        "📅 <b>Запись на маникюр</b>\n"
        "━━━━━━━━━━━━━━━━━\n\n"
        "Выберите удобную дату:",
        parse_mode="HTML", reply_markup=dates_kb(dates)
    )
    await cb.answer()


@router.callback_query(F.data.startswith("d_"))
async def cb_date(cb: CallbackQuery, db: Database):
    date = cb.data[2:]
    times = await db.get_times(date)
    if not times:
        dates = await db.get_dates()
        await cb.message.edit_text(
            f"😔 <b>Нет свободных слотов</b>\n"
            "━━━━━━━━━━━━━━━━━\n\n"
            f"На <b>{fmt(date)}</b> все слоты заняты.\n"
            "Выберите другую дату:",
            parse_mode="HTML",
            reply_markup=dates_kb(dates) if dates else back_kb()
        )
        await cb.answer()
        return
    await cb.message.edit_text(
        f"🕐 <b>Выберите время</b>\n"
        "━━━━━━━━━━━━━━━━━\n\n"
        f"📅 Дата: <b>{fmt(date)}</b>\n\n"
        "Выберите удобное время:",
        parse_mode="HTML", reply_markup=times_kb(date, times)
    )
    await cb.answer()


@router.callback_query(F.data.startswith("t_"))
async def cb_time(cb: CallbackQuery, state: FSMContext, db: Database):
    _, date, time = cb.data.split("_", 2)
    existing = await db.my_booking(cb.from_user.id)
    if existing:
        await cb.message.edit_text(
            "⚠️ <b>У вас уже есть запись</b>\n"
            "━━━━━━━━━━━━━━━━━\n\n"
            f"📅 {fmt(existing['date'])} в <b>{existing['time']}</b>\n\n"
            "Сначала отмените текущую запись, чтобы создать новую.",
            parse_mode="HTML", reply_markup=back_kb()
        )
        await cb.answer()
        return
    await state.update_data(date=date, time=time)
    await state.set_state(Book.name)
    await cb.message.edit_text(
        "📝 <b>Оформление записи</b>\n"
        "━━━━━━━━━━━━━━━━━\n\n"
        f"✅ Выбрано: <b>{fmt(date)}</b> в <b>{time}</b>\n\n"
        "👤 Введите ваше <b>имя</b>:",
        parse_mode="HTML"
    )
    await cb.answer()


@router.message(Book.name)
async def get_name(m: Message, state: FSMContext):
    if not m.text or not m.text.strip():
        await m.answer(
            "⚠️ <b>Пожалуйста, введите ваше имя</b>\n\n"
            "Это необходимо для подтверждения записи.",
            parse_mode="HTML"
        )
        return
    await state.update_data(name=m.text.strip())
    await state.set_state(Book.phone)
    await m.answer(
        "📞 <b>Номер телефона</b>\n"
        "━━━━━━━━━━━━━━━━━\n\n"
        "Введите ваш номер телефона для связи:\n"
        "<i>Пример: +7 900 123-45-67</i>",
        parse_mode="HTML"
    )


@router.message(Book.phone)
async def get_phone(m: Message, state: FSMContext):
    await state.update_data(phone=m.text.strip())
    data = await state.get_data()
    await state.set_state(Book.confirm)
    await m.answer(
        "📋 <b>Проверьте данные записи</b>\n"
        "━━━━━━━━━━━━━━━━━\n\n"
        f"👤 Имя:      <b>{data['name']}</b>\n"
        f"📞 Телефон: <b>{data['phone']}</b>\n"
        f"📅 Дата:     <b>{fmt(data['date'])}</b>\n"
        f"🕐 Время:   <b>{data['time']}</b>\n\n"
        "━━━━━━━━━━━━━━━━━\n"
        "Всё верно?",
        parse_mode="HTML", reply_markup=confirm_kb()
    )


@router.callback_query(F.data == "confirm", Book.confirm)
async def do_confirm(cb: CallbackQuery, state: FSMContext, db: Database, admin_ids: list):
    data = await state.get_data()
    user = cb.from_user
    ok = await db.book(user.id, user.username or "", data["name"], data["phone"], data["date"], data["time"])
    await state.clear()
    if not ok:
        await cb.message.edit_text(
            "😔 <b>Слот уже занят</b>\n"
            "━━━━━━━━━━━━━━━━━\n\n"
            "К сожалению, кто-то успел занять это время.\n"
            "Пожалуйста, выберите другой слот.",
            parse_mode="HTML", reply_markup=back_kb()
        )
        await cb.answer()
        return
    await cb.message.edit_text(
        "🎉 <b>Запись подтверждена!</b>\n"
        "━━━━━━━━━━━━━━━━━\n\n"
        f"📅 Дата:   <b>{fmt(data['date'])}</b>\n"
        f"🕐 Время: <b>{data['time']}</b>\n\n"
        "━━━━━━━━━━━━━━━━━\n"
        "💅 Ждём вас! До встречи! ✨",
        parse_mode="HTML", reply_markup=back_kb()
    )
    await cb.answer("✅ Вы записаны!")
    for aid in admin_ids:
        try:
            await cb.bot.send_message(
                aid,
                "📬 <b>Новая запись!</b>\n"
                "━━━━━━━━━━━━━━━━━\n\n"
                f"👤 Имя:      <b>{data['name']}</b>\n"
                f"📞 Телефон: <b>{data['phone']}</b>\n"
                f"🆔 Telegram: @{user.username or user.id}\n"
                f"📅 Дата:     <b>{fmt(data['date'])}</b>\n"
                f"🕐 Время:   <b>{data['time']}</b>",
                parse_mode="HTML"
            )
        except Exception as e:
            log.error(f"Уведомление админу {aid}: {e}")


# ─── отмена (пользователь) ────────────────────────────────────────────────────

@router.callback_query(F.data == "cancel")
async def cb_cancel(cb: CallbackQuery, db: Database):
    b = await db.my_booking(cb.from_user.id)
    if not b:
        await cb.message.edit_text(
            "ℹ️ <b>Нет активных записей</b>\n"
            "━━━━━━━━━━━━━━━━━\n\n"
            "У вас нет записей для отмены.\n"
            "Хотите записаться? Нажмите «Записаться»!",
            parse_mode="HTML", reply_markup=back_kb()
        )
        await cb.answer()
        return
    await cb.message.edit_text(
        "❓ <b>Отмена записи</b>\n"
        "━━━━━━━━━━━━━━━━━\n\n"
        f"📅 Дата:   <b>{fmt(b['date'])}</b>\n"
        f"🕐 Время: <b>{b['time']}</b>\n\n"
        "Вы уверены, что хотите отменить запись?",
        parse_mode="HTML",
        reply_markup=InlineKeyboardMarkup(inline_keyboard=[
            [InlineKeyboardButton(text="✅ Да, отменить", callback_data="do_cancel"),
             InlineKeyboardButton(text="🔙 Нет", callback_data="menu")]
        ])
    )
    await cb.answer()


@router.callback_query(F.data == "do_cancel")
async def do_cancel(cb: CallbackQuery, db: Database, admin_ids: list):
    b = await db.cancel_by_user(cb.from_user.id)
    if not b:
        await cb.message.edit_text(
            "ℹ️ <b>Запись не найдена</b>\n\n"
            "Возможно, она уже была отменена ранее.",
            parse_mode="HTML", reply_markup=back_kb()
        )
        await cb.answer()
        return
    await cb.message.edit_text(
        "✅ <b>Запись отменена</b>\n"
        "━━━━━━━━━━━━━━━━━\n\n"
        f"📅 {fmt(b['date'])} в <b>{b['time']}</b> — слот снова свободен.\n\n"
        "Если захотите записаться снова — мы всегда рады! 💅",
        parse_mode="HTML", reply_markup=back_kb()
    )
    await cb.answer()
    for aid in admin_ids:
        try:
            await cb.bot.send_message(
                aid,
                "❌ <b>Клиент отменил запись</b>\n"
                "━━━━━━━━━━━━━━━━━\n\n"
                f"👤 {b['name']} | 📞 {b['phone']}\n"
                f"📅 {fmt(b['date'])} в <b>{b['time']}</b>",
                parse_mode="HTML"
            )
        except Exception as e:
            log.error(f"Уведомление админу {aid}: {e}")


# ─── ADMIN: добавить день ─────────────────────────────────────────────────────

@router.callback_query(F.data == "a_add_day")
async def a_add_day(cb: CallbackQuery, state: FSMContext, admin_ids: list):
    if not is_admin(cb.from_user.id, admin_ids): await cb.answer(); return
    await state.set_state(Admin.add_day)
    await cb.message.edit_text(
        "📅 <b>Добавить рабочий день</b>\n"
        "━━━━━━━━━━━━━━━━━\n\n"
        "Введите дату в формате <b>ДД.ММ.ГГГГ</b>:\n"
        "Пример: <code>20.06.2025</code>",
        parse_mode="HTML"
    )
    await cb.answer()


@router.message(Admin.add_day)
async def a_add_day_process(m: Message, state: FSMContext, admin_ids: list):
    if not is_admin(m.from_user.id, admin_ids): return
    date = parse_date(m.text)
    if not date:
        await m.answer(
            "⚠️ <b>Неверная дата</b>\n\n"
            "Дата должна быть в будущем и в формате <b>ДД.ММ.ГГГГ</b>.\n"
            "Попробуйте ещё раз:",
            parse_mode="HTML"
        )
        return
    await state.update_data(date=date)
    await state.set_state(Admin.add_times)
    await m.answer(
        f"✅ Дата <b>{fmt(date)}</b> выбрана.\n"
        "━━━━━━━━━━━━━━━━━\n\n"
        "Введите временны́е слоты через запятую:\n"
        "<code>10:00, 11:30, 13:00, 15:00</code>",
        parse_mode="HTML"
    )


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
    msg = (
        f"✅ <b>Слоты добавлены!</b>\n"
        "━━━━━━━━━━━━━━━━━\n\n"
        f"📅 Дата: <b>{fmt(date)}</b>\n"
        f"🕐 Добавлено слотов: <b>{added}</b>"
    )
    if bad:
        msg += f"\n\n⚠️ Пропущены (неверный формат): {', '.join(bad)}"
    await m.answer(msg, parse_mode="HTML", reply_markup=admin_kb())


# ─── ADMIN: удалить слот ─────────────────────────────────────────────────────

@router.callback_query(F.data == "a_del_slot")
async def a_del_slot(cb: CallbackQuery, state: FSMContext, admin_ids: list):
    if not is_admin(cb.from_user.id, admin_ids): await cb.answer(); return
    await state.set_state(Admin.del_date)
    await cb.message.edit_text(
        "🗑 <b>Удалить слот</b>\n"
        "━━━━━━━━━━━━━━━━━\n\n"
        "Введите дату в формате <b>ДД.ММ.ГГГГ</b>:",
        parse_mode="HTML"
    )
    await cb.answer()


@router.message(Admin.del_date)
async def a_del_date_process(m: Message, state: FSMContext, db: Database, admin_ids: list):
    if not is_admin(m.from_user.id, admin_ids): return
    date = parse_date(m.text)
    if not date:
        await m.answer(
            "⚠️ <b>Неверная дата</b>\n\n"
            "Формат: <b>ДД.ММ.ГГГГ</b>. Попробуйте ещё раз:",
            parse_mode="HTML"
        )
        return
    slots = await db.get_all_slots(date)
    if not slots:
        await state.clear()
        await m.answer(
            f"ℹ️ На <b>{fmt(date)}</b> слотов нет.",
            parse_mode="HTML", reply_markup=admin_kb()
        )
        return
    txt = "\n".join(f"  {'🟢' if f else '🔴'} {t} {'(свободен)' if f else '(занят)'}" for t, f in slots)
    await state.update_data(date=date)
    await state.set_state(Admin.del_time)
    await m.answer(
        f"🗓 <b>{fmt(date)}</b>\n"
        "━━━━━━━━━━━━━━━━━\n\n"
        f"{txt}\n\n"
        "Введите время для удаления (пример: <code>10:00</code>):",
        parse_mode="HTML"
    )


@router.message(Admin.del_time)
async def a_del_time_process(m: Message, state: FSMContext, db: Database, admin_ids: list):
    if not is_admin(m.from_user.id, admin_ids): return
    t = parse_time(m.text)
    if not t:
        await m.answer(
            "⚠️ <b>Неверный формат времени</b>\n\n"
            "Пример: <code>10:00</code>",
            parse_mode="HTML"
        )
        return
    data = await state.get_data()
    await db.del_slot(data["date"], t)
    await state.clear()
    await m.answer(
        f"✅ <b>Слот удалён</b>\n\n"
        f"🕐 {t} на {fmt(data['date'])} удалён из расписания.",
        parse_mode="HTML", reply_markup=admin_kb()
    )


# ─── ADMIN: записи на дату ────────────────────────────────────────────────────

@router.callback_query(F.data == "a_bookings")
async def a_bookings(cb: CallbackQuery, state: FSMContext, admin_ids: list):
    if not is_admin(cb.from_user.id, admin_ids): await cb.answer(); return
    await state.set_state(Admin.bookings_date)
    await cb.message.edit_text(
        "📋 <b>Записи на дату</b>\n"
        "━━━━━━━━━━━━━━━━━\n\n"
        "Введите дату в формате <b>ДД.ММ.ГГГГ</b>:",
        parse_mode="HTML"
    )
    await cb.answer()


@router.message(Admin.bookings_date)
async def a_bookings_process(m: Message, state: FSMContext, db: Database, admin_ids: list):
    if not is_admin(m.from_user.id, admin_ids): return
    date = parse_date(m.text)
    if not date:
        await m.answer(
            "⚠️ <b>Неверная дата</b>\n\n"
            "Формат: <b>ДД.ММ.ГГГГ</b>. Попробуйте ещё раз:",
            parse_mode="HTML"
        )
        return
    bookings = await db.bookings_for_date(date)
    await state.clear()
    if not bookings:
        await m.answer(
            f"📋 <b>Записи на {fmt(date)}</b>\n"
            "━━━━━━━━━━━━━━━━━\n\n"
            "📭 На эту дату записей нет.",
            parse_mode="HTML", reply_markup=admin_kb()
        )
        return
    lines = "\n\n".join(
        f"🕐 <b>{b['time']}</b>\n"
        f"  👤 {b['name']}\n"
        f"  📞 {b['phone']}"
        for b in bookings
    )
    await m.answer(
        f"📋 <b>Записи на {fmt(date)}</b>\n"
        "━━━━━━━━━━━━━━━━━\n\n"
        f"{lines}\n\n"
        f"━━━━━━━━━━━━━━━━━\n"
        f"Всего записей: <b>{len(bookings)}</b>",
        parse_mode="HTML", reply_markup=admin_kb()
    )


# ─── ADMIN: отменить запись клиента ──────────────────────────────────────────

@router.callback_query(F.data == "a_cancel")
async def a_cancel(cb: CallbackQuery, state: FSMContext, admin_ids: list):
    if not is_admin(cb.from_user.id, admin_ids): await cb.answer(); return
    await state.set_state(Admin.cancel_date)
    await cb.message.edit_text(
        "❌ <b>Отмена записи клиента</b>\n"
        "━━━━━━━━━━━━━━━━━\n\n"
        "Введите дату в формате <b>ДД.ММ.ГГГГ</b>:",
        parse_mode="HTML"
    )
    await cb.answer()


@router.message(Admin.cancel_date)
async def a_cancel_process(m: Message, state: FSMContext, db: Database, admin_ids: list):
    if not is_admin(m.from_user.id, admin_ids): return
    date = parse_date(m.text)
    if not date:
        await m.answer(
            "⚠️ <b>Неверная дата</b>\n\n"
            "Формат: <b>ДД.ММ.ГГГГ</b>. Попробуйте ещё раз:",
            parse_mode="HTML"
        )
        return
    bookings = await db.bookings_for_date(date)
    await state.clear()
    if not bookings:
        await m.answer(
            f"📋 На <b>{fmt(date)}</b> записей нет.",
            parse_mode="HTML", reply_markup=admin_kb()
        )
        return
    await m.answer(
        f"❌ <b>Выберите запись для отмены</b>\n"
        "━━━━━━━━━━━━━━━━━\n\n"
        f"📅 Дата: <b>{fmt(date)}</b>",
        parse_mode="HTML", reply_markup=bookings_kb(bookings)
    )


@router.callback_query(F.data.startswith("cb_"))
async def a_cancel_booking(cb: CallbackQuery, db: Database, admin_ids: list):
    if not is_admin(cb.from_user.id, admin_ids): await cb.answer(); return
    b = await db.cancel_by_id(int(cb.data[3:]))
    if not b:
        await cb.message.edit_text(
            "ℹ️ <b>Запись не найдена</b>\n\n"
            "Возможно, она уже была отменена.",
            parse_mode="HTML", reply_markup=admin_kb()
        )
        await cb.answer()
        return
    await cb.message.edit_text(
        "✅ <b>Запись отменена</b>\n"
        "━━━━━━━━━━━━━━━━━\n\n"
        f"👤 {b['name']}\n"
        f"📅 {fmt(b['date'])} в <b>{b['time']}</b>",
        parse_mode="HTML", reply_markup=admin_kb()
    )
    await cb.answer("Отменено ✅")
    try:
        await cb.bot.send_message(
            b["user_id"],
            "❌ <b>Ваша запись отменена</b>\n"
            "━━━━━━━━━━━━━━━━━\n\n"
            f"📅 {fmt(b['date'])} в <b>{b['time']}</b>\n\n"
            "Приносим извинения за неудобства.\n"
            "Для новой записи нажмите /start 💅",
            parse_mode="HTML"
        )
    except Exception as e:
        log.error(f"Уведомление клиента: {e}")


# ─── ADMIN: прайс ────────────────────────────────────────────────────────────

@router.callback_query(F.data == "a_prices")
async def a_prices(cb: CallbackQuery, state: FSMContext, db: Database, admin_ids: list):
    if not is_admin(cb.from_user.id, admin_ids): await cb.answer(); return
    await state.clear()
    prices = await db.get_prices()
    await cb.message.edit_text(
        f"💰 <b>Прайс-лист</b>\n"
        "━━━━━━━━━━━━━━━━━\n\n"
        f"Позиций: <b>{len(prices)}</b>\n\n"
        "Нажмите на позицию, чтобы удалить её:",
        parse_mode="HTML", reply_markup=prices_edit_kb(prices)
    )
    await cb.answer()


@router.callback_query(F.data.startswith("dp_"))
async def del_price_cb(cb: CallbackQuery, db: Database, admin_ids: list):
    if not is_admin(cb.from_user.id, admin_ids): await cb.answer(); return
    await db.del_price(int(cb.data[3:]))
    prices = await db.get_prices()
    await cb.message.edit_text(
        f"💰 <b>Прайс-лист</b>\n"
        "━━━━━━━━━━━━━━━━━\n\n"
        f"Позиций: <b>{len(prices)}</b>\n\n"
        "Нажмите на позицию, чтобы удалить её:",
        parse_mode="HTML", reply_markup=prices_edit_kb(prices)
    )
    await cb.answer("Удалено ✅")


@router.callback_query(F.data == "ap")
async def add_price_start(cb: CallbackQuery, state: FSMContext, admin_ids: list):
    if not is_admin(cb.from_user.id, admin_ids): await cb.answer(); return
    await state.set_state(Admin.price_name)
    await cb.message.edit_text(
        "➕ <b>Добавить услугу</b>\n"
        "━━━━━━━━━━━━━━━━━\n\n"
        "Введите <b>название</b> услуги:",
        parse_mode="HTML"
    )
    await cb.answer()


@router.message(Admin.price_name)
async def add_price_name(m: Message, state: FSMContext, admin_ids: list):
    if not is_admin(m.from_user.id, admin_ids): return
    await state.update_data(price_name=m.text.strip())
    await state.set_state(Admin.price_val)
    await m.answer(
        "💰 <b>Цена услуги</b>\n"
        "━━━━━━━━━━━━━━━━━\n\n"
        "Введите цену (только цифры):\n"
        "Пример: <code>1500</code>",
        parse_mode="HTML"
    )


@router.message(Admin.price_val)
async def add_price_val(m: Message, state: FSMContext, db: Database, admin_ids: list):
    if not is_admin(m.from_user.id, admin_ids): return
    val = m.text.strip().replace("₽", "").replace(" ", "")
    if not val.isdigit():
        await m.answer(
            "⚠️ <b>Неверный формат</b>\n\n"
            "Введите только цифры, пример: <code>1500</code>",
            parse_mode="HTML"
        )
        return
    data = await state.get_data()
    await db.add_price(data["price_name"], val)
    await state.clear()
    prices = await db.get_prices()
    await m.answer(
        f"✅ <b>Услуга добавлена!</b>\n"
        "━━━━━━━━━━━━━━━━━\n\n"
        f"💎 {data['price_name']} — <b>{val}₽</b>",
        parse_mode="HTML", reply_markup=prices_edit_kb(prices)
    )


# ─── ADMIN: портфолио ────────────────────────────────────────────────────────

@router.callback_query(F.data == "a_photos")
async def a_photos(cb: CallbackQuery, state: FSMContext, db: Database, admin_ids: list):
    if not is_admin(cb.from_user.id, admin_ids): await cb.answer(); return
    await state.clear()
    photos = await db.get_photos()
    await cb.message.edit_text(
        f"📸 <b>Портфолио</b>\n"
        "━━━━━━━━━━━━━━━━━\n\n"
        f"Фотографий: <b>{len(photos)}</b>\n\n"
        "Нажмите на фото, чтобы удалить его:",
        parse_mode="HTML", reply_markup=photos_edit_kb(photos)
    )
    await cb.answer()


@router.callback_query(F.data.startswith("dph_"))
async def del_photo_cb(cb: CallbackQuery, db: Database, admin_ids: list):
    if not is_admin(cb.from_user.id, admin_ids): await cb.answer(); return
    await db.del_photo(int(cb.data[4:]))
    photos = await db.get_photos()
    await cb.message.edit_text(
        f"📸 <b>Портфолио</b>\n"
        "━━━━━━━━━━━━━━━━━\n\n"
        f"Фотографий: <b>{len(photos)}</b>\n\n"
        "Нажмите на фото, чтобы удалить его:",
        parse_mode="HTML", reply_markup=photos_edit_kb(photos)
    )
    await cb.answer("Удалено ✅")


@router.callback_query(F.data == "aph")
async def add_photo_start(cb: CallbackQuery, state: FSMContext, admin_ids: list):
    if not is_admin(cb.from_user.id, admin_ids): await cb.answer(); return
    await state.set_state(Admin.photo)
    await cb.message.edit_text(
        "📸 <b>Добавить фото в портфолио</b>\n"
        "━━━━━━━━━━━━━━━━━\n\n"
        "Отправьте фотографию работы:",
        parse_mode="HTML"
    )
    await cb.answer()


@router.message(Admin.photo, F.photo)
async def add_photo_receive(m: Message, state: FSMContext, admin_ids: list):
    if not is_admin(m.from_user.id, admin_ids): return
    await state.update_data(file_id=m.photo[-1].file_id)
    await state.set_state(Admin.photo_cap)
    await m.answer(
        "✏️ <b>Подпись к фото</b>\n"
        "━━━━━━━━━━━━━━━━━\n\n"
        "Введите подпись к фотографии\n"
        "или отправьте <b>-</b> чтобы пропустить:",
        parse_mode="HTML"
    )


@router.message(Admin.photo)
async def add_photo_not_photo(m: Message, admin_ids: list):
    if not is_admin(m.from_user.id, admin_ids): return
    await m.answer(
        "⚠️ <b>Нужна фотография</b>\n\n"
        "Пожалуйста, отправьте именно <b>фотографию</b>, а не файл или текст.",
        parse_mode="HTML"
    )


@router.message(Admin.photo_cap)
async def add_photo_caption(m: Message, state: FSMContext, db: Database, admin_ids: list):
    if not is_admin(m.from_user.id, admin_ids): return
    data = await state.get_data()
    caption = "" if m.text.strip() == "-" else m.text.strip()
    await db.add_photo(data["file_id"], caption)
    await state.clear()
    photos = await db.get_photos()
    await m.answer(
        f"✅ <b>Фото добавлено в портфолио!</b>\n"
        "━━━━━━━━━━━━━━━━━\n\n"
        f"📸 Всего фотографий: <b>{len(photos)}</b>",
        parse_mode="HTML", reply_markup=photos_edit_kb(photos)
    )


# ─── fallback ─────────────────────────────────────────────────────────────────

@router.callback_query()
async def cb_fallback(cb: CallbackQuery):
    await cb.answer()


@router.message()
async def msg_fallback(m: Message, state: FSMContext):
    await state.clear()
    await m.answer(
        "🤔 <b>Не понимаю эту команду</b>\n\n"
        "Пожалуйста, используйте кнопки меню ниже:",
        parse_mode="HTML", reply_markup=main_kb()
    )
