"""main-smoke is self-contained and runs the declared checks (#657)."""
from __future__ import annotations

import json
import subprocess
from pathlib import Path

import pytest
import yaml

REPO_ROOT = Path(__file__).resolve().parents[2]
WORKFLOW = yaml.safe_load((REPO_ROOT / ".github/workflows/main-smoke.yml").read_text(encoding="utf-8"))


def test_no_job_calls_a_workflow_in_another_repository():
    """An unreadable reusable workflow fails the run before any job starts."""
    assert all("uses" not in job for job in WORKFLOW["jobs"].values())


@pytest.mark.parametrize(
    ("commands", "passes", "says"),
    [
        ([{"name": "a", "run": "true"}, {"name": "b", "run": "true"}], True, "b: PASS"),
        ([{"name": "a", "run": "exit 3"}, {"name": "b", "run": "true"}], False, "b: PASS"),
        ([{"name": "slow", "run": "sleep 30"}], False, "slow: FAIL (timeout"),
        ([], False, "nothing was verified"),
    ],
)
def test_the_step_runs_every_declared_check_and_fails_if_one_does(tmp_path, commands, passes, says):
    (tmp_path / ".github").mkdir()
    plan = {"schema_version": "1", "timeout_seconds": 1, "commands": commands}
    (tmp_path / ".github/aeos-smoke.json").write_text(json.dumps(plan), encoding="utf-8")
    step = WORKFLOW["jobs"]["smoke"]["steps"][-1]["run"]
    result = subprocess.run(["bash", "-e", "-c", step], cwd=tmp_path, capture_output=True, text=True)
    assert (result.returncode == 0) is passes
    assert says in result.stdout + result.stderr
