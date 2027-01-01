#!/usr/bin/env python3
"""Tests for machine_view: the per-article Markdown sidecar and its HTML/index wiring.

Four acceptance layers (Discovery, Retrieval, Understanding, Integrity) run over a
small synthetic archive built by the real build functions, plus unit tests of the
pure helpers in tools/machine_view.py.
"""

import html as html_lib
import json
import os
import re
import shutil
from html.parser import HTMLParser
from pathlib import Path

import pytest

from _fixtures import *

import machine_view as mv

REAL_ROOT = Path(__file__).resolve().parents[2]
FIXTURE_ERRATA_DATE = "2026-05-10"  # newest *published* erratum in MV_ERRATUM_TEXT


# ---------------------------------------------------------------------------
# Helpers
# ---------------------------------------------------------------------------
def _rebuild_module():
    pytest.importorskip("jinja2")
    pytest.importorskip("markdown")
    import rebuild_local
    return rebuild_local


def _split_sidecar(text):
    """Return (front_matter_dict, body) of a sidecar."""
    yaml = pytest.importorskip("yaml")
    assert text.startswith("---\n"), "sidecar must open with a front matter block"
    end = text.index("\n---\n", 4)
    return yaml.safe_load(text[4:end]), text[end + len("\n---\n"):].lstrip("\n")


class _Collector(HTMLParser):
    """Text, headings, link targets and table count of one element's subtree."""

    def __init__(self, root_class=None):
        super().__init__(convert_charrefs=True)
        self.root_class = root_class
        self.depth = 0
        self.text = []
        self.headings = []
        self.hrefs = []
        self.tables = 0
        self._heading = None

    _VOID = {"area", "base", "br", "col", "embed", "hr", "img", "input", "link", "meta", "source", "wbr"}

    def handle_starttag(self, tag, attrs):
        a = dict(attrs)
        if self.root_class and not self.depth:
            if self.root_class in (a.get("class") or "").split():
                self.depth = 1
            return
        if self.root_class and tag not in self._VOID:
            self.depth += 1
        if tag in ("h1", "h2", "h3", "h4", "h5", "h6"):
            self._heading = [tag, []]
        if tag == "a" and a.get("href"):
            self.hrefs.append(a["href"])
        if tag == "table":
            self.tables += 1

    def handle_endtag(self, tag):
        if tag in self._VOID:
            return
        if self.root_class:
            if not self.depth:
                return
            self.depth -= 1
            if not self.depth:
                return
        if self._heading and tag == self._heading[0]:
            self.headings.append((tag, " ".join("".join(self._heading[1]).split())))
            self._heading = None

    def handle_data(self, data):
        if self.root_class and not self.depth:
            return
        self.text.append(data)
        if self._heading:
            self._heading[1].append(data)

    @property
    def normalized_text(self):
        return " ".join("".join(self.text).split())


def _collect(html, root_class=None):
    c = _Collector(root_class)
    c.feed(html)
    return c


def _jsonld(page):
    m = re.search(r'<script type="application/ld\+json">(.*?)</script>', page, re.DOTALL)
    assert m, "article page must carry JSON-LD"
    return json.loads(m.group(1))


class _Archive:
    """A built synthetic archive: tmp repo root, index, site dir."""

    def __init__(self, module, monkeypatch, root):
        self.m = module
        self.monkeypatch = monkeypatch
        self.root = root
        self.site = root / "site"

    def write(self, specs):
        root = self.root
        for sub in ("articles", "templates", "static"):
            (root / sub).mkdir(exist_ok=True)
        shutil.copytree(REAL_ROOT / "templates", root / "templates", dirs_exist_ok=True)
        shutil.copytree(REAL_ROOT / "static", root / "static", dirs_exist_ok=True)
        shutil.copy(REAL_ROOT / "hernanicosta.json", root / "hernanicosta.json")
        for spec in specs:
            d = root / "articles" / spec["folder"]
            d.mkdir(parents=True, exist_ok=True)
            (d / "metadata.json").write_text(json.dumps(spec["meta"]), encoding="utf-8")
            (d / "article.md").write_text(spec["article_md"], encoding="utf-8")
            if spec["errata"]:
                (d / "errata.md").write_text(spec["errata"], encoding="utf-8")
        return self

    def rebuild(self):
        m = self.m
        for name, value in (
            ("REPO_ROOT", self.root),
            ("ARTICLES_DIR", self.root / "articles"),
            ("SITE_DIR", self.site),
            ("TEMPLATE_DIR", self.root / "templates"),
            ("STATIC_DIR", self.root / "static"),
            ("CITATION_GRAPH_PATH", self.root / "citation_graph.json"),
        ):
            self.monkeypatch.setattr(m, name, value)
        index = m.build_index()
        m.build_sitemap(index)
        m.build_llms_full(index)
        m.build_llms_index(index)
        m.build_site(index)
        self.index = index
        return self

    def read(self, rel):
        return (self.site / rel).read_text(encoding="utf-8")

    def sidecar(self, slug):
        return self.read(f"articles/{slug}/index.md")

    def page(self, slug):
        return self.read(f"articles/{slug}/index.html")


def _build(monkeypatch, tmp_path, *specs):
    return _Archive(_rebuild_module(), monkeypatch, tmp_path).write(specs).rebuild()


@pytest.fixture
def plain(monkeypatch, tmp_path):
    """Archive with: no errata, an erratum, an updated_date, both, and empty topics."""
    return _build(
        monkeypatch, tmp_path,
        mv_article_spec("plain"),
        mv_article_spec("with-erratum", errata=MV_ERRATUM_TEXT),
        mv_article_spec("with-update", updated_date="2026-06-01"),
        mv_article_spec("with-both", errata=MV_ERRATUM_TEXT, updated_date="2026-03-01"),
        mv_article_spec("no-topics", topics=[]),
        mv_article_spec("with-doi", doi="10.5281/zenodo.1234567"),
    )


SLUGS = ["plain", "with-erratum", "with-update", "with-both", "no-topics", "with-doi"]


