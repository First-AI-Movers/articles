#!/usr/bin/env python3
"""Machine view of an article: the generated per-article Markdown sidecar.

`rebuild_local.build_site` writes ``site/articles/<slug>/index.md`` for every
English article from ``article.md`` and ``metadata.json`` only. The sidecar is a
build output under ``site/`` (nothing committed), served by GitHub Pages as
``text/markdown; charset=utf-8``.

Design rules (see docs/ARCHITECTURE.md, "Machine view"):

* The YAML front matter is an explicit allow-list (``ALLOWED_KEYS``). Fields are
  named one by one; nothing is copied wholesale from ``metadata.json``, so the
  Airtable record id, ``publication_receipt``, funnel stage and any future internal
  field stay out by construction.
* The body is the ``article.md`` body with its front matter stripped and nothing
  else changed. Only the published corrections and the in-archive references,
  when the HTML page shows them, are appended.
* ``date_modified`` is real or absent: the newest published erratum date, or an
  explicit ``updated_date`` in ``metadata.json``. Never a git or build date.
* Output is a pure function of its inputs, so two builds give identical bytes.
"""

import json
import re
from urllib.parse import urlsplit

SITE_BASE = "https://articles.firstaimovers.com"

DEFAULT_AUTHOR = "Dr. Hernani Costa"
DEFAULT_AUTHOR_URL = "https://drhernanicosta.com"
AUTHOR_ORCID_URL = "https://orcid.org/0000-0002-6813-4641"
DEFAULT_PUBLISHER = "First AI Movers"
DEFAULT_PUBLISHER_URL = "https://firstaimovers.com"
LICENSE_NAME = "CC BY 4.0"
LICENSE_URL = "https://creativecommons.org/licenses/by/4.0/"
LANGUAGE = "en"

# The allow-list, in output order. Adding a key here is the only way a new field
# reaches the public machine view.
ALLOWED_KEYS = (
    "title",
    "author",
    "author_url",
    "author_orcid",
    "publisher",
    "publisher_url",
    "canonical_url",
    "archive_url",
    "markdown_url",
    "date_published",
    "date_modified",
    "corrections",
    "license",
    "license_url",
    "language",
    "translation_of",
    "original_markdown_url",
    "ai_translated",
    "topics",
    "tags",
    "doi",
)
# Only on the sidecar of a translated page.
TRANSLATION_KEYS = ("translation_of", "original_markdown_url", "ai_translated")
# Present on every sidecar. `date_modified` and `doi` are conditional.
REQUIRED_KEYS = tuple(k for k in ALLOWED_KEYS if k not in ("date_modified", "corrections", "doi") + TRANSLATION_KEYS)

_ISO_DATE_RE = re.compile(r"^\d{4}-\d{2}-\d{2}$")
# U+0085, U+2028 and U+2029 are line breaks to a YAML reader even inside a
# double-quoted scalar; escape them so the front matter stays one line per key.
_YAML_LINE_BREAKS = {"\u0085": "\\u0085", "\u2028": "\\u2028", "\u2029": "\\u2029"}


# ---------------------------------------------------------------------------
# URLs
# ---------------------------------------------------------------------------
def archive_url_for(slug_or_folder, site_base=SITE_BASE):
    """Absolute URL of the archive HTML page."""
    return f"{site_base}/articles/{slug_or_folder}/"


def markdown_url_for(slug_or_folder, site_base=SITE_BASE):
    """Absolute URL of the Markdown sidecar."""
    return f"{archive_url_for(slug_or_folder, site_base)}index.md"


def translation_url_for(lang, slug_or_folder, site_base=SITE_BASE):
    """Absolute URL of a translated article page."""
    return f"{site_base}/{lang}/articles/{slug_or_folder}/"


def translation_markdown_url_for(lang, slug_or_folder, site_base=SITE_BASE):
    """Absolute URL of a translated page's Markdown sidecar."""
    return f"{translation_url_for(lang, slug_or_folder, site_base)}index.md"


# ---------------------------------------------------------------------------
# dateModified: real or absent
# ---------------------------------------------------------------------------
def real_modified_date(published_date, erratum_dates=(), updated_date=None):
    """Return the newest real modification date as YYYY-MM-DD, or None.

    Sources are only the dates of published errata and an explicit editorial
    ``updated_date``. Malformed dates are ignored, and so is any date earlier than
    the publication date (it cannot be a modification of this article).
    """
    candidates = [d for d in (*erratum_dates, updated_date) if isinstance(d, str) and _ISO_DATE_RE.match(d)]
    if isinstance(published_date, str) and _ISO_DATE_RE.match(published_date):
        candidates = [d for d in candidates if d >= published_date]
    return max(candidates) if candidates else None


