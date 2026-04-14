import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import logging
from aiogram import Router, F
from aiogram.types import Message, CallbackQuery
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.filters import Command

from config import ADMIN_IDS
from database import db
from keyboards.keyboards import (
    admin_menu_kb, admin_bookings_kb, main_menu_kb,
    admin_prices_kb, admin_photos_kb
)
from utils.helpers import fmt_date, parse_date, is_valid_date, is_valid_time

router = Router()
logger = logging.getLogger(__name__)


def is_admin(user_id: int) -> bool:
    return user_id in ADMIN_IDS


class AdminFSM(StatesGroup):
    add_day = State()
    add_slot_date = State()
    add_slot_time = State()
    del_slot_date = State()
    del_slot_time = State()
    close_day = State()
    view_bookings_date = State()
    cancel_booking_date = State()
    add_price_name = State()
    add_price_value = State()
    waiting_photo = State()
    waiting_photo_caption = State()


# ─── Вход в панель ───────────────────────────────────────────────────────────

@router.message(Command("admin"))
async def admin_panel(message: Message, state: FSMContext):
    if not is_admin(message.from_user.id):
        return
    await state.clear()
    await message.answer("🔧 <b>Админ-панель</b>", parse_mode="HTML", reply_markup=admin_menu_kb())


@router.callback_query(F.data == "admin")
async def admin_menu(callback: CallbackQuery, state: FSMContext):
    if not is_admin(callback.from_user.id):
        await callback.answer()
        return
    await state.clear()
    try:
        await callback.message.edit_text("🔧 <b>Админ-панель</b>", parse_mode="HTML", reply_markup=admin_menu_kb())
    except Exception:
        await callback.message.answer("🔧 <b>Админ-панель</b>", parse_mode="HTML", reply_markup=admin_menu_kb())
    await callback.answer()


# ─── Расписание: добавить рабочий день ───────────────────────────────────────

@router.callback_query(F.data == "admin_add_day")
async def admin_add_day_start(callback: CallbackQuery, state: FSMContext):
    if not is_admin(callback.from_user.id):
        await callback.answer()
        return
    await state.set_state(AdminFSM.add_day)
    await callback.message.edit_text(
        "📅 <b>Добавление рабочего дня</b>\n\n"
        "Введите дату в формате <b>ДД.ММ.ГГГГ</b>\n"
        "Пример: <code>15.06.2025</code>",
        parse_mode="HTML"
    )
    await callback.answer()


@router.message(AdminFSM.add_day)
async def admin_add_day_process(message: Message, state: FSMContext):
    if not is_admin(message.from_user.id):
        return
    if not is_valid_date(message.text.strip()):
        await message.answer(
            "⚠️ Неверный формат даты. Введите в формате <b>ДД.ММ.ГГГГ</b>\n"
            "Пример: <code>15.06.2025</code>",
            parse_mode="HTML"
        )
        return
    date = parse_date(message.text.strip())
    await state.update_data(slot_date=date)
    await state.set_state(AdminFSM.add_slot_time)
    await message.answer(
        f"✅ Дата <b>{fmt_date(date)}</b> выбрана.\n\n"
        f"Теперь введите временные слоты через запятую:\n"
        f"Пример: <code>10:00, 11:30, 13:00, 15:00</code>",
        parse_mode="HTML"
    )


# ─── Расписание: добавить слоты к дате ───────────────────────────────────────

@router.callback_query(F.data == "admin_add_slot")
async def admin_add_slot_start(callback: CallbackQuery, state: FSMContext):
    if not is_admin(callback.from_user.id):
        await callback.answer()
        return
    await state.set_state(AdminFSM.add_slot_date)
    await callback.message.edit_text(
        "🕐 <b>Добавление слотов</b>\n\n"
        "Введите дату в формате <b>ДД.ММ.ГГГГ</b>:",
        parse_mode="HTML"
    )
    await callback.answer()


