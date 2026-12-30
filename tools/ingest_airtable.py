#!/usr/bin/env python3
"""Ingest articles from Airtable into the archive.

Fetches records from an Airtable base, validates them against the article
schema, and writes new article folders (article.md + metadata.json).

Environment variables:
    AIRTABLE_PAT          — Personal Access Token (required)
    AIRTABLE_BASE_ID      — Base ID (required; any base but OWN_BASE_ID is refused)
    AIRTABLE_TABLE_NAME   — Table name or ID (required)
    AIRTABLE_VIEW_NAME    — Optional view name or ID

Usage:
    python3 tools/ingest_airtable.py --dry-run
    python3 tools/ingest_airtable.py --write
    python3 tools/ingest_airtable.py --write --since-hours 72
    python3 tools/ingest_airtable.py --write --record-id recXXXXXXXXXXXXXX
    python3 tools/ingest_airtable.py --dry-run --limit 5
"""

import argparse
import json
import os
import re
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import NamedTuple
from urllib.parse import urlencode

import requests

sys.path.insert(0, str(Path(__file__).resolve().parent))
import new_article_rules  # noqa: E402

REPO_ROOT = Path(__file__).resolve().parent.parent
ARTICLES_DIR = REPO_ROOT / "articles"
SCHEMA_PATH = Path(__file__).resolve().parent / "article_schema.json"

# E41h (post-PR-#169) — machine-readable summary so the workflow can
# distinguish "0 created" runs from "N created" runs and skip the
# rebuild + PR-create + auto-merge tail when nothing was ingested.
# Written at the end of every successful main() invocation (write and
# dry-run paths alike). Not committed; lives in the workflow's
# scratch dir for one job. .gitignore'd defensively.
SUMMARY_PATH = REPO_ROOT / "ingest-summary.json"

# ---------------------------------------------------------------------------
# Configurable field mapping: Airtable field name → article payload key.
# Edit this mapping if your Airtable base uses different field names.
# ---------------------------------------------------------------------------
AIRTABLE_FIELD_MAP = {
    "title": "Title",
    "slug": "slug",
    "published_date": "Pub Date",
    "canonical_url": "GUID",
    "article_markdown": "Content HTML",
    "author": "Author",
    "author_url": "Author URL",
    "company": "Company",
    "company_url": "Company URL",
    "tags": "tags",
    "funnel_stage": "Funnel Stage",
    "first_ai_movers_services": "First AI Movers Services",
    # The live "Pubs/beehiiv" base does not have a literal "Status" field;
    # editorial state is tracked in "FAIM Status" (singleSelect: Ready, Posted, ...).
    # Allowed-status logic remains case-insensitive against ALLOWED_STATUSES below.
    "status": "FAIM Status",
    "word_count": "Word Count",
    "read_time_minutes": "Read Time",
    "license": "License",
    # Three records that tools/new_article_rules.py asks for. A base without these fields
    # simply yields no value, and the rule then refuses the article.
    "pictures_checked": "Pictures Checked",
    "independent_reader": "Independent Reader",
    "sources_checked": "Sources Checked",  # a text field that holds a JSON list
}

# Status values that are allowed for archive ingestion.
#
# `Posted` means: the article has already been published in the upstream
# system (Hashnode/Beehiiv/Medium/etc.) and is now safe to mirror into the
# canonical archive. `Ready` means: prepared for upstream publication but not
# yet posted — those records must NOT be archived because their canonical
# URLs may not yet resolve and post-publication edits may still happen.
#
# Comparison is case-insensitive (see _validate_payload / main).
ALLOWED_STATUSES = {"posted"}

# ---------------------------------------------------------------------------
# Eligibility gate selector (ADR:archive-eligibility-by-verified-publication-receipt).
#
# `status`  -- the historical gate above: admitted iff `FAIM Status` is in
#              ALLOWED_STATUSES. The rollback position; never a silent fallback.
# `receipt` -- admitted iff the record's publication is VERIFIED on a public page
#              (tools/publication_receipt.py): a Hashnode post id embedded on the
#              publication page, or a first-party source page that declares itself
#              canonical. `FAIM Status` becomes advisory. Requires a verifier, which
#              main() builds; the three tools share this one function so a record is
#              classified identically by ingestion, reconciliation and recovery.
# Read from the ARCHIVE_ELIGIBILITY_GATE environment variable; the workflows pass the
# repository variable of the same name, defaulting to `status`.
# ---------------------------------------------------------------------------
ELIGIBILITY_GATE_ENV = "ARCHIVE_ELIGIBILITY_GATE"
GATE_STATUS = "status"
GATE_RECEIPT = "receipt"
CLASS_ELIGIBLE = "eligible"
CLASS_STATUS_SKIPPED = "status_skipped"


