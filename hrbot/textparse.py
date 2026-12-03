"""Small text helpers shared by the rule-based parser: dates, amounts, names."""
import calendar
import re
from datetime import date, datetime, timedelta
from typing import Optional, Tuple

URDU_DIGITS = str.maketrans("۰۱۲۳۴۵۶۷۸۹٠١٢٣٤٥٦٧٨٩", "01234567890123456789")

MONTHS = {
    "january": 1, "february": 2, "march": 3, "april": 4, "may": 5, "june": 6, "july": 7,
    "august": 8, "september": 9, "october": 10, "november": 11, "december": 12,
    "jan": 1, "feb": 2, "mar": 3, "apr": 4, "jun": 6, "jul": 7, "aug": 8, "sep": 9, "sept": 9,
    "oct": 10, "nov": 11, "dec": 12,
    "جنوری": 1, "فروری": 2, "مارچ": 3, "اپریل": 4, "مئی": 5, "جون": 6, "جولائی": 7,
    "اگست": 8, "ستمبر": 9, "اکتوبر": 10, "نومبر": 11, "دسمبر": 12,
}
# Month names that are safe to treat as a month on their own ("April mein ...").
FULL_MONTHS = {k: v for k, v in MONTHS.items() if len(k) > 4 or not k.isascii()}
FULL_MONTHS.update({"june": 6, "july": 7})
_MONTH_ALT = "|".join(sorted(MONTHS, key=len, reverse=True))

DAY_MONTH_RE = re.compile(rf"(?<!\w)(\d{{1,2}})(?:st|nd|rd|th)?\s*(?:of\s+)?({_MONTH_ALT})(?!\w)(?:,?\s*(\d{{4}}))?", re.I)
MONTH_DAY_RE = re.compile(rf"(?<!\w)({_MONTH_ALT})\s+(\d{{1,2}})(?:st|nd|rd|th)?(?!\w)(?:,?\s*(\d{{4}}))?", re.I)
NUMERIC_DATE_RE = re.compile(r"(?<![\d/])(\d{1,2})[/-](\d{1,2})(?:[/-](\d{2,4}))?(?![\d/])")
ISO_DATE_RE = re.compile(r"(?<!\d)(\d{4})-(\d{1,2})-(\d{1,2})(?!\d)")


def clean(text: str) -> str:
    text = (text or "").translate(URDU_DIGITS)
    return text.replace("؟", "?").replace("،", ",").replace("۔", ".")


def month_name(m: int) -> str:
    return calendar.month_name[m]


def find_date(text: str) -> Optional[Tuple[int, int, Optional[int], int]]:
    """First day+month mention. Returns (day, month, year or None, start_pos)."""
    best = None
    for m in DAY_MONTH_RE.finditer(text):
        day, mon, year = int(m.group(1)), MONTHS[m.group(2).lower()], m.group(3)
        if 1 <= day <= 31:
            best = (day, mon, int(year) if year else None, m.start())
            break
    for m in MONTH_DAY_RE.finditer(text):
        day, mon, year = int(m.group(2)), MONTHS[m.group(1).lower()], m.group(3)
        if 1 <= day <= 31 and (best is None or m.start() < best[3]):
            best = (day, mon, int(year) if year else None, m.start())
            break
    if best is None:
        m = NUMERIC_DATE_RE.search(text)
        if m and 1 <= int(m.group(1)) <= 31 and 1 <= int(m.group(2)) <= 12:
            year = m.group(3)
            if year and len(year) == 2:
                year = "20" + year
            best = (int(m.group(1)), int(m.group(2)), int(year) if year else None, m.start())
    return best


def format_day_month(day: int, month: int, year: Optional[int] = None) -> str:
    out = f"{day} {month_name(month)}"
    return f"{out} {year}" if year else out


def parse_any_date(value: str) -> Optional[date]:
    """Parse a date stored in the sheet (ISO, '12 April', '12/4/2026', ...)."""
    value = clean(str(value or "")).strip()
    if not value:
        return None
    m = ISO_DATE_RE.search(value)
    if m:
        try:
            return date(int(m.group(1)), int(m.group(2)), int(m.group(3)))
        except ValueError:
            return None
    for fmt in ("%d/%m/%Y", "%m/%d/%Y", "%d-%m-%Y", "%d.%m.%Y"):
        try:
            return datetime.strptime(value.split()[0], fmt).date()
        except ValueError:
            pass
    found = find_date(value)
    if found:
        day, mon, year, _ = found
        try:
            return date(year or date.today().year, mon, day)
        except ValueError:
            return None
    return None


def month_range(month: int, today: date, year: Optional[int] = None) -> Tuple[date, date]:
    if year is None:
        year = today.year if month <= today.month else today.year - 1
    last = calendar.monthrange(year, month)[1]
    return date(year, month, 1), date(year, month, last)


AMOUNT_RE = r"(\d[\d,]*(?:\.\d+)?)\s*(k|hazar|hazaar|hazzar|thousand|ہزار|lakh|lac|لاکھ|%|percent|fisad|فیصد)?(?!\w)"


def parse_amount(number: str, unit: Optional[str]) -> str:
    """'50', 'k' -> '50000'; '20', '%' -> '20%'."""
    unit = (unit or "").lower()
    if unit in ("%", "percent", "fisad", "فیصد"):
        return f"{number.replace(',', '')}%"
    try:
        value = float(number.replace(",", ""))
    except ValueError:
        return number
    if unit in ("k", "hazar", "hazaar", "hazzar", "thousand", "ہزار"):
        value *= 1000
    elif unit in ("lakh", "lac", "لاکھ"):
        value *= 100000
    return str(int(value)) if value == int(value) else str(value)


def to_number(value) -> Optional[float]:
    text = clean(str(value or "")).lower().replace("pkr", "").replace("rs", "").strip()
    m = re.match(AMOUNT_RE, text)
    if not m or m.group(2) in ("%", "percent", "fisad", "فیصد"):
        return None
    try:
        return float(parse_amount(m.group(1), m.group(2)))
    except ValueError:
        return None


def fmt_number(value: float) -> str:
    return f"{int(value):,}" if value == int(value) else f"{value:,.2f}"


def week_start(today: date) -> date:
    return today - timedelta(days=today.weekday())