@router.message(AdminFSM.add_slot_date)
async def admin_add_slot_date(message: Message, state: FSMContext):
    if not is_admin(message.from_user.id):
        return
    if not is_valid_date(message.text.strip()):
        await message.answer(
            "⚠️ Неверный формат даты. Введите в формате <b>ДД.ММ.ГГГГ</b>\n"
            "Пример: <code>15.06.2025</code>",
            parse_mode="HTML"
        )
        return
    await state.update_data(slot_date=parse_date(message.text.strip()))
    await state.set_state(AdminFSM.add_slot_time)
    await message.answer(
        "🕐 Введите время через запятую:\n"
        "Пример: <code>10:00, 12:00, 14:00</code>",
        parse_mode="HTML"
    )


@router.message(AdminFSM.add_slot_time)
async def admin_add_slot_time(message: Message, state: FSMContext):
    if not is_admin(message.from_user.id):
        return
    data = await state.get_data()
    date = data.get("slot_date", "")
    raw_times = [t.strip() for t in message.text.split(",")]
    valid_times = [t for t in raw_times if is_valid_time(t)]
    invalid_times = [t for t in raw_times if not is_valid_time(t)]

    if not valid_times:
        await message.answer(
            "⚠️ Неверный формат времени. Введите через запятую в формате <b>ЧЧ:ММ</b>\n"
            "Пример: <code>10:00, 12:00, 14:00</code>",
            parse_mode="HTML"
        )
        return

    added = 0
    for time in valid_times:
        if await db.add_slot(date, time):
            added += 1

    await state.clear()
    msg = f"✅ Добавлено <b>{added}</b> слотов на <b>{fmt_date(date)}</b>."
    if invalid_times:
        msg += f"\n⚠️ Пропущено (неверный формат): {', '.join(invalid_times)}"
    await message.answer(msg, parse_mode="HTML", reply_markup=admin_menu_kb())


# ─── Расписание: удалить слот ────────────────────────────────────────────────

@router.callback_query(F.data == "admin_del_slot")
async def admin_del_slot_start(callback: CallbackQuery, state: FSMContext):
    if not is_admin(callback.from_user.id):
        await callback.answer()
        return
    await state.set_state(AdminFSM.del_slot_date)
    await callback.message.edit_text(
        "🗑 <b>Удаление слота</b>\n\n"
        "Введите дату в формате <b>ДД.ММ.ГГГГ</b>:",
        parse_mode="HTML"
    )
    await callback.answer()


@router.message(AdminFSM.del_slot_date)
async def admin_del_slot_date(message: Message, state: FSMContext):
    if not is_admin(message.from_user.id):
        return
    if not is_valid_date(message.text.strip()):
        await message.answer(
            "⚠️ Неверный формат даты. Введите в формате <b>ДД.ММ.ГГГГ</b>",
            parse_mode="HTML"
        )
        return
    date = parse_date(message.text.strip())
    slots = await db.get_all_slots_for_date(date)
    if not slots:
        await state.clear()
        await message.answer("На эту дату слотов нет.", reply_markup=admin_menu_kb())
        return
    slots_text = "\n".join([f"• {t} {'✅ свободен' if av else '❌ занят'}" for t, av in slots])
    await state.update_data(del_date=date)
    await state.set_state(AdminFSM.del_slot_time)
    await message.answer(
        f"📅 Слоты на <b>{fmt_date(date)}</b>:\n\n{slots_text}\n\n"
        f"Введите время для удаления (например <code>10:00</code>):",
        parse_mode="HTML"
    )


@router.message(AdminFSM.del_slot_time)
async def admin_del_slot_time(message: Message, state: FSMContext):
    if not is_admin(message.from_user.id):
        return
    if not is_valid_time(message.text.strip()):
        await message.answer(
            "⚠️ Неверный формат времени. Введите в формате <b>ЧЧ:ММ</b>, например <code>10:00</code>",
            parse_mode="HTML"
        )
        return
    data = await state.get_data()
    await db.remove_slot(data["del_date"], message.text.strip())
    await state.clear()
    await message.answer("✅ Слот удалён.", reply_markup=admin_menu_kb())


