import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import logging
from aiogram import Router, F
from aiogram.types import Message, CallbackQuery
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup
from aiogram.filters import Command

from config import ADMIN_ID
from database import db
from keyboards.keyboards import admin_menu_kb, admin_bookings_kb, main_menu_kb

router = Router()
logger = logging.getLogger(__name__)


def is_admin(user_id: int) -> bool:
    return user_id == ADMIN_ID


class AdminFSM(StatesGroup):
    add_day = State()
    add_slot_date = State()
    add_slot_time = State()
    del_slot_date = State()
    del_slot_time = State()
    close_day = State()
    view_bookings_date = State()
    cancel_booking_date = State()


@router.message(Command("admin"))
async def admin_panel(message: Message, state: FSMContext):
    if not is_admin(message.from_user.id):
        return
    await state.clear()
    await message.answer(
        "🔧 <b>Админ-панель</b>",
        parse_mode="HTML",
        reply_markup=admin_menu_kb()
    )


@router.callback_query(F.data == "admin")
async def admin_menu(callback: CallbackQuery, state: FSMContext):
    if not is_admin(callback.from_user.id):
        return
    await state.clear()
    await callback.message.edit_text(
        "🔧 <b>Админ-панель</b>",
        parse_mode="HTML",
        reply_markup=admin_menu_kb()
    )


@router.callback_query(F.data == "admin_add_day")
async def admin_add_day_start(callback: CallbackQuery, state: FSMContext):
    if not is_admin(callback.from_user.id):
        return
    await state.set_state(AdminFSM.add_day)
    await callback.message.edit_text(
        "📅 Введите дату рабочего дня в формате <b>ГГГГ-ММ-ДД</b>\nНапример: <code>2025-06-15</code>",
        parse_mode="HTML"
    )


@router.message(AdminFSM.add_day)
async def admin_add_day_process(message: Message, state: FSMContext):
    if not is_admin(message.from_user.id):
        return
    date = message.text.strip()
    await state.update_data(add_day_date=date)
    await state.set_state(AdminFSM.add_slot_time)
    await state.update_data(slot_date=date)
    await message.answer(
        f"✅ Дата <b>{date}</b> выбрана.\n\n"
        f"Введите временные слоты через запятую:\nНапример: <code>10:00, 11:30, 13:00, 15:00</code>",
        parse_mode="HTML"
    )


@router.callback_query(F.data == "admin_add_slot")
async def admin_add_slot_start(callback: CallbackQuery, state: FSMContext):
    if not is_admin(callback.from_user.id):
        return
    await state.set_state(AdminFSM.add_slot_date)
    await callback.message.edit_text(
        "📅 Введите дату для добавления слотов (ГГГГ-ММ-ДД):",
        parse_mode="HTML"
    )


@router.message(AdminFSM.add_slot_date)
async def admin_add_slot_date(message: Message, state: FSMContext):
    if not is_admin(message.from_user.id):
        return
    await state.update_data(slot_date=message.text.strip())
    await state.set_state(AdminFSM.add_slot_time)
    await message.answer(
        "🕐 Введите время через запятую (ЧЧ:ММ):\nНапример: <code>10:00, 12:00, 14:00</code>",
        parse_mode="HTML"
    )


@router.message(AdminFSM.add_slot_time)
async def admin_add_slot_time(message: Message, state: FSMContext):
    if not is_admin(message.from_user.id):
        return
    data = await state.get_data()
    date = data.get("slot_date", "")
    times = [t.strip() for t in message.text.split(",")]
    added = 0
    for time in times:
        if await db.add_slot(date, time):
            added += 1
    await state.clear()
    await message.answer(
        f"✅ Добавлено <b>{added}</b> слотов на <b>{date}</b>.",
        parse_mode="HTML",
        reply_markup=admin_menu_kb()
    )


@router.callback_query(F.data == "admin_del_slot")
async def admin_del_slot_start(callback: CallbackQuery, state: FSMContext):
    if not is_admin(callback.from_user.id):
        return
    await state.set_state(AdminFSM.del_slot_date)
    await callback.message.edit_text(
        "📅 Введите дату для удаления слота (ГГГГ-ММ-ДД):",
        parse_mode="HTML"
    )


@router.message(AdminFSM.del_slot_date)
async def admin_del_slot_date(message: Message, state: FSMContext):
    if not is_admin(message.from_user.id):
        return
    date = message.text.strip()
    slots = await db.get_all_slots_for_date(date)
    if not slots:
        await state.clear()
        await message.answer("На эту дату слотов нет.", reply_markup=admin_menu_kb())
        return
    slots_text = "\n".join([f"• {t} {'✅' if av else '❌ (занят)'}" for t, av in slots])
    await state.update_data(del_date=date)
    await state.set_state(AdminFSM.del_slot_time)
    await message.answer(
        f"Слоты на {date}:\n{slots_text}\n\nВведите время для удаления:",
        parse_mode="HTML"
    )


