#!/usr/bin/env python3
"""Rules that a new article must meet before it enters the archive.

One module for every way in: both intake tools call `problems()` before they write
a folder, and `tools/tests/test_new_article_rules.py` calls `archive_problems()` over
`articles/`, so an article added by hand in a pull request meets the same rules.

The rules hold for articles published on or after RULES_FROM. Older articles keep
their text; corrections to them follow docs/ERRATA.md.

1. A percentage or an amount of money needs an outside link in the same block, or the
   same number in another block that has one. A number that we made up must be called
   that (see OWN_EXAMPLE). "Our price" with a link to our own page is a source too.
2. A price needs a month and a year, or a full date, in the same block.
3. A partner link needs a clear line at the top of the article (see DISCLOSURE).
4. An article with pictures needs `pictures_checked`: the date on which a person looked
   at each one for adverts and private data. A tool cannot see that safely.
5. An article that sets Claude or Anthropic next to a competitor in its title, address
   or headings needs `independent_reader`: a reader of another model family, with GO.
6. An article needs `sources_checked`: the list of its statements on law, price, product
   function, security and health, each with the page that carries it, the date on which
   that page was read, and who compared the two. An empty list means that a reader found
   no such statement; a missing list stops the article. SOURCES_NOT_YET names the hosts
   whose publisher cannot write the list yet.

What these rules do not show: that the page behind a link opens, that it says the same
as the article, or that a list is complete. A person or a reader still has to compare.
"""

import argparse
import html
import json
import re
import sys
from datetime import date, timedelta
from pathlib import Path
from urllib.parse import parse_qsl, urlsplit

from source_sign import without_sign

REPO_ROOT = Path(__file__).resolve().parent.parent
ARTICLES_DIR = REPO_ROOT / "articles"
RULES_FROM = "2027-01-01"

_MONTH = (r"(?:Jan(?:uary)?|Feb(?:ruary)?|Mar(?:ch)?|Apr(?:il)?|May|June?|July?|Aug(?:ust)?|"
          r"Sept?(?:ember)?|Oct(?:ober)?|Nov(?:ember)?|Dec(?:ember)?)")
DATE = re.compile(rf"\b{_MONTH}\.?\s+(?:\d{{1,2}},?\s+)?20\d\d\b|\b20\d\d-\d\d-\d\d\b", re.I)
PERCENT = re.compile(r"\d+(?:[.,]\d+)*\s?(?:%|percent\b|per cent\b)", re.I)
MONEY = re.compile(r"(?:US\$|[$€£])\s?\d+(?:[.,]\d+)*|\b\d+(?:[.,]\d+)*\s?(?:EUR|USD|GBP|euros?|dollars)\b", re.I)
PRICE_WORD = re.compile(r"\b(?:pric(?:e|es|ed|ing)|subscription|plans?|tier)\b|"
                        r"(?:/|\bper |\ba |\ban )\s?(?:mo|month|year|user|seat|person|minute|hour|(?:1M|million) tokens)\b", re.I)
OWN_EXAMPLE = re.compile(r"\b(?:assum(?:e|es|ing)|suppose|hypothetical|illustrative|made-up|invented)\b", re.I)
URL = re.compile(r"https?://[^\s)>\]\"']+")
PICTURE = re.compile(r"!\[[^\]]*\]\(|<img\b", re.I)
CODE = re.compile(r"^(```|~~~).*?^\1[^\n]*$", re.S | re.M)
COMMENT = re.compile(r"<!--.*?-->", re.S)
OWN_PRICE = re.compile(r"\bour (?:own )?(?:prices?|fees?|rates?)\b", re.I)
OWN_HOSTS = ("firstaimovers.com", "drhernanicosta.com")

PARTNER_KEYS = {"via", "aff", "aff_id", "affiliate", "affiliate_id", "fpr", "fp_ref", "ref",
                "referral", "referral_code", "referralcode", "partner", "a_aid", "tap_a", "tap_s",
                "inv", "rc", "invite", "invite_code"}
PARTNER_HOSTS = ("amzn.to", "googleadservices.com")
# The forms that our own articles have used; the site replaces each by the normal page.
KNOWN_PARTNER_LINKS = tuple(json.loads((Path(__file__).resolve().parent / "removed_passages.json")
                                       .read_text(encoding="utf-8"))["partner_links"]["normal_pages"])
