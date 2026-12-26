#!/usr/bin/env python3
"""Tests for tools/audit_publisher_coverage.py.

The publishers and GitHub are faked: `fetch` is a dict lookup and the `gh` shell-outs
are stubbed, so the sitemap walk, the classification and the issue lifecycle are all
exercised without a network.
"""

from __future__ import annotations

import importlib
import json
import re
import sys
from datetime import date
from pathlib import Path

import pytest

REPO_ROOT = Path(__file__).resolve().parents[2]
TODAY = date(2026, 12, 5)
REPO = "example-org/example-archive"
RADAR = "https://radar.firstaimovers.com"
NEWS = "https://www.firstaimovers.com"


@pytest.fixture
def mod():
    sys.path.insert(0, str(REPO_ROOT / "tools"))
    m = importlib.import_module("audit_publisher_coverage")
    yield m
    importlib.reload(m)


def _sitemap(entries):
    rows = "".join(
        f"<url><loc>{url}</loc>{f'<lastmod>{lastmod}T08:00:00.000Z</lastmod>' if lastmod else ''}</url>"
        for url, lastmod in entries)
    return f'<?xml version="1.0"?><urlset>{rows}</urlset>'


def _index(children):
    rows = "".join(f"<sitemap><loc>{child}</loc></sitemap>" for child in children)
    return f'<?xml version="1.0"?><sitemapindex>{rows}</sitemapindex>'


def _page(title, published=None):
    stamp = f'<script type="application/ld+json">{{"datePublished":"{published}T09:00:00Z"}}</script>' if published else ""
    return f'<html><head><meta property="og:title" content="{title}">{stamp}</head></html>'


class _Web:
    """A fake public web: URL -> body (200), int (that status) or an exception."""

    def __init__(self, pages):
        self.pages = dict(pages)
        self.requested = []

    def __call__(self, url):
        self.requested.append(url)
        value = self.pages.get(url, 404)
        if isinstance(value, Exception):
            raise value
        return (value, "") if isinstance(value, int) else (200, value)


def _archive(urls=(), slugs=(), titles=(), canonicals=()):
    return {"urls": set(urls) | {u.lower() for u in canonicals}, "slugs": set(slugs),
            "titles": set(titles), "canonicals": list(canonicals)}


def _web(radar_entries=(), news_entries=(), pages=None):
    site = {
        f"{RADAR}/sitemap.xml": _index([f"{RADAR}/sitemap.xml?page=1"]),
        f"{RADAR}/sitemap.xml?page=1": _sitemap(radar_entries),
        f"{NEWS}/sitemap.xml": _sitemap(news_entries),
    }
    site.update(pages or {})
    return _Web(site)


class TestSitemapEntries:
    def test_follows_the_index_and_keeps_only_posts(self, mod):
        web = _web(radar_entries=[
            (RADAR, "2026-12-05"), (f"{RADAR}/archive", "2026-12-05"), (f"{RADAR}/page/about", "2026-12-05"),
            (f"{RADAR}/a-post", "2026-11-01"), (f"{RADAR}/undated-post", None)])
        entries = mod.sitemap_entries(mod.PUBLISHERS[0], web)
        assert entries == [(f"{RADAR}/a-post", date(2026, 11, 1)), (f"{RADAR}/undated-post", None)]

    def test_newsletter_posts_live_under_p(self, mod):
        web = _web(news_entries=[(f"{NEWS}/p/a-post", "2026-11-01"), (f"{NEWS}/t/a-tag", None), (f"{NEWS}/about", None)])
        assert [url for url, _ in mod.sitemap_entries(mod.PUBLISHERS[1], web)] == [f"{NEWS}/p/a-post"]

    def test_an_unreadable_child_page_is_an_unread_sitemap_not_a_short_one(self, mod):
        web = _web()
        web.pages[f"{RADAR}/sitemap.xml?page=1"] = 503
        with pytest.raises(mod.SitemapUnread):
            mod.sitemap_entries(mod.PUBLISHERS[0], web)

    def test_transport_failure_is_an_unread_sitemap(self, mod):
        web = _web()
        web.pages[f"{RADAR}/sitemap.xml"] = mod.receipts.FetchError("timed out")
        with pytest.raises(mod.SitemapUnread):
            mod.sitemap_entries(mod.PUBLISHERS[0], web)

    def test_an_index_over_the_bound_is_refused_not_truncated(self, mod, monkeypatch):
        monkeypatch.setattr(mod, "MAX_SITEMAP_PAGES", 2)
        web = _web()
        web.pages[f"{RADAR}/sitemap.xml"] = _index([f"{RADAR}/sitemap.xml?page={n}" for n in (1, 2, 3)])
        with pytest.raises(mod.SitemapUnread, match="over the bound"):
            mod.sitemap_entries(mod.PUBLISHERS[0], web)


