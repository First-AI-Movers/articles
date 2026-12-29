"""Tests for removed_passages.py: the closed list of passages the archive leaves out."""

import hashlib
import json
import re
import sys
from pathlib import Path

import pytest

sys.path.insert(0, str(Path(__file__).resolve().parent.parent))

import rebuild_local as rl
import removed_passages as rp

ARTICLES = Path(__file__).resolve().parents[2] / "articles"
GUIDE = "2025-10-04-gmail-filter-setup-60-second-guide"
GARMIN = "2025-07-10-unlocking-your-garmin-data-anyone-can-get-health-insigh"
AGENTS = "2025-10-04-ai-super-agents-guide-2025"
PARTNER = re.compile(r"[?&]pc=|partnerlinks|//pplx\.ai/|gamma\.app/signup|airtable\.com/invite|referral_?code|#via=|//try\.elevenlabs"
                     r"|/invitation[/?]|[?&]inv=|//amzn\.to/", re.I)
TEXT = "one\ntwo\nadvert\nmore advert\nfive"


def _entry(first, last, lines, **extra):
    return {"first_line": first, "last_line": last, "sha256": rp.digest(lines), **extra}


def test_a_listed_passage_goes_and_the_notice_takes_its_place():
    listed = {"a": [_entry(1, 1, ["one"]), _entry(3, 4, ["advert", "more advert"], notice="_Removed._")]}
    assert rp.leave_out("a", TEXT, listed) == "two\n_Removed._\nfive"


def test_an_article_that_is_not_listed_is_unchanged():
    assert rp.leave_out("b", TEXT, {"a": [_entry(3, 3, ["advert"])]}) == TEXT


@pytest.mark.parametrize("first,last", [(2, 3), (3, 3), (4, 5), (5, 9)])
def test_a_mismatch_stops_and_cuts_nothing(first, last):
    entry = {**_entry(3, 4, ["advert", "more advert"]), "first_line": first, "last_line": last}
    with pytest.raises(rp.RemovedPassageMismatch):
        rp.leave_out("a", TEXT, {"a": [entry]})


@pytest.mark.parametrize("lines", [[(3, 4), (4, 5)], [(4, 5), (1, 2)], [(3, 2)], [(0, 1)]])
def test_a_list_with_overlapping_or_unordered_passages_is_refused(tmp_path, lines):
    path = tmp_path / "list.json"
    path.write_text(json.dumps({"articles": {"a": [
        {"first_line": a, "last_line": b, "sha256": "0"} for a, b in lines]}}))
    with pytest.raises(rp.RemovedPassageMismatch):
        rp.load_list(path)


SHARES = re.compile(r"pacaso|boxabl", re.I)
NEWSLETTER = re.compile(r"_bhiiv=opp_|ad_network/advertiser|in partnership with|(?:from|our) (?:our |your )?(?:partner|sponsor):", re.I)


def _with_notice(words):
    return {f: p for f, p in rp.load_list().items() if any(words in x.get("notice", "") for x in p)}


def test_the_closed_list_removes_the_adverts_and_nothing_else():
    listed = _with_notice("old paid advert")
    assert len(listed) == 24
    shares = 0
    for folder, passages in listed.items():
        source = (ARTICLES / folder / "article.md").read_text(encoding="utf-8")
        public = rl._read_public_article(ARTICLES / folder / "article.md")
        shares += bool(SHARES.search(source))
        assert SHARES.search(source) or NEWSLETTER.search(source)
        assert not NEWSLETTER.search(public)
        assert not re.search(r"pacaso|boxabl|offering circular|per share|/share\\b", public, re.I)
        assert public.count("An old paid advert was removed here on ") == 1
        cut = {n for p in passages for n in range(p["first_line"], p["last_line"] + 1)}
        kept = [l for n, l in enumerate(source.split("\n"), 1) if n not in cut]
        left = rp.leave_out(folder, source).split("\n")
        plain = rp.plain_links("\n".join(kept)).split("\n")  # one of them also has a partner link
        assert [l for l in left if "An old paid advert was removed" not in l] == plain
    assert shares == 3


def test_no_public_text_carries_a_newsletter_advert():
    """Also for an article that nobody has listed: a new one would show up here."""
    found = [p.parent.name for p in ARTICLES.glob("*/article.md")
             if re.search(r"_bhiiv=opp_|ad_network/advertiser", rl._read_public_article(p))]
    assert found == []


def test_a_picture_that_no_longer_opens_goes_and_only_the_picture():
    listed = _with_notice("no longer opened")
    assert len(listed) == 9
    for folder, passages in listed.items():
        assert [p["last_line"] - p["first_line"] for p in passages] == [0]
        line = (ARTICLES / folder / "article.md").read_text(encoding="utf-8").split("\n")[passages[0]["first_line"] - 1]
        assert re.fullmatch(r"!\[[^\]]*\]\(<?https://media\.beehiiv\.com/\S+\)", line.strip())


def test_the_guide_loses_its_video_links_and_keeps_every_step():
    path = ARTICLES / GUIDE / "article.md"
    source, public = path.read_text(encoding="utf-8"), rl._read_public_article(path)
    assert "loom.com" in source and "media.beehiiv.com" not in source
    assert "loom.com" not in public and "media.beehiiv.com" not in public
    assert public.count("were removed on 28 December 2026 for privacy reasons") == 1
    for n in range(1, 9):
        assert public.count(f"Step {n}: ") == 1


