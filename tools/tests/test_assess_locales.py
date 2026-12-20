#!/usr/bin/env python3
"""Tests for the /assess/ locale catalog (tools/assess_locales.py).

What is held here: the catalog is structurally sound; every language carries the
same ids, placeholders and figures as English; regions are wording only and each
has a fixture; hreflang is reciprocal, names only real language pages and carries
x-default; withholding one language rolls back its page, sitemap entry and every
sibling's link to it; the optional contact message carries no answer.
"""

from __future__ import annotations

import copy
import json
import re
import shutil
import unicodedata
from pathlib import Path

import pytest

import assess_locales as al

FIXTURES = Path(__file__).resolve().parent / "fixtures"
SITE_URL = "https://example.invalid"
NBSP = "\u00a0"
LOCALES = ("en-GB", "en-US", "es-ES", "es-MX", "pt-PT", "pt-BR", "fr-FR", "fr-CA")


@pytest.fixture(scope="module")
def model():
    return al.load_model()


@pytest.fixture(scope="module")
def languages():
    return al.load_languages()


def _resolved(languages, tag):
    lang = tag.split("-")[0]
    return al.resolve_strings(languages[lang], tag)


def test_the_shipped_catalog_is_sound_and_covers_the_four_languages(model, languages):
    assert al.validate(model, languages) == []
    assert al.published(languages) == ["en", "es", "pt", "fr"]
    tags = [tag for lang in al.LANGUAGE_ORDER for tag in languages[lang]["regions"]]
    assert sorted(tags) == sorted(LOCALES), "the eight locales are English US/GB, Spanish ES/MX, Portuguese PT/BR, French FR/CA"


def test_the_validator_catches_each_kind_of_drift(model, languages):
    """Mutation control: a validator that never fails proves nothing."""
    def problems(mutate):
        broken = copy.deepcopy(languages)
        mutate(broken)
        return al.validate(model, broken)

    assert any("missing string" in p for p in problems(lambda d: d["es"]["strings"].pop("h1")))
    assert any("unknown string" in p for p in problems(lambda d: d["es"]["strings"].update(extra="x")))
    assert any("placeholders" in p for p in problems(lambda d: d["fr"]["strings"]["record"].update(date="Date : ")))
    assert any("reason ids differ" in p for p in problems(lambda d: d["pt"]["strings"]["reasons"].pop("STOP_OUTPUT_NOT_USEFUL")))
    assert any("choice ids differ" in p for p in problems(lambda d: d["fr"]["strings"]["questions"]["q3"]["choices"].pop("comparable")))
    assert any("line count" in p for p in problems(lambda d: d["es"]["strings"].update(message_text="una sola línea")))
    assert any("not NFC" in p for p in problems(lambda d: d["pt"]["strings"].update(h1=unicodedata.normalize("NFD", d["pt"]["strings"]["h1"]))))
    assert any("unknown string" in p for p in problems(lambda d: d["pt"]["regions"]["pt-BR"]["overrides"].update(nope="x")))
    assert any("cannot be withheld" in p for p in problems(lambda d: d["en"].update(status="withheld")))
    assert any("not a listed region" in p for p in problems(lambda d: d["fr"].update(default_region="fr-BE")))


def test_a_translation_neither_invents_nor_drops_a_figure(languages):
    """The page carries no ROI figure; only the examples' own numbers exist, and they are the same everywhere."""
    ref = dict(al._flatten(languages["en"]["strings"]))
    for lang in ("es", "pt", "fr"):
        for path, value in al._flatten(languages[lang]["strings"]):
            assert al.number_tokens(value) == al.number_tokens(ref[path]), f"{lang}: {path} changes a figure"


def test_no_currency_or_roi_claim_in_any_language(languages):
    for lang, data in languages.items():
        for path, value in al._flatten(data["strings"]):
            assert not re.search(r"[€$£]|R\$|\bROI\b|\bretorno\b.*\binversi|retour sur investissement", value, re.I), f"{lang}: {path}"
            if ".placeholder" in path:
                continue  # the examples' own numbers, asserted equal to English above
            digits = set(re.findall(r"\d+", value))
            assert digits <= {"7"}, f"{lang}: {path} carries a figure {digits}"


def test_every_region_has_a_fixture_and_the_fixture_holds(languages):
    fixtures = json.loads((FIXTURES / "assess_regional_fixtures.json").read_text(encoding="utf-8"))
    assert sorted(k for k in fixtures if not k.startswith("_")) == sorted(LOCALES)
    for tag in LOCALES:
        fx = fixtures[tag]
        strings = _resolved(languages, tag)
        lang = tag.split("-")[0]
        assert fx["path"] == al.page_path(lang), f"{tag}: a region shares its language's one URL"
        for path, expected in fx["equals"].items():
            assert al.lookup(strings, path) == expected, f"{tag}: {path}"
        for path, needle in fx["contains"].items():
            assert needle in al.lookup(strings, path), f"{tag}: {path} lacks {needle!r}"
        for path, needle in fx["not_contains"].items():
            assert needle not in al.lookup(strings, path), f"{tag}: {path} has {needle!r}"


