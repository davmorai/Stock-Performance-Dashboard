from collections import Counter

from stocks import SECTOR_ETFS, TOP_10_BY_SECTOR


def test_top_10_by_sector_has_no_ticker_in_more_than_one_sector():
    counts = Counter(t for tickers in TOP_10_BY_SECTOR.values() for t in tickers)
    duplicates = sorted(t for t, n in counts.items() if n > 1)
    assert duplicates == []


def test_top_10_by_sector_has_ten_unique_tickers_per_sector():
    for sector, tickers in TOP_10_BY_SECTOR.items():
        assert len(set(tickers)) == 10, sector


def test_every_sector_with_etf_has_a_top_10_list():
    assert set(SECTOR_ETFS) == set(TOP_10_BY_SECTOR)
