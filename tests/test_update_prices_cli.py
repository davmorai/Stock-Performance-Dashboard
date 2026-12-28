import pytest

from pipeline import update_prices as cli
from pipeline.price_store import UpdateResult


def test_cli_updates_given_tickers(monkeypatch, capsys):
    calls = []

    def fake_update(tickers, up_to):
        calls.append(tickers)
        return UpdateResult(fetched=list(tickers), requests=1)

    monkeypatch.setattr(cli, "update_prices", fake_update)

    exit_code = cli.main(["--tickers", "aapl", "msft"])

    assert exit_code == 0
    assert calls == [["AAPL", "MSFT"]]
    assert "Yahoo requests: 1" in capsys.readouterr().out


def test_cli_reports_failed_tickers(monkeypatch, capsys):
    monkeypatch.setattr(cli, "update_prices", lambda tickers, up_to: UpdateResult(failed=["NOPE"]))

    assert cli.main(["--tickers", "NOPE"]) == 1
    assert "NOPE" in capsys.readouterr().err


def test_cli_default_tickers_include_sector_etfs_and_vix():
    tickers = cli.default_tickers()

    assert {"XLK", "XLE", "^VIX", "AAPL"} <= set(tickers)


def test_cli_all_includes_every_ticker_the_app_can_show():
    from stocks import STOCKS, TOP_10_BY_SECTOR

    tickers = set(cli.all_tickers())

    assert set(STOCKS) <= tickers
    assert {t for lst in TOP_10_BY_SECTOR.values() for t in lst} <= tickers
    assert {"XLK", "^VIX"} <= tickers


def test_cli_all_and_tickers_cannot_be_combined():
    with pytest.raises(SystemExit):
        cli.main(["--all", "--tickers", "AAPL"])


@pytest.mark.parametrize(
    ("result", "code"),
    [
        pytest.param(UpdateResult(fetched=["A"], failed=["DELISTED"]), 0, id="partial_failure_ok"),
        pytest.param(UpdateResult(failed=["A", "B"]), 1, id="nothing_updated_fails"),
        pytest.param(UpdateResult(up_to_date=["A"]), 0, id="already_up_to_date"),
    ],
)
def test_exit_code(result, code):
    assert cli.exit_code(result) == code


def test_cli_warning_is_github_annotation_in_actions(monkeypatch, capsys):
    monkeypatch.setenv("GITHUB_ACTIONS", "true")
    monkeypatch.setattr(cli, "update_prices", lambda tickers, up_to: UpdateResult(fetched=["A"], failed=["X"]))

    assert cli.main(["--tickers", "A", "X"]) == 0
    assert capsys.readouterr().err.startswith("::warning::")
