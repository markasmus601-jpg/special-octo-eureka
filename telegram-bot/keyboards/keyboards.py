from aiogram.types import InlineKeyboardMarkup, InlineKeyboardButton
from aiogram.utils.keyboard import InlineKeyboardBuilder
from utils.helpers import fmt_date


# ─── Главное меню ────────────────────────────────────────────────────────────

def main_menu_kb():
    builder = InlineKeyboardBuilder()
    builder.row(InlineKeyboardButton(text="📅 Записаться на маникюр", callback_data="book"))
    builder.row(
        InlineKeyboardButton(text="💅 Прайс-лист", callback_data="prices"),
        InlineKeyboardButton(text="🖼 Портфолио", callback_data="portfolio"),
    )
    builder.row(InlineKeyboardButton(text="❌ Отменить мою запись", callback_data="cancel_booking"))
    return builder.as_markup()


# ─── Выбор даты / времени ────────────────────────────────────────────────────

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
    builder.row(InlineKeyboardButton(text="◀️ Назад к датам", callback_data="book"))
    return builder.as_markup()


def confirm_kb():
    builder = InlineKeyboardBuilder()
    builder.row(
        InlineKeyboardButton(text="✅ Подтвердить запись", callback_data="confirm_booking"),
    )
    builder.row(InlineKeyboardButton(text="❌ Отмена", callback_data="main_menu"))
    return builder.as_markup()


def cancel_confirm_kb():
    builder = InlineKeyboardBuilder()
    builder.row(InlineKeyboardButton(text="✅ Да, отменить запись", callback_data="confirm_cancel"))
    builder.row(InlineKeyboardButton(text="◀️ Нет, вернуться", callback_data="main_menu"))
    return builder.as_markup()


# ─── Админ-панель ────────────────────────────────────────────────────────────

def admin_menu_kb():
    builder = InlineKeyboardBuilder()
    # Расписание
    builder.row(InlineKeyboardButton(text="━━━ 📅 РАСПИСАНИЕ ━━━", callback_data="noop"))
    builder.row(
        InlineKeyboardButton(text="➕ Добавить день", callback_data="admin_add_day"),
        InlineKeyboardButton(text="🕐 Добавить слоты", callback_data="admin_add_slot"),
    )
    builder.row(
        InlineKeyboardButton(text="🗑 Удалить слот", callback_data="admin_del_slot"),
        InlineKeyboardButton(text="🚫 Закрыть день", callback_data="admin_close_day"),
    )
    # Записи клиентов
    builder.row(InlineKeyboardButton(text="━━━ 📋 ЗАПИСИ ━━━", callback_data="noop"))
    builder.row(InlineKeyboardButton(text="📋 Посмотреть записи на дату", callback_data="admin_view_bookings"))
    builder.row(InlineKeyboardButton(text="❌ Отменить запись клиента", callback_data="admin_cancel_booking"))
    # Контент
    builder.row(InlineKeyboardButton(text="━━━ 🎨 КОНТЕНТ ━━━", callback_data="noop"))
    builder.row(
        InlineKeyboardButton(text="💰 Прайс-лист", callback_data="admin_prices"),
        InlineKeyboardButton(text="📸 Портфолио", callback_data="admin_photos"),
    )
    return builder.as_markup()


def admin_bookings_kb(bookings: list):
    builder = InlineKeyboardBuilder()
    for b in bookings:
        builder.row(InlineKeyboardButton(
            text=f"❌ {b['name']} — {b['time']}",
            callback_data=f"admin_cancel_{b['id']}"
        ))
    builder.row(InlineKeyboardButton(text="◀️ Назад в меню", callback_data="admin"))
    return builder.as_markup()


# ─── Управление прайсом ──────────────────────────────────────────────────────

def admin_prices_kb(prices: list):
    builder = InlineKeyboardBuilder()
    if prices:
        for p in prices:
            builder.row(InlineKeyboardButton(
                text=f"🗑 {p['name']} — {p['price']}₽",
                callback_data=f"del_price_{p['id']}"
            ))
    builder.row(InlineKeyboardButton(text="➕ Добавить услугу", callback_data="add_price"))
    builder.row(InlineKeyboardButton(text="◀️ Назад в меню", callback_data="admin"))
    return builder.as_markup()


# ─── Управление фото ─────────────────────────────────────────────────────────

def admin_photos_kb(photos: list):
    builder = InlineKeyboardBuilder()
    if photos:
        for i, p in enumerate(photos, 1):
            caption = p.get("caption") or f"Фото {i}"
            builder.row(InlineKeyboardButton(
                text=f"🗑 {caption}",
                callback_data=f"del_photo_{p['id']}"
            ))
    builder.row(InlineKeyboardButton(text="📸 Добавить фото", callback_data="add_photo"))
    builder.row(InlineKeyboardButton(text="◀️ Назад в меню", callback_data="admin"))
    return builder.as_markup()


# ─── Портфолио ───────────────────────────────────────────────────────────────

def portfolio_link_kb():
    builder = InlineKeyboardBuilder()
    builder.row(InlineKeyboardButton(
        text="🖼 Смотреть портфолио в Pinterest",
        url="https://ru.pinterest.com/crystalwithluv/_created/"
    ))
    builder.row(InlineKeyboardButton(text="🏠 Главное меню", callback_data="main_menu"))
    return builder.as_markup()


def portfolio_back_kb():
    builder = InlineKeyboardBuilder()
    builder.row(InlineKeyboardButton(text="🏠 Главное меню", callback_data="main_menu"))
    return builder.as_markup()