# ─── Расписание: закрыть день ────────────────────────────────────────────────

@router.callback_query(F.data == "admin_close_day")
async def admin_close_day_start(callback: CallbackQuery, state: FSMContext):
    if not is_admin(callback.from_user.id):
        await callback.answer()
        return
    await state.set_state(AdminFSM.close_day)
    await callback.message.edit_text(
        "🚫 <b>Закрытие дня</b>\n\n"
        "Введите дату в формате <b>ДД.ММ.ГГГГ</b>:",
        parse_mode="HTML"
    )
    await callback.answer()


@router.message(AdminFSM.close_day)
async def admin_close_day_process(message: Message, state: FSMContext):
    if not is_admin(message.from_user.id):
        return
    if not is_valid_date(message.text.strip()):
        await message.answer(
            "⚠️ Неверный формат даты. Введите в формате <b>ДД.ММ.ГГГГ</b>",
            parse_mode="HTML"
        )
        return
    date = parse_date(message.text.strip())
    await db.close_day(date)
    await state.clear()
    await message.answer(
        f"🚫 День <b>{fmt_date(date)}</b> закрыт для записи.",
        parse_mode="HTML",
        reply_markup=admin_menu_kb()
    )


# ─── Записи: просмотр ────────────────────────────────────────────────────────

@router.callback_query(F.data == "admin_view_bookings")
async def admin_view_bookings_start(callback: CallbackQuery, state: FSMContext):
    if not is_admin(callback.from_user.id):
        await callback.answer()
        return
    await state.set_state(AdminFSM.view_bookings_date)
    await callback.message.edit_text(
        "📋 <b>Записи на дату</b>\n\n"
        "Введите дату в формате <b>ДД.ММ.ГГГГ</b>:",
        parse_mode="HTML"
    )
    await callback.answer()


@router.message(AdminFSM.view_bookings_date)
async def admin_view_bookings_date(message: Message, state: FSMContext):
    if not is_admin(message.from_user.id):
        return
    if not is_valid_date(message.text.strip()):
        await message.answer(
            "⚠️ Неверный формат даты. Введите в формате <b>ДД.ММ.ГГГГ</b>",
            parse_mode="HTML"
        )
        return
    date = parse_date(message.text.strip())
    bookings = await db.get_bookings_for_date(date)
    await state.clear()
    if not bookings:
        await message.answer(
            f"На <b>{fmt_date(date)}</b> записей нет.",
            parse_mode="HTML",
            reply_markup=admin_menu_kb()
        )
        return
    text = f"📋 <b>Записи на {fmt_date(date)}:</b>\n\n"
    for b in bookings:
        text += f"🕐 <b>{b['time']}</b> — {b['name']} ({b['phone']})\n"
    await message.answer(text, parse_mode="HTML", reply_markup=admin_menu_kb())


# ─── Записи: отмена ──────────────────────────────────────────────────────────

@router.callback_query(F.data == "admin_cancel_booking")
async def admin_cancel_booking_start(callback: CallbackQuery, state: FSMContext):
    if not is_admin(callback.from_user.id):
        await callback.answer()
        return
    await state.set_state(AdminFSM.cancel_booking_date)
    await callback.message.edit_text(
        "❌ <b>Отмена записи клиента</b>\n\n"
        "Введите дату в формате <b>ДД.ММ.ГГГГ</b>:",
        parse_mode="HTML"
    )
    await callback.answer()


@router.message(AdminFSM.cancel_booking_date)
async def admin_cancel_booking_date(message: Message, state: FSMContext):
    if not is_admin(message.from_user.id):
        return
    if not is_valid_date(message.text.strip()):
        await message.answer(
            "⚠️ Неверный формат даты. Введите в формате <b>ДД.ММ.ГГГГ</b>",
            parse_mode="HTML"
        )
        return
    date = parse_date(message.text.strip())
    bookings = await db.get_bookings_for_date(date)
    await state.clear()
    if not bookings:
        await message.answer(
            f"На <b>{fmt_date(date)}</b> записей нет.",
            parse_mode="HTML",
            reply_markup=admin_menu_kb()
        )
        return
    await message.answer(
        f"Выберите запись для отмены на <b>{fmt_date(date)}</b>:",
        parse_mode="HTML",
        reply_markup=admin_bookings_kb(bookings)
    )


