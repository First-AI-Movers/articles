"""Rendering regression tests for imported articles (issue 423)."""

import pytest

from rebuild_local import _render_markdown


@pytest.mark.parametrize(("source", "expected"), [
    (r"\## Heading", "<h2>Heading</h2>"),
    (r"\#\# Heading", "<h2>Heading</h2>"),
    (r"\*\*word\*\*", "<strong>word</strong>"),
    (r"\[source]\(https://example.org/)", '<a href="https://example.org/">source</a>'),
    (r"\> Quote", "<blockquote>"),
    (r"1\. First", "<ol>"),
    (r"\- Item", "<ul>"),
    (r"\* Item", "<ul>"),
])
def test_imported_markup(source, expected):
    assert expected in _render_markdown(r"\# Title" + "\n\n" + source)


def test_code_stays_literal():
    literal = r"\## \*\*word\*\* \[link]\(url) \> 1\."
    source = f"\\## Heading\n\n`{literal}`\n\n~~~\n{literal}\n~~~\n\n    {literal}"
    html = _render_markdown(source)
    assert html.count(literal.replace(">", "&gt;")) == 3
    assert "<h2>Heading</h2>" in html


def test_code_alone_does_not_trigger_repair():
    html = _render_markdown("~~~\n\\# Example\n~~~\n\n1\\. Literal")
    assert "<p>1. Literal</p>" in html


def test_unmarked_article_keeps_escapes():
    assert _render_markdown(r"1\. Literal") == "<p>1. Literal</p>"


def test_repaired_html_is_sanitized():
    html = _render_markdown(r'\*\*safe\*\* <script>alert(1)</script>')
    assert "<strong>safe</strong>" in html
    assert "<script" not in html


def test_indented_list_continuation_is_prose():
    html = _render_markdown("1\\. Parent\n    \\*   \\*\\*Child\\*\\*")
    assert "<li><strong>Child</strong></li>" in html
