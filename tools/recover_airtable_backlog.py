#!/usr/bin/env python3
"""Bounded, deterministic recovery of the aged-out Airtable backlog.

Read-selects the OLDEST records the eligibility gate admits that are ABSENT
from the archive — the backlog the daily 72-hour cron window can never re-reach
(a record whose LAST_MODIFIED_TIME ages past 72h without a re-save drops out of
the `IS_AFTER(LAST_MODIFIED_TIME(), now-72h)` filter permanently; that window is
a fetch bound, never the admission fact) — and, with ``--apply``, writes their
article folders in bounded batches.

This tool NEVER writes to Airtable and NEVER opens a PR. It reuses
``ingest_airtable``'s exact field map / schema validation / status gate / article
writer and ``audit_airtable_reconciliation``'s archive index + classification, so
a record it recovers is byte-identical to one the daily ingestion path would have
created. A companion workflow rebuilds deterministic artifacts and opens the
batch PR; the operator/AI exact-head merges it.

Determinism & safety:
  * Batch is hard-capped at ``HARD_MAX_BATCH`` (5) creates — a larger
    ``--batch-size`` is a hard error, not a silent clamp.
  * Selection order is deterministic (oldest ``published_date`` first, record-id
    tiebreak), so an interrupted run resumes safely and the same backlog state
    always yields the same next batch.
  * ``ingest_airtable._write_article`` is idempotent (skips on existing folder /
    duplicate title / duplicate canonical URL), so re-running never double-writes.
  * Only schema-valid records the configured gate admits (status: Posted; receipt:
    a verified publication receipt, never inferred freshness) that are absent from
    the archive by record id, normalized canonical URL, AND normalized title are
    recoverable. Invalid / not-admitted / already-present records are excluded
    (and never mutated). Batch size is hard-capped at ``HARD_MAX_BATCH``.

Public-safety: stdout / summary emit value-safe COUNTS and already-public
identifiers only (record id and canonical URL are committed in every
metadata.json in this public repo; slug/folder derive from them). Article titles
and bodies are NEVER printed.

Environment (same as ingest_airtable):
    AIRTABLE_PAT, AIRTABLE_BASE_ID, AIRTABLE_TABLE_NAME, AIRTABLE_VIEW_NAME
    AIRTABLE_BASE_ID must name the archive's own base (OWN_BASE_ID); any other is refused.

Usage:
    python3 tools/recover_airtable_backlog.py                     # dry-run, batch of 5
    python3 tools/recover_airtable_backlog.py --batch-size 5 --apply
    python3 tools/recover_airtable_backlog.py --json --summary-file "$GITHUB_STEP_SUMMARY"
"""
from __future__ import annotations

import argparse
import json
import os
import sys
from pathlib import Path

# Reuse the exact ingestion + reconciliation contracts (field map, validation,
# status gate, canonical-URL normalization, writer, archive index) so a recovered
# record is classified and written identically to the real ingestion path.
sys.path.insert(0, str(Path(__file__).resolve().parent))
import ingest_airtable as ing  # noqa: E402
import audit_airtable_reconciliation as recon  # noqa: E402

HARD_MAX_BATCH = 5
#: The archive's own article base, the only one this tool opens
#: (docs/AUTONOMOUS_AIRTABLE_PUBLISHING_PLAN.md).
OWN_BASE_ID = "apphbuWvlyV6KM4Hr"


def own_base_id():
    """``AIRTABLE_BASE_ID`` when it names the archive's own base; any other value stops the run.

    The message never repeats the value.
    """
    if ing._env_required("AIRTABLE_BASE_ID") != OWN_BASE_ID:
        raise SystemExit("AIRTABLE_BASE_ID is not the archive's own article base; nothing was read")
    return OWN_BASE_ID