@router.message(AdminFSM.del_slot_time)
async def admin_del_slot_time(message: Message, state: FSMContext):
    if not is_admin(message.from_user.id):
        return
    data = await state.get_data()
    await db.remove_slot(data["del_date"], message.text.strip())
    await state.clear()
    await message.answer(
        f"✅ Слот удалён.", reply_markup=admin_menu_kb()
    )


@router.callback_query(F.data == "admin_close_day")
async def admin_close_day_start(callback: CallbackQuery, state: FSMContext):
    if not is_admin(callback.from_user.id):
        return
    await state.set_state(AdminFSM.close_day)
    await callback.message.edit_text(
        "🚫 Введите дату для закрытия (ГГГГ-ММ-ДД):",
        parse_mode="HTML"
    )


@router.message(AdminFSM.close_day)
async def admin_close_day_process(message: Message, state: FSMContext):
    if not is_admin(message.from_user.id):
        return
    date = message.text.strip()
    await db.close_day(date)
    await state.clear()
    await message.answer(
        f"🚫 День <b>{date}</b> закрыт для записи.",
        parse_mode="HTML",
        reply_markup=admin_menu_kb()
    )


@router.callback_query(F.data == "admin_view_bookings")
async def admin_view_bookings_start(callback: CallbackQuery, state: FSMContext):
    if not is_admin(callback.from_user.id):
        return
    await state.set_state(AdminFSM.view_bookings_date)
    await callback.message.edit_text(
        "📋 Введите дату для просмотра записей (ГГГГ-ММ-ДД):",
        parse_mode="HTML"
    )


@router.message(AdminFSM.view_bookings_date)
async def admin_view_bookings_date(message: Message, state: FSMContext):
    if not is_admin(message.from_user.id):
        return
    date = message.text.strip()
    bookings = await db.get_bookings_for_date(date)
    await state.clear()
    if not bookings:
        await message.answer(f"На <b>{date}</b> записей нет.", parse_mode="HTML", reply_markup=admin_menu_kb())
        return
    text = f"📋 <b>Записи на {date}:</b>\n\n"
    for b in bookings:
        text += f"🕐 {b['time']} — <b>{b['name']}</b> ({b['phone']})\n"
    await message.answer(text, parse_mode="HTML", reply_markup=admin_menu_kb())


@router.callback_query(F.data == "admin_cancel_booking")
async def admin_cancel_booking_start(callback: CallbackQuery, state: FSMContext):
    if not is_admin(callback.from_user.id):
        return
    await state.set_state(AdminFSM.cancel_booking_date)
    await callback.message.edit_text(
        "📅 Введите дату для отмены записи (ГГГГ-ММ-ДД):",
        parse_mode="HTML"
    )


@router.message(AdminFSM.cancel_booking_date)
async def admin_cancel_booking_date(message: Message, state: FSMContext):
    if not is_admin(message.from_user.id):
        return
    date = message.text.strip()
    bookings = await db.get_bookings_for_date(date)
    await state.clear()
    if not bookings:
        await message.answer(f"На <b>{date}</b> записей нет.", parse_mode="HTML", reply_markup=admin_menu_kb())
        return
    await message.answer(
        f"Выберите запись для отмены:",
        reply_markup=admin_bookings_kb(bookings)
    )


@router.callback_query(F.data.startswith("admin_cancel_"))
async def admin_cancel_booking_confirm(callback: CallbackQuery):
    if not is_admin(callback.from_user.id):
        return
    booking_id = int(callback.data.split("_")[-1])
    booking = await db.cancel_booking_by_id(booking_id)
    if not booking:
        await callback.message.edit_text("Запись не найдена.", reply_markup=admin_menu_kb())
        return

    if booking.get("reminder_job_id"):
        from utils.scheduler import cancel_reminder
        cancel_reminder(booking["reminder_job_id"])

    await callback.message.edit_text(
        f"✅ Запись отменена:\n"
        f"👤 {booking['name']} — 📆 {booking['date']} в {booking['time']}",
        reply_markup=admin_menu_kb()
    )

    try:
        await callback.bot.send_message(
            booking["user_id"],
            f"❌ <b>Ваша запись отменена администратором.</b>\n\n"
            f"📆 {booking['date']} в {booking['time']}\n\n"
            f"Для повторной записи нажмите /start",
            parse_mode="HTML"
        )
    except Exception as e:
        logger.error(f"Не удалось уведомить клиента: {e}")
