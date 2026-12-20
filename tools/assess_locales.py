#!/usr/bin/env python3
"""Locale catalog of the /assess/ workflow assessment.

One source feeds both the build and the browser: `templates/assess_i18n/model.json`
is the language-neutral rule table (stable choice ids and reason ids), and one
`<lang>.json` per language holds the words. A language owns one URL
(`/assess/`, `/es/assess/`, ...). A region (en-GB, es-MX, ...) is only a set of
wording overrides chosen on that page, never a second URL, so there is no thin
regional copy for a search engine to find and `hreflang` is emitted only for the
language pages, which really are equivalent.

Roll-back is per language: set `"status": "withheld"` in that language's file.
The page, its sitemap entry, its language-selector entry and every sibling's
`hreflang` link to it disappear together; the English page can never be withheld.
"""

from __future__ import annotations

import json
import re
import unicodedata
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parent.parent
I18N_DIR = REPO_ROOT / "templates" / "assess_i18n"
REFERENCE_LANGUAGE = "en"
# The order the language selector, hreflang set and sitemap list languages in.
LANGUAGE_ORDER = ("en", "es", "pt", "fr")
STATUSES = ("published", "withheld")
_PLACEHOLDER = re.compile(r"\{(\w+)\}")
_NUMBER = re.compile(r"\d+(?:[.,]\d+)?")


def page_path(lang: str) -> str:
    """The one URL path of a language's assessment page."""
    return "/assess/" if lang == REFERENCE_LANGUAGE else f"/{lang}/assess/"


def output_relpath(lang: str) -> str:
    return page_path(lang).lstrip("/") + "index.html"


def load_model(i18n_dir: Path = I18N_DIR) -> dict:
    return json.loads((i18n_dir / "model.json").read_text(encoding="utf-8"))


def load_languages(i18n_dir: Path = I18N_DIR) -> dict[str, dict]:
    """Every language file, published or not, keyed by language code."""
    out: dict[str, dict] = {}
    for lang in LANGUAGE_ORDER:
        path = i18n_dir / f"{lang}.json"
        if path.exists():
            out[lang] = json.loads(path.read_text(encoding="utf-8"))
    return out


def published(languages: dict[str, dict]) -> list[str]:
    return [lang for lang in LANGUAGE_ORDER if languages.get(lang, {}).get("status") == "published"]


def deep_merge(base: dict, over: dict) -> dict:
    """Mirror of `deepMerge` in static/assess.js: dicts merge, anything else replaces."""
    out = dict(base)
    for key, value in over.items():
        if isinstance(value, dict) and isinstance(out.get(key), dict):
            out[key] = deep_merge(out[key], value)
        else:
            out[key] = value
    return out


def resolve_strings(language: dict, region: str | None = None) -> dict:
    """The strings of one region: the language's strings with the region's overrides on top."""
    entry = language["regions"].get(region or language["default_region"]) or language["regions"][language["default_region"]]
    return deep_merge(language["strings"], entry.get("overrides", {}))


def lookup(strings: dict, path: str) -> str:
    cur = strings
    for part in path.split("."):
        cur = cur[part]
    return cur


def _flatten(node, prefix=""):
    """Every leaf of a strings tree as (dotted path, value)."""
    if isinstance(node, dict):
        for key, value in node.items():
            yield from _flatten(value, f"{prefix}{key}.")
    elif isinstance(node, list):
        for i, value in enumerate(node):
            yield from _flatten(value, f"{prefix}{i}.")
    else:
        yield prefix[:-1], node


