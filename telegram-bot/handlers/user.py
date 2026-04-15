import sys
import os
sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

import logging
from aiogram import Router, F
from aiogram.types import Message, CallbackQuery, InputMediaPhoto
from aiogram.fsm.context import FSMContext
from aiogram.fsm.state import State, StatesGroup

from database import db
from keyboards.keyboards import (
    main_menu_kb, dates_kb, times_kb, confirm_kb,
    cancel_confirm_kb, portfolio_back_kb
)
from utils.scheduler import schedule_reminder
from utils.helpers import fmt_date

router = Router()
logger = logging.getLogger(__name__)


class BookingFSM(StatesGroup):
    waiting_name = State()
    waiting_phone = State()
    confirm = State()


@router.message(F.text == "/start")
async def cmd_start(message: Message, state: FSMContext):
    await state.clear()
    await message.answer(
        "👋 <b>Добро пожаловать!</b>\n\n"
        "Я помогу вам записаться на приём 💅\n"
        "Выберите действие:",
        parse_mode="HTML",
        reply_markup=main_menu_kb()
    )


@router.callback_query(F.data == "main_menu")
async def main_menu(callback: CallbackQuery, state: FSMContext):
    await state.clear()
    try:
        await callback.message.edit_text(
            "👋 <b>Главное меню</b>\n\nВыберите действие:",
            parse_mode="HTML",
            reply_markup=main_menu_kb()
        )
    except Exception:
        await callback.message.answer(
            "👋 <b>Главное меню</b>\n\nВыберите действие:",
            parse_mode="HTML",
            reply_markup=main_menu_kb()
        )
    await callback.answer()


@router.callback_query(F.data == "noop")
async def noop(callback: CallbackQuery):
    await callback.answer()


# ─── Прайс ───────────────────────────────────────────────────────────────────

@router.callback_query(F.data == "prices")
async def show_prices(callback: CallbackQuery):
    prices = await db.get_prices()
    if not prices:
        text = (
            "💅 <b>Прайс-лист</b>\n\n"
            "Прайс пока не заполнен, уточняйте у мастера."
        )
    else:
        lines = "\n".join(f"• {p['name']} — <b>{p['price']}₽</b>" for p in prices)
        text = f"💅 <b>Прайс-лист</b>\n\n{lines}"
    await callback.message.edit_text(text, parse_mode="HTML", reply_markup=main_menu_kb())
    await callback.answer()


# ─── Портфолио ───────────────────────────────────────────────────────────────

@router.callback_query(F.data == "portfolio")
async def show_portfolio(callback: CallbackQuery):
    photos = await db.get_photos()
    if not photos:
        await callback.message.edit_text(
            "🖼 <b>Портфолио мастера</b>\n\nФотографии пока не добавлены.",
            parse_mode="HTML",
            reply_markup=main_menu_kb()
        )
        await callback.answer()
        return

    await callback.message.edit_text(
        f"🖼 <b>Портфолио мастера</b>\n\nОтправляю фото ({len(photos)} шт.)...",
        parse_mode="HTML"
    )
    await callback.answer()

    if len(photos) == 1:
        await callback.message.answer_photo(
            photos[0]["file_id"],
            caption=photos[0].get("caption") or "💅 Работа мастера",
            reply_markup=portfolio_back_kb()
        )
    else:
        media = [
            InputMediaPhoto(
                media=p["file_id"],
                caption=p.get("caption") or ""
            )
            for p in photos[:10]
        ]
        await callback.message.answer_media_group(media)
        await callback.message.answer(
            "💅 Это все работы мастера.",
            reply_markup=portfolio_back_kb()
        )


# ─── Запись ──────────────────────────────────────────────────────────────────

@router.callback_query(F.data == "book")
async def show_dates(callback: CallbackQuery, state: FSMContext):
    await state.clear()
    dates = await db.get_available_dates()
    if not dates:
        await callback.message.edit_text(
            "😔 <b>Свободных дат нет.</b>\n\nПопробуйте позже или свяжитесь с мастером.",
            parse_mode="HTML",
            reply_markup=main_menu_kb()
        )
        await callback.answer()
        return
    await callback.message.edit_text(
        "📅 <b>Выберите дату записи:</b>",
        parse_mode="HTML",
        reply_markup=dates_kb(dates)
    )
    await callback.answer()