def modified_date(meta, errata_entries=()):
    """`real_modified_date` for one article's metadata and its published errata."""
    return real_modified_date(
        meta.get("published_date"),
        [e.get("date") for e in errata_entries],
        meta.get("updated_date"),
    )


# ---------------------------------------------------------------------------
# Public text
# ---------------------------------------------------------------------------
def public_markdown(md_text, canonical_url=""):
    """The article source as the public archive shows it.

    Removes third-party pre-signed URLs (the Beehiiv audio embed that carries AWS
    credential material) so neither the HTML page nor the Markdown sidecar
    republishes one, and, when the article's canonical URL is given, makes its
    links resolvable from the archive (`resolve_links`). Used by every public
    representation so they keep agreeing; the source ``article.md`` is not
    rewritten.
    """
    from scrub_presigned_urls import scrub_text
    text = keep_literal_list_lines(strip_conversion_residue(scrub_text(md_text)))
    text = resolve_links(decode_quote_entities(text), canonical_url)
    front = _FRONT_MATTER_RE.match(text)
    start = front.end() if front else 0
    return text[:start] + restore_imported_markdown(text[start:])


_FRONT_MATTER_RE = re.compile(r"\A---\n.*?\n---\n", re.DOTALL)
_IMPORT_MARKER = re.compile(r"^\\#|\\\*\\\*", re.MULTILINE)
_ARTICLE_CODE = re.compile(
    r"^(?P<fence>`{3,}|~{3,})[^\n]*\n[\s\S]*?^(?P=fence)[ \t]*$"
    # Indentation continuing a list item is prose. Code starts a new block.
    r"|(?:\A|(?<=\n\n))(?: {4}|\t).*(?:\n(?: {4}|\t).*)*"
    r"|(?<!\\)(?P<ticks>`+)[\s\S]*?(?P=ticks)(?!`)"
    r"|<(?P<tag>pre|code)\b[^>]*>[\s\S]*?</(?P=tag)>",
    re.MULTILINE | re.IGNORECASE,
)
_IMPORT_ESCAPE = re.compile(
    r"\\(?=[#*\[>])|(?<=\])\\(?=\()|^\\(?=-\s)|(?<=\d)\\(?=\.\s)", re.MULTILINE
)


def restore_imported_markdown(body):
    """Markdown signs that an import escaped (`\\##`, `\\*\\*`, `\\-`, `1\\.`) work again.

    Only an article with an escaped heading or bold sign outside code is repaired, and
    only as a whole: a partial repair would take away the sign that marks it.
    """
    if not _IMPORT_MARKER.search(body):
        return body
    parts = []
    start = 0
    for code in _ARTICLE_CODE.finditer(body):
        parts.extend((body[start:code.start()], code[0]))
        start = code.end()
    parts.append(body[start:])
    if not any(_IMPORT_MARKER.search(text) for text in parts[::2]):
        return body
    parts[::2] = [_IMPORT_ESCAPE.sub("", text) for text in parts[::2]]
    return "".join(parts)


# The tail of an image tag whose start was lost when the article was converted:
# `" width="100%">` at the start of a line, sometimes followed by real text.
_IMG_TAIL_RE = re.compile(r'^"\s+width="\d+%?"\s*/?>[ \t]*')
# A link with neither text nor destination. It renders as an empty, focusable anchor.
_VOID_LINK_RE = re.compile(r"\[\]\(\)")


# A line that opens with a list marker written as text: an escaped Markdown marker
# (`\\- `, `\\* `, `1\\. `) or a typed bullet (`• `, `– `).
_LITERAL_ITEM_RE = re.compile(r"^(?:\\[-*+]|\d{1,3}\\\.|[•–▪◦►])\s")


def keep_literal_list_lines(md_text):
    """Keep a run of text-bullet lines on separate lines.

    Where the original shows a list as plain lines separated by line breaks, the
    converted source has them as consecutive lines with an escaped marker
    (``\\- one`` / ``\\- two``). Markdown joins consecutive lines into one
    paragraph, so the items ran together as ``- one - two``. A hard line break (two
    trailing spaces) is added between two such lines. Lines already separated by a
    blank line, real Markdown lists and fenced code are left alone.
    """
    lines = md_text.split("\n")
    fenced = False
    for i, line in enumerate(lines[:-1]):
        if _FENCE_RE.match(line.lstrip()):
            fenced = not fenced
            continue
        if fenced or not _LITERAL_ITEM_RE.match(line) or not _LITERAL_ITEM_RE.match(lines[i + 1]):
            continue
        if not line.endswith("  ") and not line.endswith("\\"):
            lines[i] = line.rstrip() + "  "
    return "\n".join(lines)


