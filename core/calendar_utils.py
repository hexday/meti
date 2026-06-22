"""
MeTi Calendar v2.5
===================
Dual calendar: Miladi (Gregorian) + Shahanshahi (Imperial Iranian).

Shahanshahi year = Gregorian year + 559
2026 Miladi = 2585 Shahanshahi

No Shamsi/Jalali.
"""

import re
from datetime import datetime, date, timedelta, timezone
from typing import Optional

IRAN_TZ = timezone(timedelta(hours=3, minutes=30))
SHAHANSHAHI_OFFSET = 559  # Gregorian + 559 = Shahanshahi

MILADI_MONTHS_FA = [
    "", "ژانویه", "فوریه", "مارس", "آوریل", "مه", "ژوئن",
    "ژوئیه", "اوت", "سپتامبر", "اکتبر", "نوامبر", "دسامبر",
]
MILADI_MONTHS_EN = [
    "", "January", "February", "March", "April", "May", "June",
    "July", "August", "September", "October", "November", "December",
]
MILADI_MONTHS_RU = [
    "", "Январь", "Февраль", "Март", "Апрель", "Май", "Июнь",
    "Июль", "Август", "Сентябрь", "Октябрь", "Ноябрь", "Декабрь",
]
MILADI_MONTHS_AR = [
    "", "يناير", "فبراير", "مارس", "أبريل", "مايو", "يونيو",
    "يوليو", "أغسطس", "سبتمبر", "أكتوبر", "نوفمبر", "ديسمبر",
]

_FA_DIGITS = str.maketrans("0123456789", "۰۱۲۳۴۵۶۷۸۹")
_EN_DIGITS = str.maketrans("۰۱۲۳۴۵۶۷۸۹٠١٢٣٤٥٦٧٨٩", "01234567890123456789")


def to_persian_digits(text: str) -> str:
    return str(text).translate(_FA_DIGITS)

def to_english_digits(text: str) -> str:
    return str(text).translate(_EN_DIGITS)

def now_iran() -> datetime:
    return datetime.now(IRAN_TZ)

def miladi_to_shahanshahi(year: int) -> int:
    return year + SHAHANSHAHI_OFFSET

def shahanshahi_to_miladi(sy: int) -> int:
    return sy - SHAHANSHAHI_OFFSET


def format_date_dual(dt: date, lang: str = "fa") -> str:
    """Format date in Miladi + Shahanshahi."""
    sy = miladi_to_shahanshahi(dt.year)
    iso = dt.strftime("%Y-%m-%d")
    m = dt.month

    if lang == "fa":
        return f"📅 {to_persian_digits(dt.day)} {MILADI_MONTHS_FA[m]} {to_persian_digits(dt.year)} | {to_persian_digits(sy)} شاهنشاهی"
    elif lang == "en":
        return f"📅 {MILADI_MONTHS_EN[m]} {dt.day}, {dt.year} | {sy} Imperial"
    elif lang == "ru":
        return f"📅 {dt.day} {MILADI_MONTHS_RU[m]} {dt.year} | {sy} Имперский"
    elif lang == "ar":
        return f"📅 {dt.day} {MILADI_MONTHS_AR[m]} {dt.year} | {sy} شاهنشاهي"
    return f"📅 {iso} | {sy} Shahanshahi"


def format_datetime_iran(dt: datetime, lang: str = "fa") -> str:
    """Format datetime with Iran TZ."""
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    iran = dt.astimezone(IRAN_TZ)
    sy = miladi_to_shahanshahi(iran.year)
    t = iran.strftime("%H:%M")
    m = iran.month

    if lang == "fa":
        return f"{to_persian_digits(iran.day)} {MILADI_MONTHS_FA[m]} {to_persian_digits(iran.year)} ساعت {to_persian_digits(t)}"
    elif lang == "en":
        return f"{MILADI_MONTHS_EN[m]} {iran.day}, {iran.year} at {t}"
    elif lang == "ru":
        return f"{iran.day} {MILADI_MONTHS_RU[m]} {iran.year} в {t}"
    elif lang == "ar":
        return f"{iran.day} {MILADI_MONTHS_AR[m]} {iran.year} الساعة {t}"
    return f"{iran.strftime('%Y-%m-%d')} {t}"


def parse_shahanshahi_year(text: str) -> Optional[int]:
    """Extract Shahanshahi year from text and convert to Miladi."""
    text = to_english_digits(text)
    m = re.search(r'25\d{2}', text)
    if m:
        sy = int(m.group())
        if 2500 <= sy <= 2700:
            return shahanshahi_to_miladi(sy)
    return None
