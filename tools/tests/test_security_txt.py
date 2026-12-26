"""The security contact is published at /.well-known/security.txt (RFC 9116)."""
from __future__ import annotations

import re
from datetime import datetime
from pathlib import Path

import yaml

REPO_ROOT = Path(__file__).resolve().parents[2]

SECURITY_TXT = REPO_ROOT / "static" / ".well-known" / "security.txt"


def test_security_txt_has_contact_expiry_and_own_canonical():
    fields = dict(
        line.split(": ", 1) for line in SECURITY_TXT.read_text(encoding="utf-8").splitlines()
    )
    email = fields["Contact"].removeprefix("mailto:")
    assert email in (REPO_ROOT / "SECURITY.md").read_text(encoding="utf-8")
    assert datetime.fromisoformat(fields["Expires"]).tzinfo is not None
    assert fields["Canonical"] == "https://articles.firstaimovers.com/.well-known/security.txt"


def test_deploy_uploads_dot_directories():
    """upload-pages-artifact drops dot-directories unless told otherwise."""
    wf = yaml.safe_load(
        (REPO_ROOT / ".github" / "workflows" / "build-and-deploy.yml").read_text(encoding="utf-8")
    )
    steps = [step for job in wf["jobs"].values() for step in job["steps"]]
    upload = [s for s in steps if "upload-pages-artifact@" in s.get("uses", "")]
    assert len(upload) == 1
    assert upload[0]["with"]["include-hidden-files"] is True
    for step in steps:
        if "uses" in step:
            assert re.search(r"@[0-9a-f]{40}$", step["uses"]), step["uses"]