class TestAudit:
    def test_a_recent_post_absent_from_the_archive_is_missing(self, mod):
        web = _web(radar_entries=[(f"{RADAR}/new-post", "2026-11-01")],
                   pages={f"{RADAR}/new-post": _page("A New Post", "2026-11-01")})
        report = mod.audit(web, _archive(), today=TODAY)
        assert report["missing"] == [{"url": f"{RADAR}/new-post", "published": "2026-11-01"}]
        assert mod.conclusive(report)

    def test_presence_by_canonical_url_or_slug_reads_no_page(self, mod):
        web = _web(radar_entries=[(f"{RADAR}/By-Url/", "2026-11-01"), (f"{RADAR}/by-slug", "2026-11-01")])
        archive = _archive(urls={f"{RADAR}/by-url"}, slugs={"by-slug"})
        report = mod.audit(web, archive, today=TODAY)
        assert report["present"] == 2 and report["missing"] == []
        assert not [u for u in web.requested if "sitemap.xml" not in u]

    def test_presence_by_title_after_reading_the_page(self, mod):
        web = _web(news_entries=[(f"{NEWS}/p/renamed-slug", "2026-11-01")],
                   pages={f"{NEWS}/p/renamed-slug": _page("Don’t Wait — Act", "2026-11-01")})
        report = mod.audit(web, _archive(titles={mod.ing._normalize_title("Don't Wait - Act")}), today=TODAY)
        assert report["present"] == 1 and report["missing"] == []

    def test_a_post_last_changed_before_the_window_is_not_read(self, mod):
        web = _web(radar_entries=[(f"{RADAR}/old-post", "2026-01-12")])
        report = mod.audit(web, _archive(), today=TODAY)
        assert report["outside_window"] == 1 and report["missing"] == []
        assert f"{RADAR}/old-post" not in web.requested

    @pytest.mark.parametrize("today", [date(2026, 12, 26), date(2027, 12, 26)])
    def test_a_missing_post_does_not_leave_the_report_by_growing_old(self, mod, today):
        # 2026-06-28 fell out of a purely sliding 180-day window on 2026-12-26.
        url = f"{RADAR}/still-undecided"
        web = _web([(url, "2026-06-28")], pages={url: _page("Still Undecided", "2026-06-28")})
        report = mod.audit(web, _archive(), today=today)
        assert report["window_start"] == mod.WINDOW_FLOOR.isoformat()
        assert report["missing"] == [{"url": url, "published": "2026-06-28"}]

    def test_a_post_older_than_the_floor_still_ages_out(self, mod):
        url = f"{RADAR}/before-the-floor"
        web = _web([(url, "2026-06-23")], pages={url: _page("Before", "2026-06-23")})
        report = mod.audit(web, _archive(), today=date(2027, 1, 10))
        assert report["outside_window"] == 1 and report["missing"] == []

    def test_an_old_post_edited_recently_is_outside_the_window_by_its_own_date(self, mod):
        web = _web(radar_entries=[(f"{RADAR}/old-post", "2026-12-01")],
                   pages={f"{RADAR}/old-post": _page("Old Post", "2025-03-01")})
        assert mod.audit(web, _archive(), today=TODAY)["outside_window"] == 1

    def test_a_post_inside_the_grace_period_is_pending_not_missing(self, mod):
        web = _web(radar_entries=[(f"{RADAR}/fresh", "2026-12-04")],
                   pages={f"{RADAR}/fresh": _page("Fresh", "2026-12-04")})
        report = mod.audit(web, _archive(), today=TODAY)
        assert report["pending"] == 1 and report["missing"] == []

    def test_unread_and_undated_pages_are_counted_and_make_the_run_inconclusive(self, mod):
        web = _web(radar_entries=[(f"{RADAR}/gone", "2026-11-01"), (f"{RADAR}/undated", "2026-11-01")],
                   pages={f"{RADAR}/gone": 500, f"{RADAR}/undated": _page("Undated")})
        report = mod.audit(web, _archive(), today=TODAY)
        assert (report["unread_pages"], report["undated"], report["missing"]) == (1, 1, [])
        assert not mod.conclusive(report)

    def test_an_unread_host_is_reported_and_the_other_host_is_still_audited(self, mod):
        web = _web(news_entries=[(f"{NEWS}/p/new-post", "2026-11-01")],
                   pages={f"{NEWS}/p/new-post": _page("New", "2026-11-01")})
        web.pages[f"{RADAR}/sitemap.xml"] = 500
        report = mod.audit(web, _archive(), today=TODAY)
        assert [h["host"] for h in report["unread_hosts"]] == ["radar.firstaimovers.com"]
        assert report["hosts"] == ["www.firstaimovers.com"] and len(report["missing"]) == 1
        assert not mod.conclusive(report)

    def test_more_candidates_than_the_read_budget_is_flagged(self, mod):
        entries = [(f"{RADAR}/post-{n}", "2026-11-01") for n in range(3)]
        web = _web(radar_entries=entries, pages={url: _page(f"Post {n}", "2026-11-01") for n, (url, _) in enumerate(entries)})
        report = mod.audit(web, _archive(), today=TODAY, max_page_reads=2)
        assert report["truncated"] and len(report["missing"]) == 2
        assert not mod.conclusive(report)


