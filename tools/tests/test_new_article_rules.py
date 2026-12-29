"""The rules for new articles, and the archive itself under them."""

import json
import subprocess
import sys

import pytest

import new_article_rules as rules

REPO_ROOT = rules.REPO_ROOT

SOURCE = "[study](https://example.org/study)"


def _article(text, **more):
    return {"title": "A title", "slug": "a-title", "published_date": rules.RULES_FROM,
            "canonical_url": "https://radar.firstaimovers.com/a-title", "article_markdown": text, **more}


def _found(text, **more):
    return rules.kinds(rules.problems(_article(text, **more)))


def test_no_archived_article_breaks_a_rule():
    assert rules.archive_problems() == {}


def test_older_articles_are_left_alone():
    assert _found("Sales grew 40%.", published_date="2026-12-31") == []


@pytest.mark.parametrize("text", [
    "Sales grew 40%.",
    "Sales grew 40 percent.",
    "The deal was worth $10 billion.",
    "Sales grew 40% ([ours](https://radar.firstaimovers.com/x)).",
    "<p>Sales grew 40%.</p><p>" + SOURCE + "</p>",
])
def test_a_number_needs_an_outside_source(text):
    assert _found(text) == ["No source link"]


@pytest.mark.parametrize("text", [
    f"Sales grew 40% ({SOURCE}).",
    f"**TL;DR:** Sales grew 40%.\n\nSales grew 40 percent ({SOURCE}).",
    "Assume that sales grow by 40%.",
    "```\nwidth: 40%\n```",
    "<!-- 40% -->",
    "See [the page](https://example.org/a%20b?x=40%25).",
    "It has five parts and began in 2025.",
])
def test_these_numbers_pass(text):
    assert _found(text) == []


def test_a_price_needs_its_date():
    text = "It costs $20 per month ([prices](https://example.org/pricing))"
    assert _found(text + ".") == ["Price without its date"]
    assert _found(text + ", read on 3 January 2027.") == []
    assert _found(text + ", as of January 2027.") == []


def test_our_own_price_may_point_to_our_own_page():
    text = "Our price is €500 per month in January 2027 ([offer](https://www.firstaimovers.com/offer))."
    assert _found(text) == []


@pytest.mark.parametrize("url", ["https://example.org/?via=me", "https://example.org/#via=me",
                                 "https://example.org/p?x=1&aff_id=9"])
def test_a_partner_link_needs_a_line_at_the_top(url):
    assert _found(f"Try [it]({url}).") == ["Partner link without a clear line at the top"]
    assert _found(f"This article contains affiliate links.\n\nTry [it]({url}).") == []
    assert _found(f"Try [it]({url}).\n\n{'word ' * 200}\n\nThis article contains affiliate links.") != []


def test_every_known_partner_link_is_seen():
    assert rules.KNOWN_PARTNER_LINKS
    for start in rules.KNOWN_PARTNER_LINKS:
        assert rules.is_partner_link(start + "x1")
    for url in ("https://other.example/?referralCode=x1", "https://amzn.to/x1", "https://other.example/invitation/x1",
                "https://www.amazon.nl/dp/1?tag=x-21", "https://www.googleadservices.com/pagead/aclk?ai=x1"):
        assert rules.is_partner_link(url), url


def test_a_branch_name_or_a_campaign_tag_is_no_partner_link():
    assert not rules.is_partner_link("https://github.com/a/b/blob/x?ref=main")
    assert not rules.is_partner_link("https://example.org/?utm_source=news")
    assert not rules.is_partner_link("https://lovable.dev/")
    assert not rules.is_partner_link("https://www.amazon.nl/dp/0061339202")
    assert not rules.is_partner_link("https://n8n.io/pricing")


def test_pictures_need_a_person():
    text = "![A chart](https://example.org/a.png)"
    assert _found(text) == ["Pictures without 'pictures_checked'"]
    assert _found(text, pictures_checked="yes") == ["Pictures without 'pictures_checked'"]
    assert _found(text, pictures_checked="2027-01-02") == []


