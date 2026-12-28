"""Download of the daily snapshot from the `data` branch (GitHub is simulated)."""
import io
import urllib.request

import pandas as pd
import pytest
import streamlit as st

import data_utils
from pipeline import download_store as module
from pipeline import price_store
from pipeline.download_store import download_store


def _snapshot(last_day: str, ticker: str = "AAA") -> pd.DataFrame:
    dates = pd.bdate_range(end=last_day, periods=3)
    df = pd.DataFrame({"date": dates, "ticker": ticker, "open": 1.0, "high": 1.0, "low": 1.0,
                       "close": [1.0, 2.0, 3.0], "volume": 0.0})
    df["ticker"] = df["ticker"].astype("string")
    return df[price_store.COLUMNS]


class FakeGitHub:
    """Serves a snapshot file (or an error) and counts downloads."""

    def __init__(self, snapshot: pd.DataFrame | None):
        buffer = io.BytesIO()
        if snapshot is not None:
            snapshot.to_parquet(buffer, index=False)
        self.content = buffer.getvalue()
        self.available = snapshot is not None
        self.requests: list[str] = []

    def __call__(self, url, timeout=None):
        self.requests.append(url)
        if not self.available:
            raise ConnectionError("404: no data branch yet")
        return io.BytesIO(self.content)


@pytest.fixture
def github(monkeypatch):
    def _serve(snapshot):
        fake = FakeGitHub(snapshot)
        monkeypatch.setattr(urllib.request, "urlopen", fake)
        return fake
    return _serve


def test_empty_local_store_is_replaced_by_snapshot(github):
    github(_snapshot("2026-12-18"))

    assert download_store() is True
    assert price_store.load_store()["date"].max() == pd.Timestamp("2026-12-18")


def test_newer_local_store_is_kept(github):
    price_store.write_store_atomically(_snapshot("2026-12-21", "LOCAL"), price_store.STORE_PATH)
    github(_snapshot("2026-12-18"))

    assert download_store() is False
    assert set(price_store.load_store()["ticker"]) == {"LOCAL"}


def test_network_error_keeps_local_store(github):
    price_store.write_store_atomically(_snapshot("2026-12-18", "LOCAL"), price_store.STORE_PATH)
    github(None)

    with pytest.raises(ConnectionError):
        download_store()

    assert set(price_store.load_store()["ticker"]) == {"LOCAL"}
    assert not list(price_store.STORE_PATH.parent.glob("*.tmp"))


def test_cli_exit_codes(github, capsys):
    github(_snapshot("2026-12-18"))
    assert module.main() == 0

    github(None)
    assert module.main() == 1
    assert "Download failed" in capsys.readouterr().err


# --- first app start -------------------------------------------------------------

def test_first_start_seeds_store_once_per_session(github):
    fake = github(_snapshot("2026-12-18"))
    st.session_state.clear()

    data_utils.seed_store_from_snapshot()
    data_utils.seed_store_from_snapshot()

    assert len(fake.requests) == 1
    assert not data_utils.get_store().empty


def test_existing_store_is_not_downloaded_again(github):
    price_store.write_store_atomically(_snapshot("2026-12-18", "LOCAL"), price_store.STORE_PATH)
    fake = github(_snapshot("2026-12-21"))
    st.session_state.clear()

    data_utils.seed_store_from_snapshot()

    assert fake.requests == []


def test_failed_snapshot_download_is_silent(github):
    github(None)
    st.session_state.clear()

    data_utils.seed_store_from_snapshot()  # must not raise; Yahoo update takes over

    assert data_utils.get_store().empty