DISCLOSURE = re.compile(r"\b(?:partner|affiliate|referral) links?\b", re.I)
DISCLOSURE_WITHIN = 600

CLAUDE = re.compile(r"\b(?:claude|anthropic)\b", re.I)
COMPETITOR = re.compile(r"\b(?:openai|chatgpt|codex|gpt-?\d\w*|gemini|copilot|cursor|grok|mistral|llama|"
                        r"deepseek|perplexity|junie|windsurf|opencode)\b", re.I)

SOURCE_PARTS = ("statement", "source", "read", "checked_by")
SOURCE_MAX_AGE = timedelta(days=14)
SOURCES_NOT_YET = ("radar.firstaimovers.com",)


def _blocks(text):
    """The article's blocks: paragraphs, lists and tables, without code and comments."""
    text = COMMENT.sub("", CODE.sub("", text))
    parts = re.split(r"\n\s*\n|(?<=</p>)|(?<=</ul>)|(?<=</ol>)|(?<=</table>)", text, flags=re.I)
    return [b.strip() for b in parts if b.strip()]


def _host(url):
    try:
        return (urlsplit(url).hostname or "").lower()
    except ValueError:
        return ""


def _is_own(host):
    return any(host == own or host.endswith("." + own) for own in OWN_HOSTS)


def _has_outside_link(block):
    return any(host and not _is_own(host) for host in map(_host, URL.findall(block)))


def _numbers(block):
    """Percentages and amounts of money, in one spelling each. Links are left out, so
    a number inside an address is not a claim."""
    plain = URL.sub("", block)
    found = [re.sub(r"\s?(?:%|percent|per cent)$", "%", m, flags=re.I) for m in PERCENT.findall(plain)]
    return found + [re.sub(r"\s", "", m).lower() for m in MONEY.findall(plain)]


def is_partner_link(url):
    """Whether a link is a known partner link, or carries a partner code in its query or
    fragment."""
    if url.startswith(KNOWN_PARTNER_LINKS):
        return True
    try:
        parts = urlsplit(url)
    except ValueError:
        return False
    keys = {k.lower() for part in (parts.query, parts.fragment) for k, v in parse_qsl(part) if v}
    host = (parts.hostname or "").lower()
    if host in PARTNER_HOSTS or host.endswith(tuple("." + h for h in PARTNER_HOSTS)):
        return True
    if re.search(r"/(?:invitation|invite)/[^/]", parts.path):
        return True
    if "amazon." in host and "tag" in keys:
        return True
    if host.endswith(("github.com", "githubusercontent.com")):
        keys.discard("ref")  # there it names a branch
    return bool(keys & PARTNER_KEYS)


def _short(block):
    line = " ".join(block.split())
    return line if len(line) <= 80 else line[:77] + "..."


def _plain(text):
    """The words that a reader sees, without HTML, link addresses and emphasis, so that a
    copied sentence is found whichever way the article was marked up."""
    text = re.sub(r"</?[a-z][^>]*>", "", COMMENT.sub("", text), flags=re.I)
    text = re.sub(r"!?\[([^\]]*)\]\([^)]*\)", r"\1", html.unescape(text))
    return " ".join(re.sub(r"[*_`\\]", "", text).split())


def _day(value):
    value = str(value or "").strip()
    try:
        return date.fromisoformat(value) if re.fullmatch(r"\d{4}-\d\d-\d\d", value) else None
    except ValueError:
        return None


def _source_problems(payload, text):
    """Rule 6."""
    if _host(str(payload.get("canonical_url") or "")) in SOURCES_NOT_YET:
        return []
    entries = payload.get("sources_checked")
    if not isinstance(entries, list):
        return ["No 'sources_checked', the list of checked statements with their sources"]
    found, words, published = [], _plain(text), _day(payload.get("published_date"))
    for number, entry in enumerate(entries, 1):
        parts = {k: str(entry.get(k) or "").strip() for k in SOURCE_PARTS} if isinstance(entry, dict) else {}
        missing = [k for k in SOURCE_PARTS if not parts.get(k)]
        if missing:
            found.append(f"Incomplete entry in 'sources_checked': number {number} lacks {', '.join(missing)}")
            continue
        statement, host = _plain(parts["statement"]), _host(parts["source"])
        if not statement or statement not in words:
            found.append(f"Checked statement that is not in the article: {_short(parts['statement'])}")
        if not URL.fullmatch(parts["source"]) or "." not in host or (_is_own(host) and not OWN_PRICE.search(statement)):
            found.append(f"Checked statement without an outside page as its source: {_short(parts['statement'])}")
        read = _day(parts["read"])
        if not read or not published or not timedelta(0) <= published - read <= SOURCE_MAX_AGE:
            found.append(f"Source not read within {SOURCE_MAX_AGE.days} days before publication: "
                         f"{_short(parts['statement'])}")
    return found