def test_a_comparison_with_anthropic_needs_another_reader():
    more = {"title": "Claude Code or Codex?"}
    refused = ["Compares Anthropic with a competitor"]
    assert _found("Text.", **more) == refused
    assert _found("Text.", independent_reader="Claude, GO", **more) == refused
    assert _found("Text.", independent_reader="GPT (OpenAI), 2 January 2027, CHANGE", **more) == refused
    assert _found("Text.", independent_reader="GPT (OpenAI), 2 January 2027, GO", **more) == []
    assert _found("Claude and Codex are named here only.") == []


ELSEWHERE = "https://www.firstaimovers.com/p/a-title"
ENTRY = {"statement": "The act applies.", "source": "https://example.org/law", "read": "2026-12-31",
         "checked_by": "a second session"}


def _listed(text, *entries, **more):
    return _found(text, canonical_url=ELSEWHERE, sources_checked=list(entries), **more)


def test_a_new_article_needs_its_list_of_sources():
    assert _found("Text.", canonical_url=ELSEWHERE) == ["No 'sources_checked'"]
    assert _found("Text.", canonical_url=ELSEWHERE, sources_checked="yes") == ["No 'sources_checked'"]
    assert _listed("Text.") == []
    assert _found("Text.", canonical_url=ELSEWHERE, published_date="2026-12-31") == []


def test_radar_is_not_asked_for_the_list_yet():
    assert rules.SOURCES_NOT_YET == ("radar.firstaimovers.com",)
    assert _found("Text.") == []


@pytest.mark.parametrize("part", rules.SOURCE_PARTS)
def test_an_entry_needs_its_four_parts(part):
    assert _listed("The act applies.", ENTRY) == []
    assert _listed("The act applies.", {**ENTRY, part: " "}) == ["Incomplete entry in 'sources_checked'"]
    assert _listed("The act applies.", "The act applies.") == ["Incomplete entry in 'sources_checked'"]


@pytest.mark.parametrize("text", [
    "<p>The <strong>act</strong>&nbsp;applies.</p>",
    "The [act](https://example.org/law)\n**applies**.",
])
def test_the_words_are_found_in_any_markup(text):
    assert _listed(text, ENTRY) == []


@pytest.mark.parametrize("text", ["The act does not apply.", "The Act applies.", "<!-- The act applies. -->"])
def test_other_words_are_not_the_checked_statement(text):
    assert _listed(text, ENTRY) == ["Checked statement that is not in the article"]


@pytest.mark.parametrize("source", ["example.org/law", "https://law", "the law", "https://radar.firstaimovers.com/x"])
def test_the_source_is_an_outside_page(source):
    assert _listed("The act applies.", {**ENTRY, "source": source}) == [
        "Checked statement without an outside page as its source"]


def test_our_own_price_may_have_our_own_page_as_its_source():
    own = {**ENTRY, "statement": "Our price is on the page.", "source": "https://www.firstaimovers.com/offer"}
    assert _listed("Our price is on the page.", own) == []


@pytest.mark.parametrize("read, passes", [("2027-01-01", True), ("2026-12-18", True), ("2026-12-17", False),
                                          ("2027-01-02", False), ("20261231", False), ("2026-12-32", False)])
def test_the_source_was_read_shortly_before_publication(read, passes):
    found = _listed("The act applies.", {**ENTRY, "read": read})
    assert found == ([] if passes else ["Source not read within 14 days before publication"])


def test_kinds_never_repeat_the_text_of_the_article():
    text = "Secretword grew 40%.\n\nSecretword costs $5 per month.\n\n[x](https://secretword.example/?via=me) ![s](s.png)"
    found = rules.problems(_article(text, title="Claude and Codex"))
    assert len(rules.kinds(found)) == 5
    assert "secretword" not in " ".join(rules.kinds(found)).lower()
    wrong = {"statement": "Secretword is safe, for all: yes", "source": "https://secretword", "read": "never",
             "checked_by": "x"}
    kinds = _listed("Text.", wrong, {"statement": "Secretword"})
    assert len(kinds) == 4
    assert "secretword" not in " ".join(kinds).lower()