class Eligibility(NamedTuple):
    """One record's admission decision: `klass` is `eligible`, `status_skipped`, or a
    receipt class from tools/publication_receipt.py (`excluded`, `rights_denied`,
    `no_receipt`, `receipt_unverifiable`); `receipt` is recorded in metadata.json."""

    admitted: bool
    klass: str
    reason: str
    receipt: dict | None


def eligibility_gate():
    """The configured gate: `status` (default) or `receipt`. Anything else is a
    configuration error, not a fallback."""
    value = os.environ.get(ELIGIBILITY_GATE_ENV, "").strip().lower()
    if value in ("", GATE_STATUS):
        return GATE_STATUS
    if value == GATE_RECEIPT:
        return GATE_RECEIPT
    raise SystemExit(f"{ELIGIBILITY_GATE_ENV} must be '{GATE_STATUS}' or '{GATE_RECEIPT}', got {value!r}")


def build_receipt_verifier():
    """The production verifier: polite public-page fetcher + this module's canonical
    normalizer. Imported lazily so the status gate never loads it."""
    sys.path.insert(0, str(Path(__file__).resolve().parent))
    import publication_receipt as pr  # noqa: E402
    return pr.Verifier(pr.build_http_fetcher(), normalize_url=_normalize_canonical_url)


def eligibility(payload, record, *, allow_no_status_gate, gate=None, verifier=None):
    """Admission decision for one record under the configured gate.

    Under `status` this is exactly the historical check. Under `receipt` the raw
    Airtable fields are handed to the verifier; the editorial status is carried in
    the reason for the log line but never decides. Callers ask for presence first:
    the gate governs admission, never retention.
    """
    gate = gate or eligibility_gate()
    status = (payload.get("status") or "").lower()
    if gate == GATE_STATUS:
        if not status and not allow_no_status_gate:
            return Eligibility(False, CLASS_STATUS_SKIPPED,
                               "no Status field and --allow-no-status-gate not set", None)
        if status and status not in ALLOWED_STATUSES:
            return Eligibility(False, CLASS_STATUS_SKIPPED,
                               f"status '{status}' not in {ALLOWED_STATUSES}", None)
        return Eligibility(True, CLASS_ELIGIBLE, "status gate", None)
    if verifier is None:
        raise ValueError("the receipt gate requires a verifier (see build_receipt_verifier)")
    decision = verifier.decide(
        (record or {}).get("fields", {}) or {},
        canonical_url=payload.get("canonical_url", "") or "",
        slug=payload.get("slug", "") or "",
        license_value=payload.get("license", "") or "",
    )
    reason = f"{decision.reason} (editorial_status='{status or '-'}')"
    return Eligibility(decision.eligible, decision.klass, reason, decision.receipt)


AIRTABLE_API_URL = "https://api.airtable.com/v0"

# E41g (issue #164) — sort the list-fetch response newest-first by the
# Airtable `Date Added` field so newly-added Posted records cannot be
# hidden behind older re-saved records inside the `INGEST_MAX_RECORDS`
# scan window. The default Airtable response order is by record ID,
# lexically ascending (oldest first), which silently consumed the
# scan budget on already-archived re-saves.
LIST_SORT_FIELD = "Date Added"
LIST_SORT_DIRECTION = "desc"


def _yaml_quote(value):
    """Serialize a string as a YAML scalar using JSON double-quoted string rules.

    JSON double-quoted strings are valid YAML 1.2 scalars and safely escape
    quotes, backslashes, newlines, and other control characters.
    """
    return json.dumps(str(value), ensure_ascii=False)


def _load_schema():
    with SCHEMA_PATH.open(encoding="utf-8") as f:
        return json.load(f)


#: The archive's own article base and table (docs/AUTONOMOUS_AIRTABLE_PUBLISHING_PLAN.md).
OWN_BASE_ID = "apphbuWvlyV6KM4Hr"
OWN_TABLE_ID = "tbluKwm5UcUhRmyNq"


def _own_source_line(base_id, table_name):
    """Say whether the settings name our own base and table, without repeating a value."""
    word = {True: "same", False: "not the same"}
    return (f"[source] own base: {word[base_id == OWN_BASE_ID]}; "
            f"own table by its number: {word[table_name == OWN_TABLE_ID]}")


