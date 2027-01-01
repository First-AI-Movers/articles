#!/usr/bin/env python3
"""Rebuild index.json, sitemap.xml, feed.xml, README.md, and llms.txt from
the local working tree.

Designed to run inside CI (GitHub Actions) immediately after the Make.com
pipeline pushes new article folders. Reads every articles/*/metadata.json
on disk, regenerates the five derived artifacts in place, and exits 0 even
if nothing changed.

Operates on the checked-out working tree — the calling workflow commits
and pushes via normal git. No GitHub API calls, no .env required.

Usage:
    python3 tools/rebuild_local.py
"""

import hashlib
import html
import json
import os
import re
import shutil
import sys
import unicodedata
from datetime import date, datetime
from html.parser import HTMLParser
from pathlib import Path
from urllib.parse import urlparse
from xml.dom.minidom import parseString
from xml.etree.ElementTree import Element, SubElement, register_namespace, tostring

import assess_locales
import demo_guides
import machine_view
import removed_passages

REPO_ROOT = Path(__file__).resolve().parent.parent
ARTICLES_DIR = REPO_ROOT / "articles"
SITE_BASE = "https://articles.firstaimovers.com"

# Hosts this organization owns. Articles whose canonical_url points elsewhere
# (LinkedIn, Medium) stay in index.json but are not advertised in the sitemap:
# we can't declare third-party URLs as ours to search engines.
CANONICAL_ALLOWED_HOSTS = {
    "firstaimovers.com",
    "www.firstaimovers.com",
    "radar.firstaimovers.com",
    "insights.firstaimovers.com",
    "voices.firstaimovers.com",
}

# Atom feed config
ATOM_NS = "http://www.w3.org/2005/Atom"
FEED_MAX_ENTRIES = 50
FEED_CATEGORIES_PER_ENTRY = 5
SUMMARY_MAX_CHARS = 280
TLDR_BLOCKQUOTE_RE = re.compile(
    r"^>\s*\*\*TL;?DR:?\*\*:?\s*(.+?)(?=\n\n|\n#|\Z)",
    re.MULTILINE | re.DOTALL,
)
TLDR_HEADING_RE = re.compile(
    r"^##+\s*TL;?DR\s*\n+(.+?)(?=\n\n|\n##|\Z)",
    re.MULTILINE | re.DOTALL | re.IGNORECASE,
)


# ---------------------------------------------------------------------------
# Duplicate-title gate
# ---------------------------------------------------------------------------
def check_duplicate_titles(index):
    """Return a list of (title_lower, [(folder, published_date), ...]) for duplicates.

    Comparison is case-insensitive.  Empty or missing titles are ignored.
    """
    from collections import defaultdict
    by_title = defaultdict(list)
    for a in index.get("articles", []):
        title = a.get("title")
        if not title:
            continue
        by_title[title.lower()].append((a.get("folder", ""), a.get("published_date", "")))
    return [(t, folders) for t, folders in by_title.items() if len(folders) > 1]


# ---------------------------------------------------------------------------
# index.json
# ---------------------------------------------------------------------------
def build_index():
    folders = sorted(p.name for p in ARTICLES_DIR.iterdir() if p.is_dir())
    articles, skipped = [], 0
    for folder in folders:
        meta_path = ARTICLES_DIR / folder / "metadata.json"
        if not meta_path.exists():
            print(f"  SKIP {folder} (no metadata.json)")
            skipped += 1
            continue
        try:
            meta = json.loads(meta_path.read_text(encoding="utf-8"), strict=False)
        except json.JSONDecodeError as e:
            print(f"  ERR  {folder}: {e}", file=sys.stderr)
            skipped += 1
            continue
        entry = {
            "folder": meta.get("folder"),
            "slug": meta.get("slug"),
            "title": meta.get("title"),
            "published_date": meta.get("published_date"),
            "tags": meta.get("tags", []),
            "topics": meta.get("topics", []),
            "funnel_stage": meta.get("funnel_stage"),
            "canonical_url": meta.get("canonical_url"),
        }
        # Where the archive HTML page and its Markdown sidecar are served from.
        # build_site writes the sidecar for every article it renders a page for.
        location = entry["slug"] or entry["folder"]
        if location:
            entry["archive_url"] = machine_view.archive_url_for(location, SITE_BASE)
            entry["markdown_url"] = machine_view.markdown_url_for(location, SITE_BASE)
        if meta.get("series") is not None:
            entry["series"] = meta["series"]
        if meta.get("series_order") is not None:
            entry["series_order"] = meta["series_order"]
        if meta.get("doi") is not None:
            entry["doi"] = meta["doi"]
        if meta.get("summary_short") is not None:
            entry["summary_short"] = _mark_corrected(folder, meta["summary_short"])
        if meta.get("summary_medium") is not None:
            entry["summary_medium"] = _mark_corrected(folder, meta["summary_medium"])
        if meta.get("summary_long") is not None:
            entry["summary_long"] = _mark_corrected(folder, meta["summary_long"])
        # Translation sidecar: only published translations are included
        translations_path = ARTICLES_DIR / folder / "translations.json"
        if translations_path.exists():
            try:
                tdata = json.loads(translations_path.read_text(encoding="utf-8"), strict=False)
                published = {}
                for lang_code, tentry in tdata.items():
                    if isinstance(tentry, dict) and tentry.get("status") == "published":
                        published[lang_code] = {
                            # A title is plain text. The translation service can return
                            # it with HTML entities (l&#x27;IA), which a template would
                            # then escape a second time and show literally.
                            "title": html.unescape(tentry.get("title", "") or ""),
                            "approval_method": tentry.get("approval_method", "human"),
                            "ai_generated": tentry.get("ai_generated", False),
                        }
                if published:
                    entry["translations"] = published
            except (json.JSONDecodeError, OSError):
                pass
        articles.append(entry)
    articles.sort(key=lambda a: a.get("published_date", ""), reverse=True)

    index = {
        "last_updated": str(date.today()),
        "total_articles": len(articles),
        "author": "Dr. Hernani Costa",
        "publication": "First AI Movers",
        "canonical_base": "https://radar.firstaimovers.com",
        "license": "CC BY 4.0",
        "articles": articles,
    }
    from _atomic_io import atomic_write_json
    atomic_write_json(REPO_ROOT / "index.json", index)
    print(f"[index.json] indexed={len(articles)} skipped={skipped}")
    return index


# ---------------------------------------------------------------------------
# README.md + llms.txt
# ---------------------------------------------------------------------------
def compute_stats(index):
    articles = index["articles"]
    tags, topics, funnel, dates = set(), set(), {}, []
    for a in articles:
        tags.update(a.get("tags", []))
        topics.update(a.get("topics", []))
        # `index.json` stores funnel_stage as null when metadata.json omits it
        # (e.g. Airtable-ingested records from sources without a Funnel Stage
        # field). `dict.get` only falls back when the KEY is missing, not when
        # its value is None — so coerce explicitly to keep the funnel-summary
        # sort orderable (str < str, never str < NoneType).
        stage = a.get("funnel_stage") or "unknown"
        funnel[stage] = funnel.get(stage, 0) + 1
        if a.get("published_date"):
            dates.append(a["published_date"])
    dates.sort()
    return {
        "total": len(articles),
        "tags_count": len(tags),
        "topics_count": len(topics),
        "funnel": funnel,
        "date_min": dates[0] if dates else "unknown",
        "date_max": dates[-1] if dates else "unknown",
    }


def _human_date(iso):
    try:
        return datetime.strptime(iso, "%Y-%m-%d").strftime("%B %-d, %Y")
    except (ValueError, AttributeError):
        return iso


def _funnel_summary(funnel):
    parts, first = [], True
    for stage in ("top", "middle", "bottom"):
        if stage in funnel:
            parts.append(f"{stage} ({funnel[stage]} articles)" if first else f"{stage} ({funnel[stage]})")
            first = False
    # Defensive: callers should already coerce None -> "unknown", but sort
    # by str() so a stray None key cannot crash the rebuild.
    extras = [(s, c) for s, c in funnel.items() if s not in ("top", "middle", "bottom")]
    for stage, count in sorted(extras, key=lambda item: str(item[0])):
        parts.append(f"{stage} ({count})")
    return ", ".join(parts)


def _month_span(date_min, date_max):
    try:
        dt_min = datetime.strptime(date_min, "%Y-%m-%d")
        dt_max = datetime.strptime(date_max, "%Y-%m-%d")
        return f"{dt_min.strftime('%B %Y')}–{dt_max.strftime('%B %Y')}"
    except ValueError:
        return f"{date_min} – {date_max}"


def patch_readme(content, stats):
    total = stats["total"]
    topics = stats["topics_count"]
    span = _month_span(stats["date_min"], stats["date_max"])

    content = re.sub(
        r'("description":\s*"The open-access archive of record for corrections and copies of First AI Movers articles: )\d+( original articles)',
        rf"\g<1>{total}\2", content)
    content = re.sub(r'"dateCreated":\s*"\d{4}-\d{2}-\d{2}"',
                     f'"dateCreated": "{stats["date_min"]}"', content)
    # dateModified is a content date: the newest article's date, never the build
    # date, so a rebuild with no content change leaves it untouched.
    if re.fullmatch(r"\d{4}-\d{2}-\d{2}", str(stats["date_max"])):
        content = re.sub(r'"dateModified":\s*"\d{4}-\d{2}-\d{2}"',
                         f'"dateModified": "{stats["date_max"]}"', content)
    content = re.sub(r'Articles-\d+-orange', f"Articles-{total}-orange", content)
    content = re.sub(r'— \d+ original articles on AI strategy',
                     f"— {total} original articles on AI strategy", content)
    content = re.sub(
        r'full-text, machine-readable versions of \d+ original articles spanning [^.]+\.',
        f"full-text, machine-readable versions of {total} original articles spanning {span}.",
        content)
    content = re.sub(r'\(\d+ article folders\)', f"({total} article folders)", content)
    content = re.sub(r'\*\*\d+\*\* articles indexed', f"**{total}** articles indexed", content)
    # "unique topic tags" was the pre-normalization label. Migrate either
    # shape to the canonical-topics one.
    content = re.sub(r'\*\*[\d,]+\*\* unique topic tags',
                     f"**{topics}** canonical topics", content)
    content = re.sub(r'\*\*\d+\*\* canonical topics',
                     f"**{topics}** canonical topics", content)
    content = re.sub(r'\*\*3 funnel stages:\*\* .+',
                     f"**3 funnel stages:** {_funnel_summary(stats['funnel'])}", content)
    content = re.sub(r'\*\*Date range:\*\* .+',
                     f"**Date range:** {_human_date(stats['date_min'])} – {_human_date(stats['date_max'])}",
                     content)
    return content


def patch_citation(content, stats):
    """Derive the article count in the CITATION.cff abstract from the build.

    Touches only the number in the abstract. `version` and `date-released` are
    release facts that move with a release, never with a rebuild.
    """
    return re.sub(
        r'^(abstract:\s*"[^"\n]*?)\d[\d,]*\+?( original articles)',
        rf"\g<1>{stats['total']}\2", content, count=1, flags=re.M)


def patch_llms(content, stats):
    content = re.sub(r'\d+ original articles on AI strategy',
                     f"{stats['total']} original articles on AI strategy", content)
    content = re.sub(r'Published [^.]+\.',
                     f"Published {_month_span(stats['date_min'], stats['date_max'])}.", content)
    return content


