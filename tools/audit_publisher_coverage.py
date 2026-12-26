#!/usr/bin/env python3
"""Read-only publisher <-> archive coverage audit (public pages only).

The Airtable reconciliation (`tools/audit_airtable_reconciliation.py`) compares the
source base with the archive. It cannot see a post that was published without a
source record, or whose record is incomplete: both are invisible to it, and the
archive falls behind the publishers with every check green.

This tool asks the publishers instead. It reads their public sitemaps, keeps the
post URLs the archive does not hold (by canonical URL, by slug, then by title),
reads each remaining page for its publication date and title, and reports the
posts published inside the window that are still absent after a grace period.

It also reports the reverse case: an archived article whose original is no longer
listed by its publisher and whose canonical URL now answers 404 or 410. The
archive page of such an article is `noindex` and names that URL as canonical, so
once the original is gone the article cannot be found through search at all.

A post that is meant to stay out, and an original that is not coming back, are
editorial decisions. They are recorded in `tools/archive_exclusions.json` with a
reason; the report counts them and stops asking about them.

It needs no credential and sends none. It never writes to the archive, the source
base or a publisher, and it never adds an article: which posts belong in the
archive is an editorial decision. With `--route-issue` it keeps exactly one open
GitHub issue in step with the result (opened or refreshed while either list has
an entry, closed once both are empty), through the `gh` CLI and `GH_TOKEN`.

Usage:
    python3 tools/audit_publisher_coverage.py              # human-readable report
    python3 tools/audit_publisher_coverage.py --json
    python3 tools/audit_publisher_coverage.py --route-issue   # in CI
"""

from __future__ import annotations

import argparse
import html
import json
import os
import re
import subprocess
import sys
from dataclasses import dataclass
from datetime import date, datetime, timedelta, timezone
from pathlib import Path
from urllib.parse import urlsplit

sys.path.insert(0, str(Path(__file__).resolve().parent))
import ingest_airtable as ing  # noqa: E402  (title and canonical-URL normalizers)
import publication_receipt as receipts  # noqa: E402  (the polite public-page fetcher)

REPO_ROOT = Path(__file__).resolve().parents[1]
ARTICLES_DIR = REPO_ROOT / "articles"
EXCLUSIONS_FILE = REPO_ROOT / "tools" / "archive_exclusions.json"

WINDOW_DAYS = 180        # posts published longer ago than this are not reported...
# ...unless they were published on or after this date. The window slides every day, so
# without a fixed start a missing post would leave the report by growing old, with no
# decision taken and no copy archived, and the issue would close itself.
WINDOW_FLOOR = date(2026, 6, 24)
GRACE_DAYS = 3           # a post this new may simply not have been ingested yet
MAX_SITEMAP_PAGES = 60   # per publisher; a larger index is reported, never truncated
MAX_PAGE_READS = 150     # post pages read per run; more candidates => `truncated`
MAX_ORIGINAL_READS = 60  # canonical URLs absent from a sitemap, read per run
GONE_STATUSES = (404, 410)

ISSUE_TITLE = "Publisher coverage: the archive and its publishers disagree"
ISSUE_MARKER = "<!-- publisher-coverage-audit -->"
RESULT_PREFIX = "PUBLISHER_COVERAGE_RESULT:"


@dataclass(frozen=True)
class Publisher:
    """One public site whose sitemap lists posts the archive should hold."""

    host: str
    post_path: re.Pattern

    def is_post(self, url: str) -> bool:
        parts = urlsplit(url)
        return (parts.hostname or "").lower() == self.host and bool(self.post_path.match(parts.path))


PUBLISHERS = (
    # Radar: a post is one path segment; `/page/...` and `/archive` are site pages.
    Publisher("radar.firstaimovers.com", re.compile(r"^/(?!archive/?$)[^/]+/?$")),
    # Newsletter: posts live under `/p/`.
    Publisher("www.firstaimovers.com", re.compile(r"^/p/[^/]+/?$")),
)

_URL_BLOCK_RE = re.compile(r"<url>(.*?)</url>", re.S)
_SITEMAP_BLOCK_RE = re.compile(r"<sitemap>(.*?)</sitemap>", re.S)
_LOC_RE = re.compile(r"<loc>\s*(.*?)\s*</loc>", re.S)
_HREF_RE = re.compile(r'href=["\']([^"\'#?]+)', re.I)
_LASTMOD_RE = re.compile(r"<lastmod>\s*(\d{4}-\d{2}-\d{2})")
_DATE_PUBLISHED_RE = re.compile(r'"datePublished"\s*:\s*"(\d{4}-\d{2}-\d{2})')
_META_PUBLISHED_RE = re.compile(
    r'<meta[^>]+property=["\']article:published_time["\'][^>]+content=["\'](\d{4}-\d{2}-\d{2})', re.I)