def _names_own_table(pat, base_id, table_name):
    """Whether the setting is the name of our own table: a record read by the setting is also in the table by its number.

    Airtable's list call looks in the named table only. An empty table answers no.
    """
    def first(table, **extra):
        resp = requests.get(f"{AIRTABLE_API_URL}/{base_id}/{table}?{urlencode({'maxRecords': 1, **extra})}",
                            headers={"Authorization": f"Bearer {pat}"}, timeout=60)
        resp.raise_for_status()
        return next((r["id"] for r in resp.json().get("records", [])), None)

    record = first(table_name)
    return record is not None and first(OWN_TABLE_ID, filterByFormula=f"RECORD_ID()='{record}'") == record


def _env_required(name):
    value = os.environ.get(name, "").strip()
    if not value:
        raise SystemExit(f"Missing required env var: {name}")
    return value


def own_base_id():
    """``AIRTABLE_BASE_ID`` when it names the archive's own base; any other value stops the run.

    The message never repeats the value.
    """
    if _env_required("AIRTABLE_BASE_ID") != OWN_BASE_ID:
        raise SystemExit("AIRTABLE_BASE_ID is not the archive's own article base; nothing was read")
    return OWN_BASE_ID


def _to_list(value):
    """Coerce Airtable linked-record / multi-select / comma-string to list."""
    if value is None:
        return []
    if isinstance(value, list):
        return [str(v).strip() for v in value if str(v).strip()]
    if isinstance(value, str):
        return [v.strip() for v in value.split(",") if v.strip()]
    return []


def _to_int(value):
    if value is None:
        return None
    if isinstance(value, int):
        return value
    try:
        return int(value)
    except (ValueError, TypeError):
        return None


def _to_str(value):
    if value is None:
        return None
    return str(value).strip()


def _json_list(value):
    """The list that a text field holds as JSON. Other text is returned as it is, and
    _validate_payload then says that the field must be a list."""
    text = _to_str(value)
    if not text:
        return None
    try:
        return json.loads(text)
    except ValueError:
        return text


def _normalize_date(value):
    """Normalize Airtable date values to YYYY-MM-DD.

    Accepts bare dates (2026-04-25) and ISO timestamps
    (2026-04-25T00:00:00.000Z or 2026-04-25T00:00:00Z).
    Returns YYYY-MM-DD string or None if unparseable.
    """
    if value is None:
        return None
    s = str(value).strip()
    # Already a bare date
    if re.match(r"^\d{4}-\d{2}-\d{2}$", s):
        return s
    # ISO timestamp with or without milliseconds
    m = re.match(r"^(\d{4}-\d{2}-\d{2})T", s)
    if m:
        return m.group(1)
    return None


def _normalize_article_body(value):
    """Normalize article body from Airtable.

    Preserves Markdown as-is. Preserves HTML inside Markdown (Markdown allows
    raw HTML). Normalizes line endings and strips whitespace.
    # TODO: Add HTML-to-Markdown conversion after dry-run confirms Content HTML format.
    """
    if value is None:
        return ""
    text = str(value)
    # Normalize line endings
    text = text.replace("\r\n", "\n").replace("\r", "\n")
    return text.strip()


def _slug_from_canonical_url(url):
    """Extract a slug from the final path segment of a canonical URL.

    Returns a normalized slug (lowercase, a-z/0-9/hyphens only, no leading/trailing
    hyphens, collapsed duplicates) or None if no valid segment exists.
    """
    if not url:
        return None
    try:
        from urllib.parse import urlparse
        parsed = urlparse(str(url).strip())
        path = parsed.path.rstrip("/")
        if not path:
            return None
        segment = path.split("/")[-1]
        if not segment:
            return None
        # Normalize: lowercase, keep only a-z 0-9 hyphens, collapse duplicates
        slug = re.sub(r"[^a-z0-9-]", "", segment.lower())
        slug = re.sub(r"-+", "-", slug).strip("-")
        return slug if slug else None
    except Exception:
        return None


def _build_folder_name(published_date, slug):
    """Generate repo folder name: YYYY-MM-DD-<slug>."""
    safe_slug = re.sub(r"[^a-z0-9-]", "", slug.lower())
    return f"{published_date}-{safe_slug}"


def _folder_exists(folder):
    return (ARTICLES_DIR / folder).exists()


