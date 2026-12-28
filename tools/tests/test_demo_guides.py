#!/usr/bin/env python3
"""Tests for the step-by-step guides on /demos/: only the exact released files reach the page."""

from __future__ import annotations

import hashlib
import json
import sys
from pathlib import Path

import pytest
from jinja2 import Environment, FileSystemLoader, select_autoescape

REPO_ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(REPO_ROOT / "tools"))

import demo_guides  # noqa: E402
import machine_view  # noqa: E402

ENTRY = {
    "slug": "sample-tool", "title": "Check a <sample>", "summary": "Run one check & read the result.",
    "made_from": "sample-tool [1.0]", "made_from_url": "https://github.com/First-AI-Movers/sample-tool",
    "made_on": "27 December 2026",
}


class Shelf:
    def __init__(self, root: Path):
        self.folder = root / "guides" / ENTRY["slug"]
        self.manifest = root / "manifests" / f"{ENTRY['slug']}.json"
        self.listing = root / "list.json"
        self.folder.mkdir(parents=True)
        self.manifest.parent.mkdir()
        (self.folder / "poster.png").write_bytes(b"\x89PNG\r\n" + b"x" * 50)
        for name in demo_guides.FILES:
            (self.folder / name).write_bytes(name.encode() * 100)
        self.release()
        self.listing.write_text(json.dumps([ENTRY]), encoding="utf-8")

    def release(self, customer_ready=True):
        artifacts = {
            artifact: {"sha256": hashlib.sha256((self.folder / name).read_bytes()).hexdigest()}
            for name, (artifact, _) in demo_guides.FILES.items()
        }
        self.manifest.write_text(json.dumps(
            {"customer_ready": customer_ready, "video_duration_s": 74.6, "artifacts": artifacts}), encoding="utf-8")

    def load(self):
        return demo_guides.load_guides(self.listing, self.folder.parent, self.manifest.parent)


@pytest.fixture
def shelf(tmp_path):
    return Shelf(tmp_path)


def test_the_committed_guides_are_the_released_ones():
    demo_guides.load_guides()


def test_a_released_guide_is_listed_with_sizes_and_length(shelf):
    guide, = shelf.load()
    assert (guide["pdf_size"], guide["duration"]) == ("1 KB", "1 minute 15 seconds")


@pytest.mark.parametrize("name", [*demo_guides.FILES, "poster.png"])
def test_a_missing_file_stops_the_build(shelf, name):
    (shelf.folder / name).unlink()
    with pytest.raises(demo_guides.GuideError, match=f"{name} is missing"):
        shelf.load()


@pytest.mark.parametrize("name", demo_guides.FILES)
def test_a_file_from_another_build_stops_the_build(shelf, name):
    (shelf.folder / name).write_bytes(b"rehearsal")
    with pytest.raises(demo_guides.GuideError, match=f"{name} is not the released file"):
        shelf.load()


def test_a_rehearsal_stops_the_build(shelf):
    shelf.release(customer_ready=False)
    with pytest.raises(demo_guides.GuideError, match="customer_ready"):
        shelf.load()


def test_a_guide_without_its_release_manifest_stops_the_build(shelf):
    shelf.manifest.unlink()
    with pytest.raises(demo_guides.GuideError, match="manifest is missing"):
        shelf.load()


def test_an_oversized_file_stops_the_build(shelf):
    (shelf.folder / "walkthrough.vtt").write_bytes(b"x" * 100_001)
    shelf.release()
    with pytest.raises(demo_guides.GuideError, match="the limit is 100000"):
        shelf.load()


def test_a_guide_folder_that_is_not_listed_stops_the_build(shelf):
    (shelf.folder.parent / "forgotten").mkdir()
    with pytest.raises(demo_guides.GuideError, match="not listed: forgotten"):
        shelf.load()


def test_an_extra_file_in_a_guide_folder_stops_the_build(shelf):
    (shelf.folder / "rehearsal.mp4").write_bytes(b"x")
    with pytest.raises(demo_guides.GuideError, match="do not belong to the guide: rehearsal.mp4"):
        shelf.load()


def test_a_new_poster_gets_a_new_address(shelf):
    before = shelf.load()[0]["poster"]
    (shelf.folder / "poster.png").write_bytes(b"\x89PNG\r\n" + b"y" * 50)
    assert shelf.load()[0]["poster"] != before


def _page(guides):
    # The same escaping rule as build_site().
    env = Environment(loader=FileSystemLoader(str(REPO_ROOT / "templates")),
                      autoescape=select_autoescape(["html", "htm", "xml", "xhtml", "j2"]))
    template = env.get_template("demos.html.j2")
    context = template.new_context({"guides": guides, "rel_root": "../", "site_url": "https://example.org"})
    return "".join(template.blocks["content"](context))


def test_page_and_markdown_show_the_same_guide(shelf):
    guides = shelf.load()
    page = _page(guides)
    text = machine_view.build_demos_sidecar(962, site_base="https://example.org", guides=guides)
    for name in demo_guides.FILES:
        assert f"../guides/sample-tool/{name}" in page
        assert f"https://example.org/guides/sample-tool/{name}" in text
    assert 'kind="captions"' in page and 'preload="none"' in page
    # The films carry their captions in the picture; a track that starts by itself shows every line twice.
    assert "walkthrough.vtt\">" in page
    assert "Check a &lt;sample&gt;" in page and "Check a <sample>" not in page
    assert r"sample-tool \[1.0\]" in text


def test_without_guides_neither_view_has_the_section():
    assert 'id="guides"' not in _page([])
    assert "Step-by-step guides" not in machine_view.build_demos_sidecar(962)


def test_the_fingerprint_follows_the_content_of_the_demo_pages(tmp_path):
    for name in demo_guides.DEMO_PAGE_SOURCES:
        (tmp_path / name).parent.mkdir(parents=True, exist_ok=True)
        (tmp_path / name).write_bytes((REPO_ROOT / name).read_bytes())
    (tmp_path / "server.json").write_bytes((REPO_ROOT / "server.json").read_bytes())
    seen = {demo_guides.demo_pages_version(tmp_path)[1]}
    assert seen == {demo_guides.demo_pages_version()[1]}
    for changed in ("static/ask.js", "templates/partials/page_policy.html.j2", "tools/assess_locales.py"):
        (tmp_path / changed).write_text("changed", encoding="utf-8")
        seen.add(demo_guides.demo_pages_version(tmp_path)[1])
    assert len(seen) == 4


def test_listing_a_guide_does_not_change_the_state_it_was_made_from():
    assert "tools/demo_guides.json" not in demo_guides.DEMO_PAGE_SOURCES


def test_the_fingerprint_covers_every_font_file():
    fonts = {str(path.relative_to(REPO_ROOT)) for path in (REPO_ROOT / "static/fonts").rglob("*.woff2")}
    assert fonts and fonts <= set(demo_guides.DEMO_PAGE_SOURCES)


def test_the_fingerprint_covers_the_questions_in_every_language():
    texts = {f"templates/assess_i18n/{path.name}" for path in (REPO_ROOT / "templates/assess_i18n").glob("*.json")}
    assert texts <= set(demo_guides.DEMO_PAGE_SOURCES)


@pytest.mark.parametrize("name", ["demos", "ask", "assess"])
def test_each_demo_page_names_its_state(name):
    template = (REPO_ROOT / "templates" / f"{name}.html.j2").read_text(encoding="utf-8")
    assert '{% include "partials/demos_version.html.j2" %}' in template