# ---------------------------------------------------------------------------
# Layer 1: Discovery
# ---------------------------------------------------------------------------
class TestDiscovery:
    @pytest.mark.parametrize("slug", SLUGS)
    def test_one_markdown_alternate_and_one_canonical(self, plain, slug):
        page = plain.page(slug)
        alternates = re.findall(r'<link rel="alternate" type="text/markdown"[^>]*>', page)
        assert len(alternates) == 1
        assert f'href="{MV_SITE_BASE}/articles/{slug}/index.md"' in alternates[0]
        canonicals = re.findall(r'<link rel="canonical"[^>]*>', page)
        assert canonicals == [f'<link rel="canonical" href="https://radar.firstaimovers.com/{slug}">']

    @pytest.mark.parametrize("slug", SLUGS)
    def test_open_md_link_next_to_archive_notice(self, plain, slug):
        page = plain.page(slug)
        notice = re.search(r'<p class="archive-notice">(.*?)</p>', page, re.DOTALL).group(1)
        assert "Archive copy" in notice
        assert re.search(
            rf'<a [^>]*href="{re.escape(MV_SITE_BASE)}/articles/{slug}/index\.md"[^>]*>Open \.md</a>', notice)

    def test_index_json_entries_carry_archive_and_markdown_urls(self, plain):
        entries = json.loads((plain.root / "index.json").read_text(encoding="utf-8"))["articles"]
        assert len(entries) == len(SLUGS)
        for e in entries:
            assert e["archive_url"] == f"{MV_SITE_BASE}/articles/{e['slug']}/"
            assert e["markdown_url"] == f"{MV_SITE_BASE}/articles/{e['slug']}/index.md"

    def test_every_index_markdown_url_exists_in_built_site(self, plain):
        entries = json.loads((plain.root / "index.json").read_text(encoding="utf-8"))["articles"]
        for e in entries:
            rel = e["markdown_url"].removeprefix(MV_SITE_BASE + "/")
            assert (plain.site / rel).is_file(), rel

    def test_sitemap_lists_no_article_page_and_no_markdown_file(self, plain):
        xml = (plain.root / "sitemap.xml").read_text(encoding="utf-8")
        assert "/articles/" not in xml
        assert ".md" not in xml

    def test_llms_index_rows_gain_markdown_url(self, plain):
        text = (plain.root / "llms-index.txt").read_text(encoding="utf-8")
        for slug in SLUGS:
            assert f"- Markdown: {MV_SITE_BASE}/articles/{slug}/index.md" in text

    def _translated(self, monkeypatch, tmp_path, ai_generated):
        spec = mv_article_spec("translated")
        a = _Archive(_rebuild_module(), monkeypatch, tmp_path).write([spec])
        d = tmp_path / "articles" / spec["folder"]
        (d / "translations.json").write_text(json.dumps(
            {"de": {"status": "published", "title": "Übersetzt", "approval_method": "human",
                    "ai_generated": ai_generated}}), encoding="utf-8")
        (d / "article.de.md").write_text(
            "---\ntitle: x\n---\n# Übersetzt\n\nText mit [Link](/p/anderes).\n", encoding="utf-8")
        a.rebuild()
        return a

    def test_translated_page_links_its_own_markdown_not_the_english_one(self, monkeypatch, tmp_path):
        a = self._translated(monkeypatch, tmp_path, ai_generated=False)
        de = a.read("de/articles/translated/index.html")
        own = f"{MV_SITE_BASE}/de/articles/translated/index.md"
        assert f'<link rel="alternate" type="text/markdown" href="{own}">' in de
        assert f'href="{MV_SITE_BASE}/articles/translated/index.md"' not in de
        assert f'href="{MV_SITE_BASE}/articles/translated/index.md"' in a.page("translated")

    def test_translated_sidecar_describes_the_translation(self, monkeypatch, tmp_path):
        a = self._translated(monkeypatch, tmp_path, ai_generated=True)
        fm, body = _split_sidecar(a.read("de/articles/translated/index.md"))
        english, _ = _split_sidecar(a.sidecar("translated"))
        page = f"{MV_SITE_BASE}/de/articles/translated/"
        assert set(mv.REQUIRED_KEYS) <= set(fm) <= set(mv.ALLOWED_KEYS)
        assert fm["title"] == "Übersetzt"
        assert fm["language"] == "de"
        assert fm["canonical_url"] == fm["archive_url"] == page
        assert fm["markdown_url"] == page + "index.md"
        assert fm["translation_of"] == english["canonical_url"]
        assert fm["original_markdown_url"] == english["markdown_url"]
        assert fm["ai_translated"] is True
        assert fm["date_published"] == english["date_published"]
        assert body.startswith("# Übersetzt")
        assert "title: x" not in body
        # Links resolve the same way as on the English sidecar.
        assert "](/p/anderes)" not in body and "/p/anderes)" in body

    def test_human_translation_is_not_marked_ai_translated(self, monkeypatch, tmp_path):
        a = self._translated(monkeypatch, tmp_path, ai_generated=False)
        fm, _ = _split_sidecar(a.read("de/articles/translated/index.md"))
        assert "ai_translated" not in fm
        assert not set(mv.TRANSLATION_KEYS) & set(_split_sidecar(a.sidecar("translated"))[0])


class TestRepositoryDiscoveryFiles:
    """The committed llms.txt, which the build patches but does not regenerate."""

    def test_llms_txt_describes_the_markdown_url_pattern(self):
        text = (REAL_ROOT / "llms.txt").read_text(encoding="utf-8")
        assert "/articles/{slug}/index.md" in text
        assert "markdown_url" in text

    def test_llms_txt_no_longer_states_a_stale_corpus_size(self):
        text = (REAL_ROOT / "llms.txt").read_text(encoding="utf-8")
        assert "7 MB" not in text


# ---------------------------------------------------------------------------
# Layer 2: Retrieval
# ---------------------------------------------------------------------------
class TestRetrieval:
    @pytest.mark.parametrize("slug", SLUGS)
    def test_sidecar_exists_is_utf8_with_parseable_front_matter(self, plain, slug):
        raw = (plain.site / "articles" / slug / "index.md").read_bytes()
        text = raw.decode("utf-8")
        fm, _ = _split_sidecar(text)
        assert fm["title"] == f"Fixture {slug}"

    @pytest.mark.parametrize("slug", SLUGS)
    def test_sidecar_body_equals_article_body(self, plain, slug):
        spec = mv_article_spec(slug)
        _, body = _split_sidecar(plain.sidecar(slug))
        expected = spec["article_md"].split("---\n", 2)[2].strip("\n")
        assert body.startswith(expected)

    def test_sidecar_body_is_exactly_the_article_body_when_nothing_is_appended(self, plain):
        spec = mv_article_spec("plain")
        _, body = _split_sidecar(plain.sidecar("plain"))
        assert body == spec["article_md"].split("---\n", 2)[2].strip("\n") + "\n"

    def test_two_builds_are_byte_identical(self, plain):
        first = {p.relative_to(plain.site): p.read_bytes() for p in plain.site.glob("articles/*/index.md")}
        assert len(first) == len(SLUGS)
        plain.rebuild()
        second = {p.relative_to(plain.site): p.read_bytes() for p in plain.site.glob("articles/*/index.md")}
        assert first == second

    def test_non_ascii_title_survives_as_utf8(self, monkeypatch, tmp_path):
        a = _build(monkeypatch, tmp_path, mv_article_spec("umlaut", title="Größe: „Ärger“ — 日本語"))
        fm, _ = _split_sidecar(a.sidecar("umlaut"))
        assert fm["title"] == "Größe: „Ärger“ — 日本語"