# Translation table for dash and quote normalization. Driven by the E41e
# duplicate-title incident (issue #156) where the legacy archive entry's
# em-dash compared unequal to the Airtable record's title. Maps Unicode
# punctuation variants to their ASCII equivalents BEFORE casefold so that
# titles which differ only in typography collapse to one form.
_TITLE_TRANSLATIONS = str.maketrans({
    # Em / en / minus / horizontal-bar / non-breaking-hyphen → ASCII hyphen.
    "—": "-",  # em dash —
    "–": "-",  # en dash –
    "−": "-",  # minus sign −
    "―": "-",  # horizontal bar ―
    "‑": "-",  # non-breaking hyphen ‑
    # Curly single quotes → ASCII apostrophe.
    "‘": "'",  # left single quotation mark ‘
    "’": "'",  # right single quotation mark ’
    "‚": "'",  # single low-9 quotation mark ‚
    "‛": "'",  # single high-reversed-9 quotation mark ‛
    # Curly double quotes → ASCII double-quote.
    "“": '"',  # left double quotation mark “
    "”": '"',  # right double quotation mark ”
    "„": '"',  # double low-9 quotation mark „
    "‟": '"',  # double high-reversed-9 quotation mark ‟
    # Non-breaking space → regular space (collapsed below).
    " ": " ",
})


def _normalize_title(title):
    """Return a canonical comparable form of an article title.

    Applies, in order:
      1. None/empty guard.
      2. Unicode NFKC normalization (compatibility decomposition + canonical
         composition; collapses presentation forms, ligatures, etc.).
      3. Punctuation translation: dash and quote variants → ASCII.
      4. Whitespace collapse: runs of any whitespace → single space.
      5. Strip leading/trailing whitespace.
      6. casefold() (more aggressive than lower() for non-ASCII).

    The output is intentionally LESS conservative than the original
    `.strip().casefold()` so post-publication typography drift between
    Airtable and the archive does not allow duplicate titles to slip in
    (E41e incident #156).
    """
    import unicodedata
    if not title:
        return ""
    s = unicodedata.normalize("NFKC", str(title))
    s = s.translate(_TITLE_TRANSLATIONS)
    s = " ".join(s.split())  # collapse all whitespace runs to one space
    return s.strip().casefold()


def _normalize_canonical_url(url):
    """Return a canonical comparable form of an article's canonical URL.

    Conservative: strip whitespace, drop trailing slash, lowercase scheme
    and host, leave path/query/fragment untouched. Used to dedupe the
    Airtable `GUID` against any existing `metadata.json.canonical_url`.
    """
    if not url:
        return ""
    try:
        from urllib.parse import urlparse, urlunparse
        s = str(url).strip()
        if not s:
            return ""
        parsed = urlparse(s)
        # If no scheme/netloc, treat as opaque string (rare path).
        if not parsed.scheme or not parsed.netloc:
            return s.rstrip("/")
        scheme = parsed.scheme.lower()
        netloc = parsed.netloc.lower()
        path = parsed.path.rstrip("/")
        rebuilt = urlunparse((scheme, netloc, path, parsed.params, parsed.query, parsed.fragment))
        return rebuilt
    except Exception:
        return str(url).strip().rstrip("/")


def _title_exists(title):
    """Whether a normalized title already exists in any archived metadata.json.

    Uses _normalize_title so dash/quote/whitespace/compatibility-form
    differences between Airtable and the archive do not allow a duplicate.
    """
    if not ARTICLES_DIR.exists():
        return False
    target = _normalize_title(title)
    if not target:
        return False
    for p in ARTICLES_DIR.iterdir():
        if not p.is_dir():
            continue
        meta = p / "metadata.json"
        if not meta.exists():
            continue
        try:
            data = json.loads(meta.read_text(encoding="utf-8"))
            if _normalize_title(data.get("title", "")) == target:
                return True
        except Exception:
            continue
    return False


def _canonical_url_exists(canonical_url):
    """Whether a normalized canonical URL already exists in any archived
    metadata.json. Defense in depth: catches duplicates even when the
    title drifted post-publication."""
    if not ARTICLES_DIR.exists():
        return False
    target = _normalize_canonical_url(canonical_url)
    if not target:
        return False
    for p in ARTICLES_DIR.iterdir():
        if not p.is_dir():
            continue
        meta = p / "metadata.json"
        if not meta.exists():
            continue
        try:
            data = json.loads(meta.read_text(encoding="utf-8"))
            if _normalize_canonical_url(data.get("canonical_url", "")) == target:
                return True
        except Exception:
            continue
    return False