def problems(payload):
    """What a new article must still fix, as readable sentences. Empty means it may enter."""
    if str(payload.get("published_date") or "") < RULES_FROM:
        return []
    text = str(payload.get("article_markdown") or "")
    blocks = _blocks(text)
    found = []

    linked = {n for b in blocks if _has_outside_link(b) or (OWN_PRICE.search(b) and URL.search(b))
              for n in _numbers(b)}
    for block in blocks:
        if OWN_EXAMPLE.search(block):
            continue
        missing = [n for n in dict.fromkeys(_numbers(block)) if n not in linked]
        if missing:
            found.append(f"No source link for {', '.join(missing)} in: {_short(block)}")
        if MONEY.search(URL.sub("", block)) and PRICE_WORD.search(block) and not DATE.search(block):
            found.append(f"Price without its date in: {_short(block)}")

    partner = [u for u in dict.fromkeys(URL.findall(text)) if is_partner_link(u)]
    if partner and not DISCLOSURE.search(COMMENT.sub("", text)[:DISCLOSURE_WITHIN]):
        hosts = ", ".join(dict.fromkeys(_host(u) for u in partner))
        found.append(f"Partner link without a clear line at the top: {hosts}")

    if PICTURE.search(text) and not DATE.fullmatch(str(payload.get("pictures_checked") or "").strip()):
        found.append("Pictures without 'pictures_checked', the date on which a person looked at each one")

    headings = "\n".join(b for b in text.splitlines() if b.startswith("#"))
    front = "\n".join([str(payload.get("title") or ""), str(payload.get("slug") or "").replace("-", " "), headings])
    if CLAUDE.search(front) and COMPETITOR.search(front):
        reader = str(payload.get("independent_reader") or "")
        if not re.search(r"\bGO\b", reader) or CLAUDE.search(reader):
            found.append("Compares Anthropic with a competitor, without 'independent_reader': "
                         "a reader of another model family, with GO")
    return found + _source_problems(payload, text)


def kinds(found):
    """The rules that were broken, without a word of the article: for a public run log
    that may see a record before its publication."""
    return list(dict.fromkeys(re.split(r" for \S| in: |: |, ", s)[0] for s in found))


def archive_problems(articles_dir=ARTICLES_DIR):
    """{folder: [sentences]} for each archived article under the rules that breaks one."""
    out = {}
    for meta_path in sorted(Path(articles_dir).glob("*/metadata.json")):
        if meta_path.parent.name < RULES_FROM:
            continue
        payload = json.loads(meta_path.read_text(encoding="utf-8"))
        body = without_sign((meta_path.parent / "article.md").read_text(encoding="utf-8"))
        payload["article_markdown"] = re.sub(r"\A---\n.*?\n---\n", "", body, flags=re.S)
        if found := problems(payload):
            out[meta_path.parent.name] = found
    return out


def main(argv=None):
    parser = argparse.ArgumentParser(description="Check new articles against the rules")
    parser.add_argument("--payload-file", type=Path,
                        help="Check one article payload (JSON) instead of the archive")
    args = parser.parse_args(argv)
    if args.payload_file:
        payload = json.loads(args.payload_file.read_text(encoding="utf-8"))
        found = problems(payload)
        broken = {payload.get("slug", "payload"): found} if found else {}
    else:
        broken = archive_problems()
    for folder, found in broken.items():
        for sentence in found:
            print(f"[refused] {folder}: {sentence}", file=sys.stderr)
    print(f"New articles that break a rule: {len(broken)}")
    return 1 if broken else 0


if __name__ == "__main__":
    sys.exit(main())
