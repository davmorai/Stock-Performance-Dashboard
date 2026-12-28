"""Update the local price store from the command line.

    uv run python -m pipeline.update_prices                 # stored tickers + defaults
    uv run python -m pipeline.update_prices --all           # every ticker the app can show
    uv run python -m pipeline.update_prices --tickers AAPL MSFT

Exit code 1 only if nothing could be updated (e.g. Yahoo unreachable), so a single
delisted ticker does not make every scheduled run fail.
"""

from __future__ import annotations

import argparse
import os
import sys

from config import VIX_TICKER
from pipeline.price_store import UpdateResult, last_dates, load_store, update_prices
from stocks import DEFAULT_STOCKS, SECTOR_ETFS, STOCKS, TOP_10_BY_SECTOR
from time_logic import get_now, last_completed_session


def default_tickers() -> list[str]:
    """Everything already in the store, plus default stocks, sector ETFs and the VIX."""
    stored = last_dates(load_store())
    return sorted(set(stored) | set(DEFAULT_STOCKS) | set(SECTOR_ETFS.values()) | {VIX_TICKER})


def all_tickers() -> list[str]:
    """Every ticker the app offers: stock list, Top 10 lists, sector ETFs, VIX and stored ones."""
    top_10 = {t for tickers in TOP_10_BY_SECTOR.values() for t in tickers}
    return sorted(set(default_tickers()) | set(STOCKS) | top_10)


def _warn(message: str) -> None:
    # Shown as a yellow annotation in the GitHub Actions run summary
    prefix = "::warning::" if os.environ.get("GITHUB_ACTIONS") == "true" else "Warning: "
    print(prefix + message, file=sys.stderr)


def exit_code(result: UpdateResult) -> int:
    """1 if tickers needed an update but none succeeded, otherwise 0."""
    succeeded = len(result.fetched) + len(result.reloaded)
    return 1 if result.failed and succeeded == 0 else 0


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Update the local price store (data/prices.parquet).")
    selection = parser.add_mutually_exclusive_group()
    selection.add_argument("--tickers", nargs="+", help="Tickers to update")
    selection.add_argument("--all", action="store_true", help="All tickers the app can show")
    args = parser.parse_args(argv)

    if args.tickers:
        tickers = [t.upper() for t in args.tickers]
    elif args.all:
        tickers = all_tickers()
    else:
        tickers = default_tickers()

    up_to = last_completed_session(get_now())
    print(f"Updating {len(tickers)} tickers up to {up_to} ...")

    result = update_prices(tickers, up_to=up_to)

    print(f"  new rows:       {len(result.fetched)}")
    print(f"  full reload:    {len(result.reloaded)} {result.reloaded or ''}")
    print(f"  up to date:     {len(result.up_to_date)}")
    print(f"  Yahoo requests: {result.requests}")
    if result.failed:
        _warn(f"no data for {len(result.failed)} ticker(s): {', '.join(result.failed)}")
    return exit_code(result)


if __name__ == "__main__":
    raise SystemExit(main())
