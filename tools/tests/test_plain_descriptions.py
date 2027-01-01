"""Plain text for article previews, including translations and topic cards."""

import html
import re
from pathlib import Path

import pytest

import rebuild_local as build


@pytest.mark.parametrize("prefix", ["> **TL;DR:** ", "## TL;DR\n\n", ""])
def test_summary_keeps_words_before_truncating(tmp_path, monkeypatch, prefix):
    monkeypatch.setattr(build, "ARTICLES_DIR", tmp_path)
    folder = tmp_path / "example"
    folder.mkdir()
    url = "https://example.org/" + "a" * build.SUMMARY_MAX_CHARS
    (folder / "article.md").write_text(
        prefix + f"**Who this is for:** _people_ who *use* `snake_case` and "
        f"[read this]({url}). Keep snake_case and 5 * 3.")
    expected = "Who this is for: people who use snake_case and read this. Keep snake_case and 5 * 3."
    assert build._source_summary("example", "Title", "2026-01-01") == expected
    monkeypatch.setattr(build, "_correction_for", lambda _: {
        "type": "correction", "date": "2026-01-02", "title": "Update", "description": ""})
    marked = "Corrected 2026-01-02 (Update): " + expected
    assert build._extract_summary("example", "Title", "2026-01-01") == marked
    monkeypatch.setattr(build, "SUMMARY_MAX_CHARS", 70)
    assert build._extract_summary("example", "Title", "2026-01-01") == build._truncate(marked, 70)


def test_summary_starts_with_the_article_not_its_heading_or_byline(tmp_path, monkeypatch):
    monkeypatch.setattr(build, "ARTICLES_DIR", tmp_path)
    (tmp_path / "example").mkdir()
    words = "You have mastered automation and your team is faster now, so here is what comes next for you."
    (tmp_path / "example" / "article.md").write_text(
        "\\*\\*Author:\\*\\* Dr. Hernani Costa, founder of First AI Movers, an architect and adviser for small companies.\n\n"
        "By Dr. Hernani Costa, a long line about when and where this article was first printed for its readers.\n\n"
        f"\\## The Next Step\n{words}\n")
    assert build._source_summary("example", "Title", "2026-01-01") == words


SITE = Path(__file__).resolve().parents[2] / "site"
MARKUP = re.compile(r"\*\*|\]\(http|`")


@pytest.mark.skipif(not SITE.exists(), reason="requires a local build")
@pytest.mark.parametrize("cards", [False, True], ids=["descriptions", "topic-cards"])
def test_built_previews(cards):
    if cards:
        pages = (SITE / "topics").glob("*/index.html")
        pattern = re.compile(r'<p class="summary">(.*?)</p>', re.S)
    else:
        pages = SITE.rglob("*.html")
        pattern = re.compile(r'<meta (?:name|property)="(?:og:|twitter:)?description" content="([^"]*)"')
    checked = 0
    affected = []
    for page in pages:
        previews = [html.unescape(value) for value in pattern.findall(page.read_text(encoding="utf-8"))]
        if cards or "articles" in page.relative_to(SITE).parts:
            assert previews and all(0 < len(value) <= build.SUMMARY_MAX_CHARS for value in previews), page
            if not cards:
                assert len(previews) == 3 and len(set(previews)) == 1, page
        checked += len(previews)
        if any(MARKUP.search(value) for value in previews):
            affected.append(page.relative_to(SITE))
    assert checked
    assert not affected, f"{len(affected)} affected pages, including {affected[:3]}"