def _record_to_payload(record):
    """Map an Airtable record fields dict to an article payload dict."""
    fields = record.get("fields", {})
    payload = {}

    for key, airtable_name in AIRTABLE_FIELD_MAP.items():
        raw = fields.get(airtable_name)
        if key in ("tags", "first_ai_movers_services"):
            payload[key] = _to_list(raw)
        elif key in ("word_count", "read_time_minutes"):
            payload[key] = _to_int(raw)
        elif key == "sources_checked":
            payload[key] = _json_list(raw)
        elif key == "published_date":
            payload[key] = _normalize_date(raw)
        elif key == "article_markdown":
            payload[key] = _normalize_article_body(raw)
        else:
            payload[key] = _to_str(raw)

    # Derive missing slug from canonical URL (GUID) when Airtable slug is absent
    if not payload.get("slug") and payload.get("canonical_url"):
        derived = _slug_from_canonical_url(payload["canonical_url"])
        if derived:
            payload["slug"] = derived

    # Drop None values so defaults are handled later
    payload = {k: v for k, v in payload.items() if v is not None}
    return payload


def _populated_field_names(record):
    """Which mapped fields a record carries, plus a count of its other fields.

    An invalid record is skipped quietly every run. Saying what it does carry tells
    a reader of the run log whether it is an empty row or a real article that lacks
    one required field. Only field names this tool already documents are printed;
    any other field is counted, never named, and no value is printed at all.
    """
    fields = record.get("fields") or {}
    populated = {str(name) for name, value in fields.items() if value not in (None, "", [], {})}
    known = sorted(populated & set(AIRTABLE_FIELD_MAP.values()))
    return f"{', '.join(known) if known else 'none'}; {len(populated) - len(known)} other"


def _validate_payload(payload, schema):
    """Return (errors, warnings) tuples."""
    errors = []
    warnings = []
    required = set(schema.get("required", []))
    props = schema.get("properties", {})

    for key in required:
        if not payload.get(key):
            errors.append(f"Missing required field: {key}")

    for key, value in payload.items():
        prop = props.get(key, {})
        ptype = prop.get("type")
        if ptype == "string" and not isinstance(value, str):
            errors.append(f"Field {key} must be a string")
        elif ptype == "integer" and not isinstance(value, int):
            errors.append(f"Field {key} must be an integer")
        elif ptype == "array" and not isinstance(value, list):
            errors.append(f"Field {key} must be a list")

    # Slug pattern
    slug = payload.get("slug", "")
    if slug and not re.match(r"^[a-z0-9-]+$", slug):
        errors.append(f"Slug '{slug}' must be lowercase alphanumeric with hyphens only")

    # Date pattern
    date = payload.get("published_date", "")
    if date and not re.match(r"^\d{4}-\d{2}-\d{2}$", date):
        errors.append(f"Published date '{date}' must be YYYY-MM-DD")

    # Status gate
    status = payload.get("status", "").lower()
    if status and status not in ALLOWED_STATUSES:
        warnings.append(f"Status '{status}' is not in allowed set {ALLOWED_STATUSES}; record will be skipped")

    return errors, warnings


def _already_present(payload):
    """Whether the archive already holds this payload's article: by folder name,
    by normalized title, or (E41e, issue #156) by normalized canonical URL even
    when the title drifted post-publication. This is the writer's own idempotency
    check, exposed so callers can ask it BEFORE paying for a receipt lookup."""
    folder = _build_folder_name(payload["published_date"], payload["slug"])
    if _folder_exists(folder):
        return True
    if _title_exists(payload["title"]):
        return True
    canonical = payload.get("canonical_url")
    return bool(canonical and _canonical_url_exists(canonical))


