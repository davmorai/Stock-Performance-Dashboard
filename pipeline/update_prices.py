"""Update the local price store from the command line.

    uv run python -m pipeline.update_prices                 # stored tickers + defaults
    uv run python -m pipeline.update_prices --tickers AAPL MSFT
"""
from __future__ import annotations

import argparse
import sys

from config import VIX_TICKER
from pipeline.price_store import last_dates, load_store, update_prices
from stocks import DEFAULT_STOCKS, SECTOR_ETFS
from time_logic import get_now, last_completed_session


def default_tickers() -> list[str]:
    """Everything already in the store, plus default stocks, sector ETFs and the VIX."""
    stored = last_dates(load_store())
    return sorted(set(stored) | set(DEFAULT_STOCKS) | set(SECTOR_ETFS.values()) | {VIX_TICKER})


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Update the local price store (data/prices.parquet).")
    parser.add_argument("--tickers", nargs="+", help="Tickers to update (default: stored tickers + defaults)")
    args = parser.parse_args(argv)

    tickers = [t.upper() for t in args.tickers] if args.tickers else default_tickers()
    up_to = last_completed_session(get_now())
    print(f"Updating {len(tickers)} tickers up to {up_to} ...")

    result = update_prices(tickers, up_to=up_to)

    print(f"  new rows:      {len(result.fetched)}")
    print(f"  full reload:   {len(result.reloaded)} {result.reloaded or ''}")
    print(f"  up to date:    {len(result.up_to_date)}")
    print(f"  Yahoo requests: {result.requests}")
    if result.failed:
        print(f"  no data for:   {result.failed}", file=sys.stderr)
        return 1
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