# Apostrophes and quotation marks that a translation service returned as HTML
# entities. `&amp;` is decoded only where the result cannot start another entity.
_QUOTE_ENTITY_RE = re.compile(r"&(?:#x27|#39|apos|quot);|&amp;(?!#?\w+;)")
_CODE_SPAN_RE = re.compile(r"(`+[^`]*`+)")
_QUOTE_ENTITIES = {"&#x27;": "'", "&#39;": "'", "&apos;": "'", "&quot;": '"', "&amp;": "&"}


def decode_quote_entities(md_text):
    """Turn ``&#x27;``, ``&quot;`` and ``&amp;`` in prose back into the characters.

    Machine-translated articles came back with apostrophes and quotation marks as
    HTML entities (``d&#x27;architecture``). A browser decodes them, so the HTML page
    reads correctly, but the Markdown view showed them as written. They are decoded
    here so every representation carries the same text. Fenced code and inline code
    spans are left alone, because an entity there may be the subject.
    """
    if "&" not in md_text:
        return md_text
    out, fenced = [], False
    for line in md_text.split("\n"):
        if _FENCE_RE.match(line.lstrip()):
            fenced = not fenced
        elif not fenced and "&" in line:
            line = "".join(
                part if part.startswith("`") else _QUOTE_ENTITY_RE.sub(lambda m: _QUOTE_ENTITIES[m.group(0)], part)
                for part in _CODE_SPAN_RE.split(line))
        out.append(line)
    return "\n".join(out)


def strip_conversion_residue(md_text):
    """Drop two leftovers of the HTML-to-Markdown conversion that are not content.

    * ``" width="100%">`` at the start of a line is the end of an image tag whose
      beginning is gone. Shown as text it means nothing, and directly above a
      ``---`` rule it turns into a heading. The fragment is removed; text after it
      on the same line stays.
    * ``[]()`` is a link with no text and no destination. It is removed.

    Fenced code blocks are left alone. Nothing else on the line changes.
    """
    if '" width="' not in md_text and "[]()" not in md_text:
        return md_text
    out, fenced = [], False
    for line in md_text.split("\n"):
        if _FENCE_RE.match(line.lstrip()):
            fenced = not fenced
        elif not fenced:
            cleaned = _VOID_LINK_RE.sub("", _IMG_TAIL_RE.sub("", line))
            if cleaned != line:
                line = cleaned.rstrip()
        out.append(line)
    return "\n".join(out)


# A Markdown inline link destination: `](destination)` or `](destination "title")`.
_LINK_DEST_RE = re.compile(r"\]\((?P<dest>[^()\s]+)(?P<rest>\s+\"[^\"]*\")?\)")
_EMPTY_LINK_RE = re.compile(r"\[(?P<text>[^\[\]]*)\]\(None\)")
_BARE_HOST_RE = re.compile(
    r"^(?:www\.[a-z0-9-]+(?:\.[a-z0-9-]+)+|[a-z0-9-]+(?:\.[a-z0-9-]+)*\.(?:com|org|net|io|ai|eu|nl))(?:[/?#].*)?$",
    re.IGNORECASE)
_FENCE_RE = re.compile(r"^(```|~~~)")
# A link whose Markdown syntax was backslash-escaped when the article was converted:
# `\[text]\(<https://example.com>)`. It renders as literal brackets and a bare URL.
_ESCAPED_LINK_RE = re.compile(
    r"\\\[(?P<text>[^\[\]\n]+?)\\?\]\\\(<(?P<url>(?:https?://|mailto:)[^<>\s]+)>\)")
_ESCAPED_EMPTY_LINK_RE = re.compile(r"\\\[(?P<text>[^\[\]\n]+?)\\?\]\\\(\)")


# Conversion sometimes put an autolink inside an HTML anchor, or a second
# Markdown link inside the destination of the first.
_WRAPPED_AUTOLINK_RE = re.compile(r'<a href="(<https?://[^<>\s"]+>)">\1</a>')
_NESTED_DEST_RE = re.compile(
    r"(?<!!)\[([^\[\]]+)\]\((https?://[^\s()\[\]<>]*)"
    r"\[([^\[\]]+)\]\(([^()]*)\)([^\s()\[\]<>]*)\)")