def _write_article(payload, record_id, dry_run, receipt=None):
    """Write article.md and metadata.json for a validated payload.

    `receipt`, when the receipt gate admitted the record, is recorded verbatim as
    `publication_receipt` so the archive can answer "why is this here?" without
    re-reading the source. Returns (folder_name, created_bool).
    """
    published_date = payload["published_date"]
    slug = payload["slug"]
    folder = _build_folder_name(published_date, slug)
    article_dir = ARTICLES_DIR / folder

    if _already_present(payload):
        return folder, False  # idempotent skip: folder, title or canonical URL exists

    title = payload["title"]

    if dry_run:
        return folder, True  # would create

    article_dir.mkdir(parents=True, exist_ok=True)

    # article.md front matter
    front_matter = {
        "title": title,
        "author": payload.get("author", "Dr. Hernani Costa"),
        "author_url": payload.get("author_url", "https://drhernanicosta.com"),
        "author_linkedin": "https://www.linkedin.com/in/hernani-costa-ai-ceo-firstaimovers/",
        "publication": payload.get("company", "First AI Movers"),
        "publication_url": payload.get("company_url", "https://firstaimovers.com"),
        "canonical_url": payload["canonical_url"],
        "published_date": published_date,
        "license": payload.get("license", "CC BY 4.0"),
    }
    fm_lines = ["---"]
    for k, v in front_matter.items():
        fm_lines.append(f"{k}: {_yaml_quote(v)}")
    fm_lines.append("---")
    article_body = payload.get("article_markdown", "")
    md_content = "\n".join(fm_lines) + "\n\n" + article_body.lstrip("\n")

    (article_dir / "article.md").write_text(md_content, encoding="utf-8")

    # metadata.json
    metadata = {
        "id": record_id,
        "title": title,
        "slug": slug,
        "folder": folder,
        "published_date": published_date,
        "author": payload.get("author", "Dr. Hernani Costa"),
        "author_url": payload.get("author_url", "https://drhernanicosta.com"),
        "company": payload.get("company", "First AI Movers"),
        "company_url": payload.get("company_url", "https://firstaimovers.com"),
        "canonical_url": payload["canonical_url"],
        "tags": payload.get("tags", []),
        "word_count": payload.get("word_count"),
        "read_time_minutes": payload.get("read_time_minutes"),
        "funnel_stage": payload.get("funnel_stage"),
        "first_ai_movers_services": payload.get("first_ai_movers_services", []),
        # Normalize to lowercase so values written by this script match the
        # convention already used across the archive (existing 829 articles
        # all store status as lowercase "published").
        "status": payload.get("status", "published").lower(),
        "pictures_checked": payload.get("pictures_checked"),
        "independent_reader": payload.get("independent_reader"),
        "sources_checked": payload.get("sources_checked"),
        "topics": [],  # populated by normalize_tags.py
    }
    if receipt:
        metadata["publication_receipt"] = dict(receipt)
    # Drop None values to keep JSON clean
    metadata = {k: v for k, v in metadata.items() if v is not None}
    text = json.dumps(metadata, indent=2, ensure_ascii=False)
    if not text.endswith("\n"):
        text += "\n"
    (article_dir / "metadata.json").write_text(text, encoding="utf-8")

    return folder, True


def _fetch_records(pat, base_id, table_name, view_name=None, since_hours=None, record_id=None, limit=None, sort_direction=None):
    """Yield Airtable record dicts.

    `sort_direction` overrides the default list sort ("desc", newest-first);
    the oldest-first backlog top-up passes "asc" so it drains the oldest
    aged-out Posted records first.
    """
    headers = {"Authorization": f"Bearer {pat}"}

    if record_id:
        url = f"{AIRTABLE_API_URL}/{base_id}/{table_name}/{record_id}"
        resp = requests.get(url, headers=headers, timeout=60)
        resp.raise_for_status()
        yield resp.json()
        return

    params = {}
    if view_name:
        params["view"] = view_name
    if limit:
        params["maxRecords"] = limit
    if since_hours:
        cutoff = (datetime.now(timezone.utc) - timedelta(hours=since_hours)).strftime("%Y-%m-%dT%H:%M:%SZ")
        params["filterByFormula"] = f"IS_AFTER(LAST_MODIFIED_TIME(), '{cutoff}')"
    # Newest-first sort by `Date Added` (E41g). Applies only to the list
    # path; the --record-id path above returns a single record by ID and
    # does not need (or accept) sort parameters.
    params["sort[0][field]"] = LIST_SORT_FIELD
    params["sort[0][direction]"] = sort_direction or LIST_SORT_DIRECTION

    url = f"{AIRTABLE_API_URL}/{base_id}/{table_name}"
    while True:
        query = urlencode(params)
        full_url = f"{url}?{query}" if query else url
        resp = requests.get(full_url, headers=headers, timeout=60)
        resp.raise_for_status()
        data = resp.json()
        for record in data.get("records", []):
            yield record
        offset = data.get("offset")
        if not offset:
            break
        params["offset"] = offset