class TestGoneOriginals:
    """Archived articles whose canonical URL the publisher no longer serves."""

    def test_an_unlisted_canonical_that_answers_404_is_gone(self, mod):
        web = _web(radar_entries=[(f"{RADAR}/still-here", "2026-01-01")],
                   pages={f"{RADAR}/Removed-Post": 404, f"{NEWS}/p/removed": 410})
        archive = _archive(canonicals=[f"{RADAR}/still-here", f"{RADAR}/Removed-Post", f"{NEWS}/p/removed"])
        report = mod.audit(web, archive, today=TODAY)
        assert report["gone"] == [{"url": f"{RADAR}/Removed-Post", "status": 404},
                                  {"url": f"{NEWS}/p/removed", "status": 410}]
        assert f"{RADAR}/still-here" not in web.requested, "a listed original is not read"
        assert mod.conclusive(report)

    def test_an_unlisted_canonical_that_still_answers_is_not_gone(self, mod):
        web = _web(pages={f"{RADAR}/renamed-upstream": "<html>moved, still served</html>"})
        report = mod.audit(web, _archive(canonicals=[f"{RADAR}/renamed-upstream"]), today=TODAY)
        assert report["gone"] == [] and mod.conclusive(report)

    def test_an_unread_original_is_counted_not_called_gone(self, mod):
        web = _web(pages={f"{RADAR}/flaky": 503, f"{RADAR}/unreachable": mod.receipts.FetchError("reset")})
        report = mod.audit(web, _archive(canonicals=[f"{RADAR}/flaky", f"{RADAR}/unreachable"]), today=TODAY)
        assert report["gone"] == [] and report["unread_pages"] == 2
        assert not mod.conclusive(report)

    def test_originals_on_hosts_that_were_not_read_are_left_alone(self, mod):
        web = _web()
        web.pages[f"{NEWS}/sitemap.xml"] = 500
        archive = _archive(canonicals=["https://insights.firstaimovers.com/elsewhere", f"{NEWS}/p/unknown-state"])
        report = mod.audit(web, archive, today=TODAY)
        assert report["gone"] == []
        assert not [u for u in web.requested if "sitemap.xml" not in u]

    def test_more_unlisted_originals_than_the_read_budget_is_flagged(self, mod, monkeypatch):
        monkeypatch.setattr(mod, "MAX_ORIGINAL_READS", 1)
        web = _web(pages={f"{RADAR}/a": 404, f"{RADAR}/b": 404})
        report = mod.audit(web, _archive(canonicals=[f"{RADAR}/a", f"{RADAR}/b"]), today=TODAY)
        assert report["truncated"] and len(report["gone"]) == 1


