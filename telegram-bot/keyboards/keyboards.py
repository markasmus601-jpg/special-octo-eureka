from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton
from aiogram.utils.keyboard import InlineKeyboardBuilder
from utils.helpers import fmt_date


def main_menu_kb():
    builder = InlineKeyboardBuilder()
    builder.row(InlineKeyboardButton(text="📅 Записаться", callback_data="book"))
    builder.row(InlineKeyboardButton(text="❌ Отменить запись", callback_data="cancel_booking"))
    builder.row(InlineKeyboardButton(text="💅 Прайс", callback_data="prices"))
    builder.row(InlineKeyboardButton(text="🖼 Портфолио", callback_data="portfolio"))
    return builder.as_markup()


def dates_kb(dates: list):
    builder = InlineKeyboardBuilder()
    for date in dates:
        builder.row(InlineKeyboardButton(
            text=f"📆 {fmt_date(date)}",
            callback_data=f"date_{date}"
        ))
    builder.row(InlineKeyboardButton(text="🏠 Главное меню", callback_data="main_menu"))
    return builder.as_markup()


def times_kb(date: str, times: list):
    builder = InlineKeyboardBuilder()
    for time in times:
        builder.row(InlineKeyboardButton(text=f"🕐 {time}", callback_data=f"time_{date}_{time}"))
    builder.row(InlineKeyboardButton(text="◀️ Назад", callback_data="book"))
    return builder.as_markup()


def confirm_kb():
    builder = InlineKeyboardBuilder()
    builder.row(InlineKeyboardButton(text="✅ Подтвердить", callback_data="confirm_booking"))
    builder.row(InlineKeyboardButton(text="❌ Отмена", callback_data="main_menu"))
    return builder.as_markup()


def cancel_confirm_kb():
    builder = InlineKeyboardBuilder()
    builder.row(InlineKeyboardButton(text="✅ Да, отменить", callback_data="confirm_cancel"))
    builder.row(InlineKeyboardButton(text="🏠 Нет, назад", callback_data="main_menu"))
    return builder.as_markup()


def admin_menu_kb():
    builder = InlineKeyboardBuilder()
    builder.row(InlineKeyboardButton(text="➕ Добавить рабочий день", callback_data="admin_add_day"))
    builder.row(InlineKeyboardButton(text="🕐 Добавить слот к дате", callback_data="admin_add_slot"))
    builder.row(InlineKeyboardButton(text="🗑 Удалить слот", callback_data="admin_del_slot"))
    builder.row(InlineKeyboardButton(text="🚫 Закрыть день", callback_data="admin_close_day"))
    builder.row(InlineKeyboardButton(text="📋 Записи на дату", callback_data="admin_view_bookings"))
    builder.row(InlineKeyboardButton(text="❌ Отменить запись клиента", callback_data="admin_cancel_booking"))
    return builder.as_markup()


def admin_bookings_kb(bookings: list):
    builder = InlineKeyboardBuilder()
    for b in bookings:
        builder.row(InlineKeyboardButton(
            text=f"❌ {b['name']} — {b['time']}",
            callback_data=f"admin_cancel_{b['id']}"
        ))
    builder.row(InlineKeyboardButton(text="◀️ Назад", callback_data="admin"))
    return builder.as_markup()


def portfolio_kb():
    builder = InlineKeyboardBuilder()
    builder.row(InlineKeyboardButton(
        text="🖼 Смотреть портфолио",
        url="https://ru.pinterest.com/crystalwithluv/_created/"
    ))
    builder.row(InlineKeyboardButton(text="🏠 Главное меню", callback_data="main_menu"))
    return builder.as_markup()