def validate(model: dict, languages: dict[str, dict]) -> list[str]:
    """Structural problems of the catalog; an empty list means it is sound."""
    problems: list[str] = []
    if REFERENCE_LANGUAGE not in languages:
        return ["the English reference language file is missing"]
    ref = dict(_flatten(languages[REFERENCE_LANGUAGE]["strings"]))
    if languages[REFERENCE_LANGUAGE].get("status") != "published":
        problems.append("English is the reference and the x-default; it cannot be withheld")
    rule_ids = {r["id"] for r in model["rules"]} | {model["build_reason"], model["insufficient_reason"]}
    for lang, data in languages.items():
        if data.get("language") != lang:
            problems.append(f"{lang}: file declares language {data.get('language')!r}")
        if data.get("status") not in STATUSES:
            problems.append(f"{lang}: status {data.get('status')!r} is not one of {STATUSES}")
        if data.get("default_region") not in data.get("regions", {}):
            problems.append(f"{lang}: default_region {data.get('default_region')!r} is not a listed region")
        for tag in data.get("regions", {}):
            if not tag.startswith(f"{lang}-"):
                problems.append(f"{lang}: region {tag!r} does not belong to the language")
        flat = dict(_flatten(data["strings"]))
        for path in sorted(set(ref) - set(flat)):
            problems.append(f"{lang}: missing string {path}")
        for path in sorted(set(flat) - set(ref)):
            problems.append(f"{lang}: unknown string {path}")
        for path, value in flat.items():
            if path not in ref:
                continue
            if unicodedata.normalize("NFC", value) != value:
                problems.append(f"{lang}: {path} is not NFC-normalized")
            if not value.strip():
                problems.append(f"{lang}: {path} is empty")
            if sorted(_PLACEHOLDER.findall(value)) != sorted(_PLACEHOLDER.findall(ref[path])):
                problems.append(f"{lang}: {path} changes the placeholders of the English string")
            if value.count("\n") != ref[path].count("\n"):
                problems.append(f"{lang}: {path} changes the line count of the English string")
        # Choice and reason ids are the contract; words are free, ids are not.
        reasons = set(data["strings"].get("reasons", {}))
        if reasons != rule_ids:
            problems.append(f"{lang}: reason ids differ from the model: {sorted(reasons ^ rule_ids)}")
        for q in model["questions"]:
            have = set(data["strings"].get("questions", {}).get(q["id"], {}).get("choices", {}))
            if have != set(q["choices"]):
                problems.append(f"{lang}: {q['id']} choice ids differ from the model: {sorted(have ^ set(q['choices']))}")
        for tag, entry in data.get("regions", {}).items():
            for path, value in _flatten(entry.get("overrides", {})):
                if path not in flat:
                    problems.append(f"{tag}: override of unknown string {path}")
                elif sorted(_PLACEHOLDER.findall(value)) != sorted(_PLACEHOLDER.findall(flat[path])):
                    problems.append(f"{tag}: override {path} changes the placeholders")
                if unicodedata.normalize("NFC", value) != value:
                    problems.append(f"{tag}: override {path} is not NFC-normalized")
    return problems


def number_tokens(text: str) -> list[str]:
    """The figures a string contains, so a translation can be checked not to invent or drop one."""
    return sorted(_NUMBER.findall(text))


def alternates(languages: dict[str, dict], site_url: str) -> list[dict]:
    """The hreflang set: every published language page plus x-default (the English page)."""
    langs = published(languages)
    out = [{"hreflang": lang, "href": f"{site_url}{page_path(lang)}"} for lang in langs]
    out.append({"hreflang": "x-default", "href": f"{site_url}{page_path(REFERENCE_LANGUAGE)}"})
    return out


def revision(languages: dict[str, dict], model: dict) -> str:
    """A short content revision of everything a visitor can see, for record provenance and cache keys."""
    import hashlib

    blob = json.dumps([model, [languages[k] for k in sorted(languages)]], sort_keys=True, ensure_ascii=False)
    return hashlib.sha256(blob.encode("utf-8")).hexdigest()[:12]


def _inline_json(value) -> str:
    """JSON safe to embed in a <script type="application/json"> element."""
    return json.dumps(value, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")


def build_contexts(site_url: str, i18n_dir: Path = I18N_DIR) -> dict[str, dict]:
    """Template context for every published language page, keyed by language code."""
    model = load_model(i18n_dir)
    languages = load_languages(i18n_dir)
    problems = validate(model, languages)
    if problems:
        raise ValueError("assess locale catalog is unsound:\n  " + "\n  ".join(problems))
    live = published(languages)
    catalog = {
        "revision": revision(languages, model),
        "languages": {
            lang: {
                "native_name": languages[lang]["native_name"],
                "default_region": languages[lang]["default_region"],
                "regions": {
                    tag: {"label": entry["label"], "overrides": entry.get("overrides", {})}
                    for tag, entry in languages[lang]["regions"].items()
                },
                "strings": languages[lang]["strings"],
            }
            for lang in live
        },
        "paths": {lang: page_path(lang) for lang in live},
    }
    contexts: dict[str, dict] = {}
    for lang in live:
        data = languages[lang]
        page_catalog = dict(catalog, page_language=lang)
        contexts[lang] = {
            "lang": data["default_region"],
            "page_lang": lang,
            "T": (lambda strings: (lambda path: lookup(strings, path)))(resolve_strings(data)),
            "model": model,
            "language_links": [
                {
                    "lang": other,
                    "native_name": languages[other]["native_name"],
                    "path": page_path(other).lstrip("/"),
                }
                for other in live
            ],
            "regions": [
                {"tag": tag, "label": entry["label"]} for tag, entry in data["regions"].items()
            ],
            "hreflang_links": alternates(languages, site_url),
            "catalog_json": _inline_json(page_catalog),
            "model_json": _inline_json(model),
            "privacy_strict": True,
            # The site header and footer are English on every page; say so to a screen reader.
            "chrome_lang": "en",
        }
    return contexts