_WEB_URL_RE = re.compile(r"""https?://[^\s<>()\[\]"']+""")
_SPACED_DEST_RE = re.compile(
    r"""(?<!!)\\?\[([^\[\]]+?)\\?\]\\?\(<?https?://[^()"']*\s+[^()"'\s][^()"']*\)""")
# An autolink as the text of a link would put one link inside another.
_AUTOLINK_TEXT_RE = re.compile(r"\[<(https?://[^<>\s]+)>\]\(")


def _repair_converted_prose(text, article):
    def nested(match):
        label, prefix, word, inner, suffix = match.groups()
        if prefix in ("http://", "https://") and not suffix and _WEB_URL_RE.fullmatch(inner):
            return f"[{label}]({inner})"
        # A citation can interrupt a different URL. Only use the outer
        # address if a complete link elsewhere in this article confirms it.
        target = prefix + word + suffix
        if _WEB_URL_RE.fullmatch(target) and f"]({target})" in article:
            return f"[{label}]({target})"
        return label

    text = _WRAPPED_AUTOLINK_RE.sub(r"\1", text)
    text = _NESTED_DEST_RE.sub(nested, text)
    text = _SPACED_DEST_RE.sub(r"\1", text)
    return _AUTOLINK_TEXT_RE.sub(r"[\1](", text)


def _origin(url):
    parts = urlsplit(url or "")
    return f"https://{parts.netloc}" if parts.scheme == "https" and parts.netloc else ""


def _restore_escaped_link(match):
    # The destination keeps its angle brackets, so a URL with parentheses stays whole.
    return f"[{match.group('text').replace(chr(92) + '_', '_')}](<{match.group('url')}>)"


def resolve_links(md_text, canonical_url):
    """Make an article's links work from the archive, without changing where they lead.

    An article is written for its original site, so some links only resolve there:

    * a root-relative link (``/page/about``) points at the original site; it is
      made absolute on the canonical URL's origin instead of this archive's;
    * a link written without a scheme (``www.example.com/x``) is read by a browser
      as a relative path; it gets ``https://``;
    * a link with no destination at all (``[text](None)``) is reduced to its text.

    Some articles were converted with their link syntax backslash-escaped
    (``\\[text]\\(<https://example.com>)``), which renders as literal brackets
    beside a bare URL where the original has a link. Those become links again;
    the same form with an empty destination is reduced to its text.

    Fenced code blocks are left alone. Links that already carry a scheme, anchors
    and ``mailto:`` links are untouched.
    """
    origin = _origin(canonical_url)

    def destination(match):
        dest = match.group("dest")
        if dest.startswith("/") and not dest.startswith("//"):
            if not origin:
                return match.group(0)
            dest = origin + dest
        elif _BARE_HOST_RE.match(dest):
            dest = "https://" + dest
        else:
            return match.group(0)
        return f"]({dest}{match.group('rest') or ''})"

    out, fenced = [], False
    for line in md_text.split("\n"):
        if _FENCE_RE.match(line.lstrip()):
            fenced = not fenced
        elif not fenced:
            if "http" in line:
                line = "".join(
                    part if part.startswith("`") else _repair_converted_prose(part, md_text)
                    for part in _CODE_SPAN_RE.split(line))
            if "\\[" in line:
                line = _ESCAPED_LINK_RE.sub(_restore_escaped_link, line)
                line = _ESCAPED_EMPTY_LINK_RE.sub(lambda m: m.group("text").replace("\\_", "_"), line)
            if "](" in line:
                line = _LINK_DEST_RE.sub(destination, _EMPTY_LINK_RE.sub(lambda m: m.group("text"), line))
        out.append(line)
    return "\n".join(out)


def _strip_front_matter(text):
    if text.startswith("---"):
        parts = text.split("---", 2)
        if len(parts) >= 3:
            return parts[2]
    return text


def article_body(md_text):
    """The article.md body: front matter stripped, surrounding blank lines trimmed."""
    return _strip_front_matter(md_text).strip("\n")


# ---------------------------------------------------------------------------
# Front matter
# ---------------------------------------------------------------------------
def _yaml_scalar(value):
    text = json.dumps(str(value), ensure_ascii=False)
    for ch, escaped in _YAML_LINE_BREAKS.items():
        text = text.replace(ch, escaped)
    return text


def _yaml_list(key, values):
    values = [v for v in values if isinstance(v, str) and v.strip()]
    if not values:
        return [f"{key}: []"]
    return [f"{key}:"] + [f"  - {_yaml_scalar(v)}" for v in values]


