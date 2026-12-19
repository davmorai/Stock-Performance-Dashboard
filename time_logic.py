from datetime import datetime
from zoneinfo import ZoneInfo

from config import LOCAL_TIMEZONE

# Simplified trading hours in local time (weekdays only), as "HH:MM" strings.
# To be replaced by exchange calendars (time zones, lunch breaks, holidays) in a later issue.
_TRADING_HOURS = {
    "NYSE":   ("15:30", "22:00"),
    "NASDAQ": ("15:30", "22:00"),
    "LSE":    ("09:30", "17:30"),
    "TSE":    ("02:00", "08:00"),
    "DAX":    ("09:00", "17:30"),
    "SIX":    ("09:00", "17:30"),
}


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


def get_market_status(now: datetime) -> dict[str, bool]:
    """Open (True) or closed (False) per exchange at the given time."""
    is_weekday = now.weekday() < 5  # 0 = Monday, 6 = Sunday
    time_hhmm = now.strftime("%H:%M")

    status = {
        exchange: is_weekday and opens <= time_hhmm <= closes
        for exchange, (opens, closes) in _TRADING_HOURS.items()
    }
    status["Crypto"] = True  # Crypto trades 24/7
    return status