# ---------------------------------------------------------------------------
# Layer 3: Understanding
# ---------------------------------------------------------------------------
class TestUnderstanding:
    @pytest.mark.parametrize("slug", SLUGS)
    def test_front_matter_keys_within_allow_list_and_required_present(self, plain, slug):
        fm, _ = _split_sidecar(plain.sidecar(slug))
        assert set(fm) <= set(mv.ALLOWED_KEYS)
        assert set(mv.REQUIRED_KEYS) <= set(fm)
        assert fm["license"] == "CC BY 4.0"
        assert fm["license_url"] == "https://creativecommons.org/licenses/by/4.0/"
        assert fm["language"] == "en"
        assert fm["canonical_url"] == f"https://radar.firstaimovers.com/{slug}"
        assert fm["archive_url"] == f"{MV_SITE_BASE}/articles/{slug}/"
        assert fm["markdown_url"] == f"{MV_SITE_BASE}/articles/{slug}/index.md"
        assert fm["author_orcid"] == "https://orcid.org/0000-0002-6813-4641"
        assert fm["publisher"] == "First AI Movers"

    def test_doi_only_when_present(self, plain):
        assert "doi" not in _split_sidecar(plain.sidecar("plain"))[0]
        assert _split_sidecar(plain.sidecar("with-doi"))[0]["doi"] == "10.5281/zenodo.1234567"

    @pytest.mark.parametrize("slug", SLUGS)
    def test_jsonld_agrees_with_sidecar(self, plain, slug):
        fm, _ = _split_sidecar(plain.sidecar(slug))
        ld = _jsonld(plain.page(slug))
        assert ld["datePublished"] == str(fm["date_published"])
        assert ld["url"] == fm["canonical_url"]
        assert ld["license"] == fm["license_url"]
        assert ld["mainEntityOfPage"]["@id"] == fm["canonical_url"]
        assert ld.get("dateModified") == (str(fm["date_modified"]) if "date_modified" in fm else None)

    @pytest.mark.parametrize("slug,expected", [
        ("plain", None),
        ("with-erratum", FIXTURE_ERRATA_DATE),
        ("with-update", "2026-06-01"),
        ("with-both", FIXTURE_ERRATA_DATE),   # the newer of erratum and updated_date
        ("no-topics", None),
    ])
    def test_date_modified_present_exactly_when_real(self, plain, slug, expected):
        fm, _ = _split_sidecar(plain.sidecar(slug))
        ld = _jsonld(plain.page(slug))
        if expected is None:
            assert "date_modified" not in fm
            assert "dateModified" not in ld
        else:
            assert str(fm["date_modified"]) == expected
            assert ld["dateModified"] == expected

    def test_a_draft_erratum_never_sets_date_modified(self, plain):
        # MV_ERRATUM_TEXT holds a later, unpublished (draft) entry dated 2026-07-01.
        assert "2026-07-01" not in plain.sidecar("with-erratum")
        assert "2026-07-01" not in plain.page("with-erratum")

    def test_article_section_omitted_when_topics_empty(self, plain):
        assert "articleSection" not in _jsonld(plain.page("no-topics"))
        assert _jsonld(plain.page("plain"))["articleSection"] == ["AI Strategy"]
        assert _split_sidecar(plain.sidecar("no-topics"))[0]["topics"] == []

    def test_visible_dates_are_time_elements(self, plain):
        page = plain.page("with-erratum")
        assert '<time datetime="2026-04-01">2026-04-01</time>' in page
        assert f'<time datetime="{FIXTURE_ERRATA_DATE}">{FIXTURE_ERRATA_DATE}</time>' in page
        meta = re.search(r'<p class="meta">(.*?)</p>', page, re.DOTALL).group(1)
        assert "<time" in meta

    def test_jsonld_url_with_query_string_stays_valid_json(self, monkeypatch, tmp_path):
        url = "https://medium.com/@firstaimovers/q?source=rss&utm=a"
        a = _build(monkeypatch, tmp_path, mv_article_spec("ampersand", canonical_url=url))
        ld = _jsonld(a.page("ampersand"))
        assert ld["url"] == url and ld["mainEntityOfPage"]["@id"] == url

    def test_corrections_are_appended_to_the_sidecar(self, plain):
        _, body = _split_sidecar(plain.sidecar("with-erratum"))
        assert "## Corrections and editorial notes" in body
        assert "### Source link updated" in body
        assert "The original link no longer resolved." in body
        assert "Wording clarified." in body
        assert "Not public." not in body
        assert "## Corrections" not in _split_sidecar(plain.sidecar("plain"))[1]

    def test_front_matter_names_the_published_corrections(self, plain):
        named = _split_sidecar(plain.sidecar("with-erratum"))[0]["corrections"]
        assert any(n.endswith("Source link updated") for n in named)
        assert not any("2026-07-01" in n for n in named)  # the draft entry
        assert "corrections" not in _split_sidecar(plain.sidecar("plain"))[0]

    def test_in_archive_references_are_appended_when_the_page_shows_them(self, monkeypatch, tmp_path):
        a, b = mv_article_spec("citing"), mv_article_spec("cited", title="Cited [One]")
        arch = _Archive(_rebuild_module(), monkeypatch, tmp_path).write([a, b])
        graph = {
            "nodes": [{"folder": b["folder"], "slug": "cited", "title": "Cited [One]",
                       "published_date": "2026-04-01"},
                      {"folder": a["folder"], "slug": "citing", "title": "Fixture citing",
                       "published_date": "2026-04-01"}],
            "edges": [{"source_folder": a["folder"], "target_folder": b["folder"],
                       "matched_url": "https://radar.firstaimovers.com/cited", "anchor_text": "c"}],
        }
        (tmp_path / "citation_graph.json").write_text(json.dumps(graph), encoding="utf-8")
        arch.rebuild()
        _, body = _split_sidecar(arch.sidecar("citing"))
        assert "## References in this archive" in body
        assert f"- [Cited \\[One\\]]({MV_SITE_BASE}/articles/cited/) — 2026-04-01" in body
        assert "References in this archive" in arch.page("citing")
        assert "References in this archive" not in arch.sidecar("cited")


