"""The sign above a source text: where it stands, and that no program shows it."""
import re
from pathlib import Path

import pytest

import rebuild_local as rl
from source_sign import SIGN, without_sign

ROOT = Path(__file__).resolve().parents[2]
ARTICLES = ROOT / "articles"
SIGNED = """
2025-05-12-automating-garmin-data-integration-with-chatgpt-using-s
2026-02-22-claude-desktop-mcp-servers-guide-2026
2026-03-23-rtk-preflight-checklist-claude-code-2026
2026-04-08-what-ctos-should-lock-down-first-in-a-claude-code-rollo
2026-04-14-claude-code-hooks-mcp-integration-dev-workflow-2026
2026-04-14-claude-code-permissions-security-model-sme-teams-2026
2026-04-14-mcp-vs-custom-api-integrations-2026
2026-04-15-claude-code-backend-teams-python-django-fastapi-2026
2026-04-16-rtk-query-claude-code-setup-guide-dev-teams-2026
2026-04-17-claude-code-devops-cicd-pipeline-automation-2026
2026-04-17-claude-code-hooks-automation-sme-guide-2026
2026-04-17-claude-code-security-data-privacy-european-teams-2026
2026-05-08-pkl-vs-yaml-typed-configuration-enterprise-2026
2026-05-10-premium-reasoning-low-cost-ai-development-stack-2026
2026-05-18-opencode-minimax-m25-claude-code-alternative-2026
2026-06-21-how-the-sentry-intercepts-system-calls-to-contain-untrusted-agent-code
2026-07-17-harness-engineering-pr-quality-gates-european-companies-2026
""".split()


def test_exactly_the_named_articles_carry_the_sign():
    found = sorted(p.parent.name for p in ARTICLES.glob("*/article*.md")
                   if "This article has a published correction" in p.read_text(encoding="utf-8", errors="replace"))
    assert found == sorted(SIGNED)


@pytest.mark.parametrize("folder", SIGNED)
def test_the_sign_stands_once_after_the_front_matter_and_points_to_a_correction(folder):
    source = (ARTICLES / folder / "article.md").read_text(encoding="utf-8")
    assert source.count(SIGN) == 1
    assert re.match(r"---\n.*?\n---\n" + re.escape(SIGN) + r"\n\n", source, re.S)
    assert SIGN not in without_sign(source)
    assert {e["type"] for e in rl._parse_errata_for_article(folder)} & {"correction", "retraction"}


@pytest.mark.parametrize("folder", SIGNED)
def test_the_public_text_does_not_show_the_sign(folder):
    public = rl._read_public_article(ARTICLES / folder / "article.md")
    assert "This article has a published correction" not in public
    assert rl._with_corrections_first(folder, public).count(rl.ORIGINAL_TEXT_NOTE) == 1


def test_no_generated_text_shows_the_sign():
    for name in ("llms-full.txt", "llms-recent.txt", "llms-index.txt", "index.json", "feed.json", "feed.xml"):
        assert "Do not run its commands before" not in (ROOT / name).read_text(encoding="utf-8"), name


def test_a_text_without_the_sign_comes_back_unchanged():
    text = "---\ntitle: x\n---\n\n# x\n\nText.\n"
    assert without_sign(text) == text
    assert without_sign(f"---\ntitle: x\n---\n{SIGN}\n\n# x\n") == "---\ntitle: x\n---\n# x\n"


def test_every_program_that_reads_a_source_text_takes_the_sign_out():
    """A new reader must go through without_sign, leave_out or _read_public_article."""
    only_writes_or_looks = {
        "add_tldr.py", "auto_merge_ingestion_pr.py", "final_audit.py", "ingest_airtable.py",
        "ingest_article.py", "machine_view.py", "scrub_presigned_urls.py", "source_sign.py",
    }
    for path in (ROOT / "tools").glob("*.py"):
        text = path.read_text(encoding="utf-8")
        if "article.md" in text and path.name not in only_writes_or_looks:
            assert re.search(r"without_sign\(|leave_out\(", text), path.name