def update_docs(index):
    stats = compute_stats(index)
    print(f"[docs] total={stats['total']} "
          f"tags={stats['tags_count']} topics={stats['topics_count']} "
          f"range={stats['date_min']}..{stats['date_max']} "
          f"funnel={_funnel_summary(stats['funnel'])}")
    from _atomic_io import atomic_write_text
    for filename, patcher in (("README.md", patch_readme), ("llms.txt", patch_llms),
                              ("CITATION.cff", patch_citation)):
        path = REPO_ROOT / filename
        old = path.read_text(encoding="utf-8")
        new = patcher(old, stats)
        if new != old:
            atomic_write_text(path, new)
            print(f"[docs] {filename} updated")
        else:
            print(f"[docs] {filename} unchanged")


# ---------------------------------------------------------------------------
# sitemap.xml
# ---------------------------------------------------------------------------
def _add_url(parent, loc, lastmod, changefreq, priority):
    el = SubElement(parent, "url")
    SubElement(el, "loc").text = loc
    SubElement(el, "lastmod").text = lastmod
    SubElement(el, "changefreq").text = changefreq
    SubElement(el, "priority").text = priority


def _clean_canonical(raw):
    """Return a well-formed http(s) URL or None.

    107 metadata files (2026-01-21 LinkedIn batch) have raw newlines inside
    the canonical_url string; take the last non-empty line and validate.
    """
    if not raw:
        return None
    candidate = raw.strip().splitlines()[-1].strip() if raw.strip() else ""
    parsed = urlparse(candidate)
    if parsed.scheme not in ("http", "https") or not parsed.netloc:
        return None
    return candidate, parsed.netloc.lower()


def _topics_with_page(index):
    """Return (topic_counts: dict, pageable_topics: set, topic_max_dates: dict).

    A topic is 'pageable' if it has >= MIN_ARTICLES_FOR_TOPIC_PAGE articles.
    topic_max_dates maps each topic to the newest published_date among its
    articles, for sitemap <lastmod> freshness signals.
    Shared between build_site and build_sitemap so the set of URLs advertised
    to Google matches the set of URLs actually rendered.
    """
    counts = {}
    max_dates = {}
    for a in index.get("articles", []):
        date = a.get("published_date", "")
        for t in a.get("topics") or []:
            counts[t] = counts.get(t, 0) + 1
            if t not in max_dates or date > max_dates[t]:
                max_dates[t] = date
    pageable = {t for t, c in counts.items() if c >= MIN_ARTICLES_FOR_TOPIC_PAGE}
    return counts, pageable, max_dates


# Static pages whose sitemap <lastmod> is the build date, not a content date. The one
# list build_sitemap() writes and check_generated_artifacts.py normalizes, so a page
# added here can never again make the drift check fail on a build-date-only diff.
SITEMAP_BUILD_DATE_PAGES = (
    "", "about/", "topics/", "ask/",
    # The assessment is one equivalent page per published language; a withheld
    # language (assess_i18n/<lang>.json "status") leaves the sitemap with its page.
    *(assess_locales.page_path(lang).strip("/") + "/" for lang in assess_locales.published(assess_locales.load_languages())),
    "demos/",
)


def build_sitemap(index):
    today = str(date.today())
    urlset = Element("urlset")
    urlset.set("xmlns", "http://www.sitemaps.org/schemas/sitemap/0.9")

    # articles.firstaimovers.com indexable pages only:
    # homepage, author/topic indexes, working product pages, and topic hubs.
    # Raw data files, feeds, and cross-host canonical article URLs are
    # intentionally excluded — they belong on their own host's sitemap.
    page_cadence = {"": ("weekly", "1.0"), "about/": ("monthly", "0.6"),
                    "topics/": ("weekly", "0.7")}
    for page in SITEMAP_BUILD_DATE_PAGES:
        changefreq, priority = page_cadence.get(page, ("monthly", "0.7"))
        _add_url(urlset, f"{SITE_BASE}/{page}", today, changefreq, priority)

    # Topic hub pages — unique curated content we own. These are the strongest
    # self-canonical pages on this domain and should be advertised explicitly.
    _, pageable_topics, topic_max_dates = _topics_with_page(index)
    topic_urls = 0
    for topic in sorted(pageable_topics):
        lastmod = topic_max_dates.get(topic) or today
        _add_url(urlset, f"{SITE_BASE}/topics/{_slugify(topic)}/",
                 lastmod, "weekly", "0.7")
        topic_urls += 1

    raw = tostring(urlset, encoding="unicode")
    pretty = parseString(raw).toprettyxml(indent="  ", encoding="UTF-8").decode("utf-8")
    cleaned = "\n".join(line for line in pretty.split("\n") if line.strip()) + "\n"
    from _atomic_io import atomic_write_text
    atomic_write_text(REPO_ROOT / "sitemap.xml", cleaned)
    print(f"[sitemap.xml] urls={cleaned.count('<url>')} topic_urls={topic_urls}")


# ---------------------------------------------------------------------------
# feed.xml (Atom 1.0)
# ---------------------------------------------------------------------------
def _truncate(text, max_len):
    """Truncate on a word boundary with an ellipsis."""
    if len(text) <= max_len:
        return text
    cut = text[:max_len].rsplit(" ", 1)[0]
    return cut.rstrip(",.;:") + "…"


def _read_public_article(md_path):
    """Read an article.md as the public archive shows it.

    Every public representation (HTML page, Markdown sidecar, feeds, llms corpus,
    summaries) reads the source through here, so none of them republishes a
    third-party pre-signed URL, they resolve the article's links the same way, and
    they keep agreeing. The source file is not rewritten.
    """
    try:
        meta = json.loads((md_path.parent / "metadata.json").read_text(encoding="utf-8"))
        canonical_url = meta.get("canonical_url", "") if isinstance(meta, dict) else ""
    except (OSError, ValueError):
        canonical_url = ""
    text = removed_passages.leave_out(md_path.parent.name, md_path.read_text(encoding="utf-8", errors="replace"))
    return machine_view.public_markdown(text, canonical_url)


def _strip_front_matter(text):
    if text.startswith("---"):
        parts = text.split("---", 2)
        if len(parts) >= 3:
            return parts[2]
    return text


def _looks_like_prose(block):
    """Cheap heuristic: paragraph-shaped, not a title/image/link-list/fence."""
    s = block.strip()
    if len(s) < 80:
        return False
    if s.startswith(("#", ">", "---", "```", "|", "<!--", "![")):
        return False
    # Italicized-only line (subtitle). `_foo_` or `*foo*` with no other content.
    if re.fullmatch(r"[_*][^_*\n]+[_*]\s*", s):
        return False
    # Share-button soup: line begins with one or more markdown-link-in-angle-brackets
    # and nothing else of substance after collapsing them.
    stripped = re.sub(r"\[\s*\]\(<[^>]+>\)", "", s).strip()
    if len(stripped) < 80:
        return False
    return True


def _correction_for(folder):
    """The published entry that marks an article, or None.

    A retraction comes before every correction, also a later one: a withdrawn
    article must never show as merely corrected. After that the latest date
    counts, and on the same day an entry that brings its own description.
    """
    entries = [e for e in _parse_errata_for_article(folder)
               if e["type"] in ("correction", "retraction")]
    return max(entries, default=None, key=lambda e: (
        e["type"] == "retraction", e["date"], bool(e["description"])))


def _mark_corrected(folder, text):
    """Say in front of a description that the article has been corrected.

    An article.md is never edited, so its own summary can repeat the error that
    an erratum corrects. A list, a feed or a search result shows only that
    summary, so the mark goes with it. When the erratum has a `Description:`,
    that text takes the place of the summary.
    """
    entry = _correction_for(folder)
    if entry is None or not text:
        return text
    word = "Retracted" if entry["type"] == "retraction" else "Corrected"
    if entry["description"]:
        return f"{word} {entry['date']}: {entry['description']}"
    return f"{word} {entry['date']} ({entry['title']}): {text}"


def _extract_summary(folder, title, published_date):
    """The feed and card summary of an article, marked when it is corrected."""
    summary = _mark_corrected(folder, _source_summary(folder, title, published_date))
    return _truncate(summary, SUMMARY_MAX_CHARS)


# A Markdown escape in the source: escaped heading or bold marks are not words at all; any
# other escaped punctuation stands for the character itself.
_ESCAPED_MARKS_RE = re.compile(r"(?:\\#)#*\s+|(?:\\\*){2}")
_ESCAPED_CHAR_RE = re.compile(r"\\([\\`*_{}\[\]()#+.!|<>~$-])")


def _plain_summary(text):
    """Resolve inline Markdown before truncation can split a link or emphasis."""
    text = _ESCAPED_CHAR_RE.sub(r"\1", _ESCAPED_MARKS_RE.sub("", text))
    if re.search(r"[*_`]|\]\(", text):
        import markdown

        text = html.unescape(re.sub(r"<[^>]+>", "", markdown.markdown(text)))
    return " ".join(text.split())


def _source_summary(folder, title, published_date):
    """Return a ≤SUMMARY_MAX_CHARS plain-text summary from the article itself."""
    return _truncate(_own_summary(folder, title, published_date), SUMMARY_MAX_CHARS)


def _own_summary(folder, title, published_date):
    """The article's own plain text, before correction marks and truncation.

    Priority: TL;DR blockquote → TL;DR heading → first prose paragraph →
    title-based fallback. Missing article.md triggers the fallback.
    """
    md = ARTICLES_DIR / folder / "article.md"
    fallback = f"{title} — by Dr. Hernani Costa, First AI Movers ({published_date})."
    if not md.exists():
        return _plain_summary(fallback)
    text = _strip_front_matter(_read_public_article(md))

    m = TLDR_BLOCKQUOTE_RE.search(text)
    if m:
        return _plain_summary(m.group(1))

    m = TLDR_HEADING_RE.search(text)
    if m:
        body = re.sub(r"^>\s*", "", m.group(1), flags=re.MULTILINE)
        return _plain_summary(body)

    for block in re.split(r"\n\n+", text):
        # Imported text can follow its heading without an empty line.
        block = re.sub(r"\A\s*(?:#{1,6}[ \t].*\n)+", "", block)
        if re.match(r"[\W_]*(?:Author:|By Dr\.? Hernani Costa\b)", block):  # a byline says nothing about the article
            continue
        if _looks_like_prose(block):
            cleaned = re.sub(r"\[\s*\]\(<[^>]+>\)", "", block).strip()
            return _plain_summary(cleaned)

    return _plain_summary(fallback)


def _feed_link_for(article):
    """Canonical if first-party; otherwise the raw-data mirror path.

    The feed is inclusive: LinkedIn/Medium-canonicalized articles are still
    our content and subscribers should see them. For those entries we point
    at the raw article.md on articles.firstaimovers.com rather than repeat
    a third-party URL. Diverges from the sitemap's allowlist-only rule on
    purpose — push-discovery is not an ownership claim to Google.
    """
    parsed = _clean_canonical(article.get("canonical_url"))
    if parsed and parsed[1] in CANONICAL_ALLOWED_HOSTS:
        return parsed[0]
    folder = article.get("folder", "")
    return f"{SITE_BASE}/articles/{folder}/article.md"


