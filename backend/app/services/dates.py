"""Deterministic date helpers. All deadline statuses are computed here, in plain code."""
import re
from datetime import date, timedelta

MONTH_NAMES = [
    "January", "February", "March", "April", "May", "June",
    "July", "August", "September", "October", "November", "December",
]
_MONTHS = {name.lower(): i for i, name in enumerate(MONTH_NAMES, start=1)}
_MONTH_ALT = "|".join(MONTH_NAMES)

DATE_PATTERN = (
    r"(?:\d{1,2}(?:st|nd|rd|th)?\s+(?:%s)\s+\d{4}|(?:%s)\s+\d{1,2},?\s+\d{4}|\d{4}-\d{2}-\d{2})"
    % (_MONTH_ALT, _MONTH_ALT)
)


def parse_date(text):
    """Parse the date formats found in contracts. Returns datetime.date or None."""
    if not text:
        return None
    if isinstance(text, date):
        return text
    t = str(text).strip()
    m = re.search(r"(\d{4})-(\d{2})-(\d{2})", t)
    if m:
        try:
            return date(int(m.group(1)), int(m.group(2)), int(m.group(3)))
        except ValueError:
            return None
    m = re.search(r"(\d{1,2})(?:st|nd|rd|th)?\s+(" + _MONTH_ALT + r")\s+(\d{4})", t, re.I)
    if m:
        return _mk(int(m.group(3)), m.group(2), int(m.group(1)))
    m = re.search(r"(" + _MONTH_ALT + r")\s+(\d{1,2}),?\s+(\d{4})", t, re.I)
    if m:
        return _mk(int(m.group(3)), m.group(1), int(m.group(2)))
    return None


def _mk(year, month_name, day):
    try:
        return date(year, _MONTHS[month_name.lower()], day)
    except (ValueError, KeyError):
        return None


def to_iso(d):
    return d.isoformat() if d else None


def format_date(value):
    """ISO string or date -> '1 March 2026'. Returns '' for empty input."""
    d = parse_date(value) if not isinstance(value, date) else value
    if not d:
        return ""
    return f"{d.day} {MONTH_NAMES[d.month - 1]} {d.year}"


def date_status(iso_date, today=None):
    """Compute status from a date: Overdue / Due soon / Upcoming. Returns (status, days_until)."""
    d = parse_date(iso_date)
    if not d:
        return None, None
    today = today or date.today()
    days = (d - today).days
    if days < 0:
        return "Overdue", days
    if days <= 30:
        return "Due soon", days
    return "Upcoming", days


def add_days(iso_date, days):
    d = parse_date(iso_date)
    if not d or days is None:
        return None
    return (d + timedelta(days=int(days))).isoformat()
