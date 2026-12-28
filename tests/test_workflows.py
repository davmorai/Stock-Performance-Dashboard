"""Sanity checks for the GitHub Actions workflows (they cannot run locally)."""
from pathlib import Path

import pytest
import yaml

WORKFLOWS = Path(__file__).parent.parent / ".github" / "workflows"


def _load(name: str) -> dict:
    workflow = yaml.safe_load((WORKFLOWS / name).read_text(encoding="utf-8"))
    workflow["on"] = workflow.get("on", workflow.get(True))  # YAML reads a bare `on` as True
    return workflow


def _runs(workflow: dict) -> str:
    return "\n".join(step.get("run", "") for job in workflow["jobs"].values() for step in job["steps"])


@pytest.fixture
def update_data():
    return _load("update-data.yml")


def test_update_data_runs_manually_only(update_data):
    # No schedule by default; the README explains how to enable a daily run
    assert list(update_data["on"]) == ["workflow_dispatch"]


def test_update_data_may_push(update_data):
    assert update_data["permissions"] == {"contents": "write"}


def test_update_data_updates_all_tickers_and_publishes_single_commit(update_data):
    runs = _runs(update_data)

    assert "python -m pipeline.download_store" in runs
    assert "python -m pipeline.update_prices --all" in runs
    assert "git push --force" in runs and " data" in runs


def test_workflows_use_same_action_versions():
    def uses(workflow):
        return {step["uses"] for job in workflow["jobs"].values() for step in job["steps"] if "uses" in step}

    assert uses(_load("update-data.yml")) == uses(_load("tests.yml"))