@router.callback_query(F.data.startswith("date_"))
async def show_times(callback: CallbackQuery):
    date = callback.data.split("_", 1)[1]
    times = await db.get_available_slots(date)
    if not times:
        dates = await db.get_available_dates()
        if dates:
            await callback.message.edit_text(
                f"😔 На <b>{fmt_date(date)}</b> нет свободных слотов. Выберите другую дату:",
                parse_mode="HTML",
                reply_markup=dates_kb(dates)
            )
        else:
            await callback.message.edit_text(
                "😔 <b>Свободных дат нет.</b>\n\nПопробуйте позже.",
                parse_mode="HTML",
                reply_markup=main_menu_kb()
            )
        await callback.answer()
        return
    await callback.message.edit_text(
        f"🕐 <b>Выберите время на {fmt_date(date)}:</b>",
        parse_mode="HTML",
        reply_markup=times_kb(date, times)
    )
    await callback.answer()


@router.callback_query(F.data.startswith("time_"))
async def select_time(callback: CallbackQuery, state: FSMContext):
    parts = callback.data.split("_", 2)
    date = parts[1]
    time = parts[2]

    existing = await db.get_user_booking(callback.from_user.id)
    if existing:
        await callback.message.edit_text(
            f"⚠️ <b>У вас уже есть запись:</b>\n\n"
            f"📆 {fmt_date(existing['date'])} в 🕐 {existing['time']}\n\n"
            f"Чтобы записаться на другое время — сначала отмените текущую запись.",
            parse_mode="HTML",
            reply_markup=main_menu_kb()
        )
        await callback.answer()
        return

    await state.update_data(date=date, time=time)
    await state.set_state(BookingFSM.waiting_name)
    await callback.message.edit_text(
        f"✅ Выбрано: <b>{fmt_date(date)}</b> в <b>{time}</b>\n\n"
        f"Введите ваше <b>имя</b>:",
        parse_mode="HTML"
    )
    await callback.answer()


@router.message(BookingFSM.waiting_name)
async def get_name(message: Message, state: FSMContext):
    await state.update_data(name=message.text.strip())
    await state.set_state(BookingFSM.waiting_phone)
    await message.answer(
        "📞 Введите ваш <b>номер телефона</b>:",
        parse_mode="HTML"
    )


@router.message(BookingFSM.waiting_phone)
async def get_phone(message: Message, state: FSMContext):
    phone = message.text.strip()
    await state.update_data(phone=phone)
    data = await state.get_data()
    await state.set_state(BookingFSM.confirm)
    await message.answer(
        f"📋 <b>Проверьте данные перед подтверждением:</b>\n\n"
        f"👤 Имя: <b>{data['name']}</b>\n"
        f"📞 Телефон: <b>{phone}</b>\n"
        f"📆 Дата: <b>{fmt_date(data['date'])}</b>\n"
        f"🕐 Время: <b>{data['time']}</b>\n\n"
        f"Всё верно?",
        parse_mode="HTML",
        reply_markup=confirm_kb()
    )