def _ingest_from(records, schema, *, dry_run, allow_no_status_gate, max_created, counters,
                 gate=None, verifier=None):
    """Process a record iterator, updating `counters` in place.

    `counters` carries {seen, created, skipped, invalid}. Returns True when the
    `max_created` cap is reached (the caller should stop). This is the exact
    per-record logic the recent-window pass and the oldest-backlog top-up share,
    so both classify and write identically.
    """
    for record in records:
        counters["seen"] += 1
        record_id = record.get("id", "unknown")
        payload = _record_to_payload(record)
        errors, warnings = _validate_payload(payload, schema)

        if errors:
            print(f"[INVALID] {record_id}: {'; '.join(errors)} "
                  f"(populated fields: {_populated_field_names(record)})", file=sys.stderr)
            counters["invalid"] += 1
            continue

        # Presence BEFORE eligibility: a record the archive already holds is skipped
        # without paying for a receipt lookup, so the full-view backfill scan costs
        # one sitemap read plus one page per genuinely missing candidate.
        if _already_present(payload):
            folder = _build_folder_name(payload["published_date"], payload["slug"])
            print(f"[SKIP] {record_id}: folder '{folder}' already exists or title duplicate")
            counters["skipped"] += 1
            continue

        elig = eligibility(payload, record, allow_no_status_gate=allow_no_status_gate,
                           gate=gate, verifier=verifier)
        if not elig.admitted:
            print(f"[SKIP] {record_id}: {elig.reason}", file=sys.stderr)
            counters["skipped"] += 1
            classes = counters.setdefault("classes", {})
            classes[elig.klass] = classes.get(elig.klass, 0) + 1
            continue

        # After eligibility, and by rule name only: this log is public, and a record
        # may hold text that is not published yet.
        refused = new_article_rules.kinds(new_article_rules.problems(payload))
        if refused:
            print(f"[REFUSED] {record_id}: {'; '.join(refused)}. "
                  f"See tools/new_article_rules.py", file=sys.stderr)
            counters["invalid"] += 1
            continue

        folder, was_created = _write_article(payload, record_id, dry_run, receipt=elig.receipt)
        if was_created:
            action = "[CREATE]" if not dry_run else "[WOULD CREATE]"
            print(f"{action} {folder}")
            counters["created"] += 1
            if max_created is not None and counters["created"] >= max_created:
                print(f"[stop] reached --max-created={max_created}")
                return True
        else:
            print(f"[SKIP] {record_id}: folder '{folder}' already exists or title duplicate")
            counters["skipped"] += 1
    return False