def render_front_matter(fields):
    """Render the allow-listed fields as a YAML block. Unknown keys raise."""
    unknown = sorted(set(fields) - set(ALLOWED_KEYS))
    if unknown:
        raise ValueError(f"front matter keys outside the allow-list: {unknown}")
    lines = ["---"]
    for key in ALLOWED_KEYS:
        if key not in fields:
            continue
        value = fields[key]
        if isinstance(value, (list, tuple)):
            lines.extend(_yaml_list(key, value))
        elif isinstance(value, bool):
            lines.append(f"{key}: {'true' if value else 'false'}")
        else:
            lines.append(f"{key}: {_yaml_scalar(value)}")
    lines.append("---")
    return "\n".join(lines) + "\n"


def build_front_matter_fields(meta, *, title, canonical_url, slug_or_folder, date_modified=None,
                              site_base=SITE_BASE):
    """Pick the allow-listed fields out of metadata.json. Nothing else is read."""
    fields = {
        "title": title,
        "author": meta.get("author") or DEFAULT_AUTHOR,
        "author_url": meta.get("author_url") or DEFAULT_AUTHOR_URL,
        "author_orcid": AUTHOR_ORCID_URL,
        "publisher": meta.get("company") or DEFAULT_PUBLISHER,
        "publisher_url": meta.get("company_url") or DEFAULT_PUBLISHER_URL,
        "canonical_url": canonical_url,
        "archive_url": archive_url_for(slug_or_folder, site_base),
        "markdown_url": markdown_url_for(slug_or_folder, site_base),
        "date_published": meta.get("published_date") or "",
    }
    if date_modified:
        fields["date_modified"] = date_modified
    fields.update({
        "license": LICENSE_NAME,
        "license_url": LICENSE_URL,
        "language": LANGUAGE,
        "topics": list(meta.get("topics") or []),
        "tags": list(meta.get("tags") or []),
    })
    if meta.get("doi"):
        fields["doi"] = meta["doi"]
    return fields


# ---------------------------------------------------------------------------
# Appended sections (only what the HTML page also shows)
# ---------------------------------------------------------------------------
def correction_titles(errata_entries):
    """Date, kind and title of each published entry, for the front matter.

    The corrections themselves stand after the article. A reader that stops before
    the end, or takes only the first page, learns here that they exist.
    """
    return [f"{e.get('date', '')} {(e.get('type') or '').replace('-', ' ')}: {e.get('title', '')}"
            for e in errata_entries]


def _link_text(text):
    return str(text).replace("\\", "\\\\").replace("[", "\\[").replace("]", "\\]")


def render_corrections(errata_entries):
    """Published corrections, mirroring the page's 'Corrections and editorial notes'."""
    if not errata_entries:
        return ""
    out = ["## Corrections and editorial notes", ""]
    for e in errata_entries:
        kind = (e.get("type") or "").replace("-", " ").title()
        out.append(f"### {e.get('title', '')}")
        out.append("")
        out.append(f"{e.get('date', '')} · {kind} · Editor: {e.get('editor', '')}")
        out.append("")
        body = (e.get("body") or "").strip()
        if body:
            out.append(body)
            out.append("")
    return "\n".join(out).rstrip("\n") + "\n"


def render_references(outgoing, truncated=False, site_base=SITE_BASE):
    """In-archive references, mirroring the page's 'References in this archive'."""
    if not outgoing:
        return ""
    out = ["## References in this archive", ""]
    for c in outgoing:
        url = archive_url_for(c.get("slug", ""), site_base)
        out.append(f"- [{_link_text(c.get('title', ''))}]({url}) — {c.get('published_date', '')}")
    if truncated:
        out.append("")
        out.append(f"Showing first {len(outgoing)}.")
    return "\n".join(out) + "\n"


def build_sidecar(meta, md_text, *, title, canonical_url, slug_or_folder, errata_entries=(),
                  outgoing_citations=(), outgoing_truncated=False, site_base=SITE_BASE):
    """Return the full text of ``index.md`` for one article."""
    date_modified = modified_date(meta, errata_entries)
    fields = build_front_matter_fields(
        meta, title=title, canonical_url=canonical_url, slug_or_folder=slug_or_folder,
        date_modified=date_modified, site_base=site_base)
    if errata_entries:
        fields["corrections"] = correction_titles(errata_entries)
    parts = [render_front_matter(fields), "\n", article_body(public_markdown(md_text, canonical_url)), "\n"]
    corrections = render_corrections(errata_entries)
    if corrections:
        parts += ["\n", corrections]
    references = render_references(outgoing_citations, outgoing_truncated, site_base)
    if references:
        parts += ["\n", references]
    return "".join(parts)