_OG_TITLE_RE = re.compile(r'<meta[^>]+property=["\']og:title["\'][^>]+content=["\']([^"\']*)["\']', re.I)
_TITLE_RE = re.compile(r"<title[^>]*>(.*?)</title>", re.I | re.S)


class SitemapUnread(Exception):
    """A publisher sitemap could not be read in full. Nothing is concluded from it."""


# --------------------------------------------------------------------------
# Pure functions
# --------------------------------------------------------------------------


def _parse_date(value: str | None) -> date | None:
    try:
        return date.fromisoformat(value) if value else None
    except ValueError:
        return None


def sitemap_entries(publisher: Publisher, fetch) -> list[tuple[str, date | None]]:
    """Every post URL the publisher's sitemap lists, with its `lastmod` when present.

    Follows one level of sitemap index. Raises `SitemapUnread` when any part cannot
    be read or the index is larger than `MAX_SITEMAP_PAGES`: a partial listing would
    read as "nothing missing" for the pages that were skipped.
    """
    def read(url):
        try:
            status, text = fetch(url)
        except receipts.FetchError as exc:
            raise SitemapUnread(f"{url}: {exc}") from exc
        if status != 200:
            raise SitemapUnread(f"{url}: HTTP {status}")
        return text

    root = read(f"https://{publisher.host}/sitemap.xml")
    documents = [root]
    if "<sitemapindex" in root:
        children = [html.unescape(m) for block in _SITEMAP_BLOCK_RE.findall(root)
                    for m in _LOC_RE.findall(block)]
        if len(children) > MAX_SITEMAP_PAGES:
            raise SitemapUnread(
                f"{publisher.host}: sitemap index lists {len(children)} pages, over the bound of {MAX_SITEMAP_PAGES}")
        documents = [read(child) for child in children]
    entries: dict[str, date | None] = {}
    for document in documents:
        for block in _URL_BLOCK_RE.findall(document):
            loc = _LOC_RE.search(block)
            if not loc:
                continue
            url = html.unescape(loc.group(1)).strip()
            if publisher.is_post(url):
                lastmod = _LASTMOD_RE.search(block)
                entries.setdefault(url, _parse_date(lastmod.group(1)) if lastmod else None)
    return sorted(entries.items())


def load_exclusions(path: Path) -> dict:
    """The recorded editorial decisions. A malformed file raises: a decision that
    cannot be read must not pass for "nothing was decided"."""
    data = json.loads(path.read_text(encoding="utf-8"))
    out = {}
    for key in ("posts", "collections", "originals_not_returning"):
        for row in data[key]:
            if not (row["url"].startswith("https://") and _parse_date(row["decided"]) and row["reason"].strip()):
                raise ValueError(f"{path.name}: {key} entry needs an https url, a date and a reason: {row}")
        out[key] = [row["url"] for row in data[key]]
    return out


def collection_posts(publisher: Publisher, page_url: str, fetch) -> set[str]:
    """Normalized URLs of the posts a publisher's collection page links to.

    Raises `SitemapUnread` when the page cannot be read or links to no post: its
    posts would otherwise be reported as missing.
    """
    try:
        status, text = fetch(page_url)
    except receipts.FetchError as exc:
        raise SitemapUnread(f"{page_url}: {exc}") from exc
    posts = {ing._normalize_canonical_url(html.unescape(href)).lower()
             for href in _HREF_RE.findall(text) if publisher.is_post(html.unescape(href))}
    if status != 200 or not posts:
        raise SitemapUnread(f"{page_url}: HTTP {status}, {len(posts)} posts linked")
    return posts


def build_archive_identity(articles_dir: Path) -> dict:
    """Normalized canonical URLs, slugs and titles of every archived article."""
    urls: set[str] = set()
    slugs: set[str] = set()
    titles: set[str] = set()
    canonicals: list[str] = []
    for meta in sorted(articles_dir.glob("*/metadata.json")):
        try:
            data = json.loads(meta.read_text(encoding="utf-8"))
        except (ValueError, OSError):
            continue
        if data.get("canonical_url"):
            urls.add(ing._normalize_canonical_url(data["canonical_url"]).lower())
            canonicals.append(str(data["canonical_url"]).strip())
        if data.get("slug"):
            slugs.add(str(data["slug"]).strip().lower())
        title = ing._normalize_title(data.get("title", ""))
        if title:
            titles.add(title)
    return {"urls": urls, "slugs": slugs, "titles": titles, "canonicals": canonicals}