# ---------------------------------------------------------------------------
# Layer 4: Integrity
# ---------------------------------------------------------------------------
class TestIntegrity:
    @pytest.mark.parametrize("slug", ["plain", "no-topics"])
    def test_html_body_and_sidecar_body_agree(self, plain, slug):
        m = plain.m
        html = _collect(plain.page(slug), "article-body")
        front, body = _split_sidecar(plain.sidecar(slug))
        # The page shows the title once, in its header: a body heading that repeats it is
        # not rendered a second time, and that is the only difference between the views.
        rendered = _collect(m._single_page_h1(m._render_markdown(body), front["title"]))
        assert html.normalized_text == rendered.normalized_text
        assert html.headings == rendered.headings
        assert html.hrefs == rendered.hrefs
        assert html.tables == rendered.tables == 1

    def test_sidecar_and_page_agree_when_the_source_has_a_presigned_embed(self, monkeypatch, tmp_path):
        body = MV_ARTICLE_BODY + "\n" + MV_PRESIGNED_AUDIO + "\n\nAfter the embed.\n"
        a = _build(monkeypatch, tmp_path, mv_article_spec("embed", body=body))
        html = _collect(a.page("embed"), "article-body")
        _, sbody = _split_sidecar(a.sidecar("embed"))
        assert html.normalized_text == _collect(a.m._render_markdown(sbody)).normalized_text
        assert "After the embed." in sbody

    def test_no_internal_field_reaches_a_sidecar(self, plain):
        for slug in SLUGS:
            text = plain.sidecar(slug)
            assert MV_AIRTABLE_RECORD_ID not in text
            assert not re.search(r"\brec(?=[A-Za-z0-9]{0,13}[0-9A-Z])[A-Za-z0-9]{14}\b", text)
            for forbidden in ("publication_receipt", "post_id", "funnel_stage",
                              MV_PUBLICATION_RECEIPT["post_id"], "HASHNODE_POST", "verified_at"):
                assert forbidden not in text, forbidden

    def test_no_presigned_url_or_non_public_host_in_a_sidecar_or_page(self, monkeypatch, tmp_path):
        body = MV_ARTICLE_BODY + "\n" + MV_PRESIGNED_AUDIO + "\n"
        a = _build(monkeypatch, tmp_path, mv_article_spec("embed", body=body))
        for text in (a.sidecar("embed"), a.page("embed")):
            assert not re.search(r"X-Amz-(Signature|Credential|Algorithm)|AKIA[A-Z0-9]{8,}", text)
            assert not re.search(
                r"https?://(localhost|127\.|10\.|192\.168\.|[^/\s\"')]*\.(internal|local|ts\.net)\b)", text)

    def test_editing_one_paragraph_changes_sidecar_and_llms_corpus_in_one_rebuild(self, monkeypatch, tmp_path):
        spec = mv_article_spec("edit")
        arch = _build(monkeypatch, tmp_path, spec)
        before_sidecar = arch.sidecar("edit")
        before_full = (tmp_path / "llms-full.txt").read_text(encoding="utf-8")
        path = tmp_path / "articles" / spec["folder"] / "article.md"
        path.write_text(path.read_text(encoding="utf-8").replace(
            "The closing paragraph stays unchanged.", "The closing paragraph was edited."), encoding="utf-8")
        arch.rebuild()
        assert arch.sidecar("edit") != before_sidecar
        assert "The closing paragraph was edited." in arch.sidecar("edit")
        full = (tmp_path / "llms-full.txt").read_text(encoding="utf-8")
        assert full != before_full and "The closing paragraph was edited." in full

    def test_build_never_modifies_the_article_source(self, monkeypatch, tmp_path):
        spec = mv_article_spec("source", body=MV_ARTICLE_BODY + "\n" + MV_PRESIGNED_AUDIO + "\n")
        arch = _build(monkeypatch, tmp_path, spec)
        src = (tmp_path / "articles" / spec["folder"] / "article.md").read_text(encoding="utf-8")
        assert src == spec["article_md"]
        assert arch.sidecar("source")  # exists


# ---------------------------------------------------------------------------
# The real archive (every committed article), built once
# ---------------------------------------------------------------------------
@pytest.fixture(scope="module")
def real_site(tmp_path_factory):
    m = _rebuild_module()
    out = tmp_path_factory.mktemp("real-site") / "site"
    index = json.loads((REAL_ROOT / "index.json").read_text(encoding="utf-8"))
    mp = pytest.MonkeyPatch()
    try:
        mp.setattr(m, "SITE_DIR", out)
        m.build_site(index)
    finally:
        mp.undo()
    return out, index["articles"]


class TestTopicSidecars:
    """The Markdown view of the topic hubs: /topics/index.md and /topics/<slug>/index.md."""

    COLLECTION_KEYS = ["title", "publisher", "publisher_url", "canonical_url", "archive_url", "markdown_url",
                       "article_count", "latest_article_date", "license", "license_url", "language"]
    HUB = "topics/ai-strategy/index.md"   # five fixture articles carry "AI Strategy"

    def test_hub_sidecar_front_matter_is_the_allow_list(self, plain):
        front, body = _split_sidecar(plain.read(self.HUB))
        assert list(front) == self.COLLECTION_KEYS
        assert front["title"] == "AI Strategy" and front["article_count"] == 5
        assert front["canonical_url"] == front["archive_url"]
        assert front["archive_url"] == f"{MV_SITE_BASE}/topics/ai-strategy/"
        assert front["markdown_url"] == f"{MV_SITE_BASE}/topics/ai-strategy/index.md"
        assert front["latest_article_date"] == "2026-04-01"
        assert body.startswith("# AI Strategy\n")

    def test_hub_sidecar_lists_every_article_with_its_three_urls(self, plain):
        _, body = _split_sidecar(plain.read(self.HUB))
        assert "## Articles (5)" in body
        for slug in SLUGS:
            line = (f"- [Fixture {slug}]({MV_SITE_BASE}/articles/{slug}/) — 2026-04-01 · "
                    f"[Markdown]({MV_SITE_BASE}/articles/{slug}/index.md) · "
                    f"[Original](https://radar.firstaimovers.com/{slug})")
            assert (line in body) == (slug != "no-topics")

    def test_hub_page_and_sidecar_agree_and_the_page_links_the_sidecar(self, plain):
        page = plain.read("topics/ai-strategy/index.html")
        alternates = re.findall(r'<link rel="alternate" type="text/markdown"[^>]*>', page)
        assert alternates == [f'<link rel="alternate" type="text/markdown" href="{MV_SITE_BASE}/topics/ai-strategy/index.md">']
        _, body = _split_sidecar(plain.read(self.HUB))
        assert "Articles (5)" in page
        for slug in SLUGS:
            assert (f"Fixture {slug}" in page) == (f"[Fixture {slug}]" in body)

    def test_topics_index_sidecar_lists_the_hubs_and_is_linked(self, plain):
        front, body = _split_sidecar(plain.read("topics/index.md"))
        assert list(front) == [k for k in self.COLLECTION_KEYS if k != "latest_article_date"]
        assert front["article_count"] == 6
        assert f"- [AI Strategy]({MV_SITE_BASE}/topics/ai-strategy/index.md) — 5 articles" in body
        page = plain.read("topics/index.html")
        assert f'<link rel="alternate" type="text/markdown" href="{MV_SITE_BASE}/topics/index.md">' in page

    def test_no_internal_field_reaches_a_topic_sidecar(self, plain):
        for rel in (self.HUB, "topics/index.md"):
            text = plain.read(rel)
            assert MV_AIRTABLE_RECORD_ID not in text
            assert MV_PUBLICATION_RECEIPT["post_id"] not in text
            assert "funnel" not in text and "status" not in text

    def test_intro_related_topics_and_awkward_titles(self):
        text = mv.build_topic_sidecar(
            "Topic: A", "topic-a",
            [{"title": "Brackets [and] more", "slug": "one", "published_date": "2026-05-02",
              "canonical_url": "https://radar.firstaimovers.com/one"}],
            intro={"lede": "The lede.", "key_themes": ["First theme"], "why_it_matters": "Because."},
            related=[("Topic B", "topic-b")])
        front, body = _split_sidecar(text)
        assert front["title"] == "Topic: A" and front["latest_article_date"] == "2026-05-02"
        assert "The lede.\n\n## Key themes\n\n- First theme\n\n## Why it matters\n\nBecause.\n" in body
        assert "- [Brackets \\[and\\] more](" in body
        assert body.endswith(f"## Related topics\n\n- [Topic B]({MV_SITE_BASE}/topics/topic-b/index.md)\n")

    def test_a_hub_without_an_intro_or_related_topics_has_only_its_articles(self):
        _, body = _split_sidecar(mv.build_topic_sidecar("Plain", "plain", []))
        assert body == "# Plain\n\n## Articles (0)\n"


