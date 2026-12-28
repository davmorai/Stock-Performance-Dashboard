"""Create the README screenshots from the running app (with your real local data).

    uv run --with playwright python scripts/screenshots.py
    uv run --with playwright python scripts/screenshots.py --name Dave --period "1 year"

Starts the app, opens it in your installed Chrome (or Edge), makes the window tall
enough for the whole page and saves three sharp screenshots to docs/images/:
overview.png, technical-analysis.png and sectors.png.
"""

from __future__ import annotations

import argparse
import json
import socket
import subprocess
import sys
import time
import urllib.request
from pathlib import Path

from playwright.sync_api import Page, sync_playwright

ROOT = Path(__file__).resolve().parent.parent
OUT_DIR = ROOT / "docs" / "images"
STORAGE_KEY = "stock-performance-dashboard.name"
WIDTH = 1440
IDLE = (
    "document.querySelectorAll('[data-stale=\"true\"]').length === 0"
    " && !document.querySelector('[data-testid=\"stStatusWidget\"]')"
    " && document.querySelectorAll('.js-plotly-plot').length >= 3"
)


def free_port() -> int:
    with socket.socket() as s:
        s.bind(("127.0.0.1", 0))
        return s.getsockname()[1]


def start_app(port: int) -> subprocess.Popen:
    """Run the dashboard without Streamlit's toolbar (no "Deploy" button in the screenshots)."""
    command = [
        sys.executable, "-m", "streamlit", "run", "dashboard.py",
        "--server.headless", "true", "--server.port", str(port),
        "--client.toolbarMode", "viewer", "--browser.gatherUsageStats", "false",
    ]  # fmt: skip
    app = subprocess.Popen(command, cwd=ROOT, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
    for _ in range(60):
        try:
            urllib.request.urlopen(f"http://localhost:{port}/_stcore/health", timeout=1)
            return app
        except OSError:
            time.sleep(0.5)
    app.terminate()
    raise RuntimeError("The app did not start within 30 seconds.")


def launch_browser(playwright, browser_path: str | None):
    """Installed Chrome or Edge first, so no extra browser download is needed."""
    if browser_path:
        return playwright.chromium.launch(executable_path=browser_path)
    for channel in ("chrome", "msedge", None):
        try:
            return playwright.chromium.launch(channel=channel) if channel else playwright.chromium.launch()
        except Exception:  # noqa: BLE001 - try the next browser
            continue
    raise RuntimeError("No browser found. Install Chrome or run: uv run --with playwright playwright install chromium")


def wait_until_idle(page: Page) -> None:
    page.wait_for_function(IDLE, timeout=300_000)  # first start may download price history
    page.wait_for_timeout(2_000)  # let charts finish their animation


def top_of(page: Page, selector: str, index: int = 0) -> float:
    return page.locator(selector).nth(index).bounding_box()["y"]


def capture(page: Page, name: str, top: float, bottom: float) -> None:
    container = page.locator('[data-testid="stMainBlockContainer"]').bounding_box()
    clip = {"x": container["x"] - 16, "y": top, "width": container["width"] + 32, "height": bottom - top}
    path = OUT_DIR / name
    page.screenshot(path=path, clip=clip)
    print(f"  saved {path.relative_to(ROOT)} ({int(clip['width'])}x{int(clip['height'])} px)")


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="Create the README screenshots.")
    parser.add_argument("--stocks", default="AAPL,MSFT,GOOGL,NVDA,AMZN,TSLA,META", help="Tickers in the chart")
    parser.add_argument("--period", default="1 year", help='Chart period, e.g. "6 months" or "1 year"')
    parser.add_argument("--name", help="Name in the greeting (default: Visitor)")
    parser.add_argument("--browser-path", help="Path to a Chrome/Chromium executable")
    args = parser.parse_args(argv)

    OUT_DIR.mkdir(parents=True, exist_ok=True)
    port = free_port()
    print("Starting the app ...")
    app = start_app(port)
    try:
        with sync_playwright() as playwright:
            browser = launch_browser(playwright, args.browser_path)
            context = browser.new_context(viewport={"width": WIDTH, "height": 1000}, device_scale_factor=2)
            if args.name:
                context.add_init_script(f"localStorage.setItem({json.dumps(STORAGE_KEY)}, {json.dumps(args.name)})")
            page = context.new_page()

            print("Loading the dashboard (the first start can take a while) ...")
            page.goto(f"http://localhost:{port}/?stocks={args.stocks}")
            wait_until_idle(page)
            page.get_by_role("radio", name=args.period, exact=True).first.click()  # period pills
            wait_until_idle(page)

            # Make the window as tall as the page, so nothing is cut off
            height = page.evaluate("document.querySelector('[data-testid=\"stMainBlockContainer\"]').scrollHeight")
            page.set_viewport_size({"width": WIDTH, "height": int(height) + 200})
            wait_until_idle(page)

            dividers = page.locator("hr")
            first_divider, second_divider = top_of(page, "hr", 0), top_of(page, "hr", 1)
            heatmap = page.locator(".js-plotly-plot").last.bounding_box()
            assert dividers.count() >= 2, "Expected two dividers (overview | technical analysis | sectors)"

            print("Saving screenshots ...")
            capture(page, "overview.png", top_of(page, ".date-text") - 24, first_divider - 8)
            capture(page, "technical-analysis.png", first_divider + 8, second_divider - 8)
            capture(page, "sectors.png", second_divider + 8, heatmap["y"] + heatmap["height"] + 24)
            browser.close()
    finally:
        app.terminate()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
