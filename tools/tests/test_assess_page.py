#!/usr/bin/env python3
"""Tests for the workflow assessment page (#508 §5), in every published language.

The page makes three public promises that are cheap to break by accident and
expensive to break in public: it runs entirely in the browser, it mirrors the
published article rather than a method invented here, and it never claims more
than a provisional recommendation.

These are asserted against the source files and the rendered pages rather than a
served site, so the suite stays offline and fails in `test` rather than only in
the browser e2e run. Locale parity (every language reaches the English verdict
and reason ids for every answer pattern) is in `test_assess_parity.py`; the
catalog, hreflang and roll-back rules are in `test_assess_locales.py`.
"""

from __future__ import annotations

import re
from pathlib import Path

import pytest

import assess_locales

REPO_ROOT = Path(__file__).resolve().parents[2]
TEMPLATES = REPO_ROOT / "templates"
TEMPLATE = TEMPLATES / "assess.html.j2"
SCRIPT = REPO_ROOT / "static" / "assess.js"
BASE_TEMPLATE = TEMPLATES / "base.html.j2"
REBUILD = REPO_ROOT / "tools" / "rebuild_local.py"
ARTICLE = (
    REPO_ROOT / "articles"
    / "2026-09-27-before-you-automate-a-workflow-7-questions"
    / "article.md"
)

VERDICTS = ("BUILD", "REPAIR_FIRST", "DEFER", "STOP")
SITE_URL = "https://example.invalid"

# Call shapes that would send data off the device or persist it. Matched against
# the script with comments and strings removed, so prose describing the absence
# (which the file deliberately contains) can never satisfy or defeat the check.
FORBIDDEN_CALLS = (
    "fetch",
    "XMLHttpRequest",
    "sendBeacon",
    "localStorage",
    "sessionStorage",
    "indexedDB",
    "WebSocket",
    "EventSource",
    "document.cookie",
    "importScripts",
)

_BLOCK_COMMENT = re.compile(r"/\*.*?\*/", re.DOTALL)
_LINE_COMMENT = re.compile(r"(?<![:/])//[^\n]*")
_STRING = re.compile(r"'(?:\\.|[^'\\])*'|\"(?:\\.|[^\"\\])*\"")


def _code_only(text: str) -> str:
    """`text` with comments and string literals removed."""
    text = _BLOCK_COMMENT.sub(" ", text)
    text = _LINE_COMMENT.sub(" ", text)
    return _STRING.sub("''", text)


@pytest.fixture(scope="module")
def script() -> str:
    return SCRIPT.read_text(encoding="utf-8")


@pytest.fixture(scope="module")
def template() -> str:
    return TEMPLATE.read_text(encoding="utf-8")


@pytest.fixture(scope="module")
def model() -> dict:
    return assess_locales.load_model()


@pytest.fixture(scope="module")
def contexts() -> dict[str, dict]:
    return assess_locales.build_contexts(SITE_URL)


def _render_page(ctx: dict, lang: str, whole: bool = True) -> str:
    """The page as Jinja renders it: the whole document, or just the content block."""
    import jinja2  # a declared requirement; a skip here would be unread proof

    env = jinja2.Environment(loader=jinja2.FileSystemLoader(str(TEMPLATES)), autoescape=True)
    tmpl = env.get_template(TEMPLATE.name)
    page = assess_locales.page_path(lang)
    shared = {
        "rel_root": "../" * page.strip("/").count("/") + "../",
        "site_url": SITE_URL,
        "page_path": page,
        "site_title": "t",
        "site_description": "d",
        "stats": {"total": 1, "date_min": "a", "date_max": "b"},
        "topics_with_page": [],
        "script": lambda name: name,
    }
    full = tmpl.new_context({**shared, **ctx})
    if whole:
        return tmpl.render({**shared, **ctx})
    return "".join(tmpl.blocks["content"](full))


@pytest.fixture(scope="module")
def rendered_content(contexts) -> str:
    """The English page's content block as Jinja renders it, without the site chrome."""
    return _render_page(contexts["en"], "en", whole=False)


@pytest.fixture(scope="module")
def rendered_pages(contexts) -> dict[str, str]:
    return {lang: _render_page(ctx, lang) for lang, ctx in contexts.items()}


def test_the_assessment_makes_no_network_or_storage_call(script):
    """The page promises every answer stays in the browser. Hold it to that.

    This is the assertion that matters most on a public page: a visitor is told
    their workflow description never leaves the device, and the only thing
    keeping that true is that the file contains no call which could send it.
    """
    code = _code_only(script)
    offenders = sorted({name for name in FORBIDDEN_CALLS if name in code})
    assert not offenders, (
        f"static/assess.js now references {offenders}. The /assess/ page tells "
        f"visitors their answers never leave the browser and that nothing is "
        f"stored. Either remove the call or change the page's stated promise "
        f"first — the text and the code must not disagree."
    )


