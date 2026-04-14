def fmt_date(date_str: str) -> str:
    """Конвертирует ГГГГ-ММ-ДД → ДД.ММ.ГГГГ для отображения"""
    try:
        y, m, d = date_str.split("-")
        return f"{d}.{m}.{y}"
    except Exception:
        return date_str


def parse_date(date_str: str) -> str:
    """Конвертирует ДД.ММ.ГГГГ → ГГГГ-ММ-ДД для хранения в БД"""
    try:
        date_str = date_str.strip().replace("/", ".").replace("-", ".")
        parts = date_str.split(".")
        if len(parts) == 3:
            d, m, y = parts
            return f"{y}-{m.zfill(2)}-{d.zfill(2)}"
        return date_str
    except Exception:
        return date_str


def is_valid_date(date_str: str) -> bool:
    """Проверяет что строка является корректной датой в формате ДД.ММ.ГГГГ"""
    from datetime import datetime
    try:
        date_str = date_str.strip().replace("/", ".").replace("-", ".")
        datetime.strptime(date_str, "%d.%m.%Y")
        return True
    except Exception:
        return False


def is_valid_time(time_str: str) -> bool:
    """Проверяет что строка является корректным временем в формате ЧЧ:ММ"""
    from datetime import datetime
    try:
        datetime.strptime(time_str.strip(), "%H:%M")
        return True
    except Exception:
        return False
