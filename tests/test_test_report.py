"""The Markdown test protocol that CI writes to the run summary."""

import importlib.util
from pathlib import Path

SCRIPT = Path(__file__).parent.parent / "scripts" / "test_report.py"
spec = importlib.util.spec_from_file_location("test_report", SCRIPT)
test_report = importlib.util.module_from_spec(spec)
spec.loader.exec_module(test_report)

JUNIT = """<?xml version="1.0" encoding="utf-8"?>
<testsuites><testsuite name="pytest" time="2.5">
  <testcase classname="tests.test_a" name="test_ok" />
  <testcase classname="tests.test_a" name="test_broken"><failure message="boom" /></testcase>
  <testcase classname="tests.test_b" name="test_ok" />
  <testcase classname="tests.test_b" name="test_later"><skipped /></testcase>
</testsuite></testsuites>
"""


def test_summarize_counts_outcomes_per_file(tmp_path):
    junit = tmp_path / "junit.xml"
    junit.write_text(JUNIT, encoding="utf-8")

    totals, per_file, duration = test_report.summarize(junit)

    assert totals == {"passed": 2, "failed": 1, "skipped": 1}
    assert per_file["test_a"]["failed"] == 1
    assert duration == 2.5


def test_render_marks_failures_and_appends_coverage(tmp_path):
    junit = tmp_path / "junit.xml"
    junit.write_text(JUNIT, encoding="utf-8")
    coverage = tmp_path / "coverage.md"
    coverage.write_text("| Name | Cover |\n|---|---|\n| TOTAL | 95% |\n", encoding="utf-8")

    report = test_report.render(junit, coverage)

    assert "❌ failures" in report
    assert "| 4 | 2 | 1 | 1 |" in report
    assert "| `test_a.py` | 1 | 1 | 0 |" in report
    assert "| TOTAL | 95% |" in report


def test_render_without_coverage_file(tmp_path):
    junit = tmp_path / "junit.xml"
    junit.write_text(JUNIT.replace('<failure message="boom" />', ""), encoding="utf-8")

    report = test_report.render(junit)

    assert "✅ all passed" in report
    assert "Coverage" not in report
