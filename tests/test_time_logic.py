from datetime import date, datetime
from zoneinfo import ZoneInfo

import pytest

import time_logic
from config import LOCAL_TIMEZONE
from time_logic import (
    get_greeting,
    get_market_status,
    get_next_change,
    get_now,
    is_market_open,
    last_completed_session,
)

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


# --- is_market_open ---------------------------------------------------------
# Market tests use explicit time zones, so they do not depend on LOCAL_TIMEZONE.

BERLIN = ZoneInfo("Europe/Berlin")
TOKYO = ZoneInfo("Asia/Tokyo")


def berlin(year, month, day, hour, minute=0) -> datetime:
    return datetime(year, month, day, hour, minute, tzinfo=BERLIN)


@pytest.mark.parametrize(
    ("exchange", "now", "expected"),
    [
        # Regular sessions (Wednesday)
        pytest.param("NYSE", berlin(2026, 12, 16, 15, 29), False, id="nyse_before_open"),
        pytest.param("NYSE", berlin(2026, 12, 16, 15, 30), True, id="nyse_open_minute"),
        pytest.param("NYSE", berlin(2026, 12, 16, 21, 59), True, id="nyse_last_minute"),
        pytest.param("NYSE", berlin(2026, 12, 16, 22, 0), False, id="nyse_closed_at_close"),
        pytest.param("LSE", berlin(2026, 12, 16, 9, 0), True, id="lse_opens_0800_london"),
        pytest.param("DAX", berlin(2026, 12, 16, 9, 0), True, id="xetra_open"),
        pytest.param("SIX", berlin(2026, 12, 16, 17, 0), True, id="six_open"),
        # Tokyo lunch break
        pytest.param("TSE", datetime(2026, 12, 16, 10, 0, tzinfo=TOKYO), True, id="tse_morning_session"),
        pytest.param("TSE", datetime(2026, 12, 16, 12, 0, tzinfo=TOKYO), False, id="tse_lunch_break"),
        pytest.param("TSE", datetime(2026, 12, 16, 15, 29, tzinfo=TOKYO), True, id="tse_last_minute"),
        pytest.param("TSE", datetime(2026, 12, 16, 15, 30, tzinfo=TOKYO), False, id="tse_closed_at_close"),
        # US already on summer time, Europe not yet: NYSE opens at 14:30 Berlin time
        pytest.param("NYSE", berlin(2026, 3, 11, 14, 45), True, id="nyse_dst_gap_open_earlier"),
        pytest.param("NYSE", berlin(2026, 3, 11, 21, 30), False, id="nyse_dst_gap_closed_earlier"),
        # Holidays and early closes
        pytest.param("NYSE", berlin(2026, 12, 25, 16, 0), False, id="nyse_christmas"),
        pytest.param("DAX", berlin(2026, 12, 24, 10, 0), False, id="xetra_christmas_eve"),
        pytest.param("SIX", berlin(2026, 12, 24, 10, 0), False, id="six_christmas_eve"),
        pytest.param("NYSE", berlin(2026, 11, 27, 18, 59), True, id="nyse_black_friday_before_early_close"),
        pytest.param("NYSE", berlin(2026, 11, 27, 19, 30), False, id="nyse_black_friday_after_early_close"),
        # Weekend
        pytest.param("NYSE", berlin(2026, 12, 19, 16, 0), False, id="nyse_saturday"),
    ],
)
def test_is_market_open(exchange, now, expected):
    assert is_market_open(exchange, now) is expected


def test_is_market_open_outside_calendar_range_is_closed():
    assert is_market_open("NYSE", berlin(2100, 1, 6, 16, 0)) is False


# --- get_market_status ------------------------------------------------------


def test_get_market_status_contains_all_exchanges():
    assert list(get_market_status(at(12))) == ["NYSE", "NASDAQ", "LSE", "TSE", "DAX", "SIX", "Crypto"]


def test_get_market_status_weekday_afternoon_us_and_europe_open():
    status = get_market_status(berlin(2026, 12, 16, 16, 0))

    assert status["NYSE"] and status["NASDAQ"]
    assert status["DAX"] and status["SIX"] and status["LSE"]
    assert not status["TSE"]


def test_get_market_status_weekend_only_crypto_open():
    status = get_market_status(berlin(2026, 12, 19, 16, 0))

    assert status == {
        "NYSE": False,
        "NASDAQ": False,
        "LSE": False,
        "TSE": False,
        "DAX": False,
        "SIX": False,
        "Crypto": True,
    }


# --- get_next_change --------------------------------------------------------


def test_get_next_change_open_market_returns_next_close():
    assert get_next_change("NYSE", berlin(2026, 12, 16, 16, 0)) == berlin(2026, 12, 16, 22, 0)


def test_get_next_change_weekend_returns_monday_open():
    assert get_next_change("NYSE", berlin(2026, 12, 19, 16, 0)) == berlin(2026, 12, 21, 15, 30)


def test_get_next_change_is_in_time_zone_of_now():
    result = get_next_change("NYSE", datetime(2026, 12, 16, 10, 0, tzinfo=TOKYO))

    assert result.tzinfo == TOKYO


def test_get_next_change_crypto_has_none():
    assert get_next_change("Crypto", berlin(2026, 12, 16, 16, 0)) is None


# --- last_completed_session ---------------------------------------------------


@pytest.mark.parametrize(
    ("now", "expected"),
    [
        pytest.param(berlin(2026, 12, 16, 16, 0), date(2026, 12, 15), id="during_session_previous_day"),
        pytest.param(berlin(2026, 12, 16, 22, 30), date(2026, 12, 16), id="after_close_same_day"),
        pytest.param(berlin(2026, 12, 19, 12, 0), date(2026, 12, 18), id="saturday_friday"),
        pytest.param(berlin(2026, 12, 28, 9, 0), date(2026, 12, 24), id="after_christmas_early_close"),
    ],
)
def test_last_completed_session(now, expected):
    assert last_completed_session(now) == expected
