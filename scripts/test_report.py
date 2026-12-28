"""Turn a pytest JUnit XML (and optional coverage Markdown) into a Markdown test protocol.

Used by CI to write the test report to the GitHub Actions run summary:
    uv run python scripts/test_report.py reports/junit.xml reports/coverage.md
"""

import sys
import xml.etree.ElementTree as ET
from collections import Counter
from datetime import UTC, datetime
from pathlib import Path


def summarize(junit_path: Path) -> tuple[dict[str, int], dict[str, Counter], float]:
    """Totals, per-file counts and duration from a JUnit XML report."""
    suite = ET.parse(junit_path).getroot()
    suite = suite.find("testsuite") if suite.tag == "testsuites" else suite
    per_file: dict[str, Counter] = {}
    totals = Counter()
    for case in suite.iter("testcase"):
        module = case.get("classname", "").split(".")[1] if "." in case.get("classname", "") else "other"
        outcome = "passed"
        for tag in ("failure", "error", "skipped"):
            if case.find(tag) is not None:
                outcome = {"failure": "failed", "error": "failed", "skipped": "skipped"}[tag]
        per_file.setdefault(module, Counter())[outcome] += 1
        totals[outcome] += 1
    return dict(totals), per_file, float(suite.get("time", 0))


def render(junit_path: Path, coverage_path: Path | None = None) -> str:
    totals, per_file, duration = summarize(junit_path)
    total = sum(totals.values())
    status = "✅ all passed" if totals.get("failed", 0) == 0 else "❌ failures"
    lines = [
        "## Test report",
        "",
        f"**{status}** · {datetime.now(UTC):%Y-%m-%d %H:%M} UTC · {duration:.1f} s",
        "",
        "| Tests | Passed | Failed | Skipped |",
        "|---|---|---|---|",
        f"| {total} | {totals.get('passed', 0)} | {totals.get('failed', 0)} | {totals.get('skipped', 0)} |",
        "",
        "| Test file | Passed | Failed | Skipped |",
        "|---|---|---|---|",
    ]
    for module, counts in sorted(per_file.items()):
        lines.append(f"| `{module}.py` | {counts['passed']} | {counts['failed']} | {counts['skipped']} |")
    if coverage_path is not None and coverage_path.exists():
        lines += ["", "### Coverage", "", coverage_path.read_text(encoding="utf-8").strip()]
    return "\n".join(lines) + "\n"


if __name__ == "__main__":
    junit = Path(sys.argv[1])
    coverage = Path(sys.argv[2]) if len(sys.argv) > 2 else None
    sys.stdout.write(render(junit, coverage))