@router.callback_query(F.data == "confirm_booking", BookingFSM.confirm)
async def confirm_booking(callback: CallbackQuery, state: FSMContext):
    data = await state.get_data()
    user = callback.from_user
    job_id = f"reminder_{user.id}_{data['date']}_{data['time']}"

    booked = await db.book_slot(
        user_id=user.id,
        username=user.username or "",
        name=data["name"],
        phone=data["phone"],
        date=data["date"],
        time=data["time"],
        job_id=job_id
    )

    if not booked:
        await state.clear()
        await callback.message.edit_text(
            f"😔 <b>Этот слот уже занят.</b>\n\n"
            f"Пожалуйста, выберите другое время.",
            parse_mode="HTML",
            reply_markup=main_menu_kb()
        )
        await callback.answer()
        return

    scheduled = schedule_reminder(callback.bot, user.id, data["date"], data["time"], job_id)
    await state.clear()

    await callback.message.edit_text(
        f"🎉 <b>Запись подтверждена!</b>\n\n"
        f"📆 Дата: <b>{fmt_date(data['date'])}</b>\n"
        f"🕐 Время: <b>{data['time']}</b>\n\n"
        f"{'⏰ Напоминание придёт за 24 часа до визита.' if scheduled else ''}\n\n"
        f"Ждём вас! 💅",
        parse_mode="HTML",
        reply_markup=main_menu_kb()
    )

    from config import ADMIN_IDS
    for admin_id in ADMIN_IDS:
        try:
            await callback.bot.send_message(
                admin_id,
                f"📬 <b>Новая запись!</b>\n\n"
                f"👤 {data['name']}\n"
                f"📞 {data['phone']}\n"
                f"🆔 @{user.username or user.id}\n"
                f"📆 {fmt_date(data['date'])} в {data['time']}",
                parse_mode="HTML"
            )
        except Exception as e:
            logger.error(f"Не удалось уведомить админа {admin_id}: {e}")

    await callback.answer()


@router.callback_query(F.data == "cancel_booking_flow")
async def cancel_booking_flow(callback: CallbackQuery, state: FSMContext):
    await state.clear()
    await callback.message.edit_text(
        "❌ Запись отменена. Возвращаю в главное меню.",
        reply_markup=main_menu_kb()
    )
    await callback.answer()


# ─── Отмена записи ───────────────────────────────────────────────────────────

@router.callback_query(F.data == "cancel_booking")
async def cancel_booking_start(callback: CallbackQuery):
    booking = await db.get_user_booking(callback.from_user.id)
    if not booking:
        await callback.message.edit_text(
            "ℹ️ <b>У вас нет активных записей.</b>",
            parse_mode="HTML",
            reply_markup=main_menu_kb()
        )
        await callback.answer()
        return
    await callback.message.edit_text(
        f"❓ <b>Отменить запись?</b>\n\n"
        f"📆 {fmt_date(booking['date'])} в 🕐 {booking['time']}",
        parse_mode="HTML",
        reply_markup=cancel_confirm_kb()
    )
    await callback.answer()


@router.callback_query(F.data == "confirm_cancel")
async def confirm_cancel(callback: CallbackQuery):
    booking = await db.cancel_booking_by_user(callback.from_user.id)
    if not booking:
        await callback.message.edit_text("ℹ️ Запись не найдена.", reply_markup=main_menu_kb())
        await callback.answer()
        return

    if booking.get("reminder_job_id"):
        from utils.scheduler import cancel_reminder
        cancel_reminder(booking["reminder_job_id"])

    await callback.message.edit_text(
        f"✅ <b>Запись отменена.</b>\n\n"
        f"Слот {fmt_date(booking['date'])} в {booking['time']} снова свободен.",
        parse_mode="HTML",
        reply_markup=main_menu_kb()
    )
    await callback.answer()

    from config import ADMIN_IDS
    for admin_id in ADMIN_IDS:
        try:
            await callback.bot.send_message(
                admin_id,
                f"❌ <b>Клиент отменил запись</b>\n\n"
                f"👤 {booking['name']} ({booking['phone']})\n"
                f"📆 {fmt_date(booking['date'])} в {booking['time']}",
                parse_mode="HTML"
            )
        except Exception as e:
            logger.error(f"Не удалось уведомить админа {admin_id}: {e}")


# ─── Catch-all ────────────────────────────────────────────────────────────────

@router.message()
async def fallback_handler(message: Message, state: FSMContext):
    current_state = await state.get_state()
    if current_state:
        await state.clear()
    await message.answer(
        "👋 Не совсем понимаю. Давайте начнём сначала!\n\n"
        "Выберите действие:",
        reply_markup=main_menu_kb()
    )