def main(argv=None):
    parser = argparse.ArgumentParser(description="Ingest articles from Airtable")
    parser.add_argument("--dry-run", action="store_true",
                        help="Run in dry-run mode (default)")
    parser.add_argument("--write", action="store_true",
                        help="Write new article folders (default is dry-run)")
    parser.add_argument("--since-hours", type=int, default=72,
                        help="Only fetch records modified in the last N hours")
    parser.add_argument("--record-id",
                        help="Fetch a single Airtable record by ID")
    parser.add_argument("--limit", type=int,
                        help="Limit total records fetched (for testing)")
    parser.add_argument("--max-created", type=int,
                        help=("Stop after creating N article folders. Production "
                              "safety bound for the daily cron — limits the blast "
                              "radius of an unexpectedly large Airtable backlog. "
                              "Skips, invalids, and folder/title dedupes do NOT "
                              "count toward this cap; only successful creates do."))
    parser.add_argument("--allow-no-status-gate", action="store_true",
                        help="Allow ingestion when no Status field is present")
    parser.add_argument("--backfill-oldest", action="store_true",
                        help=("Recurrence prevention: after the recent-window pass, "
                              "fill any UNUSED daily capacity (up to --max-created) "
                              "from the OLDEST valid Posted records missing from the "
                              "archive, so a Posted record can never age out of the "
                              "72h window permanently. Requires --max-created; no-op "
                              "without it. Recent-window records keep priority."))
    parser.add_argument("--backfill-scan-limit", type=int, default=None,
                        help=("Optional raw-row cap on the backlog top-up scan. "
                              "DEFAULT: unset = scan the full view oldest-first. The "
                              "aged-out missing records are NOT the oldest by Date "
                              "Added (many long-present records precede them), and the "
                              "top-up stops once it has CREATED --max-created articles, "
                              "so a full scan reaches the missing records while the cap "
                              "still bounds work. A positive value is for testing only "
                              "and can leave backlog unreached if present records fill "
                              "the capped slice."))
    args = parser.parse_args(argv)

    if args.dry_run and args.write:
        parser.error("--dry-run and --write are mutually exclusive")

    dry_run = not args.write
    schema = _load_schema()

    pat = _env_required("AIRTABLE_PAT")
    base_id = own_base_id()
    table_name = _env_required("AIRTABLE_TABLE_NAME")
    view_name = os.environ.get("AIRTABLE_VIEW_NAME", "").strip() or None

    counters = {"seen": 0, "created": 0, "skipped": 0, "invalid": 0}
    gate = eligibility_gate()
    verifier = build_receipt_verifier() if gate == GATE_RECEIPT else None
    print(f"[gate] archive eligibility gate: {gate}")
    print(_own_source_line(base_id, table_name))

    try:
        if table_name != OWN_TABLE_ID:
            own = _names_own_table(pat, base_id, table_name)
            print(f"[source] setting is the name of our own table: {'yes' if own else 'no'}", flush=True)
            if not own:
                raise SystemExit("AIRTABLE_TABLE_NAME is not the archive's own article table; nothing was imported")

        recent = _fetch_records(pat, base_id, table_name, view_name,
                                args.since_hours, args.record_id, args.limit)
        cap_reached = _ingest_from(
            recent, schema, dry_run=dry_run,
            allow_no_status_gate=args.allow_no_status_gate,
            max_created=args.max_created, counters=counters,
            gate=gate, verifier=verifier,
        )

        # Recurrence prevention (E41): after the recent-window pass, fill any
        # UNUSED daily capacity from the OLDEST valid Posted backlog, so a
        # Posted record that aged out of the 72h window is not missed forever.
        # Recent-window records above keep priority. The scan pages oldest-first
        # and the idempotent writer SKIPS already-present records; because
        # skips do not consume the cap, the scan keeps paging PAST long-present
        # records until it CREATES --max-created genuinely-missing ones (or the
        # view is exhausted). This is why the default scan is the full view: the
        # aged-out records are not the oldest by Date Added, so a small raw cap
        # could stop before ever reaching them. Guarded: requires the
        # --max-created bound, is off unless requested, and is skipped on the
        # single-record (--record-id) path.
        if (args.backfill_oldest and not cap_reached
                and args.max_created is not None and args.record_id is None):
            remaining = args.max_created - counters["created"]
            scope = args.backfill_scan_limit if args.backfill_scan_limit else "full view"
            print(f"[backfill] recent window created {counters['created']}; "
                  f"topping up oldest backlog (up to {remaining} more, scan: {scope})")
            oldest = _fetch_records(pat, base_id, table_name, view_name,
                                    since_hours=None, record_id=None,
                                    limit=args.backfill_scan_limit,
                                    sort_direction="asc")
            _ingest_from(
                oldest, schema, dry_run=dry_run,
                allow_no_status_gate=args.allow_no_status_gate,
                max_created=args.max_created, counters=counters,
                gate=gate, verifier=verifier,
            )

    except requests.HTTPError as e:
        print(f"[ERROR] Airtable API failed: {e.response.status_code} {e.response.reason}", file=sys.stderr)
        try:
            body = e.response.json()
            print(f"  {body}", file=sys.stderr)
        except Exception:
            pass
        return 1
    except requests.RequestException as e:
        print(f"[ERROR] Network failure: {e}", file=sys.stderr)
        return 1

    mode = "(dry-run)" if dry_run else ""
    print(f"\nIngested {counters['created']} article(s) {mode}")
    print(f"Skipped {counters['skipped']} record(s)")
    print(f"Invalid {counters['invalid']} record(s)")
    print(f"Total seen {counters['seen']} record(s)")
    _write_summary(seen=counters["seen"], created=counters["created"],
                   skipped=counters["skipped"], invalid=counters["invalid"], dry_run=dry_run)
    return 0


def _write_summary(*, seen, created, skipped, invalid, dry_run):
    """Emit ingest-summary.json so the workflow can gate on `created`.

    The workflow's "Read ingest summary" step parses `created` from this
    file and skips the rebuild → PR → auto-merge tail when it equals 0.
    Without the gate, every cron tick (even ones that ingested zero
    records) would touch date-stamped generated artifacts and open a
    noise PR — incident #169 demonstrated this in production.
    """
    payload = {
        "seen": int(seen),
        "created": int(created),
        "skipped": int(skipped),
        "invalid": int(invalid),
        "dry_run": bool(dry_run),
    }
    SUMMARY_PATH.write_text(json.dumps(payload, indent=2) + "\n", encoding="utf-8")


if __name__ == "__main__":
    sys.exit(main())
