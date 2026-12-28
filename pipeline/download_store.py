"""Download the daily price snapshot from the `data` branch (published by GitHub Actions).

    uv run python -m pipeline.download_store

The local store is only replaced if the snapshot is at least as recent, so local
updates are never lost. Missing days are fetched from Yahoo afterwards as usual.
"""
from __future__ import annotations

import io
import os
import sys
import urllib.request
from pathlib import Path

import pandas as pd

from config import DATA_BRANCH_URL
from pipeline import price_store


def _latest(store: pd.DataFrame) -> pd.Timestamp | None:
    return None if store.empty else store["date"].max()


def download_store(url: str = DATA_BRANCH_URL, path: Path | None = None, timeout: float = 30) -> bool:
    """Replace the local store with the published snapshot if that is newer or equal.

    Returns True if the local store was replaced. Network errors are raised.
    """
    path = Path(path or price_store.STORE_PATH)
    with urllib.request.urlopen(url, timeout=timeout) as response:
        content = response.read()
    snapshot = pd.read_parquet(io.BytesIO(content))

    local_latest = _latest(price_store.load_store(path))
    snapshot_latest = _latest(snapshot)
    if snapshot_latest is None or (local_latest is not None and snapshot_latest < local_latest):
        return False

    path.parent.mkdir(parents=True, exist_ok=True)
    tmp = path.with_suffix(path.suffix + ".tmp")
    tmp.write_bytes(content)
    os.replace(tmp, path)
    return True


def main() -> int:
    try:
        replaced = download_store()
    except Exception as error:  # noqa: BLE001 - report any network or file problem
        print(f"Download failed: {error}", file=sys.stderr)
        return 1
    print("Local price store replaced by the published snapshot." if replaced
          else "Local price store is already newer than the published snapshot.")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
