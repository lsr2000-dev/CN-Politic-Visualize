"""Inclusive valid time shared by the five temporal readers and the importer."""
from calendar import monthrange
from datetime import date

from .membership import END, START


def iso(value):
    if not isinstance(value, str) or date.fromisoformat(value).isoformat() != value:
        raise ValueError(f"invalid date {value}")
    return value


def bounds(value, precision=None):
    """Expand ONE uncertain date, not the lifetime of an entity."""
    if precision not in (None, "day", "month", "year"):
        raise ValueError(f"invalid precision {precision}")
    if value is None:
        return None, None
    day = date.fromisoformat(iso(value))
    if precision == "month":
        return (day.replace(day=1).isoformat(),
                day.replace(day=monthrange(day.year, day.month)[1]).isoformat())
    if precision == "year":
        return f"{day.year:04}-01-01", f"{day.year:04}-12-31"
    return value, value


def interval(row):
    first, latest = bounds(row.get("start_date"), row.get("start_precision"))
    earliest, last = bounds(row.get("end_date"), row.get("end_precision"))
    end_state = row.get("end_state", "bounded" if last else "open")
    if end_state not in ("bounded", "unknown", "open") or (end_state == "bounded") != bool(last):
        raise ValueError("inconsistent end_date and end_state")
    if first and last and first > last:
        raise ValueError("reversed period")
    return first, latest, earliest, last, end_state


def overlap(row, start=START, end=END):
    """Possible overlap. A missing bound cannot rule out an intersection."""
    if iso(start) > iso(end):
        raise ValueError("reversed query window")
    first, _, _, last, _ = interval(row)
    return (first is None or first <= end) and (last is None or last >= start)


def state(row, day):
    iso(day)
    first, latest, earliest, last, end_state = interval(row)
    if first and day < first:
        return "future"
    if last and day > last:
        return "ended"
    if latest and latest <= day and (end_state == "open" or (earliest and day <= earliest)):
        return "active"
    return "uncertain"


def effective(value, day):
    return value is not None and iso(value) <= iso(day)