def build_translation_sidecar(meta, md_text, *, lang, title, canonical_url, slug_or_folder,
                              ai_generated=False, errata_entries=(), site_base=SITE_BASE):
    """Return the full text of ``index.md`` for one translated page.

    The translated page is its own canonical, so `canonical_url` and `archive_url`
    both name it and `language` is the translation's. The English original stays one
    hop away: `translation_of` is its canonical URL, `original_markdown_url` its
    Markdown. `ai_translated` repeats the notice the page shows. Corrections are
    kept because the page shows them; the in-archive reference list is the English
    page's and is not repeated here.
    """
    fields = build_front_matter_fields(
        meta, title=title, canonical_url=canonical_url, slug_or_folder=slug_or_folder,
        date_modified=modified_date(meta, errata_entries), site_base=site_base)
    page_url = translation_url_for(lang, slug_or_folder, site_base)
    fields.update({
        "canonical_url": page_url,
        "archive_url": page_url,
        "markdown_url": translation_markdown_url_for(lang, slug_or_folder, site_base),
        "language": lang,
        "translation_of": canonical_url,
        "original_markdown_url": markdown_url_for(slug_or_folder, site_base),
    })
    if ai_generated:
        fields["ai_translated"] = True
    if errata_entries:
        fields["corrections"] = correction_titles(errata_entries)
    parts = [render_front_matter(fields), "\n", article_body(public_markdown(md_text, canonical_url)), "\n"]
    corrections = render_corrections(errata_entries)
    if corrections:
        parts += ["\n", corrections]
    return "".join(parts)


# ---------------------------------------------------------------------------
# Topic hubs: the Markdown view of /topics/ and /topics/<slug>/
# ---------------------------------------------------------------------------
def topics_index_url(site_base=SITE_BASE):
    """Absolute URL of the topics index HTML page."""
    return f"{site_base}/topics/"


def topic_url_for(topic_slug, site_base=SITE_BASE):
    """Absolute URL of one topic hub HTML page."""
    return f"{site_base}/topics/{topic_slug}/"


def _collection_front_matter(title, archive_url, article_count, latest_article_date):
    fields = {
        "title": title,
        "publisher": DEFAULT_PUBLISHER,
        "publisher_url": DEFAULT_PUBLISHER_URL,
        "canonical_url": archive_url,
        "archive_url": archive_url,
        "markdown_url": f"{archive_url}index.md",
        "article_count": article_count,
    }
    if latest_article_date:
        fields["latest_article_date"] = latest_article_date
    fields.update({"license": LICENSE_NAME, "license_url": LICENSE_URL, "language": LANGUAGE})
    lines = ["---"]
    for key, value in fields.items():
        lines.append(f"{key}: {value}" if isinstance(value, int) else f"{key}: {_yaml_scalar(value)}")
    lines.append("---")
    return "\n".join(lines) + "\n"


def build_topic_sidecar(topic, topic_slug, articles, *, intro=None, related=(), site_base=SITE_BASE):
    """Return the text of ``topics/<slug>/index.md``: the hub page as Markdown.

    ``articles`` are the hub's index entries, newest first. Each is listed with its
    archive page, its Markdown sidecar and its canonical original, so a reader that
    starts here reaches every article of the topic without parsing HTML. ``related``
    is ``(name, slug)`` pairs of other topics that have a hub.
    """
    intro = intro or {}
    latest = articles[0].get("published_date", "") if articles else ""
    out = [_collection_front_matter(topic, topic_url_for(topic_slug, site_base), len(articles), latest),
           f"# {topic}", ""]
    if intro.get("lede"):
        out += [intro["lede"], ""]
    if intro.get("key_themes"):
        out += ["## Key themes", ""] + [f"- {theme}" for theme in intro["key_themes"]] + [""]
    if intro.get("why_it_matters"):
        out += ["## Why it matters", "", intro["why_it_matters"], ""]
    out += [f"## Articles ({len(articles)})", ""]
    for a in articles:
        location = a.get("slug") or a.get("folder", "")
        out.append(
            f"- [{_link_text(a.get('title', ''))}]({archive_url_for(location, site_base)}) — "
            f"{a.get('published_date', '')} · [Markdown]({markdown_url_for(location, site_base)}) · "
            f"[Original]({a.get('canonical_url', '')})")
    if related:
        out += ["", "## Related topics", ""]
        out += [f"- [{_link_text(name)}]({topic_url_for(slug, site_base)}index.md)" for name, slug in related]
    return "\n".join(out).rstrip("\n") + "\n"


