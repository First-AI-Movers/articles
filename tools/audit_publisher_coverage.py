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

It needs no credential and sends none. It never writes to the archive, the source
base or a publisher, and it never adds an article: which posts belong in the
archive is an editorial decision. With `--route-issue` it keeps exactly one open
GitHub issue in step with the result (opened or refreshed while posts are
missing, closed once none are), through the `gh` CLI and `GH_TOKEN`.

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

WINDOW_DAYS = 180        # posts published longer ago than this are not reported
GRACE_DAYS = 3           # a post this new may simply not have been ingested yet
MAX_SITEMAP_PAGES = 60   # per publisher; a larger index is reported, never truncated
MAX_PAGE_READS = 150     # post pages read per run; more candidates => `truncated`

ISSUE_TITLE = "Publisher coverage: published posts missing from the archive"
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


def build_archive_identity(articles_dir: Path) -> dict:
    """Normalized canonical URLs, slugs and titles of every archived article."""
    urls: set[str] = set()
    slugs: set[str] = set()
    titles: set[str] = set()
    for meta in sorted(articles_dir.glob("*/metadata.json")):
        try:
            data = json.loads(meta.read_text(encoding="utf-8"))
        except (ValueError, OSError):
            continue
        if data.get("canonical_url"):
            urls.add(ing._normalize_canonical_url(data["canonical_url"]).lower())
        if data.get("slug"):
            slugs.add(str(data["slug"]).strip().lower())
        title = ing._normalize_title(data.get("title", ""))
        if title:
            titles.add(title)
    return {"urls": urls, "slugs": slugs, "titles": titles}


def _slug_of(url: str) -> str:
    return urlsplit(url).path.rstrip("/").rsplit("/", 1)[-1].lower()


def page_facts(page_html: str) -> tuple[date | None, str]:
    """(publication date, title) as the post page itself states them."""
    published = _DATE_PUBLISHED_RE.search(page_html) or _META_PUBLISHED_RE.search(page_html)
    title = _OG_TITLE_RE.search(page_html) or _TITLE_RE.search(page_html)
    return (_parse_date(published.group(1)) if published else None,
            html.unescape(title.group(1)).strip() if title else "")


def audit(fetch, archive: dict, *, today: date, publishers=PUBLISHERS, window_days=WINDOW_DAYS,
          grace_days=GRACE_DAYS, max_page_reads=MAX_PAGE_READS) -> dict:
    """Compare the publishers' sitemaps with the archive. Returns the report dict.

    `missing` lists posts published inside the window, older than the grace period,
    that the archive holds by neither canonical URL, slug nor title. A sitemap that
    cannot be read puts its host in `unread_hosts` and contributes nothing else.
    """
    window_start = today - timedelta(days=window_days)
    grace_start = today - timedelta(days=grace_days)
    report = {
        "window_start": window_start.isoformat(), "today": today.isoformat(),
        "hosts": [], "unread_hosts": [], "sitemap_posts": 0, "present": 0,
        "outside_window": 0, "pending": 0, "unread_pages": 0, "undated": 0,
        "truncated": False, "missing": [],
    }
    candidates: list[str] = []
    for publisher in publishers:
        try:
            entries = sitemap_entries(publisher, fetch)
        except SitemapUnread as exc:
            report["unread_hosts"].append({"host": publisher.host, "reason": str(exc)})
            continue
        report["hosts"].append(publisher.host)
        report["sitemap_posts"] += len(entries)
        for url, lastmod in entries:
            if (ing._normalize_canonical_url(url).lower() in archive["urls"]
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
    return report


def conclusive(report: dict) -> bool:
    """Whether the run read enough to say that nothing is missing."""
    return not report["unread_hosts"] and not report["truncated"] and not report["unread_pages"]


def issue_body(report: dict, run_url: str = "") -> str:
    """The issue text: counts and public URLs only."""
    lines = [
        ISSUE_MARKER,
        "## Published posts missing from the archive",
        "",
        f"**{len(report['missing'])}** post(s) listed in a publisher sitemap and published since "
        f"{report['window_start']} are not in the archive, by canonical URL, slug or title.",
        "",
        "The usual causes are a post published without a source record, or a source record that "
        "lacks a required field (title, canonical URL, publication date or slug). Completing the "
        "source record is enough: the daily ingestion then archives the post. A post that should "
        "stay out of the archive needs an editorial decision, not a code change.",
        "",
        "| Published | Post |",
        "|---|---|",
    ]
    lines += [f"| {row['published']} | {row['url']} |" for row in report["missing"]]
    lines += [
        "",
        f"Read: {', '.join(report['hosts']) or 'no publisher'} "
        f"({report['sitemap_posts']} posts listed, {report['present']} archived, "
        f"{report['pending']} too new to judge).",
    ]
    if report["unread_hosts"]:
        lines.append("Could not read: " + ", ".join(h["host"] for h in report["unread_hosts"]) + ".")
    if report["truncated"] or report["unread_pages"] or report["undated"]:
        lines.append(
            f"Incomplete: {report['unread_pages']} page(s) unread, {report['undated']} without a "
            f"publication date{', candidate list truncated' if report['truncated'] else ''}.")
    lines += [
        "",
        "This is a read-only signal from `tools/audit_publisher_coverage.py`. It refreshes when the "
        "list changes and closes by itself once nothing is missing.",
    ]
    if run_url:
        lines.append(f"\nLatest run: {run_url}")
    return "\n".join(lines) + "\n"


def render_text(report: dict) -> str:
    out = [f"window {report['window_start']} .. {report['today']}",
           f"hosts read: {', '.join(report['hosts']) or '-'}"]
    out += [f"host unread: {h['host']} ({h['reason']})" for h in report["unread_hosts"]]
    out.append("  ".join(f"{key}={report[key]}" for key in (
        "sitemap_posts", "present", "outside_window", "pending", "unread_pages", "undated", "truncated")))
    out.append(f"missing={len(report['missing'])}")
    out += [f"  {row['published']}  {row['url']}" for row in report["missing"]]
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
    return [line for line in (body or "").splitlines() if line.startswith("| 2")]


def route_issue(repo: str, report: dict, run_url: str = "") -> str:
    """Open, refresh or close the coverage issue. Returns the action taken."""
    existing = open_issues(repo)
    if report["missing"]:
        body = issue_body(report, run_url)
        if not existing:
            _run_gh(["api", "-X", "POST", f"repos/{repo}/issues", "-f", f"title={ISSUE_TITLE}", "-f", f"body={body}"])
            return "opened"
        # Refresh only when the list of posts changed, so a standing gap is one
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
    note = "Closed automatically: every post in the publisher sitemaps is in the archive."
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
                   window_days=args.window_days, grace_days=args.grace_days)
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
    print(f"{RESULT_PREFIX} missing={len(report['missing'])} conclusive={conclusive(report)} action={action}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