class TestExclusions:
    """Editorial decisions: posts that stay out and originals that are not coming back."""

    CHRONICLES = f"{NEWS}/chronicles"

    def _exclusions(self, **kwargs):
        return {"posts": [], "collections": [], "originals_not_returning": [], **kwargs}

    def test_an_excluded_post_is_counted_and_not_listed(self, mod):
        web = _web(radar_entries=[(f"{RADAR}/left-out", "2026-11-01"), (f"{RADAR}/undecided", "2026-11-01")],
                   pages={f"{RADAR}/left-out": _page("Left Out", "2026-11-01"),
                          f"{RADAR}/undecided": _page("Undecided", "2026-11-01")})
        report = mod.audit(web, _archive(), today=TODAY, exclusions=self._exclusions(posts=[f"{RADAR}/left-out"]))
        assert report["excluded"] == 1
        assert [row["url"] for row in report["missing"]] == [f"{RADAR}/undecided"]

    def test_a_collection_leaves_out_what_its_page_links_to_and_nothing_else(self, mod):
        web = _web(news_entries=[(f"{NEWS}/p/a-story", "2026-11-01"), (f"{NEWS}/p/an-article", "2026-11-01")],
                   pages={self.CHRONICLES: f'<a href="{NEWS}/p/a-story">A story</a> <a href="{NEWS}/about">About</a>',
                          f"{NEWS}/p/a-story": _page("A Story", "2026-11-01"),
                          f"{NEWS}/p/an-article": _page("An Article", "2026-11-01")})
        report = mod.audit(web, _archive(), today=TODAY, exclusions=self._exclusions(collections=[self.CHRONICLES]))
        assert report["excluded"] == 1
        assert [row["url"] for row in report["missing"]] == [f"{NEWS}/p/an-article"]
        assert mod.conclusive(report)

    @pytest.mark.parametrize("answer", [503, "<html>no posts here</html>"])
    def test_an_unreadable_collection_reports_its_host_unread_not_its_posts_missing(self, mod, answer):
        web = _web(news_entries=[(f"{NEWS}/p/a-story", "2026-11-01")],
                   pages={self.CHRONICLES: answer, f"{NEWS}/p/a-story": _page("A Story", "2026-11-01")})
        report = mod.audit(web, _archive(), today=TODAY, exclusions=self._exclusions(collections=[self.CHRONICLES]))
        assert report["missing"] == [] and [h["host"] for h in report["unread_hosts"]] == ["www.firstaimovers.com"]
        assert not mod.conclusive(report)

    def test_an_original_that_is_not_coming_back_is_not_reported_gone(self, mod):
        web = _web(pages={f"{RADAR}/kept": 404, f"{RADAR}/lost": 404})
        report = mod.audit(web, _archive(canonicals=[f"{RADAR}/kept", f"{RADAR}/lost"]), today=TODAY,
                           exclusions=self._exclusions(originals_not_returning=[f"{RADAR}/kept"]))
        assert report["excluded"] == 1
        assert report["gone"] == [{"url": f"{RADAR}/lost", "status": 404}]

    def test_the_committed_decisions_load(self, mod):
        decisions = mod.load_exclusions(mod.EXCLUSIONS_FILE)
        assert decisions["posts"] and decisions["collections"] and decisions["originals_not_returning"]

    @pytest.mark.parametrize("broken", [{"reason": " "}, {"decided": "soon"}, {"url": "http://example.org/x"}])
    def test_a_decision_without_a_reason_a_date_or_an_https_url_is_refused(self, mod, tmp_path, broken):
        row = {"url": "https://example.org/x", "decided": "2026-12-26", "reason": "Because.", **broken}
        path = tmp_path / "exclusions.json"
        path.write_text(json.dumps(self._exclusions(posts=[row])), encoding="utf-8")
        with pytest.raises(ValueError, match="needs an https url"):
            mod.load_exclusions(path)


