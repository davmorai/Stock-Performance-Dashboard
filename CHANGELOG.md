# Changelog

All notable changes to this project are documented here.
The format follows [Keep a Changelog](https://keepachangelog.com/en/1.1.0/) and the project uses [Semantic Versioning](https://semver.org/).

## [Unreleased]

### Added

- `scripts/screenshots.py`: creates sharp README screenshots (overview, technical analysis, sectors) from the running app

### Changed

- README shows three screenshots instead of one cropped image

### Fixed

- Technical analysis table shows `n/a` instead of `None` for indicators without enough history

## [1.0.0] - 2026-12-28

First complete release: local price store, correct market logic, full test suite and CI.

### Added

- Local price store `data/prices.parquet` with incremental updates, split/dividend detection and atomic writes; CLI `pipeline.update_prices` (#27)
- App reads all prices from the store: fast restarts, offline mode, "Daily closing prices as of …" caption (#28)
- Price snapshot on the `data` branch via GitHub Actions (manual run) and automatic download on first start, merged per ticker (#31, #32)
- Exchange calendars for market status: time zones, holidays, early closes, Tokyo lunch break; next open/close on hover (#23)
- User name stored per browser (localStorage) with HTML escaping and an adaptive header layout (#26)
- Sector popup loads the largest holdings of each sector ETF, with ETF weight (#30)
- VIX gauge falls back to the last stored close when Yahoo is unreachable (#29)
- Ticker selection for the technical analysis detail metrics (#25)
- pytest suite with fixtures, fakes and app tests; CI workflow with coverage (#18, #21)
- Test protocol on every CI run (summary page and downloadable reports), ruff lint/format check in CI, Dependabot, `.python-version`
- Documentation: architecture, data pipeline, configuration, testing, contributing; flowcharts

### Changed

- Whole project translated to English: UI, code, comments and docs (#17)
- Dependency management with uv and `uv.lock`; requires Python 3.11+ (#20)
- Technical analysis always uses 2 years of daily data; indicators without enough history show `n/a` (#24)
- VIX value cached for 10 minutes; gauge bands follow the thresholds in `config.py` (#29)
- Sector popup about 2× faster: parallel requests and caching instead of sequential `.info` calls (#30)
- Sector heading corrected to "US Sector Performance (S&P 500)" (#17)
- Code formatted with ruff; repository-specific `.gitignore`

### Fixed

- Date, greeting and market status were frozen at server start (#22)
- Wrong trading hours for TSE, LSE and NYSE during daylight-saving gaps (#23)
- EMA 200 was calculated from about 21 days when "1 month" was selected (#24)
- `nan` in the technical analysis when a ticker had no data (#25)
- Name file shared by all visitors and rendered as HTML (#26)
- `TGT` listed in two sectors (#17, #18)
- Deprecated Streamlit parameter `use_container_width` (#16)

### Removed

- `requirements.txt` (replaced by `pyproject.toml` and `uv.lock`) (#20)
- `data/name.csv` and the file-based name storage (#26)
- Unused CSV files in `data/` (moved to `tests/fixtures/` where needed) (#21)

## [0.1.0] - 2026-09-02

Initial version: Streamlit dashboard with normalized performance chart, technical analysis, VIX gauge, exchange status, sector heatmap with Top 10 popup and an editable greeting.

[Unreleased]: https://github.com/davmorai/Stock-Performance-Dashboard/compare/v1.0.0...HEAD
[1.0.0]: https://github.com/davmorai/Stock-Performance-Dashboard/releases/tag/v1.0.0
[0.1.0]: https://github.com/davmorai/Stock-Performance-Dashboard/tree/v0.1.0
