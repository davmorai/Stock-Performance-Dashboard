"""User name stored per browser: loading, placeholder, escaping and saving.

The browser itself is simulated: `browser_storage.browser_name` is replaced by a fake.
"""

from pathlib import Path

import pytest
from streamlit.testing.v1 import AppTest

import browser_storage
from config import DEFAULT_NAME, MAX_NAME_LENGTH

DASHBOARD = Path(__file__).parent.parent / "dashboard.py"


class FakeBrowser:
    """Stands in for localStorage; `stored=None` means the browser has not answered yet."""

    def __init__(self, stored: str | None):
        self.stored = stored
        self.saved: list[str] = []

    def __call__(self, save: str | None = None) -> str | None:
        if save is not None:
            self.saved.append(save)
            self.stored = save
        return self.stored


@pytest.fixture
def run_app(fake_yahoo, monkeypatch):
    def _run(stored: str | None) -> tuple[AppTest, FakeBrowser]:
        browser = FakeBrowser(stored)
        monkeypatch.setattr(browser_storage, "browser_name", browser)
        app = AppTest.from_file(str(DASHBOARD), default_timeout=60)
        app.run()
        return app, browser

    return _run


def _name_html(app: AppTest) -> str:
    return next(m.value for m in app.markdown if 'class="name-text"' in m.value)


def _edit_button(app: AppTest):
    return [b for b in app.button if b.key == "edit_name"]


def test_name_from_browser_is_shown(run_app):
    app, _ = run_app("Ann")

    assert ">Ann</span>" in _name_html(app)


def test_nothing_saved_shows_default_name(run_app):
    app, _ = run_app("")

    assert f">{DEFAULT_NAME}</span>" in _name_html(app)


def test_placeholder_until_browser_answers(run_app):
    app, _ = run_app(None)

    assert ">&nbsp;</span>" in _name_html(app)
    assert DEFAULT_NAME not in _name_html(app)
    assert not _edit_button(app)


def test_name_with_html_is_escaped(run_app):
    app, _ = run_app("<b>Test</b>")

    html = _name_html(app)
    assert "&lt;b&gt;Test&lt;/b&gt;" in html
    assert "<b>Test</b>" not in html


def test_saving_stores_name_in_browser(run_app):
    app, browser = run_app("Ann")

    _edit_button(app)[0].click().run()
    app.text_input[0].set_value("  Bob ").run()
    app.button(key="save_name").click().run()

    assert browser.saved == ["Bob"]
    assert ">Bob</span>" in _name_html(app)
    assert _edit_button(app)


def test_saving_empty_name_falls_back_to_default(run_app):
    app, browser = run_app("Ann")

    _edit_button(app)[0].click().run()
    app.text_input[0].set_value("").run()
    app.button(key="save_name").click().run()

    assert browser.saved == [""]
    assert f">{DEFAULT_NAME}</span>" in _name_html(app)


def test_name_input_is_limited(run_app):
    app, _ = run_app("Ann")

    _edit_button(app)[0].click().run()

    assert app.text_input[0].max_chars == MAX_NAME_LENGTH == 30


def test_browser_name_outside_streamlit_returns_none():
    assert browser_storage.browser_name() is None
