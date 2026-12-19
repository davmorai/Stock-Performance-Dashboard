from datetime import datetime
from zoneinfo import ZoneInfo

import pytest

import time_logic
from config import LOCAL_TIMEZONE
from time_logic import get_greeting, get_market_status, get_now

TZ = ZoneInfo(LOCAL_TIMEZONE)
WEDNESDAY = (2026, 12, 16)
SATURDAY = (2026, 12, 19)


def at(hour: int, minute: int = 0, day: tuple[int, int, int] = WEDNESDAY) -> datetime:
    return datetime(*day, hour, minute, tzinfo=TZ)


# --- get_now ----------------------------------------------------------------

def test_get_now_uses_configured_time_zone():
    assert get_now().tzinfo == ZoneInfo(LOCAL_TIMEZONE)


def test_get_now_accepts_other_time_zone():
    assert get_now("Asia/Tokyo").tzinfo == ZoneInfo("Asia/Tokyo")


def test_module_has_no_time_values_at_import():
    # Regression guard: values computed at import time freeze until the server restarts.
    for name in ("now", "greeting", "time_hhmm", "nyse_nasdaq", "lse", "tse", "dax_six", "crypto"):
        assert not hasattr(time_logic, name), name


# --- get_greeting -----------------------------------------------------------

@pytest.mark.parametrize(
    ("hour", "minute", "expected"),
    [
        (0, 0, "Good evening"),
        (4, 59, "Good evening"),
        (5, 0, "Good morning"),
        (10, 59, "Good morning"),
        (11, 0, "Good afternoon"),
        (17, 59, "Good afternoon"),
        (18, 0, "Good evening"),
        (23, 59, "Good evening"),
    ],
)
def test_get_greeting_boundaries(hour, minute, expected):
    assert get_greeting(at(hour, minute)) == expected


# --- get_market_status ------------------------------------------------------

def test_get_market_status_contains_all_exchanges():
    assert list(get_market_status(at(12))) == ["NYSE", "NASDAQ", "LSE", "TSE", "DAX", "SIX", "Crypto"]


def test_get_market_status_weekday_afternoon_us_and_europe_open():
    status = get_market_status(at(16))

    assert status["NYSE"] and status["NASDAQ"]
    assert status["DAX"] and status["SIX"] and status["LSE"]
    assert not status["TSE"]


def test_get_market_status_weekend_only_crypto_open():
    status = get_market_status(at(16, day=SATURDAY))

    assert status == {"NYSE": False, "NASDAQ": False, "LSE": False, "TSE": False,
                      "DAX": False, "SIX": False, "Crypto": True}


@pytest.mark.parametrize(
    ("hour", "minute", "is_open"),
    [(15, 29, False), (15, 30, True), (22, 0, True), (22, 1, False)],
)
def test_get_market_status_nyse_opening_and_closing_minute(hour, minute, is_open):
    assert get_market_status(at(hour, minute))["NYSE"] is is_open