def _source_records_a_change(folder):
    """Whether the committed article has published errata or an explicit update date."""
    source = REAL_ROOT / "articles" / folder
    errata = source / "errata.md"
    meta = json.loads((source / "metadata.json").read_text(encoding="utf-8"), strict=False)
    return bool(meta.get("updated_date")) or (
        errata.exists() and "Status: published" in errata.read_text(encoding="utf-8"))


class TestRealArchive:
    def test_every_committed_article_has_a_valid_allow_listed_sidecar(self, real_site):
        site, articles = real_site
        assert len(articles) > 900
        for e in articles:
            assert e["markdown_url"] == f"{MV_SITE_BASE}/articles/{e['slug']}/index.md"
            text = (site / "articles" / e["slug"] / "index.md").read_bytes().decode("utf-8")
            fm, _ = _split_sidecar(text)
            assert set(mv.REQUIRED_KEYS) <= set(fm) <= set(mv.ALLOWED_KEYS), e["slug"]
            assert fm["markdown_url"] == e["markdown_url"] and fm["archive_url"] == e["archive_url"]
            assert ("date_modified" in fm) == _source_records_a_change(e["folder"]), e["slug"]

    def test_no_internal_field_or_presigned_url_in_any_committed_sidecar(self, real_site):
        site, articles = real_site
        for e in articles:
            text = (site / "articles" / e["slug"] / "index.md").read_text(encoding="utf-8")
            meta = json.loads((REAL_ROOT / "articles" / e["folder"] / "metadata.json").read_text(
                encoding="utf-8"), strict=False)
            # Only an Airtable-ingested article has a record id; tools/ingest_article.py writes none.
            if record_id := meta.get("id"):
                assert record_id not in text, e["slug"]
            assert not re.search(r"\brec(?=[A-Za-z0-9]{0,13}[0-9A-Z])[A-Za-z0-9]{14}\b", text), e["slug"]
            assert "publication_receipt" not in text and "funnel_stage" not in text, e["slug"]
            assert not re.search(r"X-Amz-(Signature|Credential)|AKIA[A-Z0-9]{12,}", text), e["slug"]

    def test_every_committed_article_page_has_one_alternate_and_one_canonical(self, real_site):
        site, articles = real_site
        for e in articles:
            page = (site / "articles" / e["slug"] / "index.html").read_text(encoding="utf-8")
            assert len(re.findall(r'<link rel="alternate" type="text/markdown" href="[^"]+">', page)) == 1
            assert len(re.findall(r'<link rel="canonical"', page)) == 1
            ld = _jsonld(page)
            assert ("dateModified" in ld) == _source_records_a_change(e["folder"]), e["slug"]
            assert ld["mainEntityOfPage"]["@id"] == ld["url"]

    def test_every_built_article_page_has_exactly_one_h1(self, real_site):
        site, _ = real_site
        pages = list(site.glob("articles/*/index.html")) + list(site.glob("*/articles/*/index.html"))
        assert len(pages) > 900
        for page in pages:
            assert len(re.findall(r"<h1[\s>]", page.read_text(encoding="utf-8"))) == 1, page

    def test_article_body_links_have_clean_destinations(self, real_site):
        site, _ = real_site
        pages = list(site.glob("articles/*/index.html")) + list(site.glob("*/articles/*/index.html"))
        assert len(pages) > 900
        for page in pages:
            body = _Collector("article-body")
            body.feed(page.read_text(encoding="utf-8"))
            assert not [h for h in body.hrefs if re.search(r"[\[\]<\s]", h)], page

    def test_internal_links_of_the_built_site_resolve(self, real_site):
        """Every internal href or src in a built page leads to a file the site has.

        One malformed CrewAI address remains in the source.
        """
        site, _ = real_site
        known_malformed = {"httpshttps://docs.crewai.com/en/introduction"}
        broken = {}
        for page in site.rglob("*.html"):
            text = page.read_text(encoding="utf-8", errors="replace")
            for raw in re.findall(r'<(?:a|img|link|script|source)\b[^>]*?(?:href|src)="([^"]*)"', text):
                href = html_lib.unescape(raw).split("#")[0].split("?")[0]
                if not href or href in known_malformed:
                    continue
                if href.startswith(("http://", "https://")):
                    if not href.startswith(MV_SITE_BASE):
                        continue
                    href = href[len(MV_SITE_BASE):] or "/"
                elif href.startswith(("mailto:", "data:", "javascript:", "tel:", "//")):
                    continue
                target = (site / href.lstrip("/")) if href.startswith("/") else (page.parent / href)
                target = Path(os.path.normpath(target))
                if not (target.is_file() or (target / "index.html").is_file()):
                    broken.setdefault(href, str(page.relative_to(site)))
        assert broken == {}, broken

    def test_every_topic_hub_has_a_sidecar_that_lists_all_its_articles(self, real_site):
        site, _ = real_site
        _, index_body = _split_sidecar((site / "topics" / "index.md").read_text(encoding="utf-8"))
        hubs = sorted(p.parent for p in site.glob("topics/*/index.html"))
        assert len(hubs) > 50
        for hub in hubs:
            front, body = _split_sidecar((hub / "index.md").read_text(encoding="utf-8"))
            listed = re.findall(r"^- \[.*\]\(.*\) — \d{4}-\d{2}-\d{2} · \[Markdown\]\(.*\) · \[Original\]\(.*\)$", body, re.M)
            assert front["article_count"] == len(listed) > 0, hub.name
            assert f"{MV_SITE_BASE}/topics/{hub.name}/index.md" in index_body, hub.name
            page = (hub / "index.html").read_text(encoding="utf-8")
            assert f'type="text/markdown" href="{front["markdown_url"]}"' in page, hub.name