def _slug_of(url: str) -> str:
    return urlsplit(url).path.rstrip("/").rsplit("/", 1)[-1].lower()


def page_facts(page_html: str) -> tuple[date | None, str]:
    """(publication date, title) as the post page itself states them."""
    published = _DATE_PUBLISHED_RE.search(page_html) or _META_PUBLISHED_RE.search(page_html)
    title = _OG_TITLE_RE.search(page_html) or _TITLE_RE.search(page_html)
    return (_parse_date(published.group(1)) if published else None,
            html.unescape(title.group(1)).strip() if title else "")


def audit(fetch, archive: dict, *, today: date, publishers=PUBLISHERS, window_days=WINDOW_DAYS,
          grace_days=GRACE_DAYS, max_page_reads=MAX_PAGE_READS, window_floor=WINDOW_FLOOR, exclusions=None) -> dict:
    """Compare the publishers' sitemaps with the archive. Returns the report dict.

    The window opens `window_days` ago, but never later than `window_floor`: a post
    leaves the report when it is archived, not when it ages. `missing` lists posts
    published inside the window, older than the grace period,
    that the archive holds by neither canonical URL, slug nor title. `gone` lists
    archived articles whose canonical URL is on a host that was read, is not in that
    host's sitemap, and answers 404 or 410. A sitemap that cannot be read puts its
    host in `unread_hosts` and contributes nothing else. `exclusions` is the result of
    `load_exclusions`: what it names is counted in `excluded` and listed nowhere.
    """
    exclusions = exclusions or {"posts": [], "collections": [], "originals_not_returning": []}
    excluded_posts = {ing._normalize_canonical_url(url).lower() for url in exclusions["posts"]}
    not_returning = {ing._normalize_canonical_url(url).lower() for url in exclusions["originals_not_returning"]}
    window_start = min(today - timedelta(days=window_days), window_floor)
    grace_start = today - timedelta(days=grace_days)
    report = {
        "window_start": window_start.isoformat(), "today": today.isoformat(),
        "hosts": [], "unread_hosts": [], "sitemap_posts": 0, "present": 0, "excluded": 0,
        "outside_window": 0, "pending": 0, "unread_pages": 0, "undated": 0,
        "truncated": False, "missing": [], "gone": [],
    }
    candidates: list[str] = []
    listed: dict[str, set[str]] = {}
    for publisher in publishers:
        try:
            entries = sitemap_entries(publisher, fetch)
            excluded = set(excluded_posts)
            for page_url in exclusions["collections"]:
                if urlsplit(page_url).hostname == publisher.host:
                    excluded |= collection_posts(publisher, page_url, fetch)
        except SitemapUnread as exc:
            report["unread_hosts"].append({"host": publisher.host, "reason": str(exc)})
            continue
        report["hosts"].append(publisher.host)
        report["sitemap_posts"] += len(entries)
        listed[publisher.host] = {ing._normalize_canonical_url(url).lower() for url, _ in entries}
        for url, lastmod in entries:
            normalized = ing._normalize_canonical_url(url).lower()
            if normalized in excluded and normalized not in archive["urls"]:
                report["excluded"] += 1
            elif (normalized in archive["urls"]
                    or _slug_of(url) in archive["slugs"]):
                report["present"] += 1
            elif lastmod is not None and lastmod < window_start:
                # Last changed before the window opened, so published before it too.
                report["outside_window"] += 1
            else:
                candidates.append(url)

    if len(candidates) > max_page_reads:
        report["truncated"] = True
        candidates = candidates[:max_page_reads]
    for url in candidates:
        try:
            status, text = fetch(url)
        except receipts.FetchError:
            status, text = 0, ""
        if status != 200:
            report["unread_pages"] += 1
            continue
        published, title = page_facts(text)
        if title and ing._normalize_title(title) in archive["titles"]:
            report["present"] += 1
        elif published is None:
            report["undated"] += 1
        elif published < window_start:
            report["outside_window"] += 1
        elif published > grace_start:
            report["pending"] += 1
        else:
            report["missing"].append({"url": url, "published": published.isoformat()})
    report["missing"].sort(key=lambda row: (row["published"], row["url"]), reverse=True)

    # The reverse direction: originals the publisher no longer lists. Only these are
    # read, so the cost is a handful of requests, not one per archived article.
    unlisted = sorted({
        url for url in archive.get("canonicals", ())
        if (urlsplit(url).hostname or "").lower() in listed
        and ing._normalize_canonical_url(url).lower() not in listed[(urlsplit(url).hostname or "").lower()]})
    if len(unlisted) > MAX_ORIGINAL_READS:
        report["truncated"] = True
        unlisted = unlisted[:MAX_ORIGINAL_READS]
    for url in unlisted:
        try:
            status, _ = fetch(url)
        except receipts.FetchError:
            status = 0
        if status in GONE_STATUSES and ing._normalize_canonical_url(url).lower() in not_returning:
            report["excluded"] += 1
        elif status in GONE_STATUSES:
            report["gone"].append({"url": url, "status": status})
        elif status != 200:
            report["unread_pages"] += 1
    return report


