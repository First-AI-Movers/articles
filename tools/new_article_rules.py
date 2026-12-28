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

What these rules do not show: that the page behind a link opens, or that it says the
same as the article. A person or a reader still has to compare them.
"""

import argparse
import json
import re
import sys
from pathlib import Path
from urllib.parse import parse_qsl, urlsplit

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


def _has_outside_link(block):
    return any(host and not any(host == own or host.endswith("." + own) for own in OWN_HOSTS)
               for host in map(_host, URL.findall(block)))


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
    return found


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
        body = (meta_path.parent / "article.md").read_text(encoding="utf-8")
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