# ---------------------------------------------------------------------------
# Pure helpers
# ---------------------------------------------------------------------------
class TestHelpers:
    def test_real_modified_date_takes_the_newest_real_source(self):
        assert mv.real_modified_date("2026-01-01", ["2026-02-01", "2026-03-01"], "2026-02-15") == "2026-03-01"
        assert mv.real_modified_date("2026-01-01", [], "2026-02-15") == "2026-02-15"

    def test_real_modified_date_absent_without_a_source(self):
        assert mv.real_modified_date("2026-01-01") is None
        assert mv.real_modified_date("2026-01-01", [], None) is None

    def test_real_modified_date_ignores_malformed_and_pre_publication_dates(self):
        assert mv.real_modified_date("2026-01-01", ["soon", "2025-12-31", None], "") is None

    def test_same_day_erratum_is_a_real_modification(self):
        assert mv.real_modified_date("2026-01-01", ["2026-01-01"]) == "2026-01-01"

    def test_render_front_matter_rejects_keys_outside_the_allow_list(self):
        with pytest.raises(ValueError):
            mv.render_front_matter({"title": "x", "id": MV_AIRTABLE_RECORD_ID})

    def test_front_matter_is_valid_yaml_for_hostile_values(self):
        yaml = pytest.importorskip("yaml")
        title = 'Quote " colon: hash # \\ line\u2028separator and\nnewline'
        text = mv.render_front_matter({"title": title, "topics": ["a: b", "c"], "tags": []})
        assert yaml.safe_load(text.split("---\n")[1]) == {
            "title": title, "topics": ["a: b", "c"], "tags": []}

    def test_public_markdown_scrubs_the_presigned_embed_only(self):
        text = "before\n\n" + MV_PRESIGNED_AUDIO + "\n\nafter\n"
        out = mv.public_markdown(text)
        assert "X-Amz" not in out and "before" in out and "after" in out
        assert mv.public_markdown(out) == out
        assert mv.public_markdown(MV_ARTICLE_BODY) == MV_ARTICLE_BODY

    def test_root_relative_links_resolve_on_the_canonical_origin(self):
        text = "See [the service](/page/service) and ![chart](/img/a.png \"A chart\").\n"
        out = mv.resolve_links(text, "https://radar.firstaimovers.com/some-article")
        assert out == ("See [the service](https://radar.firstaimovers.com/page/service) and "
                       "![chart](https://radar.firstaimovers.com/img/a.png \"A chart\").\n")

    def test_links_without_a_scheme_get_https(self):
        text = "[a](www.example.com/x) [b](example.org) [c](firstaimovers.com/subscribe?x=1)\n"
        assert mv.resolve_links(text, "") == (
            "[a](https://www.example.com/x) [b](https://example.org) [c](https://firstaimovers.com/subscribe?x=1)\n")

    def test_a_link_with_no_destination_keeps_its_text(self):
        assert mv.resolve_links("Subscribe to [the newsletter](None) today.\n", "") == "Subscribe to the newsletter today.\n"

    @pytest.mark.parametrize("line", [
        "[a](https://example.com/x)", "[b](#section)", "[c](mailto:info@example.com)", "[d](//cdn.example.com/x.js)",
        "[e](notes.md)", "[f](../other/)", "[g](image.png)", "plain text with a /slash and www.example.com",
    ])
    def test_other_links_are_left_alone(self, line):
        assert mv.resolve_links(line + "\n", "https://radar.firstaimovers.com/a") == line + "\n"

    def test_fenced_code_is_left_alone_and_resolving_twice_changes_nothing(self):
        text = "[a](/x)\n\n```md\n[example](/x) [none](None)\n```\n\n[b](www.example.com)\n"
        out = mv.resolve_links(text, "https://radar.firstaimovers.com/a")
        assert "[example](/x) [none](None)" in out
        assert "[a](https://radar.firstaimovers.com/x)" in out and "[b](https://www.example.com)" in out
        assert mv.resolve_links(out, "https://radar.firstaimovers.com/a") == out

    def test_image_tag_remnants_and_void_links_are_removed(self):
        src = "\n".join([
            "My setup, with three monitors.",
            "",
            '" width="100%">',
            "---",
            "",
            '" width="100%">Watch: []()',
            "• Homepage: []() ",
            "A [real link](https://example.com) and an image ![](https://example.com/a.png).",
            "```",
            '" width="100%">',
            "[]()",
            "```",
        ])
        out = mv.public_markdown(src).split("\n")
        assert out[2] == "" and out[3] == "---"
        assert out[5] == "Watch:"
        assert out[6] == "• Homepage:"
        assert out[7] == "A [real link](https://example.com) and an image ![](https://example.com/a.png)."
        assert out[9:11] == ['" width="100%">', "[]()"]
        # The remnant no longer becomes a heading above the rule.
        rebuild = _rebuild_module()
        assert "<h2" not in rebuild._render_markdown("\n".join(out))
        assert 'href=""' not in rebuild._render_markdown("\n".join(out))

    def test_text_without_residue_is_returned_unchanged(self):
        src = 'He said "width matters" and set width="100%" in the template.\n\n[text]()\n'
        assert mv.strip_conversion_residue(src) == src

    def test_runs_of_text_bullets_stay_on_separate_lines(self):
        src = "\n".join([
            "Intro line",
            "\\- Invest in frameworks.",
            "\\- Make learning agility an asset.",
            "\\- Last one.",
            "",
            "1\\. First",
            "2\\. Second",
            "",
            "• Homepage",
            "• Pricing",
            "",
            "- a real list",
            "- stays a list",
            "",
            "\\- alone",
            "",
            "```",
            "\\- in code",
            "\\- in code",
            "```",
        ])
        out = mv.public_markdown(src).split("\n")
        assert out[1].endswith("frameworks.  ") and out[2].endswith("asset.  ")
        assert out[3] == "\\- Last one."
        assert out[5] == "1\\. First  " and out[6] == "2\\. Second"
        assert out[8] == "• Homepage  " and out[9] == "• Pricing"
        assert out[11:13] == ["- a real list", "- stays a list"]
        assert out[14] == "\\- alone"
        assert out[17:19] == ["\\- in code", "\\- in code"]
        html_out = _rebuild_module()._render_markdown("\n".join(out))
        assert html_out.count("<br") == 4
        assert "<li>a real list</li>" in html_out
        # Applying the filter twice changes nothing more.
        assert mv.keep_literal_list_lines("\n".join(out)) == "\n".join(out)

    def test_quote_entities_in_prose_are_decoded(self):
        src = "\n".join([
            "Le contrat d&#x27;exécution, dit &quot;bien formé&quot;, R&amp;D &#39;ok&#39;.",
            "Escaped on purpose: &amp;lt; and &amp;#x27; and &lt;tag&gt; and &nbsp;.",
            "Inline `&#x27;` stays, the rest of this line is decoded: &quot;.",
            "```",
            "&#x27;code&#x27; &amp; more",
            "```",
        ])
        out = mv.public_markdown(src).split("\n")
        assert out[0] == "Le contrat d'exécution, dit \"bien formé\", R&D 'ok'."
        assert out[1] == "Escaped on purpose: &amp;lt; and &amp;#x27; and &lt;tag&gt; and &nbsp;."
        assert out[2] == "Inline `&#x27;` stays, the rest of this line is decoded: \"."
        assert out[4] == "&#x27;code&#x27; &amp; more"

    @pytest.mark.parametrize(("source", "expected"), [
        ('<a href="<https://example.org/media>"><https://example.org/media></a>',
         '<https://example.org/media>'),
        ("[Insights](http://[example.org](http://example.org))", "[Insights](http://example.org)"),
        ("[year](https://example.org/a[2025](https://other.org/)-b)\n[ref](https://example.org/a2025-b)",
         "[year](https://example.org/a2025-b)\n[ref](https://example.org/a2025-b)"),
        ("([9](https://example.org/9[3](https://other.org/)CH))", "(9)"),
        ("[words](http://[example.org](javascript:bad))", "words"),
        ("[words](https://example.org/bad path)", "words"),
        ("(\\[words]\\(<http://Some> other words, and more))", "(words)"),
    ])
    def test_broken_article_destinations(self, source, expected):
        out = mv.public_markdown(source)
        assert out == expected
        assert mv.public_markdown(out) == out
        body = _Collector()
        body.feed(_rebuild_module()._render_markdown(out))
        assert not any(re.search(r"[\[\]<\s]", href) for href in body.hrefs)
        assert len(body.hrefs) == expected.count("://")

    def test_converted_markers_in_prose_only(self):
        prose = r"\### A heading" + "\n" + r"Some \*\*important\*\* words."
        code = "\n\n" + r"`\*\*literal\*\*`" + "\n~~~\n" + prose + "\n~~~"
        assert mv.public_markdown(prose + code) == "### A heading\nSome **important** words." + code

    def test_an_imported_article_is_repaired_as_a_whole(self):
        """Headings, bold, lists and quotes together, and the front matter stays."""
        front = "---\ntitle: \"\\\\# T\"\n---\n"
        text = front + "\\# T\n\n\\- \\*\\*One\\*\\*\n\\- Two\n\n1\\. First\n\n\\> Quote\n"
        out = mv.public_markdown(text)
        assert out == front + "# T\n\n- **One**  \n- Two\n\n1. First\n\n> Quote\n"
        assert mv.public_markdown(out) == out

    def test_an_address_as_link_text_makes_one_link(self):
        out = mv.public_markdown("From [<https://example.org/a>](<https://example.org/a>).")
        assert _rebuild_module()._render_markdown(out).count("<a ") == 1

    def test_backslash_escaped_links_become_links_again(self):
        text = ("answers from \\[ChatGPT]\\(<https://www.firstaimovers.com/archive?tags=OpenAI&utm=x>), "
                "\\[\\_info@firstaimovers.com\\_\\]\\(<mailto:info@firstaimovers.com>) "
                "and \\[nothing here]\\().\n")
        out = mv.resolve_links(text, "")
        assert out == ("answers from [ChatGPT](<https://www.firstaimovers.com/archive?tags=OpenAI&utm=x>), "
                       "[_info@firstaimovers.com_](<mailto:info@firstaimovers.com>) and nothing here.\n")
        assert mv.resolve_links(out, "") == out
        html = _rebuild_module()._render_markdown(out)
        assert '<a href="https://www.firstaimovers.com/archive?tags=OpenAI&amp;utm=x">ChatGPT</a>' in html
        assert "](" not in html and "\\" not in html

    @pytest.mark.parametrize("line", [
        "an escaped bracket \\[note\\] with no link", "\\[text]\\(<not-a-url>)", "snake\\_case stays",
        "```\n\\[code]\\(<https://example.com>)\n```",
    ])
    def test_other_escapes_are_left_alone(self, line):
        assert mv.resolve_links(line + "\n", "") == line + "\n"

    def test_a_root_relative_link_without_an_https_canonical_is_kept(self):
        assert mv.resolve_links("[a](/x)\n", "") == "[a](/x)\n"
        assert mv.resolve_links("[a](/x)\n", "http://example.com/a") == "[a](/x)\n"

    def test_page_and_sidecar_resolve_links_the_same_way(self, monkeypatch, tmp_path):
        body = MV_ARTICLE_BODY + "\nRead [the guide](/the-guide) or [subscribe](www.firstaimovers.com/subscribe).\n"
        a = _build(monkeypatch, tmp_path, mv_article_spec("links", body=body))
        for text in (a.page("links"), a.sidecar("links")):
            assert "https://radar.firstaimovers.com/the-guide" in text
            assert "https://www.firstaimovers.com/subscribe" in text
        assert "](/the-guide)" not in a.sidecar("links") and 'href="/the-guide"' not in a.page("links")

    def test_article_schema_declares_the_optional_updated_date(self):
        schema = json.loads((REAL_ROOT / "tools" / "article_schema.json").read_text(encoding="utf-8"))
        prop = schema["properties"]["updated_date"]
        assert re.match(prop["pattern"], "2026-06-01") and not re.match(prop["pattern"], "June 2026")
        assert "updated_date" not in schema["required"]

    def test_llms_corpus_and_index_carry_no_presigned_url(self, monkeypatch, tmp_path):
        body = MV_ARTICLE_BODY.replace("# Machine View Fixture\n\n", "# Machine View Fixture\n\n"
                                       + MV_PRESIGNED_AUDIO + "\n\n")
        a = _build(monkeypatch, tmp_path, mv_article_spec("leak", body=body))
        for name in ("llms-full.txt", "llms-index.txt", "feed.xml"):
            path = tmp_path / name
            if path.exists():
                assert "X-Amz" not in path.read_text(encoding="utf-8"), name
        assert "X-Amz" not in a.page("leak")