def find_recoverable(records, archive, schema, *, allow_no_status_gate=False, gate=None, verifier=None):
    """Return the deterministic oldest-first list of recoverable records.

    Each item is a dict with only public-safe identifiers plus the full payload
    (payload is consumed by the writer; it is never printed):
        {record_id, payload, published_date, slug, canonical_url}

    Classification mirrors ingest_airtable.main() / reconcile() through the SAME
    eligibility function (ingest_airtable.eligibility): a record is recoverable
    iff the configured gate admits it (status: Posted, or blank-status under
    allow_no_status_gate; receipt: a verified publication receipt), it passes
    schema validation, and it is ABSENT from the archive by both record id and
    normalized canonical URL. An admitted record carries its receipt to the writer.
    """
    gate = gate or ing.eligibility_gate()
    candidates = []
    for rec in records:
        rid = str(rec.get("id", "")).strip()
        payload = ing._record_to_payload(rec)
        errors, _ = ing._validate_payload(payload, schema)
        if errors:
            continue
        url = ing._normalize_canonical_url(payload.get("canonical_url", ""))
        title = ing._normalize_title(payload.get("title", ""))
        archive_titles = archive.get("titles", set())
        # Present (not recoverable) if the archive already has this content by
        # record id, normalized canonical URL, OR normalized title. The title
        # check mirrors _write_article's own dedup, so selection advances PAST
        # identity-drifted records that are already published — without it the
        # oldest-first slice can get stuck re-selecting records the idempotent
        # writer always skips (created=0 forever).
        present = ((rid and rid in archive["ids"])
                   or (url and url in archive["urls"])
                   or (title and title in archive_titles))
        if present:
            continue
        # Presence first, receipt second: only a genuinely missing record pays for
        # the page lookup (one sitemap per run, one page per candidate).
        elig = ing.eligibility(payload, rec, allow_no_status_gate=allow_no_status_gate,
                               gate=gate, verifier=verifier)
        if not elig.admitted:
            continue
        candidates.append(
            {
                "receipt": elig.receipt,
                "record_id": rid,
                "payload": payload,
                "published_date": payload.get("published_date", ""),
                "slug": payload.get("slug", ""),
                "canonical_url": payload.get("canonical_url", ""),
            }
        )
    # Deterministic oldest-first: published_date ascending, record-id tiebreak.
    candidates.sort(key=lambda c: (c["published_date"], c["record_id"]))
    return candidates


def select_batch(candidates, batch_size):
    """Slice the oldest ``batch_size`` candidates. Hard-fails on an over-cap size."""
    if batch_size < 1:
        raise ValueError("batch_size must be >= 1")
    if batch_size > HARD_MAX_BATCH:
        raise ValueError(
            f"batch_size {batch_size} exceeds hard maximum {HARD_MAX_BATCH}"
        )
    return candidates[:batch_size]


def apply_batch(selected, *, dry_run):
    """Write (or, in dry-run, would-write) each selected record's article folder.

    Returns a list of public-safe result dicts. Never writes Airtable.
    """
    results = []
    for item in selected:
        folder, created = ing._write_article(item["payload"], item["record_id"], dry_run,
                                             receipt=item.get("receipt"))
        results.append(
            {
                "record_id": item["record_id"],
                "slug": item["slug"],
                "published_date": item["published_date"],
                "canonical_url": item["canonical_url"],
                "folder": folder,
                "created": bool(created),
            }
        )
    return results


def _counts(records, candidates, selected, results, *, dry_run):
    created = sum(1 for r in results if r["created"])
    return {
        "fetched": len(records),
        "recoverable_backlog": len(candidates),
        "batch_selected": len(selected),
        "created": created,
        "skipped_existing": len(results) - created,
        "remaining_after_batch": max(0, len(candidates) - created),
        "dry_run": bool(dry_run),
    }


def _render_summary(counts) -> str:
    mode = "dry-run" if counts["dry_run"] else "apply"
    return (
        "## Airtable backlog recovery\n\n"
        f"- Mode: {mode}\n"
        f"- Airtable records fetched: {counts['fetched']}\n"
        f"- Recoverable backlog (admitted by the eligibility gate, missing): {counts['recoverable_backlog']}\n"
        f"- Batch selected: {counts['batch_selected']}\n"
        f"- **Created this batch: {counts['created']}**\n"
        f"- Skipped (already present): {counts['skipped_existing']}\n"
        f"- Remaining backlog after batch: {counts['remaining_after_batch']}\n"
    )