def test_every_page_loads_nothing_third_party_and_touches_no_storage(rendered_pages):
    """The page's own promise: no network request, nothing stored, on every language page.

    The served head used to load GoatCounter and the theme toggle wrote to
    localStorage, which contradicted "makes no network requests, stores nothing".
    The decision (docs/decisions/assess-page-zero-requests-and-regional-wording.md)
    is to fix the page, not weaken the claim: the assessment pages are rendered
    with `privacy_strict`, which drops both. Asserted on the rendered documents.
    """
    for lang, html in rendered_pages.items():
        assert "goatcounter" not in html.lower(), f"{lang}: an analytics script is still loaded"
        assert "gc.zgo.at" not in html, f"{lang}: a third-party host is still referenced"
        assert "localStorage" not in html, f"{lang}: the page still touches localStorage"
        assert "sessionStorage" not in html and "indexedDB" not in html
        assert "pwa.js" not in html and "serviceWorker" not in html, (
            f"{lang}: the page registers a service worker at load"
        )
        scripts = re.findall(r"<script\b[^>]*\bsrc=\"([^\"]+)\"", html)
        assert scripts, f"{lang}: expected the page's own scripts"
        for src in scripts:
            assert not re.match(r"(?:https?:)?//", src), f"{lang}: third-party script {src}"
        for tag in re.findall(r"<(?:link|img|iframe|source|video|audio)\b[^>]*>", html):
            if "hreflang" in tag or 'rel="canonical"' in tag or 'rel="alternate"' in tag:
                continue  # an alternate link is a pointer, not a request
            for url in re.findall(r"(?:src|href)=\"([^\"]+)\"", tag):
                assert not re.match(r"(?:https?:)?//", url), f"{lang}: external resource {url}"


def test_other_pages_keep_their_analytics_and_theme_storage():
    """The strict mode is the assessment's alone; the archive's other pages are unchanged."""
    base = BASE_TEMPLATE.read_text(encoding="utf-8")
    assert base.count("{% if not privacy_strict %}") >= 3
    assert "data-goatcounter" in base and "localStorage.setItem('theme'" in base


def test_the_form_declares_no_submission_target(rendered_content):
    """A form with an action would post the answers somewhere on submit."""
    form = re.search(r"<form[^>]*id=\"assess-form\"[^>]*>", rendered_content)
    assert form, "the assessment form is missing"
    assert "action=" not in form.group(0), (
        "the assessment form declares an action, which would submit answers off-device"
    )
    assert "method=" not in form.group(0), "the assessment form declares a submit method"


def test_all_seven_questions_are_present_in_order(rendered_content):
    """Seven questions, numbered 1..7, each as its own fieldset."""
    numbers = re.findall(r"<fieldset[^>]*data-q=\"(\d)\"", rendered_content)
    assert numbers == [str(n) for n in range(1, 8)], (
        f"expected fieldsets data-q=1..7 in order, found {numbers}"
    )


def test_the_six_scored_questions_each_offer_three_options(rendered_content, model):
    """Questions 1-6 are scored; question 7 is where the human records the verdict.

    The pattern count is therefore 3**6 = 729 per language, not 3**7: question 7
    is not a choice. `test_assess_parity.py` walks all 729.
    """
    assert len(model["questions"]) == 6
    for n in range(1, 7):
        options = re.findall(
            rf"<input type=\"radio\" name=\"q{n}\" value=\"([a-z_]+)\"", rendered_content
        )
        assert len(options) == 3, f"question {n} offers {len(options)} options, expected 3"
        assert len(set(options)) == 3, f"question {n} has duplicate option values: {options}"
        assert options == model["questions"][n - 1]["choices"]


def test_every_option_the_form_offers_is_read_by_the_rule_table(rendered_content, model):
    """An option no rule reads would silently do nothing when selected."""
    read = {(q, c) for rule in model["rules"] for q, c in rule["when"].items()}
    for n in range(1, 7):
        for value in re.findall(rf"name=\"q{n}\" value=\"([a-z_]+)\"", rendered_content):
            q = model["questions"][n - 1]
            if value == q["choices"][0]:
                continue  # the first choice is the clear one: it fires no rule by design
            assert (f"q{n}", value) in read, (
                f"option q{n}={value!r} is offered by the form but no rule reads it"
            )


def test_the_four_article_verdicts_and_an_abstention_exist(model):
    """The article's four verdicts, plus the honest 'not enough answered' case."""
    assert model["verdicts"] == [*VERDICTS, "INSUFFICIENT_EVIDENCE"], (
        "the page must be able to abstain rather than force a verdict (#508 §5)"
    )
    assert model["verdict_precedence"] == ["STOP", "REPAIR_FIRST", "DEFER"]


def test_the_verdicts_match_the_published_article(model):
    """The method is the published one, not a variant invented in this repo."""
    assert ARTICLE.exists(), "the source article is missing; the page cites it as its method"
    article = ARTICLE.read_text(encoding="utf-8")
    for verdict in VERDICTS:
        # The article escapes the underscore for Markdown: REPAIR\_FIRST.
        assert verdict.replace("_", r"\_") in article or verdict in article, (
            f"verdict {verdict} does not appear in the source article"
        )