# ---------------------------------------------------------------------------
# Layer 4: Interaction (the build side; the live control is in tests-e2e)
# ---------------------------------------------------------------------------
class TestInteractionMarkup:
    @pytest.mark.parametrize("slug", SLUGS)
    def test_switch_is_a_labelled_group_of_two_pressed_state_buttons(self, plain, slug):
        page = plain.page(slug)
        group = re.search(r'<div class="view-switch"[^>]*>(.*?)</div>', page, re.DOTALL)
        assert group, "article page must carry the Human/Machine control"
        head = re.search(r'<div class="view-switch"[^>]*>', page).group(0)
        assert 'role="group"' in head and 'aria-label="Page view"' in head
        assert f'data-markdown-url="{MV_SITE_BASE}/articles/{slug}/index.md"' in head
        buttons = re.findall(r"<button [^>]*>", group.group(1))
        assert len(buttons) == 2
        assert all('type="button"' in b and "aria-pressed=" in b for b in buttons)
        assert 'aria-pressed="true"' in buttons[0] and ">Human<" in group.group(1)

    @pytest.mark.parametrize("slug", SLUGS)
    def test_control_is_hidden_until_script_runs_so_no_script_readers_keep_the_link(self, plain, slug):
        page = plain.page(slug)
        assert re.search(r'<div class="view-switch"[^>]* hidden>', page)
        assert re.search(r'<section class="machine-view"[^>]* hidden>', page)
        assert re.search(r'<a class="open-md" href="[^"]*/index\.md"', page)

    @pytest.mark.parametrize("slug", SLUGS)
    def test_machine_panel_carries_copy_and_open_actions_and_a_status_region(self, plain, slug):
        page = plain.page(slug)
        panel = re.search(r'<section class="machine-view".*?</section>', page, re.DOTALL).group(0)
        assert "Copy Markdown" in panel and "Open .md" in panel
        assert 'role="status"' in panel and 'aria-live="polite"' in panel
        assert 'id="machine-view-text"' in panel and 'tabindex="0"' in panel

    @pytest.mark.parametrize("slug", SLUGS)
    def test_machine_text_is_fetched_not_duplicated_into_the_page(self, plain, slug):
        page = plain.page(slug)
        body = plain.sidecar(slug).split("\n---\n", 1)[1].strip()
        assert "fetch(" in page
        assert body not in page.split('id="machine-view-text"', 1)[1].split("</pre>", 1)[0]

    def test_translated_page_has_the_control_for_its_own_markdown(self, monkeypatch, tmp_path):
        spec = mv_article_spec("translated")
        a = _Archive(_rebuild_module(), monkeypatch, tmp_path).write([spec])
        d = tmp_path / "articles" / spec["folder"]
        (d / "translations.json").write_text(json.dumps(
            {"de": {"status": "published", "title": "Übersetzt", "approval_method": "human",
                    "ai_generated": False}}), encoding="utf-8")
        (d / "article.de.md").write_text("---\ntitle: x\n---\n# Übersetzt\n\nText.\n", encoding="utf-8")
        a.rebuild()
        de = a.read("de/articles/translated/index.html")
        assert f'data-markdown-url="{MV_SITE_BASE}/de/articles/translated/index.md"' in de
        assert 'id="view-machine"' in de and 'id="machine-view-text"' in de
        assert "This is a translation" in de
        assert "This is a translation" not in a.page("translated")