def main(argv=None):
    parser = argparse.ArgumentParser(
        description="Bounded, deterministic Airtable backlog recovery (never writes Airtable)."
    )
    parser.add_argument(
        "--batch-size", type=int, default=HARD_MAX_BATCH,
        help=f"Records to recover this run (1..{HARD_MAX_BATCH}; hard max {HARD_MAX_BATCH}).",
    )
    parser.add_argument(
        "--apply", action="store_true",
        help="Write article folders. Default is dry-run (selects and reports only).",
    )
    parser.add_argument(
        "--allow-no-status-gate", action="store_true",
        help="Treat blank-status records as eligible (mirrors ingest's flag).",
    )
    parser.add_argument(
        "--manifest-file",
        help="Write a detailed JSON manifest (public-safe identifiers) to this path.",
    )
    parser.add_argument(
        "--summary-file",
        help="Append a value-safe markdown summary (e.g. $GITHUB_STEP_SUMMARY).",
    )
    parser.add_argument("--json", action="store_true", help="Emit counts + selection as JSON.")
    args = parser.parse_args(argv)

    # Validate the cap BEFORE any network call so an over-cap request fails fast.
    try:
        _ = select_batch([], args.batch_size)
    except ValueError as e:
        parser.error(str(e))

    schema = ing._load_schema()
    pat = ing._env_required("AIRTABLE_PAT")
    base_id = own_base_id()
    table_name = ing._env_required("AIRTABLE_TABLE_NAME")
    view_name = os.environ.get("AIRTABLE_VIEW_NAME", "").strip() or None

    try:
        records = list(
            ing._fetch_records(
                pat, base_id, table_name, view_name,
                since_hours=None, record_id=None, limit=None,
            )
        )
    except Exception as e:  # noqa: BLE001 — surface type only; never a token-bearing message
        print(f"[ERROR] Airtable fetch failed: {type(e).__name__}", file=sys.stderr)
        return 1

    archive = recon.build_archive_index(ing.ARTICLES_DIR)
    gate = ing.eligibility_gate()
    verifier = ing.build_receipt_verifier() if gate == ing.GATE_RECEIPT else None
    print(f"[gate] archive eligibility gate: {gate}", file=sys.stderr)
    candidates = find_recoverable(
        records, archive, schema, allow_no_status_gate=args.allow_no_status_gate,
        gate=gate, verifier=verifier,
    )
    selected = select_batch(candidates, args.batch_size)
    results = apply_batch(selected, dry_run=not args.apply)
    counts = _counts(records, candidates, selected, results, dry_run=not args.apply)

    if args.json:
        print(json.dumps({"counts": counts, "selection": results}, indent=2, ensure_ascii=False))
    else:
        print(_render_summary(counts).replace("**", ""))
        for r in results:
            action = "[CREATED]" if r["created"] else "[SKIP-EXISTS]"
            if counts["dry_run"]:
                action = "[WOULD-CREATE]" if r["created"] else "[SKIP-EXISTS]"
            print(f"  {action} {r['folder']}  id={r['record_id']}")

    if args.manifest_file:
        try:
            Path(args.manifest_file).write_text(
                json.dumps({"counts": counts, "selection": results}, indent=2, ensure_ascii=False) + "\n",
                encoding="utf-8",
            )
        except OSError as e:
            print(f"[warn] could not write manifest file: {e}", file=sys.stderr)

    if args.summary_file:
        try:
            with open(args.summary_file, "a", encoding="utf-8") as fh:
                fh.write(_render_summary(counts))
        except OSError as e:
            print(f"[warn] could not write summary file: {e}", file=sys.stderr)

    return 0


if __name__ == "__main__":
    sys.exit(main())