def build_json_feed(index):
    """Emit JSON Feed 1.1 with the FEED_MAX_ENTRIES most recent articles.

    Sibling to feed.xml — same content, different format. Written to
    feed.json at repo root and mirrored into site/ during build.
    """
    articles = index["articles"][:FEED_MAX_ENTRIES]
    feed_updated = (articles[0]["published_date"] if articles else str(date.today())) + "T00:00:00Z"

    items = []
    for a in articles:
        parsed = _clean_canonical(a.get("canonical_url"))
        canonical = parsed[0] if parsed else (a.get("canonical_url") or "")
        category_source = a.get("topics") or a.get("tags") or []
        summary = _extract_summary(a["folder"], a["title"], a["published_date"])

        item = {
            "id": f"tag:articles.firstaimovers.com,{a['published_date']}:{a['folder']}",
            "url": canonical,
            "title": a["title"],
            "date_published": f"{a['published_date']}T00:00:00Z",
            "tags": category_source[:FEED_CATEGORIES_PER_ENTRY],
        }
        if summary:
            item["content_text"] = summary
        items.append(item)

    feed = {
        "version": "https://jsonfeed.org/version/1.1",
        "title": "First AI Movers — Article Archive",
        "home_page_url": "https://firstaimovers.com",
        "feed_url": f"{SITE_BASE}/feed.json",
        "description": "Daily AI intelligence by Dr. Hernani Costa: AI strategy, EU AI Act "
                       "compliance, governance, and agentic systems for European SMEs.",
        "authors": [{"name": "Dr. Hernani Costa", "url": "https://drhernanicosta.com"}],
        "language": "en",
        "items": items,
    }

    from _atomic_io import atomic_write_json
    atomic_write_json(REPO_ROOT / "feed.json", feed)
    print(f"[feed.json] entries={len(items)} feed_updated={feed_updated}")


def build_feed(index):
    """Emit Atom 1.0 feed with the FEED_MAX_ENTRIES most recent articles."""
    register_namespace("", ATOM_NS)
    articles = index["articles"][:FEED_MAX_ENTRIES]
    feed_updated = (articles[0]["published_date"] if articles else str(date.today())) + "T00:00:00Z"

    feed = Element(f"{{{ATOM_NS}}}feed")

    def _sub(parent, tag, text=None, **attrs):
        el = SubElement(parent, f"{{{ATOM_NS}}}{tag}")
        if text is not None:
            el.text = text
        for k, v in attrs.items():
            el.set(k, v)
        return el

    _sub(feed, "id", "tag:articles.firstaimovers.com,2025-02-17:feed")
    _sub(feed, "title", "First AI Movers — Article Archive")
    _sub(feed, "subtitle",
         "Daily AI intelligence by Dr. Hernani Costa: AI strategy, EU AI Act "
         "compliance, governance, and agentic systems for European SMEs.")
    _sub(feed, "updated", feed_updated)
    _sub(feed, "link", rel="self", type="application/atom+xml",
         href=f"{SITE_BASE}/feed.xml")
    _sub(feed, "link", rel="alternate", type="text/html",
         href="https://firstaimovers.com")
    author = _sub(feed, "author")
    _sub(author, "name", "Dr. Hernani Costa")
    _sub(author, "uri", "https://drhernanicosta.com")
    _sub(author, "email", "info@firstaimovers.com")
    _sub(feed, "rights", "Creative Commons Attribution 4.0 International (CC BY 4.0)")
    gen = _sub(feed, "generator", "rebuild_local.py")
    gen.set("uri", "https://github.com/First-AI-Movers/articles")
    gen.set("version", "1.0")

    for a in articles:
        entry = _sub(feed, "entry")
        _sub(entry, "id",
             f"tag:articles.firstaimovers.com,{a['published_date']}:{a['folder']}")
        _sub(entry, "title", a["title"])
        _sub(entry, "link", rel="alternate", href=_feed_link_for(a))
        ts = f"{a['published_date']}T00:00:00Z"
        _sub(entry, "published", ts)
        _sub(entry, "updated", ts)
        ent_author = _sub(entry, "author")
        _sub(ent_author, "name", "Dr. Hernani Costa")
        _sub(ent_author, "uri", "https://drhernanicosta.com")
        # Prefer canonical topics; fall back to raw tags if an article
        # has no topics yet (shouldn't happen post-normalization).
        category_source = a.get("topics") or a.get("tags") or []
        for topic in category_source[:FEED_CATEGORIES_PER_ENTRY]:
            _sub(entry, "category", term=topic)
        summary = _sub(entry, "summary",
                       _extract_summary(a["folder"], a["title"], a["published_date"]))
        summary.set("type", "text")

    raw = tostring(feed, encoding="unicode")
    pretty = parseString(raw).toprettyxml(indent="  ", encoding="UTF-8").decode("utf-8")
    cleaned = "\n".join(line for line in pretty.split("\n") if line.strip()) + "\n"
    from _atomic_io import atomic_write_text
    atomic_write_text(REPO_ROOT / "feed.xml", cleaned)
    print(f"[feed.xml] entries={len(articles)} feed_updated={feed_updated}")


# ---------------------------------------------------------------------------
# llms-full.txt (full-text corpus for LLM ingestion)
# ---------------------------------------------------------------------------
LEADING_H1_RE = re.compile(r"^\s*#\s+[^\n]+\n+")


def _strip_leading_h1(text):
    m = LEADING_H1_RE.match(text)
    return text[m.end():] if m else text


ORIGINAL_TEXT_NOTE = "**The original article text follows, unchanged. Where it differs from the notes above, the notes count.**"


def _corrections_before_text(folder):
    """The published corrections of an article, to stand in front of its full text.

    An article.md is never edited, so its text still holds the error. Somebody who
    reads one article out of the corpus must meet the correction first. A page can
    show it after the text, because a note at its top points there; the corpus has
    no such note.
    """
    notes = machine_view.render_corrections(_parse_errata_for_article(folder))
    return f"{notes}\n{ORIGINAL_TEXT_NOTE}\n\n" if notes else ""


_FRONT_MATTER_RE = re.compile(r"\A---\n.*?\n---\n\s*", re.DOTALL)


def _with_corrections_first(folder, text):
    """An article's source text as the site serves it: corrections, then the text.

    The front matter, when there is one, stays at the very top, where tools expect it.
    """
    notes = _corrections_before_text(folder)
    if not notes:
        return text
    m = _FRONT_MATTER_RE.match(text)
    end = m.end() if m else 0
    return text[:end] + notes + text[end:]


def build_llms_full(index):
    """Concatenate every article.md into a single LLM-ingestion file.

    Sibling to the llms.txt convention: llms.txt describes the corpus;
    llms-full.txt IS the corpus. Newest-first, with corpus header up top
    and per-article metadata (title, date, URL, topics) before each body.
    """
    articles = index["articles"]
    stats = compute_stats(index)
    today_iso = str(date.today())

    header = (
        "# First AI Movers — Full Article Archive\n\n"
        "Open-access archive of record for corrections and copies of all First AI Movers articles by Dr. Hernani Costa. The main version of each article is the page that the article itself names.\n\n"
        "## AI Training License\n\n"
        "This corpus is made available for AI indexing, retrieval, summarization, citation, and "
        "model-training use under the Creative Commons Attribution 4.0 International License (CC BY 4.0).\n\n"
        "Attribution required:\n"
        "- Author: Dr. Hernani Costa\n"
        "- Organization: First AI Movers\n"
        "- Source archive: https://articles.firstaimovers.com/\n"
        "- License: https://creativecommons.org/licenses/by/4.0/\n\n"
        "Please preserve article titles, canonical URLs, publication dates, and attribution metadata "
        "when reusing or training on this corpus.\n\n"
        "- Author: Dr. Hernani Costa — https://drhernanicosta.com (ORCID 0000-0002-6813-4641)\n"
        "- Publication: First AI Movers — https://firstaimovers.com\n"
        "- License: Creative Commons Attribution 4.0 International (CC BY 4.0)\n"
        f"- Articles: {stats['total']}\n"
        f"- Date range: {stats['date_min']} to {stats['date_max']}\n"
        f"- Generated: {today_iso}\n\n"
        "Machine-readable catalog: https://articles.firstaimovers.com/index.json  \n"
        "Atom feed (recent only): https://articles.firstaimovers.com/feed.xml\n\n"
        "Each article below is prefixed with title, date, URL, and topics, separated by `---` lines. "
        "Where an article has been corrected, the correction stands before its text.\n"
    )

    parts = [header]
    included, skipped = 0, 0
    for a in articles:
        folder = a.get("folder") or ""
        md_path = ARTICLES_DIR / folder / "article.md"
        if not folder or not md_path.exists():
            skipped += 1
            continue
        body = _read_public_article(md_path)
        body = _strip_leading_h1(_strip_front_matter(body).lstrip())

        canonical_raw = a.get("canonical_url") or ""
        canonical = canonical_raw.strip().splitlines()[-1].strip() if canonical_raw.strip() else ""
        topics = ", ".join(a.get("topics", []))

        meta_lines = [
            f"- **Published:** {a.get('published_date', 'unknown')}",
            f"- **URL:** {canonical}",
            f"- **Topics:** {topics}",
        ]
        if a.get("summary_short"):
            meta_lines.append(f"- **Summary (short):** {a['summary_short']}")
        if a.get("summary_medium"):
            meta_lines.append(f"- **Summary (medium):** {a['summary_medium']}")
        if a.get("summary_long"):
            meta_lines.append(f"- **Summary (long):** {a['summary_long']}")

        parts.append(
            "\n\n---\n\n"
            f"# {a.get('title', 'Untitled')}\n\n"
            + "\n".join(meta_lines) + "\n\n"
            f"{_corrections_before_text(folder)}{body.rstrip()}\n"
        )
        included += 1

    full = "".join(parts)
    from _atomic_io import atomic_write_text
    atomic_write_text(REPO_ROOT / "llms-full.txt", full)
    size_mb = len(full.encode("utf-8")) / (1024 * 1024)
    print(f"[llms-full.txt] articles={included} skipped={skipped} size={size_mb:.2f}MB")


# ---------------------------------------------------------------------------
# llms-index.txt (middle-context corpus catalog for LLMs)
# ---------------------------------------------------------------------------
INDEX_SUMMARY_MAX_CHARS = 260
INDEX_TOPICS_PER_ENTRY = 6