class TestPublicHubAndDemoSidecars:
    ALLOWED_STATIC_KEYS = frozenset({
        "title", "author", "publisher", "publisher_url",
        "canonical_url", "archive_url", "markdown_url",
        "license", "license_url", "language",
    })

    @pytest.mark.parametrize("segment,expected_canonical", [
        ("demos", f"{MV_SITE_BASE}/demos/"),
        ("ask", f"{MV_SITE_BASE}/ask/"),
        ("assess", f"{MV_SITE_BASE}/assess/"),
        ("about", "https://drhernanicosta.com"),
    ])
    def test_public_pages_emit_sidecar_and_alternate_link(self, plain, segment, expected_canonical):
        html_page = plain.read(f"{segment}/index.html")
        md_url = f"{MV_SITE_BASE}/{segment}/index.md"
        assert f'<link rel="alternate" type="text/markdown" href="{md_url}">' in html_page

        sidecar = plain.read(f"{segment}/index.md")
        fm, body = _split_sidecar(sidecar)
        assert set(fm) <= self.ALLOWED_STATIC_KEYS
        assert fm["canonical_url"] == expected_canonical
        assert fm["archive_url"] == f"{MV_SITE_BASE}/{segment}/"
        assert fm["markdown_url"] == md_url
        assert "date_modified" not in fm and "modified" not in fm
        assert body.startswith("# ")

    def test_demos_page_emits_mcp_and_app_jsonld_and_concise_description(self, plain):
        html_page = plain.read("demos/index.html")
        desc = re.search(r'<meta name="description" content="([^"]+)"', html_page)
        assert desc and len(desc.group(1)) <= 160
        blocks = re.findall(r'<script type="application/ld\+json">(.*?)</script>', html_page, re.DOTALL)
        types = {
            node.get("@type")
            for raw in blocks
            for node in json.loads(raw).get("@graph", [json.loads(raw)])
        }
        assert {"BreadcrumbList", "WebAPI", "WebApplication", "SoftwareSourceCode"} <= types
        assert "https://articles-api.firstaimovers.com/mcp" in plain.read("demos/index.md")

    def test_non_english_assess_page_does_not_advertise_missing_sidecar(self, plain):
        es_html = plain.read("es/assess/index.html")
        assert 'type="text/markdown"' not in es_html
        blocks = re.findall(r'<script type="application/ld\+json">(.*?)</script>', es_html, re.DOTALL)
        types = {
            node.get("@type")
            for raw in blocks
            for node in json.loads(raw).get("@graph", [json.loads(raw)])
        }
        assert {"BreadcrumbList", "WebApplication"} <= types
