"""The archive counts no visitors: no counter, no tracker, no host for one (docs/ANALYTICS.md)."""

import json
import re
import shutil
from pathlib import Path

import pytest

import rebuild_local as m

REPO_ROOT = Path(__file__).resolve().parents[2]
TRACKERS = re.compile(
    r"goatcounter|zgo\.at|google-analytics|googletagmanager|\bgtag\b|plausible\.io|usefathom|"
    r"cloudflareinsights|matomo|hotjar|mixpanel|amplitude\.com|segment\.(?:io|com)|posthog|clarity\.ms",
    re.IGNORECASE,
)
SHIPPED = sorted(
    p
    for folder in ("templates", "static")
    for p in (REPO_ROOT / folder).rglob("*")
    if p.suffix in {".j2", ".html", ".js", ".webmanifest"}
)


def test_no_template_and_no_script_names_a_tracker():
    assert SHIPPED
    named = {
        str(p.relative_to(REPO_ROOT)): found
        for p in SHIPPED
        if (found := TRACKERS.findall(p.read_text(encoding="utf-8")))
    }
    assert named == {}


@pytest.fixture
def site(monkeypatch, tmp_path):
    for folder in ("templates", "static"):
        shutil.copytree(REPO_ROOT / folder, tmp_path / folder)
    shutil.copy(REPO_ROOT / "hernanicosta.json", tmp_path / "hernanicosta.json")
    article = tmp_path / "articles" / "2026-01-01-test"
    article.mkdir(parents=True)
    article.joinpath("article.md").write_text("---\ntitle: Test\n---\n# Test\n\nBody.\n", encoding="utf-8")
    meta = {"title": "Test", "published_date": "2026-01-01", "canonical_url": "https://example.com", "slug": "test"}
    article.joinpath("metadata.json").write_text(json.dumps(meta), encoding="utf-8")
    monkeypatch.setattr(m, "REPO_ROOT", tmp_path)
    monkeypatch.setattr(m, "ARTICLES_DIR", tmp_path / "articles")
    monkeypatch.setattr(m, "TEMPLATE_DIR", tmp_path / "templates")
    monkeypatch.setattr(m, "STATIC_DIR", tmp_path / "static")
    monkeypatch.setattr(m, "SITE_DIR", tmp_path / "site")
    monkeypatch.setattr(m, "MIN_ARTICLES_FOR_TOPIC_PAGE", 1)
    m.build_site(
        {
            "articles": [{"folder": "2026-01-01-test", **meta, "topics": ["AI Strategy"]}],
            "topics": {"AI Strategy": ["test"]},
            "topics_with_page": ["AI Strategy"],
        }
    )
    return tmp_path / "site"


@pytest.mark.parametrize("page", ["index.html", "articles/test/index.html", "topics/ai-strategy/index.html"])
def test_a_built_page_loads_no_outside_script_and_allows_no_counter_host(site, page):
    html = (site / page).read_text(encoding="utf-8")
    assert TRACKERS.findall(html) == []
    assert re.findall(r'<script\b[^>]*\bsrc="((?:https?:)?//[^"]+)', html) == []
    policy = re.search(r'Content-Security-Policy" content="([^"]+)"', html).group(1)
    directives = {d.split()[0]: d.split()[1:] for d in policy.split(";") if d.strip()}
    assert directives["connect-src"] == ["'self'", "https://articles-api.firstaimovers.com"]
    # The exact list: any new script host fails here, whatever its name is.
    assert directives["script-src"] == ["'self'", "'unsafe-inline'"]


def test_no_built_page_names_a_tracker(site):
    pages = list(site.rglob("*.html"))
    assert pages
    assert [str(p.relative_to(site)) for p in pages if TRACKERS.search(p.read_text(encoding="utf-8"))] == []