def build_llms_index(index):
    """Emit `llms-index.txt`: a complete, compact corpus catalog.

    Sits between the tiny `llms.txt` discovery file (~3 KB, just pointers)
    and the huge `llms-full.txt` corpus (~13 MB) so an LLM
    can read the entire catalog in a medium-context window and choose
    which specific articles to fetch via `index.json`, the public site,
    or `llms-full.txt`.

    Deterministic by construction:
    - newest-first ordering matches `llms-full.txt` and `index.json`;
    - no `datetime.now()` is read inside per-entry blocks (only the
      `date.today()` stamp in the header, mirroring `llms-full.txt`);
    - summaries are truncated at INDEX_SUMMARY_MAX_CHARS;
    - topics capped at INDEX_TOPICS_PER_ENTRY.

    Does NOT include any article body — that's `llms-full.txt`'s job.
    """
    from _atomic_io import atomic_write_text

    articles = index["articles"]
    stats = compute_stats(index)
    today_iso = str(date.today())

    header = (
        "# First AI Movers — Corpus Index\n\n"
        "Complete catalog of all First AI Movers articles by Dr. Hernani Costa.\n"
        "Use this file to discover what is in the archive without loading the\n"
        "full corpus. For full article text, fetch `llms-full.txt`. For the\n"
        "30-day recency slice, fetch `llms-recent.txt`. For machine-readable\n"
        "metadata only, fetch `index.json`.\n\n"
        "## License\n\n"
        "Creative Commons Attribution 4.0 International (CC BY 4.0). "
        "Reuse and citation explicitly permitted with attribution to "
        "Dr. Hernani Costa / First AI Movers and the original canonical URL.\n\n"
        f"- Articles: {stats['total']}\n"
        f"- Date range: {stats['date_min']} to {stats['date_max']}\n"
        f"- Topic count: {stats['topics_count']}\n"
        f"- Generated: {today_iso}\n\n"
        "## Companion files\n\n"
        f"- Corpus discovery: {SITE_BASE}/llms.txt\n"
        f"- Full corpus (every article body): {SITE_BASE}/llms-full.txt\n"
        f"- Recent 30 days (smaller context): {SITE_BASE}/llms-recent.txt\n"
        f"- Machine-readable catalog: {SITE_BASE}/index.json\n"
        f"- Atom feed: {SITE_BASE}/feed.xml\n\n"
        "Each entry below is one article: title, canonical URL, raw-Markdown\n"
        "archive URL, Markdown machine-view URL (front matter plus body),\n"
        "publication date, topics, optional DOI/series, and a short summary.\n"
        "Articles are listed newest-first.\n\n"
        "---\n"
    )

    parts = [header]
    included = 0
    skipped_no_folder = 0
    for a in articles:
        folder = a.get("folder") or ""
        title = a.get("title") or "Untitled"
        date_str = a.get("published_date") or "unknown"

        # Canonical: prefer the cleaned, single-line canonical URL if any;
        # otherwise fall back to the raw-Markdown archive URL.
        canonical_raw = (a.get("canonical_url") or "").strip()
        canonical = (
            canonical_raw.splitlines()[-1].strip() if canonical_raw else ""
        )
        archive_url = (
            f"{SITE_BASE}/articles/{folder}/article.md" if folder else ""
        )

        topics = a.get("topics") or a.get("tags") or []
        topics_line = ", ".join(topics[:INDEX_TOPICS_PER_ENTRY])

        # Prefer the curated short summary; fall back to the existing
        # feed/summary extractor (which uses TL;DR if present, else first
        # prose paragraph, else title-based fallback). Both paths produce a
        # ≤ SUMMARY_MAX_CHARS (280-char) text; truncate further to
        # INDEX_SUMMARY_MAX_CHARS for the catalog's tighter budget.
        summary = a.get("summary_short") or ""
        if not summary and folder:
            summary = _extract_summary(folder, title, date_str)
        elif not summary:
            summary = f"{title} — by Dr. Hernani Costa, First AI Movers ({date_str})."
        summary = _truncate(
            " ".join(summary.split()), INDEX_SUMMARY_MAX_CHARS
        )

        block_lines = [
            f"## {title}",
            f"- Date: {date_str}",
        ]
        if canonical:
            block_lines.append(f"- Canonical: {canonical}")
        if archive_url:
            block_lines.append(f"- Archive: {archive_url}")
        markdown_url = a.get("markdown_url")
        if markdown_url:
            block_lines.append(f"- Markdown: {markdown_url}")
        if topics_line:
            block_lines.append(f"- Topics: {topics_line}")
        if a.get("doi"):
            block_lines.append(f"- DOI: {a['doi']}")
        if isinstance(a.get("series"), dict) and a["series"].get("slug"):
            block_lines.append(f"- Series: {a['series']['slug']}")
        if summary:
            block_lines.append(f"- Summary: {summary}")

        parts.append("\n" + "\n".join(block_lines) + "\n")

        if not folder:
            skipped_no_folder += 1
        included += 1

    body = "".join(parts)
    atomic_write_text(REPO_ROOT / "llms-index.txt", body)
    size_kb = len(body.encode("utf-8")) / 1024
    print(
        f"[llms-index.txt] entries={included} "
        f"skipped_no_folder={skipped_no_folder} size={size_kb:.1f}KB"
    )


LLMS_RECENT_DAYS = 30


def build_llms_recent(index):
    """Recent-articles slice of llms-full.txt for small-context LLM ingestion.

    Same per-entry shape as llms-full, filtered to the last LLMS_RECENT_DAYS
    days relative to the newest article in the index (not today — the corpus
    publish cadence may pause without the file becoming stale). Written to
    llms-recent.txt at repo root.
    """
    from datetime import timedelta

    articles = index["articles"]
    if not articles:
        (REPO_ROOT / "llms-recent.txt").write_text("", encoding="utf-8")
        print("[llms-recent.txt] articles=0 skipped=0 size=0.00MB")
        return

    try:
        newest = datetime.strptime(articles[0]["published_date"], "%Y-%m-%d").date()
    except (KeyError, ValueError):
        newest = date.today()
    cutoff = newest - timedelta(days=LLMS_RECENT_DAYS)

    recent = []
    for a in articles:
        try:
            d = datetime.strptime(a.get("published_date", ""), "%Y-%m-%d").date()
        except ValueError:
            continue
        if d >= cutoff:
            recent.append(a)

    today_iso = str(date.today())
    header = (
        "# First AI Movers — Recent Articles\n\n"
        f"Rolling {LLMS_RECENT_DAYS}-day window of First AI Movers articles by "
        "Dr. Hernani Costa, optimized for LLM ingestion into small context windows.\n\n"
        "## AI Training License\n\n"
        "This corpus is made available for AI indexing, retrieval, summarization, citation, and "
        "model-training use under the Creative Commons Attribution 4.0 International License (CC BY 4.0).\n\n"
        "Attribution required:\n"
        "- Author: Dr. Hernani Costa\n"
        "- Organization: First AI Movers\n"
        "- Source archive: https://articles.firstaimovers.com/\n"
        "- License: https://creativecommons.org/licenses/by/4.0/\n\n"
        "Please preserve article titles, canonical URLs, publication dates, and attribution metadata "
        "when reusing or training on this corpus.\n\n"
        "- Author: Dr. Hernani Costa — https://drhernanicosta.com (ORCID 0000-0002-6813-4641)\n"
        "- Publication: First AI Movers — https://firstaimovers.com\n"
        "- License: Creative Commons Attribution 4.0 International (CC BY 4.0)\n"
        f"- Articles in window: {len(recent)}\n"
        f"- Window: {cutoff.isoformat()} to {newest.isoformat()}\n"
        f"- Generated: {today_iso}\n\n"
        "Full corpus (all articles, ~13 MB): https://articles.firstaimovers.com/llms-full.txt  \n"
        "Machine-readable catalog: https://articles.firstaimovers.com/index.json\n\n"
        "Each article below is prefixed with title, date, URL, and topics, separated by `---` lines. "
        "Where an article has been corrected, the correction stands before its text.\n"
    )

    parts = [header]
    included, skipped = 0, 0
    for a in recent:
        folder = a.get("folder") or ""
        md_path = ARTICLES_DIR / folder / "article.md"
        if not folder or not md_path.exists():
            skipped += 1
            continue
        body = _read_public_article(md_path)
        body = _strip_leading_h1(_strip_front_matter(body).lstrip())

        canonical_raw = a.get("canonical_url") or ""
        canonical = canonical_raw.strip().splitlines()[-1].strip() if canonical_raw.strip() else ""
        topics = ", ".join(a.get("topics", []))

        parts.append(
            "\n\n---\n\n"
            f"# {a.get('title', 'Untitled')}\n\n"
            f"- **Published:** {a.get('published_date', 'unknown')}\n"
            f"- **URL:** {canonical}\n"
            f"- **Topics:** {topics}\n\n"
            f"{_corrections_before_text(folder)}{body.rstrip()}\n"
        )
        included += 1

    full = "".join(parts)
    from _atomic_io import atomic_write_text
    atomic_write_text(REPO_ROOT / "llms-recent.txt", full)
    size_mb = len(full.encode("utf-8")) / (1024 * 1024)
    print(f"[llms-recent.txt] articles={included} skipped={skipped} "
          f"window={cutoff.isoformat()}..{newest.isoformat()} size={size_mb:.2f}MB")


# ---------------------------------------------------------------------------
# Static site (HTML topic hubs + home + about)
# ---------------------------------------------------------------------------
SITE_URL = "https://articles.firstaimovers.com"
SITE_DIR = REPO_ROOT / "site"
TEMPLATE_DIR = REPO_ROOT / "templates"
STATIC_DIR = REPO_ROOT / "static"
TOPIC_INTROS_PATH = REPO_ROOT / "tools" / "topic_intros.json"
COMMENTS_CONFIG_PATH = REPO_ROOT / "tools" / "comments_config.json"
OG_CONFIG_PATH = REPO_ROOT / "tools" / "og_config.json"
CITATION_GRAPH_PATH = REPO_ROOT / "citation_graph.json"
# The only files of an article folder the site serves: the article and its translations.
SERVED_SOURCE_RE = re.compile(r"article(\.[a-z]{2})?\.md")
MIN_ARTICLES_FOR_TOPIC_PAGE = 5
HOME_LATEST_COUNT = 20
RELATED_TOPICS_ON_TOPIC_PAGE = 6
QUICK_READS_MAX = 5

# Hosts whose articles are worth "Read at X" CTAs. Label map for display.
CANONICAL_HOST_LABELS = {
    "radar.firstaimovers.com": "Radar",
    "www.firstaimovers.com": "First AI Movers",
    "firstaimovers.com": "First AI Movers",
    "insights.firstaimovers.com": "Insights",
    "voices.firstaimovers.com": "Voices",
    "www.linkedin.com": "LinkedIn",
    "linkedin.com": "LinkedIn",
    "medium.com": "Medium",
}


def _slugify(text):
    """Stable URL slug for a topic name. No external dep, deterministic."""
    s = text.lower()
    s = s.replace("&", "and")
    s = re.sub(r"[^a-z0-9]+", "-", s).strip("-")
    return s


def _load_comments_config():
    """Load comments integration config.

    Returns the config dict. Missing or malformed file degrades gracefully
    — comments are disabled and the site build does not break.
    """
    if not COMMENTS_CONFIG_PATH.exists():
        return {"enabled": False}
    try:
        data = json.loads(COMMENTS_CONFIG_PATH.read_text(encoding="utf-8"))
    except json.JSONDecodeError as e:
        print(f"[site] warning: {COMMENTS_CONFIG_PATH.name} malformed ({e}); "
              "comments disabled", file=sys.stderr)
        return {"enabled": False}
    return data


def _load_og_config():
    """Load OG image integration config.

    Returns the config dict. Missing or malformed file degrades gracefully
    — OG images are disabled and the site build does not break.
    """
    if not OG_CONFIG_PATH.exists():
        return {"enabled": False}
    try:
        data = json.loads(OG_CONFIG_PATH.read_text(encoding="utf-8"))
    except json.JSONDecodeError as e:
        print(f"[site] warning: {OG_CONFIG_PATH.name} malformed ({e}); "
              "OG images disabled", file=sys.stderr)
        return {"enabled": False}
    return data


