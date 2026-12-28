"""Measure how long the Top 10 popup needs for its data on the first click (empty cache).

Run from the repository root, once on the old and once on the new code:
    uv run python scripts/benchmark_top10.py
    uv run python scripts/benchmark_top10.py Technology Energy
"""

import os
import sys
import time

sys.path.insert(0, os.getcwd())  # import the app modules of the current checkout

import streamlit as st  # noqa: E402
from streamlit.logger import set_log_level  # noqa: E402

# Hide Streamlit's "No runtime found" / "missing ScriptRunContext" notes:
# they only appear because this script runs the app code outside of a Streamlit app.
set_log_level("error")

from sectors import get_top_10_data  # noqa: E402

sectors_to_test = sys.argv[1:] or ["Technology", "Health Care", "Financials"]
total = 0.0
for sector in sectors_to_test:
    st.cache_data.clear()  # simulate the first click
    started = time.perf_counter()
    rows = len(get_top_10_data(sector))
    elapsed = time.perf_counter() - started
    total += elapsed
    print(f"{sector:<25} {elapsed:6.2f} s  ({rows} rows)")
print(f"{'Average':<25} {total / len(sectors_to_test):6.2f} s")
