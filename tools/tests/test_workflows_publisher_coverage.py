#!/usr/bin/env python3
"""Guard: the publisher coverage workflow stays report-only and minimally scoped.

It reads public pages and keeps one issue current. It must never grow into
something that adds an article, opens a pull request or holds a secret, so the
properties that keep it report-only are pinned here rather than left to review.
"""

from __future__ import annotations

import re
from pathlib import Path

import pytest

yaml = pytest.importorskip("yaml")

REPO_ROOT = Path(__file__).resolve().parents[2]
WORKFLOW = REPO_ROOT / ".github" / "workflows" / "publisher-coverage.yml"
SHA_PIN_RE = re.compile(r"^[0-9a-f]{40}$")


@pytest.fixture(scope="module")
def document() -> dict:
    assert WORKFLOW.is_file(), f"{WORKFLOW.name} is missing"
    return yaml.safe_load(WORKFLOW.read_text(encoding="utf-8")) or {}


@pytest.fixture(scope="module")
def executable(document) -> str:
    """The workflow's executable content, with the explanatory comments dropped."""
    return yaml.safe_dump(document, default_flow_style=False)


def _steps(document: dict) -> list[dict]:
    return [step for job in (document.get("jobs") or {}).values() for step in (job.get("steps") or [])]


def test_triggers_are_schedule_and_dispatch_only(document):
    # PyYAML parses a bare `on:` key as the boolean True.
    triggers = document.get("on") or document.get(True) or {}
    assert set(triggers) == {"schedule", "workflow_dispatch"}, triggers


def test_runs_weekly_after_the_airtable_reconciliation(document):
    triggers = document.get("on") or document.get(True) or {}
    crons = [entry["cron"] for entry in triggers["schedule"]]
    assert len(crons) == 1
    minute, hour, _, _, weekday = crons[0].split()
    assert weekday == "1" and (int(hour), int(minute)) > (4, 23)
    assert minute not in {"0", "17"}, "avoid the minutes other scheduled jobs start on"


def test_permissions_are_exactly_read_contents_and_write_issues(document):
    assert document.get("permissions") == {"contents": "read", "issues": "write"}


def test_static_concurrency_group(document):
    concurrency = document.get("concurrency") or {}
    assert concurrency == {"group": "publisher-coverage", "cancel-in-progress": False}


def test_single_job_on_ubuntu_with_a_timeout(document):
    jobs = document.get("jobs") or {}
    assert list(jobs) == ["audit"]
    assert jobs["audit"]["runs-on"] == "ubuntu-latest"
    assert jobs["audit"]["timeout-minutes"] <= 15


def test_every_action_is_sha_pinned(document):
    """AGENTS.md: every non-local `uses:` is pinned to a 40-hex commit SHA."""
    used = [step["uses"] for step in _steps(document) if step.get("uses")]
    assert used, "the job checks out the repository and sets up Python"
    for uses in used:
        assert SHA_PIN_RE.match(uses.rpartition("@")[2]), f"{uses} is not SHA-pinned"


def test_checkout_does_not_persist_credentials(document):
    checkout = next(step for step in _steps(document) if "actions/checkout@" in step.get("uses", ""))
    assert checkout["with"]["persist-credentials"] is False


def test_no_secret_expressions(executable):
    assert "secrets." not in executable, "the audit reads public pages; GITHUB_TOKEN is the only credential"


def test_no_expression_interpolation_in_run_bodies(document):
    for step in _steps(document):
        assert "${{" not in (step.get("run") or "")


def test_the_audit_routes_its_issue_and_nothing_else_runs(document):
    runs = [step["run"].strip() for step in _steps(document) if step.get("run")]
    assert len(runs) == 2
    assert runs[0].startswith("python3 -m pip install ") and "requirements.txt" in runs[0]
    assert runs[1] == 'python3 tools/audit_publisher_coverage.py --summary-file "$GITHUB_STEP_SUMMARY" --route-issue'


def test_the_tool_accepts_the_flags_the_workflow_passes():
    import importlib
    import sys

    sys.path.insert(0, str(REPO_ROOT / "tools"))
    audit = importlib.import_module("audit_publisher_coverage")
    with pytest.raises(SystemExit) as excinfo:
        audit.main(["--summary-file", "x", "--route-issue", "--help"])
    assert excinfo.value.code == 0