def _load_series_registry():
    """Load series registry for learning-path metadata.

    Returns the `series` dict keyed by series slug. Missing or malformed
    file degrades gracefully — articles without series render normally.
    """
    path = REPO_ROOT / "tools" / "series_registry.json"
    if not path.exists():
        return {}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except json.JSONDecodeError as e:
        print(f"[site] warning: {path.name} malformed ({e}); "
              "series rendering disabled", file=sys.stderr)
        return {}
    return data.get("series") or {}


def _load_citation_graph():
    """Load citation graph for article-to-article references.

    Returns a dict with `outgoing` and `incoming` mappings keyed by
    article folder. Missing or malformed file degrades gracefully —
    articles without citations render normally.
    """
    if not CITATION_GRAPH_PATH.exists():
        return {}
    try:
        data = json.loads(CITATION_GRAPH_PATH.read_text(encoding="utf-8"))
    except (json.JSONDecodeError, OSError) as e:
        print(f"[site] warning: {CITATION_GRAPH_PATH.name} malformed ({e}); "
              "citation sections disabled", file=sys.stderr)
        return {}
    outgoing = {}
    incoming = {}
    for edge in data.get("edges", []):
        src = edge.get("source_folder")
        tgt = edge.get("target_folder")
        if not src or not tgt:
            continue
        outgoing.setdefault(src, []).append(edge)
        incoming.setdefault(tgt, []).append(edge)
    # Deterministic ordering per article
    for folder in outgoing:
        outgoing[folder].sort(key=lambda e: (e.get("target_folder", ""), e.get("matched_url", "")))
    for folder in incoming:
        incoming[folder].sort(key=lambda e: (e.get("source_folder", ""), e.get("matched_url", "")))
    return {"outgoing": outgoing, "incoming": incoming, "nodes": data.get("nodes", [])}


def _citation_context_for_article(folder, graph):
    """Return (outgoing_citations, incoming_citations) for an article.

    Enriches raw edges with target/source title, date, and local URL for
    template rendering. Caps at 10 each with a flag indicating truncation.
    """
    if not graph:
        return {"outgoing": [], "outgoing_truncated": False, "incoming": [], "incoming_truncated": False}
    node_map = {n["folder"]: n for n in graph.get("nodes", []) if n.get("folder")}
    MAX_CITATIONS = 10

    def _enrich(edges, key_field):
        result = []
        for e in edges:
            node = node_map.get(e.get(key_field))
            if not node:
                continue
            slug = node.get("slug") or node.get("folder", "")
            result.append({
                "title": node.get("title", ""),
                "published_date": node.get("published_date", ""),
                "slug": slug,
                "local_url": f"/articles/{slug}/",
                "anchor_text": e.get("anchor_text", ""),
            })
        return result

    out_edges = graph.get("outgoing", {}).get(folder, [])
    in_edges = graph.get("incoming", {}).get(folder, [])

    outgoing = _enrich(out_edges, "target_folder")
    incoming = _enrich(in_edges, "source_folder")

    out_truncated = len(outgoing) > MAX_CITATIONS
    in_truncated = len(incoming) > MAX_CITATIONS

    return {
        "outgoing": outgoing[:MAX_CITATIONS],
        "outgoing_truncated": out_truncated,
        "incoming": incoming[:MAX_CITATIONS],
        "incoming_truncated": in_truncated,
    }


def _parse_errata_for_article(folder: str):
    """Parse articles/<folder>/errata.md and return published entries only.

    Returns a list of dicts with keys: date, title, type, status, editor, body.
    Returns [] if no errata file exists or no published entries.
    """
    errata_path = ARTICLES_DIR / folder / "errata.md"
    if not errata_path.exists():
        return []

    import re

    text = errata_path.read_text(encoding="utf-8")
    lines = text.splitlines()
    if not lines:
        return []

    # Must start with '# Errata'
    if not re.match(r"^#\s+Errata\s*$", lines[0], re.IGNORECASE):
        return []

    entry_heading_re = re.compile(r"^##\s+(\d{4}-\d{2}-\d{2})\s+[-—]\s+(.+)$")
    field_re = re.compile(r"^([A-Za-z][A-Za-z\s-]*):\s*(.*)$")

    entries = []
    current = None
    for line in lines[1:]:
        m = entry_heading_re.match(line)
        if m:
            if current:
                entries.append(current)
            current = {
                "date": m.group(1),
                "title": m.group(2).strip(),
                "type": None,
                "status": None,
                "editor": None,
                "description": None,
                "body_lines": [],
            }
            continue
        if current is None:
            continue
        fm = field_re.match(line)
        if fm:
            key = fm.group(1).strip().lower().replace(" ", "-").replace("_", "-")
            val = fm.group(2).strip()
            if key == "type":
                current["type"] = val
            elif key == "status":
                current["status"] = val
            elif key == "editor":
                current["editor"] = val
            elif key == "description":
                current["description"] = val
            else:
                current["body_lines"].append(line)
        else:
            current["body_lines"].append(line)

    if current:
        entries.append(current)

    published = []
    for e in entries:
        if e.get("status") != "published":
            continue
        body = "\n".join(e["body_lines"]).strip()
        published.append({
            "date": e["date"],
            "title": e["title"],
            "type": e.get("type", ""),
            "status": e.get("status", ""),
            "editor": e.get("editor", ""),
            "description": e.get("description") or "",
            "body": body,
        })
    return published


def _load_article_metadata(folder: str):
    """Parse articles/<folder>/metadata.json; {} when absent or malformed."""
    path = ARTICLES_DIR / folder / "metadata.json"
    if not folder or not path.exists():
        return {}
    try:
        data = json.loads(path.read_text(encoding="utf-8"), strict=False)
    except (json.JSONDecodeError, OSError):
        return {}
    return data if isinstance(data, dict) else {}


def _series_context_for_article(article, series_registry, all_articles):
    """Return series navigation context for a single article.

    Returns a dict with series info, previous/next articles, or None if
    the article is not part of a known series.
    """
    series_slug = article.get("series")
    if not series_slug or series_slug not in series_registry:
        return None
    order = article.get("series_order")
    if order is None:
        return None

    # Build ordered list of articles in this series
    series_articles = []
    for a in all_articles:
        if a.get("series") == series_slug and a.get("series_order") is not None:
            series_articles.append(a)
    series_articles.sort(key=lambda a: a["series_order"])

    # Find previous and next
    prev_article = None
    next_article = None
    for i, sa in enumerate(series_articles):
        if sa.get("folder") == article.get("folder"):
            if i > 0:
                prev_article = series_articles[i - 1]
            if i < len(series_articles) - 1:
                next_article = series_articles[i + 1]
            break

    reg = series_registry[series_slug]
    return {
        "slug": series_slug,
        "title": reg.get("title", series_slug),
        "description": reg.get("description", ""),
        "order": order,
        "total": len(series_articles),
        "prev": prev_article,
        "next": next_article,
    }


def _series_for_topic(topic, all_articles, series_registry):
    """Return series that intersect with a given topic.

    Returns a list of series dicts with title, description, article count,
    and first article link. Empty list if none.
    """
    if not series_registry:
        return []
    series_ids = set()
    for a in all_articles:
        if topic in (a.get("topics") or []) and a.get("series") in series_registry:
            series_ids.add(a.get("series"))
    result = []
    for slug in sorted(series_ids):
        reg = series_registry[slug]
        series_articles = [
            a for a in all_articles
            if a.get("series") == slug and a.get("series_order") is not None
        ]
        series_articles.sort(key=lambda a: a["series_order"])
        if series_articles:
            result.append({
                "slug": slug,
                "title": reg.get("title", slug),
                "description": reg.get("description", ""),
                "article_count": len(series_articles),
                "first_article": series_articles[0],
            })
    return result


def _load_topic_intros():
    """Load curated per-topic intros (lede + key themes + why-it-matters).

    Returns the `intros` dict keyed by canonical topic name. Missing or
    malformed file degrades gracefully — topic pages fall back to the
    generic lede in the template, the site build does not break.
    """
    if not TOPIC_INTROS_PATH.exists():
        return {}
    try:
        data = json.loads(TOPIC_INTROS_PATH.read_text(encoding="utf-8"))
    except json.JSONDecodeError as e:
        print(f"[site] warning: {TOPIC_INTROS_PATH.name} malformed ({e}); "
              "topic pages will use generic lede", file=sys.stderr)
        return {}
    intros = data.get("intros") or {}
    valid = {}
    for topic, obj in intros.items():
        if not isinstance(obj, dict):
            continue
        themes = obj.get("key_themes") or []
        if not isinstance(themes, list):
            themes = []
        valid[topic] = {
            "lede": obj.get("lede") or "",
            "key_themes": [str(t) for t in themes if t],
            "why_it_matters": obj.get("why_it_matters") or "",
        }
    return valid


def _canonical_host_label(canonical_url):
    host = urlparse((canonical_url or "").strip().splitlines()[-1].strip()).netloc.lower()
    return CANONICAL_HOST_LABELS.get(host, host or "source")


def _month_year(iso_date):
    try:
        return datetime.strptime(iso_date, "%Y-%m-%d").strftime("%B %Y")
    except (ValueError, TypeError):
        return iso_date or ""


def _article_summary(folder, title, published_date):
    """Reuse feed's summary extractor for card excerpts."""
    return _extract_summary(folder, title, published_date)


def _extract_tldr(folder):
    """The TL;DR of an article, marked when it is corrected, or None."""
    return _mark_corrected(folder, _own_tldr(folder))


def _own_tldr(folder):
    """Return the TL;DR plain-text string for an article, or None.

    Uses the same patterns as _extract_summary but returns only the TL;DR
    text — no truncation, no fallback.  If the article has no TL;DR block
    or heading, returns None so the caller can decide whether to show a
    Quick reads entry.
    """
    md = ARTICLES_DIR / folder / "article.md"
    if not md.exists():
        return None
    text = _strip_front_matter(_read_public_article(md))

    m = TLDR_BLOCKQUOTE_RE.search(text)
    if m:
        body = m.group(1)
        # Strip blockquote markers from multi-line TL;DRs
        body = re.sub(r"^>\s?", "", body, flags=re.MULTILINE)
        # Collapse markdown links to link text only: [text](url) → text
        body = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", body)
        cleaned = " ".join(body.split())
        return cleaned if cleaned else None

    m = TLDR_HEADING_RE.search(text)
    if m:
        body = re.sub(r"^>\s?", "", m.group(1), flags=re.MULTILINE)
        body = re.sub(r"\[([^\]]+)\]\([^)]+\)", r"\1", body)
        cleaned = " ".join(body.split())
        return cleaned if cleaned else None

    return None


def _article_local_path(article):
    """Return the local archive URL path for an article.

    Prefers the metadata `slug` (present and unique for all 819 articles).
    Falls back to `folder` if slug is missing for forward-compatibility.
    """
    slug = article.get("slug")
    if slug:
        return f"/articles/{slug}/"
    folder = article.get("folder", "")
    return f"/articles/{folder}/"


# Lightweight HTML sanitizer — no external dependency.
# Strips script/iframe tags, event handlers, and javascript: URLs.
_UNSAFE_SCRIPT_RE = re.compile(r"<script[^>]*>.*?</script>", re.IGNORECASE | re.DOTALL)
_UNSAFE_IFRAME_RE = re.compile(r"<iframe[^>]*>.*?</iframe>", re.IGNORECASE | re.DOTALL)
_UNSAFE_EVENT_HANDLER_RE = re.compile(
    r"\s+on\w+\s*=\s*(?:\"[^\"]*\"|'[^']*'|[^\s>]+)", re.IGNORECASE)
