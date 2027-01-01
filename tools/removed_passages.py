"""Passages that the public archive leaves out, from one closed list.

An article.md is never edited after publication (docs/ERRATA.md). A few articles
carry an old paid advert after their text, or pictures that show private data.
``removed_passages.json`` names each such passage by article, line range and SHA-256 of its exact text. The public
representations leave these lines out; the source file stays as it is.

Nothing here decides by itself what has to go. If the text at the named lines is
not the text that was listed, the build stops.

The same file names the partner links, and the links to paid search adverts, that the
archive does not carry. Each one is replaced by the normal page of the provider, and the
page says so at its end.

An article imported from Medium's feed can end with an invisible picture that reports
each visit to Medium. The archive promises no tracking (docs/ANALYTICS.md), so no
public page carries such a line. It shows nothing, so nothing is said in its place.
"""
import hashlib
import json
import re
from pathlib import Path

from source_sign import without_sign

MEDIUM_COUNTER = re.compile(r"^!\[[^\]\n]*\]\(<?https://medium\.com/_/stat\b[^\n]*\)[ \t]*(?:\n|\Z)", re.M)
LIST_PATH = Path(__file__).resolve().parent / "removed_passages.json"


class RemovedPassageMismatch(ValueError):
    """The closed list and an article do not agree. Nothing is cut."""


def load_list(path=LIST_PATH):
    """The closed list: article folder -> its passages, in line order."""
    articles = json.loads(Path(path).read_text(encoding="utf-8"))["articles"]
    for folder, passages in articles.items():
        last = 0
        for p in passages:
            if not last < p["first_line"] <= p["last_line"]:
                raise RemovedPassageMismatch(f"{folder}: passages overlap or are out of order")
            last = p["last_line"]
    return articles


def digest(lines):
    return hashlib.sha256("\n".join(lines).encode("utf-8")).hexdigest()


def leave_out(folder, md_text, articles=None):
    """``md_text`` without the listed passages of ``folder``.

    A passage with a ``notice`` leaves that line in its place, so the reader sees
    that something was removed. An article that is not listed comes back unchanged.
    """
    md_text = without_sign(md_text)
    passages = (load_list() if articles is None else articles).get(folder)
    if not passages:
        return plain_links(without_counter(md_text))
    lines = md_text.split("\n")
    for p in reversed(passages):
        first, last = p["first_line"] - 1, p["last_line"]
        if digest(lines[first:last]) != p["sha256"]:
            raise RemovedPassageMismatch(
                f"{folder}: lines {p['first_line']}-{p['last_line']} are not the listed text")
        lines[first:last] = [p["notice"]] if p.get("notice") else []
    return plain_links(without_counter("\n".join(lines)))


def without_counter(md_text):
    """``md_text`` without the invisible picture that reports a visit to Medium."""
    return MEDIUM_COUNTER.sub("", md_text)


def plain_links(md_text, link_lists=None):
    """``md_text`` with each listed partner or advert link replaced by the provider's normal page.

    A text with such a link gets one closing line for each kind of link. Any other text
    comes back unchanged.
    """
    if link_lists is None:
        listed = json.loads(LIST_PATH.read_text(encoding="utf-8"))
        link_lists = [listed["partner_links"], listed["ad_links"]]
    for links in link_lists:
        replaced = 0
        for start, normal_page in links["normal_pages"].items():
            md_text, n = re.subn(re.escape(start) + r"[^\s<>()\[\]\"]*", lambda _: normal_page, md_text)
            replaced += n
        if replaced:
            md_text = md_text.rstrip("\n") + "\n\n" + links["notice"] + "\n"
    return md_text
