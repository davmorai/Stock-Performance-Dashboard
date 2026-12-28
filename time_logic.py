from datetime import date, datetime
from functools import cache
from zoneinfo import ZoneInfo

import exchange_calendars as xcals
import pandas as pd

from config import EXCHANGES, LOCAL_TIMEZONE


def get_now(tz: str = LOCAL_TIMEZONE) -> datetime:
    """Current time in the given time zone. Call on every rerun, never at import time."""
    return datetime.now(ZoneInfo(tz))


def get_greeting(now: datetime) -> str:
    """Greeting for the time of day: morning 05–11, afternoon 11–18, evening otherwise."""
    if 5 <= now.hour < 11:
        return "Good morning"
    if 11 <= now.hour < 18:
        return "Good afternoon"
    return "Good evening"


@cache
def _get_calendar(code: str) -> xcals.ExchangeCalendar:
    """Building a calendar is slow, so each one is created only once per process."""
    return xcals.get_calendar(code)


def _to_minute(now: datetime) -> pd.Timestamp:
    """Calendars work with UTC timestamps at minute precision."""
    return pd.Timestamp(now).tz_convert("UTC").floor("min")


def _in_bounds(calendar: xcals.ExchangeCalendar, minute: pd.Timestamp) -> bool:
    """Calendars cover roughly the last 20 years up to one year ahead."""
    return calendar.first_minute <= minute <= calendar.last_minute


def is_market_open(exchange: str, now: datetime) -> bool:
    """True if the exchange is trading at `now` (respects holidays, early closes, lunch breaks)."""
    calendar = _get_calendar(EXCHANGES[exchange])
    minute = _to_minute(now)
    if not _in_bounds(calendar, minute):
        return False
    return bool(calendar.is_open_on_minute(minute))


def get_next_change(exchange: str, now: datetime) -> datetime | None:
    """Next close if the exchange is open, otherwise next open, in the time zone of `now`.

    Returns None for exchanges without a calendar (Crypto) or outside the calendar range.
    """
    if exchange not in EXCHANGES:
        return None
    calendar = _get_calendar(EXCHANGES[exchange])
    minute = _to_minute(now)
    if not _in_bounds(calendar, minute):
        return None
    try:
        if calendar.is_open_on_minute(minute):
            change = calendar.next_close(minute)
        else:
            change = calendar.next_open(minute)
    except ValueError:  # next session lies beyond the calendar range
        return None
    return change.tz_convert(now.tzinfo).to_pydatetime()


def get_market_status(now: datetime) -> dict[str, bool]:
    """Open (True) or closed (False) per exchange at the given time."""
    status = {exchange: is_market_open(exchange, now) for exchange in EXCHANGES}
    status["Crypto"] = True  # Crypto trades 24/7
    return status


def last_completed_session(now: datetime, exchange: str = "NYSE") -> date:
    """Date of the last trading day whose session had already closed at `now`."""
    calendar = _get_calendar(EXCHANGES[exchange])
    last_close = calendar.previous_close(_to_minute(now))
    return calendar.minute_to_session(last_close, direction="previous").date()