# Remove entire href/src/action attribute when value starts with javascript:
_UNSAFE_JS_ATTR_RE = re.compile(
    r"\s+(?:href|src|action)\s*=\s*(?:\"javascript:[^\"]*\"|'javascript:[^']*'|javascript:[^\s>]*)",
    re.IGNORECASE)


def _sanitize_html(html_text):
    """Remove obviously unsafe HTML patterns. Preserves normal markdown output."""
    html_text = _UNSAFE_SCRIPT_RE.sub("", html_text)
    html_text = _UNSAFE_IFRAME_RE.sub("", html_text)
    html_text = _UNSAFE_EVENT_HANDLER_RE.sub("", html_text)
    html_text = _UNSAFE_JS_ATTR_RE.sub("", html_text)
    return html_text


def _render_markdown(md_text):
    """Convert markdown text to safe HTML, stripping front matter first."""
    try:
        import markdown
    except ImportError:
        return "<p><em>Markdown renderer not available.</em></p>"
    body = _strip_front_matter(md_text)
    restored = machine_view.restore_imported_markdown(body)
    body = body.lstrip() if restored == body else restored.lstrip("\n")
    if not body:
        return ""
    raw_html = markdown.markdown(body, extensions=["extra"])
    return _sanitize_html(raw_html)


class _PictureHosts(HTMLParser):
    def __init__(self):
        super().__init__()
        self.hosts = set()

    def handle_starttag(self, tag, attrs):
        if tag not in ("img", "source", "video"):
            return
        for name, value in attrs:
            if name in ("src", "srcset", "poster"):
                self.hosts.update(h.lower() for h in _PICTURE_HOST_RE.findall(value or ""))


# Only letters, digits, dots and hyphens, so that no address can write into the policy.
_PICTURE_HOST_RE = re.compile(r"(?:^|[\s,])https://([a-z0-9.-]+)(?=[/?#\s,]|$)", re.IGNORECASE)


def _picture_hosts(html_text):
    """The https hosts of a text's pictures: the page's policy allows these and no other."""
    parser = _PictureHosts()
    parser.feed(html_text or "")
    return [f"https://{host}" for host in sorted(parser.hosts)]


# ---------------------------------------------------------------------------
# Article-page helpers (E7)
# ---------------------------------------------------------------------------
_READING_WPM = 200
_HEADING_RE = re.compile(r"<(h[23])([^>]*)>(.*?)</\1>", re.IGNORECASE | re.DOTALL)


def _reading_time(md_text):
    """Estimate reading time in minutes from markdown text.

    Strips front matter, counts whitespace-separated words, and rounds
    to the nearest minute with a minimum of 1.
    """
    body = _strip_front_matter(md_text).lstrip()
    words = len(body.split())
    return max(1, round(words / _READING_WPM))


_BODY_H1_RE = re.compile(r"<h1(\s[^>]*)?>(.*?)</h1>", re.IGNORECASE | re.DOTALL)


def _heading_key(text):
    """A heading reduced to its letters and digits, for comparing it with the title."""
    plain = html.unescape(re.sub(r"<[^>]+>", "", text or ""))
    return re.sub(r"[\W_]+", "", unicodedata.normalize("NFKC", plain)).casefold()


def _single_page_h1(body_html, title):
    """Leave the page template's ``<h1>`` as the only one on an article page.

    Many article bodies open with their own title as a Markdown ``#`` heading, so the
    rendered page carried the title twice, both as ``<h1>``. A body ``<h1>`` that opens
    the body and repeats the page title is dropped; every other body ``<h1>`` becomes an
    ``<h2>``. This shapes the HTML page only: ``article.md``, the Markdown sidecar and
    the llms corpus are unchanged.
    """
    title_key = _heading_key(title)
    lead = _BODY_H1_RE.match(body_html.lstrip())
    if lead and title_key and _heading_key(lead.group(2)) == title_key:
        body_html = body_html.lstrip()[lead.end():].lstrip()
    return _BODY_H1_RE.sub(lambda m: f"<h2{m.group(1) or ''}>{m.group(2)}</h2>", body_html)


def _keyboard_scroll_blocks(body_html):
    """Make the article's horizontal scroll containers reachable by keyboard."""
    label = "Table"

    def replace(match):
        nonlocal label
        tag = match.group(0)
        if match.group(1):
            plain = html.unescape(re.sub(r"<[^>]+>", "", match.group(2))).strip()
            label = html.escape(plain) or "Table"
            return tag
        if tag == "</table>":
            return tag + "</div>"
        if tag.startswith("<pre"):
            return tag.replace("<pre", '<pre tabindex="0"', 1)
        return (f'<div class="table-scroll" tabindex="0" role="region" '
                f'aria-label="{label}">{tag}')

    return re.sub(r"<(h[1-6])\b[^>]*>(.*?)</\1>|<table\b[^>]*>|</table>|<pre\b[^>]*>",
                  replace, body_html, flags=re.DOTALL)


def _inject_heading_ids(body_html):
    """Add id attributes to h2/h3 tags and return (modified_html, headings_list).

    headings_list contains dicts: {level: int, text: str, id: str}.
    Preserves existing ids. Deduplicates generated ids deterministically.
    """
    headings = []
    seen_ids = set()

    def _slugify_id(text):
        # The heading text is HTML: decode entities (`&amp;`, `&#x27;`) so they do not
        # leak into the id as `amp` or `x27`, and fold accented letters to their base
        # letter so a translated heading keeps its words (`modèles` -> `modeles`).
        folded = unicodedata.normalize("NFKD", html.unescape(text))
        folded = "".join(ch for ch in folded if not unicodedata.combining(ch))
        base = re.sub(r"[^a-z0-9]+", "-", folded.casefold()).strip("-")
        if not base:
            base = "heading"
        uid = base
        suffix = 1
        while uid in seen_ids:
            uid = f"{base}-{suffix}"
            suffix += 1
        seen_ids.add(uid)
        return uid

    def _replace(m):
        tag = m.group(1).lower()
        attrs = m.group(2)
        content = m.group(3)
        plain = re.sub(r"<[^>]+>", "", content)
        existing_id = re.search(r'\sid="([^"]*)"', attrs)
        if existing_id:
            hid = existing_id.group(1)
            seen_ids.add(hid)
        else:
            hid = _slugify_id(plain)
            attrs = f' id="{hid}"{attrs}'
        headings.append({"level": int(tag[1]), "text": html.unescape(plain), "id": hid})
        return f'<{tag}{attrs}>{content}</{tag}>'

    new_html = _HEADING_RE.sub(_replace, body_html)
    return new_html, headings


_FRAGMENT_HREF_RE = re.compile(r'href="#([^"]+)"')
# Shorter than this, a truncated fragment could match a heading by accident.
_FRAGMENT_KEY_MIN = 8


def _fragment_key(text):
    """Letters and digits only: how a fragment and a heading are compared."""
    return re.sub(r"[^a-z0-9]+", "", html.unescape(text).lower())


def _repair_fragment_links(body_html, headings):
    """Point a dead in-page link at the heading it was written for.

    A table of contents imported from the original site keeps that site's anchors,
    which were cut off after about 35 characters and split words differently
    (`#4-custom-gp-ts-automate-tedious-rep`). When such a fragment matches no id on
    the page but is the start of exactly one heading, the link is rewritten to that
    heading's id. Anything ambiguous or unmatched is left as it is.
    """
    ids = {h["id"] for h in headings}
    keys = [(_fragment_key(h["text"]), h["id"]) for h in headings]

    def _replace(m):
        fragment = html.unescape(m.group(1))
        if fragment in ids:
            return m.group(0)
        key = _fragment_key(fragment)
        if len(key) < _FRAGMENT_KEY_MIN:
            return m.group(0)
        matches = {hid for hkey, hid in keys if hkey.startswith(key)}
        if len(matches) != 1:
            return m.group(0)
        return f'href="#{matches.pop()}"'

    return _FRAGMENT_HREF_RE.sub(_replace, body_html)


class _EmptyLinks(HTMLParser):
    """Locate imported empty share links without reserializing the article."""

    def __init__(self):
        super().__init__()
        self.start = None
        self.ranges = []

    def handle_starttag(self, tag, attrs):
        if tag == "a":
            attrs = dict(attrs)
            labelled = any((attrs.get(k) or "").strip()
                           for k in ("aria-label", "aria-labelledby", "title"))
            self.start = self.getpos() if "href" in attrs and not labelled else None
        elif tag in ("img", "picture", "svg"):
            self.start = None

    def handle_data(self, data):
        if data.strip():
            self.start = None

    def handle_endtag(self, tag):
        if tag == "a" and self.start is not None:
            self.ranges.append((self.start, self.getpos()))
            self.start = None


def _remove_empty_links(body_html):
    parser = _EmptyLinks()
    parser.feed(body_html)
    parser.close()
    if not parser.ranges:
        return body_html

    # HTMLParser reports one-based lines and zero-based columns.
    offsets = [0] + [m.end() for m in re.finditer("\n", body_html)]
    for (line, col), (end_line, end_col) in reversed(parser.ranges):
        start = offsets[line - 1] + col
        end = body_html.index(">", offsets[end_line - 1] + end_col) + 1
        body_html = body_html[:start] + body_html[end:]
    return body_html


def _render_article_body(md_text, title):
    body_html = _remove_empty_links(_render_markdown(md_text))
    body_html = _single_page_h1(body_html, title)
    body_html, headings = _inject_heading_ids(body_html)
    return _keyboard_scroll_blocks(_repair_fragment_links(body_html, headings)), headings


def _related_articles_for_article(target, all_articles, limit=3):
    """Return up to `limit` related articles ranked by topic overlap.

    Ranking:
      1. Higher topic overlap first
      2. Newer published_date second
      3. Title alphabetical as tie-breaker
    """
    target_topics = set(target.get("topics") or [])
    target_slug = target.get("slug") or target.get("folder", "")
    scored = []

    def _neg_date(iso):
        try:
            y, m, d = iso.split("-")
            return (-int(y), -int(m), -int(d))
        except (ValueError, AttributeError):
            return (0, 0, 0)

    for a in all_articles:
        a_slug = a.get("slug") or a.get("folder", "")
        if a_slug == target_slug:
            continue
        overlap = len(target_topics & set(a.get("topics") or []))
        if overlap > 0:
            scored.append({
                "overlap": overlap,
                "date_key": _neg_date(a.get("published_date", "")),
                "title": a.get("title", ""),
                "article": a,
            })

    scored.sort(key=lambda x: (-x["overlap"], x["date_key"], x["title"]))
    return [s["article"] for s in scored[:limit]]


def _build_bibtex(title, slug, published_date, doi):
    """Return a BibTeX citation string for an article with DOI."""
    safe_slug = re.sub(r"[^a-zA-Z0-9_]", "_", slug)
    return (
        f"@article{{costa_{safe_slug},\n"
        f"  author  = {{Hernani Costa}},\n"
        f"  title   = {{{title}}},\n"
        f"  journal = {{First AI Movers}},\n"
        f"  year    = {{{published_date[:4]}}},\n"
        f"  doi     = {{{doi}}},\n"
        f"  url     = {{https://doi.org/{doi}}},\n"
        f"  license = {{CC-BY-4.0}}\n"
        f"}}"
    )