def conclusive(report: dict) -> bool:
    """Whether the run read enough to say that nothing is missing."""
    return not report["unread_hosts"] and not report["truncated"] and not report["unread_pages"]


def issue_body(report: dict, run_url: str = "") -> str:
    """The issue text: counts and public URLs only."""
    lines = [ISSUE_MARKER]
    if report["missing"]:
        lines += [
            "## Published posts missing from the archive",
            "",
            f"**{len(report['missing'])}** post(s) listed in a publisher sitemap and published since "
            f"{report['window_start']} are not in the archive, by canonical URL, slug or title.",
            "",
            "The usual causes are a post published without a source record, or a source record that "
            "lacks a required field (title, canonical URL, publication date or slug). Completing the "
            "source record is enough: the daily ingestion then archives the post. A post that should "
            "stay out of the archive needs an editorial decision, recorded with its reason in "
            "`tools/archive_exclusions.json`.",
            "",
            "| Published | Post |",
            "|---|---|",
        ]
        lines += [f"| {row['published']} | {row['url']} |" for row in report["missing"]]
        lines.append("")
    if report["gone"]:
        lines += [
            "## Archived articles whose original is gone",
            "",
            f"**{len(report['gone'])}** archived article(s) name a canonical URL that its publisher no "
            "longer lists and that now answers 404 or 410.",
            "",
            "The archive page of each is `noindex` and points to that URL as canonical, so the article "
            "cannot be found through search while the original is gone. Restore the original or "
            "redirect its URL on the publisher. Canonical URLs in the archive are permanent and are "
            "not edited to follow a rename.",
            "",
            "| Status | Canonical URL |",
            "|---|---|",
        ]
        lines += [f"| {row['status']} | {row['url']} |" for row in report["gone"]]
        lines.append("")
    lines.append(
        f"Read: {', '.join(report['hosts']) or 'no publisher'} "
        f"({report['sitemap_posts']} posts listed, {report['present']} archived, "
        f"{report['excluded']} left out by decision, {report['pending']} too new to judge).")
    if report["unread_hosts"]:
        lines.append("Could not read: " + ", ".join(h["host"] for h in report["unread_hosts"]) + ".")
    if report["truncated"] or report["unread_pages"] or report["undated"]:
        lines.append(
            f"Incomplete: {report['unread_pages']} page(s) unread, {report['undated']} without a "
            f"publication date{', candidate list truncated' if report['truncated'] else ''}.")
    lines += [
        "",
        "This is a read-only signal from `tools/audit_publisher_coverage.py`. It refreshes when a "
        "list changes and closes by itself once both are empty.",
    ]
    if run_url:
        lines.append(f"\nLatest run: {run_url}")
    return "\n".join(lines) + "\n"


def render_text(report: dict) -> str:
    out = [f"window {report['window_start']} .. {report['today']}",
           f"hosts read: {', '.join(report['hosts']) or '-'}"]
    out += [f"host unread: {h['host']} ({h['reason']})" for h in report["unread_hosts"]]
    out.append("  ".join(f"{key}={report[key]}" for key in (
        "sitemap_posts", "present", "excluded", "outside_window", "pending", "unread_pages", "undated", "truncated")))
    out.append(f"missing={len(report['missing'])}")
    out += [f"  {row['published']}  {row['url']}" for row in report["missing"]]
    out.append(f"gone={len(report['gone'])}")
    out += [f"  {row['status']}  {row['url']}" for row in report["gone"]]
    return "\n".join(out)


# --------------------------------------------------------------------------
# GitHub issue lifecycle (gh CLI). One open issue, kept in step with the result.
# --------------------------------------------------------------------------


class GhError(RuntimeError):
    pass


