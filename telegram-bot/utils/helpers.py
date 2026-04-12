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
