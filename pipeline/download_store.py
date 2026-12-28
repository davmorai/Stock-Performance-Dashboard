"""Download the daily price snapshot from the `data` branch (published by GitHub Actions).

    uv run python -m pipeline.download_store

Merged per ticker: whichever history is more recent wins, and tickers that only
exist locally are kept. Missing days are fetched from Yahoo afterwards as usual.
"""

from __future__ import annotations

import io
import sys
import urllib.request
from datetime import date
from pathlib import Path

import pandas as pd

from config import DATA_BRANCH_URL
from pipeline import price_store


def merge_snapshot(local: pd.DataFrame, snapshot: pd.DataFrame) -> pd.DataFrame:
    """Per ticker, keep whichever history reaches further (local or snapshot).

    Tickers that only exist locally (e.g. typed into the app) are always kept.
    """
    local_last = price_store.last_dates(local)
    snapshot_last = price_store.last_dates(snapshot)
    from_snapshot = {t for t, d in snapshot_last.items() if d >= local_last.get(t, d)}
    merged = pd.concat(
        [local[~local["ticker"].isin(from_snapshot)], snapshot[snapshot["ticker"].isin(from_snapshot)]],
        ignore_index=True,
    )
    return merged.sort_values(["ticker", "date"]).reset_index(drop=True)[price_store.COLUMNS]


def download_store(url: str = DATA_BRANCH_URL, path: Path | None = None, timeout: float = 30) -> list[str]:
    """Merge the published snapshot into the local store.

    Returns the tickers taken from the snapshot (newer or not stored locally).
    Network errors are raised; the local store is then left untouched.
    """
    path = Path(path or price_store.STORE_PATH)
    with urllib.request.urlopen(url, timeout=timeout) as response:
        snapshot = pd.read_parquet(io.BytesIO(response.read()))
    snapshot["ticker"] = snapshot["ticker"].astype("string")

    local = price_store.load_store(path)
    merged = merge_snapshot(local, snapshot)
    local_last = price_store.last_dates(local)
    taken = sorted(t for t, d in price_store.last_dates(snapshot).items() if d > local_last.get(t, date.min))
    if taken:
        price_store.write_store_atomically(merged, path)
    return taken


def main() -> int:
    try:
        taken = download_store()
    except Exception as error:  # noqa: BLE001 - report any network or file problem
        print(f"Download failed: {error}", file=sys.stderr)
        return 1
    if taken:
        print(f"Updated {len(taken)} ticker(s) from the published snapshot.")
    else:
        print("Local price store is already as recent as the published snapshot.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