@pytest.mark.parametrize("folder,pictures_left,sha256", [
    (GARMIN, 0, "b5b03a20055aadb764666dc2a172564aedde3959d1c15878b1c0dde1c50f6de1"),
    (GUIDE, 0, "90c7ffa2572a37841ac5daf2f20be729a4a18bd697859f1dc737180739dd6d57"),
    (AGENTS, 2, "c04958d6285f8fb23573679dda874f7e0ad671b4ac327096aac4203132c7f568"),
])
def test_a_privacy_removal_leaves_no_private_picture_and_the_words_as_they_were(folder, pictures_left, sha256):
    """The pictures went out of the source itself (docs/ERRATA.md, the one exception).

    The digest is the published text without those lines. It never changes again.
    """
    source = (ARTICLES / folder / "article.md").read_text(encoding="utf-8")
    assert len(re.findall(r"!\[|<img", source, re.I)) == pictures_left
    assert hashlib.sha256(source.encode("utf-8")).hexdigest() == sha256
    assert "Pictures removed for privacy" in [e["title"] for e in rl._parse_errata_for_article(folder)]


def test_the_garmin_guide_needs_no_entry_in_the_list():
    path = ARTICLES / GARMIN / "article.md"
    assert GARMIN not in rp.load_list() and rl._read_public_article(path) == path.read_text(encoding="utf-8")


def test_a_partner_link_becomes_the_normal_page_and_the_text_says_so():
    listed = {"notice": "_Replaced._", "normal_pages": {"https://a.example/join?pc=": "https://a.example/"}}
    text = "Try [A](<https://a.example/join?pc=me&utm_source=x>), [A](https://a.example/join?pc=me) or [B](https://b.example/).\n"
    assert rp.plain_links(text, [listed]) == (
        "Try [A](<https://a.example/>), [A](https://a.example/) or [B](https://b.example/).\n\n_Replaced._\n")
    assert rp.plain_links("[B](https://b.example/)\n", [listed]) == "[B](https://b.example/)\n"


def test_no_article_goes_out_with_a_partner_link():
    changed = 0
    for path in ARTICLES.glob("*/article.md"):
        source = path.read_text(encoding="utf-8", errors="replace")
        public = rp.leave_out(path.parent.name, source)
        assert not PARTNER.search(public), path.parent.name
        has_link = bool(PARTNER.search(source))
        assert public.count("The partner links in this article were replaced") == has_link
        changed += has_link
    assert changed == 28


def test_no_article_reports_its_readers_to_medium():
    counter = "medium.com/_/stat"
    changed = 0
    for path in ARTICLES.glob("*/article.md"):
        source = path.read_text(encoding="utf-8", errors="replace")
        if counter not in source:
            continue
        changed += 1
        assert counter not in rp.leave_out(path.parent.name, source)
        kept = [line for line in source.split("\n") if counter not in line]
        assert rp.without_counter(source).rstrip("\n") == "\n".join(kept).rstrip("\n")
    assert changed == 4


def test_only_the_counter_goes_and_a_link_to_medium_stays():
    text = "One\n![](<https://medium.com/_/stat?event=post.clientViewed&postId=1>)\nTwo ![x](https://miro.medium.com/1.png)\n"
    assert rp.without_counter(text) == "One\nTwo ![x](https://miro.medium.com/1.png)\n"


def test_no_article_goes_out_with_an_advert_link_or_a_signed_address():
    changed = 0
    for path in ARTICLES.glob("*/article.md"):
        source = path.read_text(encoding="utf-8", errors="replace")
        public = rp.leave_out(path.parent.name, source)
        for gone in ("googleadservices", "X-Amz-Signature", "fisrtaimovers"):
            assert gone not in public, path.parent.name
        has_link = "googleadservices" in source
        assert public.count("The links to paid search adverts in this article were replaced") == has_link
        changed += has_link
    assert changed == 2


def test_listed_pictures_and_addresses_go_and_every_other_line_stays():
    removed = {"2025-07-12-claude-ai-no-code-app-revolution-2025": 1,
               "2025-10-10-perplexity-ai-vs-google-2025-": 2, "2025-09-28-llm-limits-solved-": 1,
               "2025-07-14-beyond-prompts-": 1}
    listed = rp.load_list()
    for start, count in removed.items():
        [folder] = [f for f in listed if f.startswith(start)]
        source = (ARTICLES / folder / "article.md").read_text(encoding="utf-8")
        passages = listed[folder]
        assert [p["first_line"] == p["last_line"] for p in passages] == [True] * count
        gone = {p["first_line"] for p in passages}
        kept = [l for n, l in enumerate(source.split("\n"), 1) if n not in gone]
        notices = [p["notice"] for p in passages if p.get("notice")]
        public = rp.leave_out(folder, source).split("\n")
        for notice in notices:
            public.remove(notice)
        expected = rp.plain_links(rp.without_counter("\n".join(kept))).split("\n")
        assert public == expected, folder