def test_the_recommendation_is_presented_as_provisional(rendered_content):
    """#508 §5: the recommendation is explicitly provisional, never advice."""
    lowered = rendered_content.lower()
    assert "provisional" in lowered, "the page must mark its recommendation provisional"
    assert "not advice" in lowered or "not a" in lowered, (
        "the page must disclaim advice/audit/certification status"
    )


# Affirmative claim shapes only. The page is REQUIRED to contain the words
# "certification" and "savings" in its disclaimers ("not advice, an audit, or any
# form of certification"), so a bare substring check would forbid the very text
# #508 asks for. These patterns match the claim, never its denial.
CLAIM_PATTERNS = (
    r"\b(?:is|are|fully)\s+certified\b",
    r"\bwe\s+guarantee\b",
    r"\bguarantees?\s+(?:that|you|your|a)\b",
    r"\bensures?\s+compliance\b",
    r"\b(?:is|are)\s+compliant\s+with\b",
    r"\bcertified\s+(?:under|by|against)\b",
)

# A measured-savings claim: a number next to a saving/reduction word.
SAVINGS_PATTERNS = (
    r"\d+\s*%[^.]{0,40}\b(?:sav|reduc|faster|cheaper)",
    r"\b(?:sav|reduc)[a-z]*[^.]{0,40}\d+\s*(?:%|hours?|minutes?|days?|€|\$)",
)


def test_no_certification_or_compliance_claim_is_made(rendered_content):
    """#508 §5: no regulatory or compliance certification claim.

    Denials are expected and required; only affirmative claims are forbidden.
    """
    lowered = rendered_content.lower()
    for pattern in CLAIM_PATTERNS:
        match = re.search(pattern, lowered)
        assert match is None, (
            f"the assessment page appears to claim {match.group(0)!r}; it is a "
            f"structured aid to judgement, not an audit or a certification"
        )


def test_no_measured_savings_claim_is_made(rendered_content):
    """#508 §5: do not invent measured savings. The baseline is the reader's to measure."""
    lowered = rendered_content.lower()
    for pattern in SAVINGS_PATTERNS:
        match = re.search(pattern, lowered)
        assert match is None, (
            f"the assessment page appears to quantify a saving ({match.group(0)!r}). "
            f"The article is explicit that the baseline must be measured by the reader; "
            f"this page cannot measure it."
        )


def test_the_page_states_that_nothing_leaves_the_device(rendered_content):
    """The promise the network guard above protects must actually be made to the visitor."""
    lowered = rendered_content.lower()
    assert "browser" in lowered, "the page must say the assessment runs in the browser"
    assert "stores nothing" in lowered or "no network" in lowered, (
        "the page must state plainly that it stores nothing and makes no network request"
    )
    assert "no third-party script" in lowered, "the page must say it loads no third-party script"


def test_the_page_is_wired_into_the_site_build_and_navigation():
    """A page nobody builds or links to is not delivered."""
    rebuild = REBUILD.read_text(encoding="utf-8")
    assert '_render("assess.html.j2", assess_locales.output_relpath(_lang), **_ctx)' in rebuild, (
        "tools/rebuild_local.py does not render the assessment pages"
    )
    base = BASE_TEMPLATE.read_text(encoding="utf-8")
    assert "assess/" in base, "the primary navigation does not link to the assessment"


def test_the_page_links_back_to_the_article_it_implements(template):
    """A visitor must be able to reach the reasoning behind the questions."""
    assert "before-you-automate-a-workflow-7-questions" in template, (
        "the page must link to the article whose method it applies"
    )


SERVICES_URL = "https://www.firstaimovers.com/services"
CONTACT_URL = "https://www.firstaimovers.com/contact"


def test_the_result_offers_a_plain_enquiry_next_step(rendered_pages):
    """#508 §3/§6: after a verdict, a truthful way to talk it through, in every language.

    Both are plain links with no query string, so nothing a visitor answered can
    ride along with the click; the result section is the only place they appear.
    """
    for lang, html in rendered_pages.items():
        result = re.search(r"<section id=\"assess-result\".*?</section>", html, re.DOTALL)
        assert result, f"{lang}: the result section is missing"
        for url in (SERVICES_URL, CONTACT_URL):
            assert f'<a href="{url}"' in result.group(0), (
                f"{lang}: the result section does not link plainly to {url}"
            )
        hrefs = re.findall(r'href="(https://www\.firstaimovers\.com/[^"]*)"', html)
        assert all("?" not in h and "#" not in h for h in hrefs), (
            f"{lang}: an enquiry link carries a query or fragment: {hrefs}"
        )
        assert "mailto:" not in html, f"{lang}: the page must not compose an email for the visitor"


def test_the_downloaded_record_names_the_contact_page(model):
    """The one-page record gives the reader the same way to follow up, in every language."""
    for lang, data in assess_locales.load_languages().items():
        assert CONTACT_URL in data["strings"]["record"]["talk"], f"{lang}: the record lost the contact page"
