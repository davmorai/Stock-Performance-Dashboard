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