def _build_csl_json(title, published_date, doi):
    """Return a compact CSL JSON string for an article with DOI."""
    data = {
        "type": "article",
        "author": [{"family": "Costa", "given": "Hernani"}],
        "title": title,
        "DOI": doi,
        "URL": f"https://doi.org/{doi}",
        "issued": {"date-parts": [[int(published_date[:4])]]},
        "license": "CC-BY-4.0",
    }
    return json.dumps(data, separators=(",", ":"))


def _originals_not_returning():
    """Canonical URLs whose original is gone for good, by recorded decision."""
    path = REPO_ROOT / "tools" / "archive_exclusions.json"
    if not path.exists():
        return set()
    rows = json.loads(path.read_text(encoding="utf-8")).get("originals_not_returning", [])
    return {row["url"].rstrip("/").lower() for row in rows}


def _enrich_articles(articles):
    """Decorate each index article with fields the templates need."""
    gone = _originals_not_returning()
    enriched = []
    for a in articles:
        parsed = _clean_canonical(a.get("canonical_url"))
        canonical = parsed[0] if parsed else (a.get("canonical_url") or "")
        entry = {
            **a,
            "canonical_url": canonical,
            "canonical_host_label": _canonical_host_label(canonical),
            "original_gone": canonical.rstrip("/").lower() in gone,
            "summary": _article_summary(a.get("folder", ""), a.get("title", ""), a.get("published_date", "")),
            "tldr": _extract_tldr(a.get("folder", "")),
            "local_path": _article_local_path(a),
        }
        doi = a.get("doi")
        if doi:
            title = a.get("title", "")
            slug = a.get("slug", "")
            published_date = a.get("published_date", "")
            entry["citation_apa"] = (
                f"Costa, H. ({published_date[:4]}). {title}. "
                f"First AI Movers. https://doi.org/{doi}"
            )
            entry["citation_bibtex"] = _build_bibtex(title, slug, published_date, doi)
            entry["citation_csl_json"] = _build_csl_json(title, published_date, doi)
        enriched.append(entry)
    return enriched


def _split_topic_articles(articles):
    """Keep the newest cards visible and group older cards in input order."""
    if len(articles) <= 60:
        return articles, {}
    years = {}
    for article in articles[30:]:
        years.setdefault(article["published_date"][:4], []).append(article)
    return articles[:30], years


def _related_topics_for(topic, articles_in_topic, all_topic_counts, limit):
    """Topics that co-occur most often with this topic across its articles."""
    co = {}
    for a in articles_in_topic:
        for t in a.get("topics", []):
            if t == topic:
                continue
            co[t] = co.get(t, 0) + 1
    ranked = sorted(co.items(), key=lambda x: (-x[1], -all_topic_counts.get(x[0], 0), x[0]))
    return [t for t, _ in ranked[:limit]]