class TestArchiveIdentity:
    def test_reads_urls_slugs_and_titles_from_metadata(self, mod, tmp_path):
        folder = tmp_path / "2026-11-01-a-post"
        folder.mkdir()
        (folder / "metadata.json").write_text(json.dumps({
            "title": "A Post", "slug": "A-Post", "canonical_url": "https://Radar.FirstAIMovers.com/a-post/"}), encoding="utf-8")
        (tmp_path / "broken").mkdir()
        (tmp_path / "broken" / "metadata.json").write_text("{", encoding="utf-8")
        identity = mod.build_archive_identity(tmp_path)
        assert identity == {"urls": {f"{RADAR}/a-post"}, "slugs": {"a-post"}, "titles": {"a post"},
                            "canonicals": ["https://Radar.FirstAIMovers.com/a-post/"]}


def _report(mod, missing=(), **overrides):
    report = {"window_start": "2026-06-08", "today": "2026-12-05", "hosts": ["radar.firstaimovers.com"],
              "unread_hosts": [], "sitemap_posts": 10, "present": 8, "excluded": 0, "outside_window": 0, "pending": 0,
              "unread_pages": 0, "undated": 0, "truncated": False, "gone": [],
              "missing": [{"url": url, "published": "2026-11-01"} for url in missing]}
    report.update(overrides)
    return report


class TestIssueBody:
    def test_lists_public_urls_and_dates_under_the_marker(self, mod):
        body = mod.issue_body(_report(mod, [f"{RADAR}/new-post"]), "https://example.test/run/1")
        assert body.startswith(mod.ISSUE_MARKER)
        assert f"| 2026-11-01 | {RADAR}/new-post |" in body
        assert "**1** post(s)" in body and "https://example.test/run/1" in body

    def test_gone_originals_get_their_own_section_and_table(self, mod):
        body = mod.issue_body(_report(mod, gone=[{"url": f"{RADAR}/removed", "status": 404}]))
        assert "## Archived articles whose original is gone" in body
        assert f"| 404 | {RADAR}/removed |" in body
        assert "## Published posts missing from the archive" not in body

    def test_says_when_the_run_was_incomplete(self, mod):
        body = mod.issue_body(_report(mod, [f"{RADAR}/new-post"], unread_pages=2,
                                      unread_hosts=[{"host": "www.firstaimovers.com", "reason": "HTTP 500"}]))
        assert "Could not read: www.firstaimovers.com." in body and "2 page(s) unread" in body


class _Gh:
    """Stub for the gh CLI: serves the open-issue listing and records every write."""

    def __init__(self, issues=()):
        self.issues = list(issues)
        self.writes = []

    def __call__(self, args):
        if "--paginate" in args:
            return "\n".join(json.dumps(row) for row in self.issues)
        self.writes.append(args)
        return "{}"