def test_the_external_intake_refuses(tmp_path):
    payload = tmp_path / "p.json"
    payload.write_text(json.dumps(_article("Secretword grew 40%.")), encoding="utf-8")
    run = subprocess.run([sys.executable, str(REPO_ROOT / "tools" / "ingest_article.py"), "--payload-file",
                          str(payload), "--write", "--articles-dir", str(tmp_path / "articles")],
                         capture_output=True, text=True)
    assert run.returncode != 0
    assert "No source link" in run.stderr
    assert "Secretword" not in run.stderr + run.stdout
    assert not (tmp_path / "articles").exists()


def test_the_nightly_intake_refuses(monkeypatch, tmp_path, capsys):
    import ingest_airtable
    monkeypatch.setattr(ingest_airtable, "ARTICLES_DIR", tmp_path / "articles")
    monkeypatch.delenv(ingest_airtable.ELIGIBILITY_GATE_ENV, raising=False)
    names = ingest_airtable.AIRTABLE_FIELD_MAP

    def record(rid, text, **more):
        values = {**_article(text, slug=rid, title=rid), "status": "Posted", **more}
        values["canonical_url"] = f"https://radar.firstaimovers.com/{rid}"
        return {"id": rid, "fields": {names[k]: v for k, v in values.items()}}

    counters = {"seen": 0, "created": 0, "skipped": 0, "invalid": 0}
    ingest_airtable._ingest_from(
        [record("bad", "Secretword grew 40%."),
         record("good", "![s](https://example.org/s.png)", pictures_checked="2027-01-02")],
        ingest_airtable._load_schema(), dry_run=False, allow_no_status_gate=False, max_created=None, counters=counters)
    said = capsys.readouterr()
    assert counters == {"seen": 2, "created": 1, "skipped": 0, "invalid": 1}
    assert "[REFUSED] bad: No source link." in said.err
    assert "Secretword" not in said.err + said.out
    meta = json.loads((tmp_path / "articles" / f"{rules.RULES_FROM}-good" / "metadata.json").read_text())
    assert meta["pictures_checked"] == "2027-01-02"
    assert "independent_reader" not in meta


def test_the_nightly_intake_keeps_the_list(monkeypatch, tmp_path, capsys):
    import ingest_airtable
    monkeypatch.setattr(ingest_airtable, "ARTICLES_DIR", tmp_path / "articles")
    monkeypatch.delenv(ingest_airtable.ELIGIBILITY_GATE_ENV, raising=False)
    names = ingest_airtable.AIRTABLE_FIELD_MAP

    def record(rid, field):
        values = {**_article("The act applies.", slug=rid, title=rid), "status": "Posted", "sources_checked": field}
        values["canonical_url"] = f"https://www.firstaimovers.com/p/{rid}"
        return {"id": rid, "fields": {names[k]: v for k, v in values.items()}}

    counters = {"seen": 0, "created": 0, "skipped": 0, "invalid": 0}
    ingest_airtable._ingest_from(
        [record("listed", json.dumps([ENTRY])), record("nothing-to-list", "[]"), record("empty", ""),
         record("no-json", "Secretword")],
        ingest_airtable._load_schema(), dry_run=False, allow_no_status_gate=False, max_created=None, counters=counters)
    said = capsys.readouterr()
    assert counters == {"seen": 4, "created": 2, "skipped": 0, "invalid": 2}
    assert "[REFUSED] empty: No 'sources_checked'." in said.err
    assert "Field sources_checked must be a list" in said.err
    assert "Secretword" not in said.err + said.out
    for rid, expected in (("listed", [ENTRY]), ("nothing-to-list", [])):
        meta = json.loads((tmp_path / "articles" / f"{rules.RULES_FROM}-{rid}" / "metadata.json").read_text())
        assert meta["sources_checked"] == expected