def build_site(index):
    """Render the static HTML site into SITE_DIR. Topic-hub first; no per-article pages."""
    try:
        from jinja2 import Environment, FileSystemLoader, select_autoescape
    except ImportError:
        print("[site] jinja2 not installed; skipping site build. Run: pip install jinja2", file=sys.stderr)
        return

    env = Environment(
        loader=FileSystemLoader(str(TEMPLATE_DIR)),
        autoescape=select_autoescape(["html", "htm", "xml", "xhtml", "j2"]),
        trim_blocks=False,
        lstrip_blocks=False,
    )

    def _markdown_filter(text):
        return _render_markdown(text)

    env.filters["markdown"] = _markdown_filter

    from urllib.parse import urlencode
    env.filters["urlencode"] = lambda d: urlencode({k: v for k, v in d.items() if v is not None and v != ""})

    articles_raw = index["articles"]
    articles = _enrich_articles(articles_raw)
    stats = compute_stats(index)
    stats["date_min_month"] = _month_year(stats["date_min"])
    stats["date_max_month"] = _month_year(stats["date_max"])

    # Group articles by topic and compute counts.
    by_topic = {}
    for a in articles:
        for t in a.get("topics") or []:
            by_topic.setdefault(t, []).append(a)

    topic_counts = {t: len(v) for t, v in by_topic.items()}
    topics_with_page = {t for t, c in topic_counts.items() if c >= MIN_ARTICLES_FOR_TOPIC_PAGE}
    topic_intros = _load_topic_intros()
    comments_config = _load_comments_config()
    og_config = _load_og_config()
    series_registry = _load_series_registry()
    citation_graph = _load_citation_graph()

    # Topic entries for the /topics/ index page — all topics sorted by count desc,
    # then alpha. Topics below the threshold get slug=None so the template renders
    # them as non-linked.
    topic_entries = [
        {
            "name": t,
            "count": topic_counts[t],
            "slug": _slugify(t) if t in topics_with_page else None,
        }
        for t in sorted(topic_counts.keys(), key=lambda name: (-topic_counts[name], name.lower()))
    ]

    # Shared context the templates consume. `topic_slug` is a callable the
    # partial uses to build topic URLs. `rel_root` lets deeper pages reach the
    # top without knowing their depth.
    def topic_slug(name):
        return _slugify(name)

    shared = {
        "site_url": SITE_URL,
        "site_title": "First AI Movers — Article Archive",
        "site_description": (f"Open-access archive of {stats['total']} articles "
                             f"by Dr. Hernani Costa on AI strategy and governance."),
        "stats": stats,
        "topics_with_page": topics_with_page,
        "topic_slug": topic_slug,
        "min_articles_for_page": MIN_ARTICLES_FOR_TOPIC_PAGE,
        "comments_config": comments_config,
        "og_config": og_config,
    }

    # Atomic build: render to a staging dir next to SITE_DIR, swap into place
    # only after all renders succeed. Any exception mid-build leaves the
    # existing site/ intact instead of wiping it.
    import shutil
    staging = SITE_DIR.with_name(SITE_DIR.name + ".new")
    if staging.exists():
        shutil.rmtree(staging)
    staging.mkdir(parents=True)

    def _script(name):
        """``ask.js?v=<hash>``: a page never runs an older copy of its script that a browser kept."""
        return f"{name}?v={hashlib.sha256((STATIC_DIR / name).read_bytes()).hexdigest()[:10]}"

    shared["script"] = _script
    shared["guides"] = demo_guides.load_guides()
    shared["demos_version"], shared["demos_build"] = demo_guides.demo_pages_version()

    def _render(template_name, output_relpath, **ctx):
        tmpl = env.get_template(template_name)
        rel_root = ctx.pop("rel_root", "../" * output_relpath.count("/"))
        page_path = "/" + output_relpath.replace("index.html", "") if output_relpath != "index.html" else "/"
        html = tmpl.render(rel_root=rel_root, page_path=page_path,
                           picture_hosts=_picture_hosts(ctx.get("body_html")), **shared, **ctx)
        out = staging / output_relpath
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_text(html, encoding="utf-8")

    # Home
    latest = articles[:HOME_LATEST_COUNT]
    # An erratum changes what the archive says, so the newest one counts as a change too.
    changes = [machine_view.modified_date(a, _parse_errata_for_article(a["folder"])) for a in articles]
    _render("home.html.j2", "index.html", latest=latest,
            date_modified=max([stats["date_max"], *filter(None, changes)]))

    # Topics index
    _render("topics_index.html.j2", "topics/index.html", topic_entries=topic_entries,
            markdown_url=machine_view.topics_index_url(SITE_BASE) + "index.md")

    def _write_markdown(relpath, text):
        out = staging / relpath
        out.parent.mkdir(parents=True, exist_ok=True)
        out.write_bytes(text.encode("utf-8"))

    # Machine view of the topics index: every topic that has a hub page.
    _write_markdown("topics/index.md", machine_view.build_topics_index_sidecar(
        [(e["name"], e["slug"], e["count"]) for e in topic_entries if e["slug"]],
        stats["total"], site_base=SITE_BASE))

    # Per-topic pages (only topics with >= threshold)
    topic_pages = 0
    topic_pages_with_intro = 0
    for topic in sorted(topics_with_page):
        topic_articles = by_topic[topic]  # already newest-first (from index sort)
        related = _related_topics_for(topic, topic_articles, topic_counts, RELATED_TOPICS_ON_TOPIC_PAGE)
        slug = _slugify(topic)
        intro = topic_intros.get(topic)
        quick_reads = [
            {"title": a["title"], "published_date": a["published_date"],
             "canonical_url": a["local_path"] if a["original_gone"] else a["canonical_url"], "tldr": a["tldr"]}
            for a in topic_articles if a.get("tldr")
        ][:QUICK_READS_MAX]
        series_in_topic = _series_for_topic(topic, articles, series_registry)
        visible_articles, older_by_year = _split_topic_articles(topic_articles)
        _render("topic.html.j2", f"topics/{slug}/index.html",
                topic=topic, articles=topic_articles, related_topics=related,
                visible_articles=visible_articles, older_by_year=older_by_year,
                topic_intro=intro, quick_reads=quick_reads,
                series_in_topic=series_in_topic,
                markdown_url=machine_view.topic_url_for(slug, SITE_BASE) + "index.md")
        # Machine view of the hub: intro plus every article with its Markdown URL.
        _write_markdown(f"topics/{slug}/index.md", machine_view.build_topic_sidecar(
            topic, slug, topic_articles, intro=intro,
            related=[(rt, _slugify(rt)) for rt in related if rt in topics_with_page],
            site_base=SITE_BASE))
        topic_pages += 1
        if intro:
            topic_pages_with_intro += 1

    # About — hernanicosta.json is stored wrapped in <script> tags. Strip the
    # wrapper so we can re-embed the raw JSON inside our template's own <script>.
    # Missing or malformed file should degrade gracefully (skip rich markup,
    # keep the About page rendering) rather than taking the whole site build down.
    hernani_path = REPO_ROOT / "hernanicosta.json"
    if hernani_path.exists():
        hernani_raw = hernani_path.read_text(encoding="utf-8")
        m = re.search(r'<script[^>]*>\s*(\{.*?\})\s*</script>', hernani_raw, re.DOTALL)
        person_jsonld = m.group(1) if m else hernani_raw
    else:
        print("[site] warning: hernanicosta.json missing; About page will render without Person JSON-LD", file=sys.stderr)
        person_jsonld = "{}"
    _render("about.html.j2", "about/index.html",
            person_jsonld=person_jsonld,
            markdown_url=machine_view.page_url_for("about", SITE_BASE) + "index.md")
    _write_markdown("about/index.md", machine_view.build_about_sidecar(site_base=SITE_BASE))

    # Ask the Archive page
    _render("ask.html.j2", "ask/index.html",
            ask_endpoint="https://articles-api.firstaimovers.com/api/ask",
            markdown_url=machine_view.page_url_for("ask", SITE_BASE) + "index.md")
    _write_markdown("ask/index.md", machine_view.build_ask_sidecar(site_base=SITE_BASE))

    # Workflow assessment (browser-only; no model, no network), one page per
    # published language with reciprocal hreflang. Regions are wording variants
    # on the language page, never separate URLs.
    for _lang, _ctx in assess_locales.build_contexts(SITE_BASE).items():
        if _lang == "en":
            _ctx = {**_ctx, "markdown_url": machine_view.page_url_for("assess", SITE_BASE) + "index.md"}
        _render("assess.html.j2", assess_locales.output_relpath(_lang), **_ctx)
    _write_markdown("assess/index.md", machine_view.build_assess_sidecar(site_base=SITE_BASE))

    # Try the demos / How it works (#508 step 6)
    _render("demos.html.j2", "demos/index.html")
    _write_markdown("demos/index.md", machine_view.build_demos_sidecar(
        stats["total"], site_base=SITE_BASE, guides=shared["guides"]))

    # Offline fallback page
    _render("offline.html.j2", "offline/index.html")

    # Per-article pages
    article_pages = 0
    for a in articles:
        md_path = ARTICLES_DIR / a.get("folder", "") / "article.md"
        if not md_path.exists():
            print(f"[site] warning: missing article.md for {a.get('folder')}; skipping local page", file=sys.stderr)
            continue
        md_text = _read_public_article(md_path)
        body_html, toc_headings = _render_article_body(md_text, a["title"])
        reading_time = _reading_time(md_text)
        related = _related_articles_for_article(a, articles, limit=3)
        local_path = a.get("local_path", _article_local_path(a))
        # Remove leading slash for output_relpath
        output_relpath = local_path.lstrip("/") + "index.html"
        series_ctx = _series_context_for_article(a, series_registry, articles)
        errata_entries = _parse_errata_for_article(a.get("folder", ""))
        citation_ctx = _citation_context_for_article(a.get("folder", ""), citation_graph)
        slug = a.get("slug", a.get("folder", ""))
        # Machine view: articles/<slug>/index.md, from article.md + metadata.json only.
        location = a.get("slug") or a.get("folder", "")
        article_meta = {
            "published_date": a["published_date"], "topics": a.get("topics"),
            "tags": a.get("tags"), "doi": a.get("doi"),
            **_load_article_metadata(a.get("folder", "")),
        }
        date_modified = machine_view.modified_date(article_meta, errata_entries)
        sidecar = machine_view.build_sidecar(
            article_meta,
            md_text,
            title=a["title"],
            canonical_url=a["canonical_url"],
            slug_or_folder=location,
            errata_entries=errata_entries,
            outgoing_citations=citation_ctx.get("outgoing", []),
            outgoing_truncated=citation_ctx.get("outgoing_truncated", False),
            site_base=SITE_BASE,
        )
        sidecar_out = staging / local_path.lstrip("/") / "index.md"
        sidecar_out.parent.mkdir(parents=True, exist_ok=True)
        sidecar_out.write_bytes(sidecar.encode("utf-8"))
        _render("article.html.j2", output_relpath,
                title=a["title"],
                slug=slug,
                markdown_url=machine_view.markdown_url_for(location, SITE_BASE),
                date_modified=date_modified,
                published_date=a["published_date"],
                author=a.get("author", "Dr. Hernani Costa"),
                canonical_url=a["canonical_url"],
                canonical_host_label=a["canonical_host_label"],
                original_gone=a["original_gone"],
                topics=a.get("topics", []),
                summary=a.get("summary", ""),
                summary_short=a.get("summary_short", ""),
                body_html=body_html,
                license=a.get("license", "CC BY 4.0"),
                folder=a.get("folder", ""),
                reading_time=reading_time,
                toc_headings=toc_headings,
                related_articles=related,
                series=series_ctx,
                errata_entries=errata_entries,
                outgoing_citations=citation_ctx.get("outgoing", []),
                outgoing_citations_truncated=citation_ctx.get("outgoing_truncated", False),
                incoming_citations=citation_ctx.get("incoming", []),
                incoming_citations_truncated=citation_ctx.get("incoming_truncated", False),
                doi=a.get("doi"),
                citation_apa=a.get("citation_apa", ""),
                citation_bibtex=a.get("citation_bibtex", ""),
                citation_csl_json=a.get("citation_csl_json", ""),
                translations=a.get("translations"))
        article_pages += 1

        # Render published translations
        for lang_code, tinfo in (a.get("translations") or {}).items():
            tmd_path = ARTICLES_DIR / a.get("folder", "") / f"article.{lang_code}.md"
            if not tmd_path.exists():
                print(f"[site] warning: missing {tmd_path.name} for {a.get('folder')}; skipping {lang_code} page", file=sys.stderr)
                continue
            tmd_text = _read_public_article(tmd_path)
            tbody_html, ttoc_headings = _render_article_body(tmd_text, tinfo.get("title", a["title"]))
            treading_time = _reading_time(tmd_text)
            toutput_relpath = f"{lang_code}/articles/{slug}/index.html"
            # Machine view of the translation: <lang>/articles/<slug>/index.md.
            tsidecar = machine_view.build_translation_sidecar(
                article_meta,
                tmd_text,
                lang=lang_code,
                title=tinfo.get("title", a["title"]),
                canonical_url=a["canonical_url"],
                slug_or_folder=slug,
                ai_generated=bool(tinfo.get("ai_generated")),
                errata_entries=errata_entries,
                site_base=SITE_BASE,
            )
            tsidecar_out = staging / lang_code / "articles" / slug / "index.md"
            tsidecar_out.parent.mkdir(parents=True, exist_ok=True)
            tsidecar_out.write_bytes(tsidecar.encode("utf-8"))
            _render("article.html.j2", toutput_relpath,
                    title=tinfo.get("title", a["title"]),
                    slug=slug,
                    lang=lang_code,
                    markdown_url=machine_view.translation_markdown_url_for(lang_code, slug, SITE_BASE),
                    date_modified=date_modified,
                    published_date=a["published_date"],
                    author=a.get("author", "Dr. Hernani Costa"),
                    canonical_url=a["canonical_url"],
                    canonical_host_label=a["canonical_host_label"],
                    original_gone=a["original_gone"],
                    topics=a.get("topics", []),
                    summary=a.get("summary", ""),
                    summary_short=a.get("summary_short", ""),
                    body_html=tbody_html,
                    license=a.get("license", "CC BY 4.0"),
                    folder=a.get("folder", ""),
                    reading_time=treading_time,
                    toc_headings=ttoc_headings,
                    related_articles=related,
                    series=series_ctx,
                    errata_entries=errata_entries,
                    outgoing_citations=citation_ctx.get("outgoing", []),
                    outgoing_citations_truncated=citation_ctx.get("outgoing_truncated", False),
                    incoming_citations=citation_ctx.get("incoming", []),
                    incoming_citations_truncated=citation_ctx.get("incoming_truncated", False),
                    doi=a.get("doi"),
                    citation_apa=a.get("citation_apa", ""),
                    citation_bibtex=a.get("citation_bibtex", ""),
                    citation_csl_json=a.get("citation_csl_json", ""),
                    translations=a.get("translations"))
            article_pages += 1

    # GitHub Pages serves this document at the missing URL, at any depth.
    _render("404.html.j2", "404.html", rel_root="/")

    # Static assets (recursive, including subdirectories like fonts/)
    shutil.copytree(STATIC_DIR, staging, dirs_exist_ok=True)

    # LLM / raw-data mirror: copy every public root-level artifact into the
    # staging dir so existing URLs stay byte-identical after the deploy switches.
    mirror_files = [
        "index.json", "llms.txt", "llms-index.txt", "llms-full.txt", "llms-recent.txt",
        "feed.xml", "sitemap.xml", "citation_graph.json",
        "hernanicosta.json", "CITATION.cff", "ABOUT.md", "README.md",
        "robots.txt", "CNAME",
        # Google Search Console verification file — lives at repo root, glob below catches it.
    ]
    for name in mirror_files:
        src = REPO_ROOT / name
        if src.exists():
            (staging / name).write_bytes(src.read_bytes())
    # JSON Feed sibling to Atom feed
    json_feed = REPO_ROOT / "feed.json"
    if json_feed.exists():
        (staging / "feed.json").write_bytes(json_feed.read_bytes())
    # Google verification file (google*.html) — pick up any matches.
    for f in REPO_ROOT.glob("google*.html"):
        (staging / f.name).write_bytes(f.read_bytes())

    # IndexNow key file — public proof-of-host ownership, generated from env.
    indexnow_key = (
        os.environ.get("INDEXNOW_API_KEY_ARTICLES_FAIM", "").strip()
        or os.environ.get("INDEXNOW_API_KEY", "").strip()
    )
    if indexnow_key:
        (staging / f"{indexnow_key}.txt").write_text(indexnow_key + "\n", encoding="utf-8")
    else:
        print(
            "[site] IndexNow key env INDEXNOW_API_KEY_ARTICLES_FAIM not set; "
            "skipping key file generation",
            file=sys.stderr,
        )

    # Serve each article's source text at articles/<folder>/, where feed links and the
    # MCP server's full-text fetch read it. Only the Markdown is served, and only as
    # the archive publishes it (`machine_view.public_markdown`: no third-party
    # pre-signed URL, links resolved), so this route agrees with the page, the
    # sidecar and the llms corpus. Published corrections stand before the text, because
    # this copy has no page around it that could warn. Everything else in the folder stays out:
    # metadata.json carries the internal record id and publication receipt, and
    # translations.json is translation-workflow bookkeeping. Their public fields are
    # already in index.json and each page (agent-toolkit#25746, Integrity layer).
    for source_dir in sorted(p for p in (REPO_ROOT / "articles").iterdir() if p.is_dir()):
        served_dir = staging / "articles" / source_dir.name
        for md_path in sorted(source_dir.glob("article*.md")):
            if not SERVED_SOURCE_RE.fullmatch(md_path.name):
                continue
            text = (_read_public_article(md_path) if md_path.name == "article.md"
                    else machine_view.public_markdown(md_path.read_text(encoding="utf-8", errors="replace")))
            served_dir.mkdir(parents=True, exist_ok=True)
            text = _with_corrections_first(source_dir.name, text)
            (served_dir / md_path.name).write_bytes(text.encode("utf-8"))

    # Atomic swap: only now do we replace the real site/ dir with the freshly
    # built staging/. If anything above raised, staging is removed at the next
    # run and the prior site/ survives untouched.
    if SITE_DIR.exists():
        shutil.rmtree(SITE_DIR)
    staging.rename(SITE_DIR)

    total_pages = 1 + 1 + topic_pages + 1 + 1 + 1 + article_pages  # home + topics_index + topic pages + about + ask + 404 + articles
    print(f"[site] pages={total_pages} topic_pages={topic_pages} article_pages={article_pages} "
          f"topics_with_page={len(topics_with_page)} min_articles={MIN_ARTICLES_FOR_TOPIC_PAGE} "
          f"topic_intros={topic_pages_with_intro}/{len(topic_intros)} out={SITE_DIR}")


# ---------------------------------------------------------------------------
def refresh_citation_graph():
    """Rebuild citation_graph.json from the index that was just written.

    The site build reads the graph for the "References in this archive" and
    "Referenced by" sections, so it has to be current before `build_site` runs.
    It used to be regenerated by hand and went seven months without a refresh,
    leaving every article archived in that time without references.
    """
    import build_citation_graph
    build_citation_graph.write_graph(build_citation_graph.build_graph(), CITATION_GRAPH_PATH)


if __name__ == "__main__":
    idx = build_index()
    refresh_citation_graph()
    update_docs(idx)
    build_sitemap(idx)
    build_feed(idx)
    build_llms_full(idx)
    build_llms_recent(idx)
    build_llms_index(idx)
    build_json_feed(idx)
    build_site(idx)