class TestRouteIssue:
    def _route(self, mod, monkeypatch, report, issues=()):
        gh = _Gh(issues)
        monkeypatch.setattr(mod, "_run_gh", gh)
        return mod.route_issue(REPO, report, ""), gh

    def _open(self, mod, body, number=7):
        return {"number": number, "title": mod.ISSUE_TITLE, "body": body}

    def test_opens_one_issue_when_posts_are_missing(self, mod, monkeypatch):
        action, gh = self._route(mod, monkeypatch, _report(mod, [f"{RADAR}/new-post"]))
        assert action == "opened" and len(gh.writes) == 1
        assert f"title={mod.ISSUE_TITLE}" in gh.writes[0]

    def test_opens_when_only_an_original_is_gone_and_refreshes_when_that_list_changes(self, mod, monkeypatch):
        first = _report(mod, gone=[{"url": f"{RADAR}/removed", "status": 404}])
        action, gh = self._route(mod, monkeypatch, first)
        assert action == "opened"
        second = _report(mod, gone=[{"url": f"{RADAR}/removed", "status": 404}, {"url": f"{RADAR}/other", "status": 410}])
        action, gh = self._route(mod, monkeypatch, second, [self._open(mod, mod.issue_body(first))])
        assert action == "refreshed"
        action, gh = self._route(mod, monkeypatch, second, [self._open(mod, mod.issue_body(second, "https://example.test/run/9"))])
        assert action == "unchanged" and gh.writes == []

    def test_an_unchanged_list_writes_nothing(self, mod, monkeypatch):
        report = _report(mod, [f"{RADAR}/new-post"])
        stale = mod.issue_body(report, "https://example.test/run/older")
        action, gh = self._route(mod, monkeypatch, report, [self._open(mod, stale)])
        assert action == "unchanged" and gh.writes == []

    def test_a_changed_list_refreshes_the_same_issue(self, mod, monkeypatch):
        old = mod.issue_body(_report(mod, [f"{RADAR}/new-post"]))
        action, gh = self._route(mod, monkeypatch, _report(mod, [f"{RADAR}/new-post", f"{RADAR}/another"]),
                                 [self._open(mod, old)])
        assert action == "refreshed" and "PATCH" in gh.writes[0] and f"repos/{REPO}/issues/7" in gh.writes[0]

    def test_closes_the_issue_once_nothing_is_missing(self, mod, monkeypatch):
        action, gh = self._route(mod, monkeypatch, _report(mod), [self._open(mod, "old body")])
        assert action == "closed"
        assert any("state=closed" in write for write in gh.writes)

    def test_an_inconclusive_clean_run_keeps_the_issue_open(self, mod, monkeypatch):
        action, gh = self._route(mod, monkeypatch, _report(mod, unread_pages=1), [self._open(mod, "old body")])
        assert action == "kept" and gh.writes == []

    def test_a_clean_run_with_no_issue_writes_nothing(self, mod, monkeypatch):
        action, gh = self._route(mod, monkeypatch, _report(mod))
        assert action == "clean" and gh.writes == []

    def test_other_issues_and_similar_titles_are_ignored(self, mod, monkeypatch):
        others = [{"number": 3, "title": mod.ISSUE_TITLE + " (old)", "body": ""}]
        action, _ = self._route(mod, monkeypatch, _report(mod), others)
        assert action == "clean"


class TestMain:
    @pytest.fixture(autouse=True)
    def _no_decisions(self, mod, monkeypatch):
        monkeypatch.setattr(mod, "load_exclusions", lambda path: {
            "posts": [], "collections": [], "originals_not_returning": []})

    def test_reports_without_a_network_or_a_write(self, mod, monkeypatch, tmp_path, capsys):
        web = _web(radar_entries=[(f"{RADAR}/new-post", "2026-11-01")],
                   pages={f"{RADAR}/new-post": _page("A New Post", "2026-11-01")})
        monkeypatch.setattr(mod.receipts, "build_http_fetcher", lambda: web)
        monkeypatch.setattr(mod, "ARTICLES_DIR", tmp_path)
        monkeypatch.setattr(mod, "_run_gh", lambda args: pytest.fail("no GitHub call without --route-issue"))
        summary = tmp_path / "summary.md"
        assert mod.main(["--json", "--window-days", "100000", "--summary-file", str(summary)]) == 0
        out = capsys.readouterr().out
        assert json.loads(out[:out.index(mod.RESULT_PREFIX)])["missing"][0]["url"] == f"{RADAR}/new-post"
        assert re.search(r"missing=1 gone=0 conclusive=True action=reported", out)
        assert "Publisher coverage" in summary.read_text(encoding="utf-8")

    def test_route_issue_needs_a_repository(self, mod, monkeypatch, tmp_path):
        monkeypatch.setattr(mod.receipts, "build_http_fetcher", lambda: _web())
        monkeypatch.setattr(mod, "ARTICLES_DIR", tmp_path)
        monkeypatch.delenv("GITHUB_REPOSITORY", raising=False)
        assert mod.main(["--route-issue"]) == 2