@router.callback_query(F.data.startswith("admin_cancel_"))
async def admin_cancel_booking_confirm(callback: CallbackQuery):
    if not is_admin(callback.from_user.id):
        await callback.answer()
        return
    booking_id = int(callback.data.split("_")[-1])
    booking = await db.cancel_booking_by_id(booking_id)
    if not booking:
        await callback.message.edit_text("Запись не найдена.", reply_markup=admin_menu_kb())
        await callback.answer()
        return

    if booking.get("reminder_job_id"):
        from utils.scheduler import cancel_reminder
        cancel_reminder(booking["reminder_job_id"])

    await callback.message.edit_text(
        f"✅ Запись отменена:\n"
        f"👤 {booking['name']} — 📆 {fmt_date(booking['date'])} в {booking['time']}",
        reply_markup=admin_menu_kb()
    )
    await callback.answer("Запись отменена ✅")

    try:
        await callback.bot.send_message(
            booking["user_id"],
            f"❌ <b>Ваша запись отменена администратором.</b>\n\n"
            f"📆 {fmt_date(booking['date'])} в {booking['time']}\n\n"
            f"Для новой записи нажмите /start",
            parse_mode="HTML"
        )
    except Exception as e:
        logger.error(f"Не удалось уведомить клиента: {e}")


# ─── Прайс: управление ───────────────────────────────────────────────────────

@router.callback_query(F.data == "admin_prices")
async def admin_prices(callback: CallbackQuery, state: FSMContext):
    if not is_admin(callback.from_user.id):
        await callback.answer()
        return
    await state.clear()
    prices = await db.get_prices()
    count = len(prices)
    text = (
        f"💰 <b>Управление прайс-листом</b>\n\n"
        f"Позиций в прайсе: <b>{count}</b>\n\n"
        f"Нажмите 🗑 на услугу, чтобы удалить её.\n"
        f"Нажмите ➕, чтобы добавить новую."
    )
    await callback.message.edit_text(text, parse_mode="HTML", reply_markup=admin_prices_kb(prices))
    await callback.answer()


@router.callback_query(F.data == "add_price")
async def add_price_start(callback: CallbackQuery, state: FSMContext):
    if not is_admin(callback.from_user.id):
        await callback.answer()
        return
    await state.set_state(AdminFSM.add_price_name)
    await callback.message.edit_text(
        "➕ <b>Добавление услуги</b>\n\n"
        "Введите <b>название</b> услуги:\n"
        "Пример: <code>Маникюр с покрытием</code>",
        parse_mode="HTML"
    )
    await callback.answer()


@router.message(AdminFSM.add_price_name)
async def add_price_name(message: Message, state: FSMContext):
    if not is_admin(message.from_user.id):
        return
    name = message.text.strip()
    if not name:
        await message.answer("⚠️ Название не может быть пустым. Введите название услуги:")
        return
    await state.update_data(price_name=name)
    await state.set_state(AdminFSM.add_price_value)
    await message.answer(
        "💰 Введите <b>цену</b> в рублях (только цифры):\n"
        "Пример: <code>1500</code>",
        parse_mode="HTML"
    )


@router.message(AdminFSM.add_price_value)
async def add_price_value(message: Message, state: FSMContext):
    if not is_admin(message.from_user.id):
        return
    price_val = message.text.strip().replace("₽", "").replace(" ", "").replace(",", ".")
    if not price_val.replace(".", "").isdigit():
        await message.answer(
            "⚠️ Введите цену <b>только цифрами</b>.\n"
            "Пример: <code>1500</code>",
            parse_mode="HTML"
        )
        return
    data = await state.get_data()
    await db.add_price(data["price_name"], price_val)
    await state.clear()
    prices = await db.get_prices()
    await message.answer(
        f"✅ Добавлено: <b>{data['price_name']}</b> — {price_val}₽",
        parse_mode="HTML",
        reply_markup=admin_prices_kb(prices)
    )