def test_regions_override_wording_only_and_stay_small(model, languages):
    """A region is an overlay, never a thin second copy: it overrides a minority of strings."""
    for lang, data in languages.items():
        total = len(list(al._flatten(data["strings"])))
        for tag, entry in data["regions"].items():
            overrides = list(al._flatten(entry.get("overrides", {})))
            assert len(overrides) < total * 0.5, f"{tag}: overrides {len(overrides)} of {total} strings"
    assert languages["en"]["regions"]["en-GB"]["overrides"] == {}, "the default English region is the original copy"


def test_french_typography_follows_the_region(languages):
    fr, ca = _resolved(languages, "fr-FR"), _resolved(languages, "fr-CA")
    for path, value in al._flatten(fr):
        if path.startswith("record.source") or path.startswith("record.talk") or path.startswith("record.method"):
            continue
        assert not re.search(r"(?<=\w) [:;?!]", value), f"fr-FR: {path} has a breakable space before punctuation"
    q = fr["questions"]["q1"]["text"]
    assert q.endswith(NBSP + "?")
    for path, value in al._flatten(ca):
        assert not re.search(NBSP + r"[?!;]", value), f"fr-CA: {path} keeps a space before ? ! ;"
    assert "question" in fr["unanswered_item"]


def test_accents_survive_in_every_non_english_language(languages):
    for lang, minimum in (("es", 40), ("pt", 40), ("fr", 40)):
        text = json.dumps(languages[lang]["strings"], ensure_ascii=False)
        accented = sum(1 for ch in text if ch.isalpha() and ord(ch) > 127)
        assert accented >= minimum, f"{lang}: only {accented} accented letters; was an accent lost?"
        assert "\ufffd" not in text and "Ã" not in text, f"{lang}: mojibake"


def test_the_contact_message_is_three_lines_and_holds_no_answer(model, languages):
    """The voluntary message is plain text to copy: three lines, nothing prefilled, nothing sent."""
    choice_words = []
    for lang in languages.values():
        for q in lang["strings"]["questions"].values():
            for c in q["choices"].values():
                choice_words += [c["form"], c["record"]]
    for tag in LOCALES:
        s = _resolved(languages, tag)
        lines = s["message_text"].split("\n")
        assert len(lines) == 3, f"{tag}: the message must be exactly three lines"
        assert lines[0].strip(), f"{tag}: the first line is the greeting"
        for line in lines:
            assert "{" not in line and "@" not in line and "http" not in line
            for word in (*model["verdicts"], *choice_words):
                assert word not in line, f"{tag}: the message carries {word!r}"
        # the two fill-in lines end where the visitor types; they hold no value
        assert re.search(r"[:：]\s*$", lines[1]) and re.search(r"[:：]\s*$", lines[2]), tag


def test_hreflang_is_reciprocal_language_only_and_has_x_default(languages):
    ctxs = al.build_contexts(SITE_URL)
    assert sorted(ctxs) == ["en", "es", "fr", "pt"]
    expected_urls = {lang: f"{SITE_URL}{al.page_path(lang)}" for lang in ctxs}
    for lang, ctx in ctxs.items():
        links = {a["hreflang"]: a["href"] for a in ctx["hreflang_links"]}
        assert set(links) == {*ctxs, "x-default"}, f"{lang}: hreflang set"
        assert links["x-default"] == expected_urls["en"]
        for other, url in expected_urls.items():
            assert links[other] == url, f"{lang}: hreflang {other} is not the equivalent page"
        assert lang in links, f"{lang}: a page lists itself"
        assert not [c for c in links if "-" in c and c != "x-default"], "no regional hreflang: regions share a URL"
    assert len({a["href"] for a in ctxs["es"]["hreflang_links"]} - set(expected_urls.values())) == 0


def test_withholding_a_language_rolls_back_its_page_and_every_link_to_it(tmp_path, model):
    i18n = tmp_path / "assess_i18n"
    shutil.copytree(al.I18N_DIR, i18n)
    fr = json.loads((i18n / "fr.json").read_text(encoding="utf-8"))
    fr["status"] = "withheld"
    (i18n / "fr.json").write_text(json.dumps(fr, ensure_ascii=False), encoding="utf-8")
    langs = al.load_languages(i18n)
    assert al.published(langs) == ["en", "es", "pt"]
    ctxs = al.build_contexts(SITE_URL, i18n)
    assert sorted(ctxs) == ["en", "es", "pt"], "the withheld language renders no page"
    for lang, ctx in ctxs.items():
        assert "fr" not in {a["hreflang"] for a in ctx["hreflang_links"]}
        assert "fr" not in {link["lang"] for link in ctx["language_links"]}
        assert "fr" not in json.loads(ctx["catalog_json"])["languages"], "its words are not shipped either"
    assert al.page_path("fr") not in [al.page_path(lang) for lang in al.published(langs)]


def test_the_sitemap_lists_exactly_the_published_language_pages():
    import rebuild_local

    listed = [p for p in rebuild_local.SITEMAP_BUILD_DATE_PAGES if p.endswith("assess/")]
    assert listed == ["assess/", "es/assess/", "pt/assess/", "fr/assess/"]


def test_the_revision_changes_when_any_visible_word_changes(model, languages):
    base = al.revision(languages, model)
    changed = copy.deepcopy(languages)
    changed["es"]["strings"]["reset"] = "Otra cosa"
    assert al.revision(changed, model) != base
    assert al.revision(languages, model) == base