def build_topics_index_sidecar(topics, article_count, *, site_base=SITE_BASE):
    """Return the text of ``topics/index.md``: every topic that has a hub page.

    ``topics`` is ``(name, slug, article_count)`` triples.
    """
    out = [_collection_front_matter("All Topics", topics_index_url(site_base), article_count, ""),
           "# All Topics", "",
           f"{len(topics)} topic hubs. Each links to a Markdown page that lists the topic's articles.", ""]
    out += [f"- [{_link_text(name)}]({topic_url_for(slug, site_base)}index.md) — {count} articles"
            for name, slug, count in topics]
    return "\n".join(out) + "\n"


# ---------------------------------------------------------------------------
# Public demo and hub pages: /demos/, /ask/, /assess/, /about/
# ---------------------------------------------------------------------------
def page_url_for(path_segment, site_base=SITE_BASE):
    """Absolute URL of a top-level archive page such as ``demos`` or ``ask``."""
    clean = path_segment.strip("/")
    return f"{site_base}/{clean}/"


def _static_page_front_matter(title, archive_url, *, canonical_url=None,
                              author=DEFAULT_AUTHOR, language=LANGUAGE):
    fields = {
        "title": title,
        "author": author,
        "publisher": DEFAULT_PUBLISHER,
        "publisher_url": DEFAULT_PUBLISHER_URL,
        "canonical_url": canonical_url or archive_url,
        "archive_url": archive_url,
        "markdown_url": f"{archive_url}index.md",
        "license": LICENSE_NAME,
        "license_url": LICENSE_URL,
        "language": language,
    }
    lines = ["---"]
    for key, value in fields.items():
        lines.append(f"{key}: {_yaml_scalar(value)}")
    lines.append("---")
    return "\n".join(lines) + "\n"


def _guide_lines(guides, site_base):
    """The step-by-step guides (``demo_guides.load_guides``) as Markdown; empty when there is none."""
    if not guides:
        return []
    out = ["## Step-by-step guides", ""]
    for guide in guides:
        base = f"{site_base}/{guide['path']}"
        out.append(
            f"- **{_link_text(guide['title'])}**: {guide['summary']} "
            f"[PDF, {guide['pdf_size']}]({base}guide.pdf), "
            f"[video, {guide['duration']}]({base}walkthrough.mp4), [captions]({base}walkthrough.vtt). "
            f"Made on {guide['made_on']} from [{_link_text(guide['made_from'])}]({guide['made_from_url']})."
        )
    return [*out, ""]


def build_demos_sidecar(article_count, *, site_base=SITE_BASE, guides=()):
    """Return the text of ``demos/index.md``: working demos, MCP endpoint, and tools."""
    url = page_url_for("demos", site_base)
    out = [
        _static_page_front_matter("Try the demos: how they work", url),
        "# Try the demos",
        "",
        f"Three working demonstrations built on this public archive of {article_count} articles. "
        "None of them calls an AI model, so none of them can invent an answer.",
        "",
        "## Demos",
        "",
        f"- [Ask the archive]({page_url_for('ask', site_base)}) ([Markdown]({page_url_for('ask', site_base)}index.md)): "
        "ask a practical question and get quoted passages from matching articles with each source's title, date, and link.",
        "- **Connect your AI assistant (public read-only MCP server):** "
        "Streamable HTTP endpoint `https://articles-api.firstaimovers.com/mcp` (no account or API key required). "
        "Tools: `search_articles`, `get_article`, `list_topics`, `get_topic_intro`, `get_quick_reads`. "
        "Claude Code setup: `claude mcp add --transport http faim-articles https://articles-api.firstaimovers.com/mcp`. "
        "Docs: <https://github.com/First-AI-Movers/articles/blob/main/docs/MCP_SERVER.md>.",
        f"- [Assess one workflow]({page_url_for('assess', site_base)}) ([Markdown]({page_url_for('assess', site_base)}index.md)): "
        "answer seven questions about one workflow for a provisional BUILD, REPAIR_FIRST, DEFER, or STOP verdict. "
        "Runs entirely in the browser with zero network calls.",
        "",
        *_guide_lines(guides, site_base),
        "## Free open-source tools (Apache License 2.0)",
        "",
        "- [access-path-audit](https://github.com/First-AI-Movers/access-path-audit): "
        "reads AI tool configuration files locally and lists the connections and credentials they open up, by name only: it never prints or stores a value and does not use the network.",
        "- [kev-exposure-check](https://github.com/First-AI-Movers/kev-exposure-check): "
        "compares a user-supplied product list with the official CISA Known Exploited Vulnerabilities (KEV) catalog without scanning hosts or networks.",
        "",
        "## Further links",
        "",
        f"- [Archive home]({site_base}/)",
        f"- [Topics Markdown index]({topics_index_url(site_base)}index.md)",
        f"- [llms.txt]({site_base}/llms.txt)",
        "- [First AI Movers services](https://www.firstaimovers.com/services)",
        "- [Contact](https://www.firstaimovers.com/contact)",
    ]
    return "\n".join(out) + "\n"