@router.callback_query(F.data.startswith("del_price_"))
async def delete_price(callback: CallbackQuery):
    if not is_admin(callback.from_user.id):
        await callback.answer()
        return
    price_id = int(callback.data.split("_")[-1])
    await db.delete_price(price_id)
    prices = await db.get_prices()
    await callback.message.edit_text(
        f"💰 <b>Прайс-лист</b>\n\nПозиций: <b>{len(prices)}</b>",
        parse_mode="HTML",
        reply_markup=admin_prices_kb(prices)
    )
    await callback.answer("Удалено ✅")


# ─── Фото: управление ────────────────────────────────────────────────────────

@router.callback_query(F.data == "admin_photos")
async def admin_photos(callback: CallbackQuery, state: FSMContext):
    if not is_admin(callback.from_user.id):
        await callback.answer()
        return
    await state.clear()
    photos = await db.get_photos()
    text = (
        f"📸 <b>Управление портфолио</b>\n\n"
        f"Фотографий: <b>{len(photos)}</b>\n\n"
        f"Нажмите 🗑 чтобы удалить фото.\n"
        f"Нажмите 📸 чтобы добавить новое."
    )
    await callback.message.edit_text(text, parse_mode="HTML", reply_markup=admin_photos_kb(photos))
    await callback.answer()


@router.callback_query(F.data == "add_photo")
async def add_photo_start(callback: CallbackQuery, state: FSMContext):
    if not is_admin(callback.from_user.id):
        await callback.answer()
        return
    await state.set_state(AdminFSM.waiting_photo)
    await callback.message.edit_text(
        "📸 <b>Добавление фото</b>\n\n"
        "Отправьте фотографию прямо сюда:",
        parse_mode="HTML"
    )
    await callback.answer()


@router.message(AdminFSM.waiting_photo, F.photo)
async def receive_photo(message: Message, state: FSMContext):
    if not is_admin(message.from_user.id):
        return
    file_id = message.photo[-1].file_id
    await state.update_data(photo_file_id=file_id)
    await state.set_state(AdminFSM.waiting_photo_caption)
    await message.answer(
        "✏️ Введите подпись для фото (или отправьте <b>-</b> чтобы пропустить):",
        parse_mode="HTML"
    )


@router.message(AdminFSM.waiting_photo_caption)
async def receive_photo_caption(message: Message, state: FSMContext):
    if not is_admin(message.from_user.id):
        return
    data = await state.get_data()
    caption = "" if message.text.strip() == "-" else message.text.strip()
    await db.add_photo(data["photo_file_id"], caption)
    await state.clear()
    photos = await db.get_photos()
    await message.answer(
        f"✅ Фото добавлено! Всего в портфолио: <b>{len(photos)}</b>",
        parse_mode="HTML",
        reply_markup=admin_photos_kb(photos)
    )


@router.message(AdminFSM.waiting_photo)
async def photo_not_sent(message: Message):
    if not is_admin(message.from_user.id):
        return
    await message.answer("⚠️ Пожалуйста, отправьте именно <b>фотографию</b>.", parse_mode="HTML")


@router.callback_query(F.data.startswith("del_photo_"))
async def delete_photo(callback: CallbackQuery):
    if not is_admin(callback.from_user.id):
        await callback.answer()
        return
    photo_id = int(callback.data.split("_")[-1])
    await db.delete_photo(photo_id)
    photos = await db.get_photos()
    await callback.message.edit_text(
        f"📸 <b>Портфолио</b>\n\nФотографий: <b>{len(photos)}</b>",
        parse_mode="HTML",
        reply_markup=admin_photos_kb(photos)
    )
    await callback.answer("Удалено ✅")