def _run_gh(args) -> str:
    proc = subprocess.run(["gh", *args], capture_output=True, text=True, check=False)
    if proc.returncode != 0:
        raise GhError(f"gh {' '.join(args[:3])}... exited {proc.returncode}: "
                      f"{proc.stderr.strip() or proc.stdout.strip()}")
    return proc.stdout


def open_issues(repo: str) -> list[dict]:
    """Open issues whose title is exactly ISSUE_TITLE (listed, not searched: the
    search index lags and a lagging dedupe files duplicates)."""
    out = _run_gh(["api", "--paginate", f"repos/{repo}/issues?state=open&per_page=100",
                   "--jq", ".[] | select(.pull_request == null) | {number, title, body} | @json"])
    rows = [json.loads(line) for line in out.splitlines() if line.strip()]
    return [row for row in rows if row["title"] == ISSUE_TITLE]


def _table(body: str) -> list[str]:
    """The data rows of the issue's tables: what a refresh is decided on."""
    return [line for line in (body or "").splitlines()
            if line.startswith("| ") and not line.startswith(("| Published", "| Status"))]


def route_issue(repo: str, report: dict, run_url: str = "") -> str:
    """Open, refresh or close the coverage issue. Returns the action taken."""
    existing = open_issues(repo)
    if report["missing"] or report["gone"]:
        body = issue_body(report, run_url)
        if not existing:
            _run_gh(["api", "-X", "POST", f"repos/{repo}/issues", "-f", f"title={ISSUE_TITLE}", "-f", f"body={body}"])
            return "opened"
        # Refresh only when a list changed, so a standing gap is one
        # issue with one edit per change, not one per run.
        if _table(existing[0]["body"]) == _table(body):
            return "unchanged"
        _run_gh(["api", "-X", "PATCH", f"repos/{repo}/issues/{existing[0]['number']}", "-f", f"body={body}"])
        return "refreshed"
    if not existing:
        return "clean"
    if not conclusive(report):
        # Nothing was found missing, but not everything was read: keep the signal.
        return "kept"
    note = ("Closed automatically: every post in the publisher sitemaps is in the archive or left out "
            "by a recorded decision, and no other archived original is gone.")
    if run_url:
        note += f" Run: {run_url}"
    for row in existing:
        _run_gh(["api", "-X", "POST", f"repos/{repo}/issues/{row['number']}/comments", "-f", f"body={note}"])
        _run_gh(["api", "-X", "PATCH", f"repos/{repo}/issues/{row['number']}", "-f", "state=closed"])
    return "closed"


def _run_url() -> str:
    server, repo, run_id = (os.environ.get(k, "") for k in ("GITHUB_SERVER_URL", "GITHUB_REPOSITORY", "GITHUB_RUN_ID"))
    return f"{server}/{repo}/actions/runs/{run_id}" if server and repo and run_id else ""


def main(argv=None) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n\n")[0])
    parser.add_argument("--json", action="store_true", help="print the report as JSON")
    parser.add_argument("--window-days", type=int, default=WINDOW_DAYS)
    parser.add_argument("--grace-days", type=int, default=GRACE_DAYS)
    parser.add_argument("--summary-file", help="append the report to this file (the CI job summary)")
    parser.add_argument("--route-issue", action="store_true",
                        help="open, refresh or close the coverage issue (needs gh, GH_TOKEN, GITHUB_REPOSITORY)")
    args = parser.parse_args(argv)

    report = audit(receipts.build_http_fetcher(), build_archive_identity(ARTICLES_DIR),
                   today=datetime.now(timezone.utc).date(),
                   window_days=args.window_days, grace_days=args.grace_days,
                   exclusions=load_exclusions(EXCLUSIONS_FILE))
    print(json.dumps(report, indent=2) if args.json else render_text(report))
    if args.summary_file:
        with open(args.summary_file, "a", encoding="utf-8") as handle:
            handle.write("### Publisher coverage\n\n```\n" + render_text(report) + "\n```\n")

    action = "reported"
    if args.route_issue:
        repo = os.environ.get("GITHUB_REPOSITORY", "")
        if not repo:
            print("::error::GITHUB_REPOSITORY is not set; cannot route the issue", file=sys.stderr)
            return 2
        try:
            action = route_issue(repo, report, _run_url())
        except GhError as exc:
            # The audit result is already printed; a failed write is reported, never hidden.
            print(f"::error::could not route the coverage issue: {exc}", file=sys.stderr)
            return 1
    print(f"{RESULT_PREFIX} missing={len(report['missing'])} gone={len(report['gone'])} "
          f"conclusive={conclusive(report)} action={action}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