def build_ask_sidecar(*, site_base=SITE_BASE):
    """Return the text of ``ask/index.md``: Machine View of Ask the Archive."""
    url = page_url_for("ask", site_base)
    out = [
        _static_page_front_matter("Ask the Archive", url),
        "# Ask the Archive",
        "",
        "Ask a practical question about AI strategy, governance, or adoption for European SMEs. "
        "Answers quote matching articles' summaries or opening text with each source's title, date, and link. "
        "No AI model writes the answer; if nothing supports the question, the service says so.",
        "",
        "## Endpoint and privacy",
        "",
        "- Interactive page: " + url,
        "- Answer endpoint: `https://articles-api.firstaimovers.com/api/ask`",
        "- Programmatic MCP endpoint: `https://articles-api.firstaimovers.com/mcp`",
        "- Do not submit private, client, or personal information. Ask about public topics only.",
        "- The answer service stores no questions and keeps no question history. "
        "We keep no log of single requests. Cloudflare, which runs this service for us, "
        "processes your IP address to deliver and protect it.",
        "",
        "## Related",
        "",
        f"- [Try the demos]({page_url_for('demos', site_base)}) ([Markdown]({page_url_for('demos', site_base)}index.md))",
        f"- [Topics index]({topics_index_url(site_base)}index.md)",
    ]
    return "\n".join(out) + "\n"


def build_assess_sidecar(*, site_base=SITE_BASE):
    """Return the text of ``assess/index.md``: Machine View of Workflow Automation Assessment."""
    url = page_url_for("assess", site_base)
    out = [
        _static_page_front_matter("Workflow Automation Assessment", url),
        "# Workflow Automation Assessment",
        "",
        "Answer seven structured questions about one workflow to get a provisional "
        "BUILD, REPAIR_FIRST, DEFER, or STOP recommendation and a downloadable one-page record.",
        "",
        "## Method and privacy",
        "",
        f"- Interactive browser tool: {url} (also available in Spanish, Portuguese, and French).",
        f"- Method article: [Before You Automate a Workflow]({site_base}/articles/before-you-automate-a-workflow-7-questions/)",
        "- Everything stays in the browser: zero network requests, no AI model calls, no storage, no analytics.",
        "- Provisional decision aid only; not advice, an audit, or a certification.",
        "",
        "## Related",
        "",
        f"- [Try the demos]({page_url_for('demos', site_base)}) ([Markdown]({page_url_for('demos', site_base)}index.md))",
    ]
    return "\n".join(out) + "\n"


def build_about_sidecar(*, site_base=SITE_BASE):
    """Return the text of ``about/index.md``: Machine View of About the Author."""
    url = page_url_for("about", site_base)
    out = [
        _static_page_front_matter(
            "About the Author — Dr. Hernani Costa, PhD",
            url,
            canonical_url=DEFAULT_AUTHOR_URL,
        ),
        "# About the Author",
        "",
        "Dr. Hernani Costa is an AI strategy consultant, builder, and entrepreneur based in Amsterdam, Netherlands. "
        "This archive collects his writing for [First AI Movers](https://firstaimovers.com).",
        "",
        "## Credentials",
        "",
        "- Education: PhD in Computational Linguistics (University of Malaga), MSc and BSc in Computer Science (University of Coimbra)",
        "- Experience: 25+ years in technology, AI systems, NLP research, and venture building",
        "- Expertise: AI strategy, EU AI Act compliance, AI governance, agentic systems, RAG architectures, MCP protocols",
        "",
        "## Verified profiles",
        "",
        "- Personal site (canonical): <https://drhernanicosta.com>",
        "- ORCID: <https://orcid.org/0000-0002-6813-4641>",
        "- LinkedIn: <https://www.linkedin.com/in/hernani-costa-ai-ceo-firstaimovers/>",
        "- GitHub: <https://github.com/hpcosta>",
        "",
        "## Citing this archive",
        "",
        f"- Machine-readable citation: {site_base}/CITATION.cff",
        "- License: CC BY 4.0 (<https://creativecommons.org/licenses/by/4.0/>)",
    ]
    return "\n".join(out) + "\n"
