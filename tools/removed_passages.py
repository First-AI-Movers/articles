"""Passages that the public archive leaves out, from one closed list.

An article.md is never edited after publication (docs/ERRATA.md). A few articles
carry an old paid advert after their text, or pictures that show private data.
``removed_passages.json`` names each such passage by article, line range and SHA-256 of its exact text. The public
representations leave these lines out; the source file stays as it is.

Nothing here decides by itself what has to go. If the text at the named lines is
not the text that was listed, the build stops.

The same file names the partner links that the archive does not carry. Each one is
replaced by the normal page of the provider, and the page says so in its last line.
"""
import hashlib
import json
import re
from pathlib import Path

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
    passages = (load_list() if articles is None else articles).get(folder)
    if not passages:
        return plain_links(md_text)
    lines = md_text.split("\n")
    for p in reversed(passages):
        first, last = p["first_line"] - 1, p["last_line"]
        if digest(lines[first:last]) != p["sha256"]:
            raise RemovedPassageMismatch(
                f"{folder}: lines {p['first_line']}-{p['last_line']} are not the listed text")
        lines[first:last] = [p["notice"]] if p.get("notice") else []
    return plain_links("\n".join(lines))


def plain_links(md_text, partner_links=None):
    """``md_text`` with each listed partner link replaced by the provider's normal page.

    A text with such a link gets one closing line that says so. Any other text comes
    back unchanged.
    """
    if partner_links is None:
        partner_links = json.loads(LIST_PATH.read_text(encoding="utf-8"))["partner_links"]
    replaced = 0
    for start, normal_page in partner_links["normal_pages"].items():
        md_text, n = re.subn(re.escape(start) + r"[^\s<>()\[\]\"]*", lambda _: normal_page, md_text)
        replaced += n
    if not replaced:
        return md_text
    return md_text.rstrip("\n") + "\n\n" + partner_links["notice"] + "\n"
