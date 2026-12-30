# Airtable Ingestion

This document describes the Airtable-to-archive ingestion pipeline (E20a and E20b).

## Purpose

Replace the Make.com-based article ingestion with a native GitHub Actions workflow that:

1. Fetches approved article records from Airtable.
2. Validates them against `tools/article_schema.json`.
3. Writes new `articles/<folder>/{article.md, metadata.json}`.
4. Normalizes tags, rebuilds derived artifacts, and opens a PR.

## Validated dry-run state

| Run | Result |
|---|---|
| **Run ID** | `25062480810` |
| **Total seen** | 67 records |
| **Skipped** | 67 (already exist in archive) |
| **Invalid** | 0 |
| **Would create** | 0 |

The dry-run scaffold is validated. Field mapping, date normalization, slug derivation, and deduplication all work correctly. **Write mode remains disabled** pending a controlled single-record write test.

## Required secrets

Configure these in the repository Settings → Secrets and variables → Actions:

| Secret | Description |
|---|---|
| `AIRTABLE_PAT` | Airtable Personal Access Token with read access to the base |
| `AIRTABLE_BASE_ID` | Airtable base ID. The import, the dispatch, the weekly audit and the backlog recovery refuse any base but the archive's own (`OWN_BASE_ID` in `tools/ingest_airtable.py`) |
| `AIRTABLE_TABLE_NAME` | Table name or ID. The import and the dispatch stop when it is not the archive's own table (`OWN_TABLE_ID` in `tools/ingest_airtable.py`) |
| `AIRTABLE_VIEW_NAME` | *(Optional)* View name or ID to filter records |

## Airtable field mapping

The ingestion script maps Airtable fields to article payload fields via `AIRTABLE_FIELD_MAP` in `tools/ingest_airtable.py`:

| Airtable field (default) | Article payload key | Required |
|---|---|---|
| `Title` | `title` | ✅ |
| `slug` | `slug` | ✅ (falls back to `GUID` if missing) |
| `Pub Date` | `published_date` | ✅ |
| `GUID` | `canonical_url` | ✅ |
| `Link` | — | ❌ ignored (image/Beehiiv assets) |
| `Content HTML` | `article_markdown` | ✅ |
| `Author` | `author` | ❌ (default: Dr. Hernani Costa) |
| `Author URL` | `author_url` | ❌ |
| `Company` | `company` | ❌ |
| `Company URL` | `company_url` | ❌ |
| `tags` | `tags` | ❌ |
| `Funnel Stage` | `funnel_stage` | ❌ |
| `First AI Movers Services` | `first_ai_movers_services` | ❌ |
| `Status` | `status` | ❌ (strongly recommended) |
| `Word Count` | `word_count` | ❌ |
| `Read Time` | `read_time_minutes` | ❌ |
| `License` | `license` | ❌ |

If your Airtable base uses different field names, edit `AIRTABLE_FIELD_MAP` in `tools/ingest_airtable.py`.

## Duplicate detection

Two-layer defense, in order of evaluation per record:

1. **Folder collision** — `articles/<YYYY-MM-DD>-<slug>/` already exists.
2. **Title duplicate** — any existing `metadata.json.title` matches after
   `_normalize_title()`. Normalization (driven by E41e issue #156):
   - Unicode NFKC.
   - Em/en/minus/horizontal-bar/non-breaking-hyphen → ASCII hyphen.
   - Curly single/double quotes → ASCII apostrophe / double-quote.
   - Whitespace runs → single space; non-breaking space → regular.
   - `casefold()`.
3. **Canonical URL duplicate** — any existing `metadata.json.canonical_url`
   matches after `_normalize_canonical_url()`. Normalization:
   - Strip whitespace, drop trailing slash, lowercase scheme + host.
   - Path/query/fragment preserved case-sensitively.

Any of the three returning True ⇒ the record is silently skipped (no PR,
no incident — idempotent dedupe).

The standalone `tools/check_duplicate_titles.py` and the
`test_no_duplicate_titles_in_index` test stay on simpler `.lower()`
comparison to avoid breaking on a small set of legacy smart-quote pairs
that predate the strict gate; cleanup of those is tracked separately.

## Eligibility gate

Which records the archive admits is selected by the repository variable
`ARCHIVE_ELIGIBILITY_GATE`, passed to the ingestion, reconciliation and backlog
recovery workflows and read by one shared function (`ingest_airtable.eligibility`),
so the three tools never disagree about a record:

- `status` (default, and the rollback position) — the status gate described below.
- `receipt` — a record is admitted only on a **verified publication receipt**
  (`tools/publication_receipt.py`): a Hashnode post id embedded on the publication
  page, resolved through the public sitemap, or — when the row has no Hashnode
  receipt or its publication URL cannot be resolved — a first-party source page
  that declares itself canonical. `FAIM Status` becomes advisory. Rows whose receipt
  could not be read (`401`/`403`/`429`, `5xx`, timeouts) are `receipt_unverifiable`
  and retried next run; an admitted article records its receipt as
  `publication_receipt` in `metadata.json`. Presence is checked first: an archived
  article is never re-judged. Decision record:
  [`docs/decisions/archive-eligibility-by-verified-publication-receipt.md`](decisions/archive-eligibility-by-verified-publication-receipt.md).

The gate is switched to `receipt` only after the read-only reconciliation delta in
that record's Validation section has been produced (#423). Any other value is a
configuration error and the tool exits.

## Status gate

Under `ARCHIVE_ELIGIBILITY_GATE=status`, only records with `FAIM Status = Posted`
are ingested.

`Posted` means the article is already live in the upstream publishing system
(Hashnode/Beehiiv/Medium/etc.) and its canonical URL resolves. Mirroring it
into the archive is therefore safe.

`Ready` means the article is prepared for upstream publication but has NOT
yet been posted. The canonical URL may not yet resolve and post-publication
edits may still occur, so `Ready` records must NOT be archived.

Records with any other `FAIM Status` value (e.g. `Draft`, `Failed`, blank)
are skipped.

If a record is missing `FAIM Status` entirely:
- Dry-run allows missing status for discovery (passes `--allow-no-status-gate`).
- Write mode requires `--allow-no-status-gate` to be set explicitly.

If a record is missing `slug` but has `GUID`:
- The ingestion script derives the slug from the last path segment of `GUID`.
- If `slug` is present in Airtable, it is used directly and never overridden.

## Workflow

`.github/workflows/ingest-airtable.yml` runs:

- **Trigger:** `workflow_dispatch` (manual) or scheduled cron (`17 6 * * *`)
- **Default mode:** `INGEST_DRY_RUN=1` (reports candidates, writes nothing)
- **Write mode:** Set repository variable `INGEST_DRY_RUN=0` to enable PR creation
- **Batch caps (E41e):**
  - `INGEST_MAX_RECORDS` (default `20`) — pages this many records from
    Airtable per run.
  - `INGEST_MAX_CREATED` (default `5`) — caps successful folder creations
    per run. Skips and dedupes do not consume the budget.
  - Both can be tuned with `gh variable set NAME --body N`.
- **List-fetch sort (E41g, issue #164):** the list path passes
  `sort[0][field]=Date Added&sort[0][direction]=desc` so newly-added
  Posted records always sort above older re-saved records inside the
  `INGEST_MAX_RECORDS` scan window. Without this sort the cron consumed
  its entire 20-record budget on the lexically-oldest record IDs (which
  are by construction the oldest already-archived records). The
  `--since-hours 72` filter on `LAST_MODIFIED_TIME()` is unchanged; the
  sort applies only within the filtered set. Why `Date Added` and not
  `LAST_MODIFIED_TIME` or `Pub Date`: archive ingestion cares about
  records *entering* Airtable, not later edits or upstream publication
  dates that may drift. The `--record-id` dispatch path is unaffected
  (no sort).
- **Incident logging:** A final workflow step opens a GitHub issue if any
  prior step in a write-mode run fails. Title format:
  `E41 cron ingestion incident: workflow run <id> failed`. Skipped on
  dry-run and on success. No secret values are recorded. Deduplicated:
  while an incident with that title prefix is open, each further failed
  run is appended to it as a comment rather than filed as a new issue; a
  successful scheduled run closes it.
- **No-content suppression (E41h):** `tools/ingest_airtable.py` writes
  `ingest-summary.json` at the repo root with the run's
  `seen/created/skipped/invalid` counts. The workflow's
  `Read ingest summary` step parses `created` and exposes it as a step
  output. The rebuild, PR-create, and auto-merge steps are gated on
  `steps.ingest_summary.outputs.created != '0'`. When `created == 0`,
  no generated artifacts are touched, no PR is opened, no auto-merge
  fires — the workflow still completes successfully. This eliminates
  the daily noise PRs (incident: PR #169, 5 generated-artifact files,
  zero article files) that occurred when no eligible Posted records
  existed for the day.
- **Auto-merge (E41f, default OFF):** when `AUTO_MERGE_INGESTION_PRS=1`
  is set as a repo variable AND `INGEST_DRY_RUN != '1'`, an additional
  step (`tools/auto_merge_ingestion_pr.py`) runs after the PR-create
  step. It verifies branch prefix (`ingest/airtable-`), exact PR title,
  the file allowlist, mergeability, and that every required CI check
  ended in `SUCCESS`. On pass it squash-merges the PR and deletes the
  branch. On any block it opens an `E41 auto-merge blocked: <reason>`
  issue rather than crashing the cron. That issue family has the same
  bounded lifecycle as the cron-incident family above, and owns it in
  Python because the workflow's cleanup step filters the
  `E41 cron ingestion incident:` prefix exactly and so cannot sweep it:
  while an incident for a given PR is open, each further blocked run is
  appended to it as a comment rather than filed as a new issue, and a run
  that finds the PR merged or closed closes the incident. Before that
  (#423), one block on PR #453 stood as five open issues (#454–#458). See
  [`docs/AUTONOMOUS_AIRTABLE_PUBLISHING_PLAN.md`](AUTONOMOUS_AIRTABLE_PUBLISHING_PLAN.md)
  for the full activation procedure.

### Dry-run (default)

```bash
# CI runs this automatically
python3 tools/ingest_airtable.py --dry-run --since-hours 72
```

### Local dry-run

```bash
AIRTABLE_PAT=patXXX AIRTABLE_BASE_ID=appXXX AIRTABLE_TABLE_NAME=Articles \
  python3 tools/ingest_airtable.py --dry-run --limit 5
```

### Local write (test only)

```bash
AIRTABLE_PAT=patXXX AIRTABLE_BASE_ID=appXXX AIRTABLE_TABLE_NAME=Articles \
  python3 tools/ingest_airtable.py --write --since-hours 72
```

## Push-based trigger (E20b)

E20b adds a **fast-path, sub-second trigger** that complements the E20a cron job. Instead of waiting for the next scheduled run, an Airtable automation fires on row create or update and dispatches a `repository_dispatch` event to this repository.

### E20a vs E20b

| Aspect | E20a (cron) | E20b (push) |
|---|---|---|
| **Trigger** | Scheduled cron (`17 6 * * *`) | Airtable automation on row create / update |
| **Latency** | Up to ~24 h (daily batch) | Seconds (sub-second dispatch) |
| **Scope** | All records modified in last 72 h | Single record by ID |
| **Role** | Safety net — catches missed or failed pushes | Fast path — immediate ingestion |
| **Workflow** | `.github/workflows/ingest-airtable.yml` | `.github/workflows/ingest-airtable-dispatch.yml` |

### How the push works

1. An Airtable automation watches for row creates or updates.
2. On change, it sends a `repository_dispatch` event to GitHub with:
   - `event_type`: `airtable-record-updated`
   - `client_payload.record_id`: the Airtable record ID (e.g. `recXXXXXXXXXXXXXX`)
3. `.github/workflows/ingest-airtable-dispatch.yml` receives the dispatch and runs:
   ```bash
   python3 tools/ingest_airtable.py --record-id <id>
   ```
4. The same validation, deduplication, tag normalization, rebuild, and PR steps from E20a run for that single record.

> **The Airtable automation sends only the record ID.** The workflow fetches the full record using the existing `AIRTABLE_PAT` secret. Do **not** put the Airtable PAT inside the Airtable automation.

### Dry-run gate still applies

E20b respects the same `INGEST_DRY_RUN` repository variable as E20a:

- If `INGEST_DRY_RUN` is unset or `1`, the dispatch workflow runs in dry-run mode even when triggered by Airtable.
- Set `INGEST_DRY_RUN=0` to enable write mode and PR creation.

This means you can safely wire up the Airtable automation while keeping write mode disabled.

### Manual testing via `workflow_dispatch`

Test the E20b workflow manually without touching Airtable:

1. Go to **Actions → Ingest Airtable dispatch (E20b) → Run workflow**.
2. Enter a record ID (e.g. `recXXXXXXXXXXXXXX`).
3. The workflow runs with the same dry-run/write logic as the cron job.

Local equivalent:

```bash
AIRTABLE_PAT=patXXX AIRTABLE_BASE_ID=appXXX AIRTABLE_TABLE_NAME=Articles \
  python3 tools/ingest_airtable.py --write --record-id recXXXXXXXXXXXXXX
```

### Rollback / disable E20b

- **Disable the Airtable automation** in Airtable → Automations to stop pushes without changing repository code.
- **Delete or disable** `.github/workflows/ingest-airtable-dispatch.yml` to stop processing dispatches.
- **Set `INGEST_DRY_RUN=1`** to revert both E20a and E20b to dry-run instantly.

## Cutover plan from Make.com

1. **Ship E20a** with `INGEST_DRY_RUN=1`.
2. **Run side-by-side** with Make.com for 1 week. Compare incoming articles.
3. **Flip to write mode** (`INGEST_DRY_RUN=0`) when dry-run output is clean.
4. **Observe 14 days.** Monitor PRs, failures, and duplicate titles.
5. **Delete Make.com scenario** when confident.

## Rollback / disable

- Set repository variable `INGEST_DRY_RUN=1` to revert both E20a and E20b to dry-run instantly.
- Delete `.github/workflows/ingest-airtable.yml` to stop cron ingestion (E20a).
- Delete `.github/workflows/ingest-airtable-dispatch.yml` to stop push ingestion (E20b).
- Revoke the Airtable PAT if needed.

## Failure visibility

When write mode is enabled and ingestion fails:
- The workflow run will show a red status.
- Check the Actions tab for the `Ingest articles from Airtable` (E20a) or `Ingest Airtable dispatch` (E20b) workflow.
- Errors include Airtable API failures, schema validation failures, and duplicate title blocks.

## Publisher coverage audit

The reconciliation compares the source base with the archive, so it cannot see a post
that was published without a source record, or one whose record lacks a required field
(the ingestion skips an incomplete record quietly). Both leave the archive behind the
publishers while every check stays green.

`tools/audit_publisher_coverage.py` asks the publishers instead. It reads the public
sitemaps of the Radar and newsletter sites, sets aside every post the archive already
holds (by canonical URL, slug or title), and reports posts published in the last 180
days that are still absent after a three-day grace period. Posts published on or after
2026-06-24 (`WINDOW_FLOOR`) stay in the report however old they get: a post leaves it
when it is archived, not when it ages.

```bash
python3 tools/audit_publisher_coverage.py          # report
python3 tools/audit_publisher_coverage.py --json
```

- It is read-only and needs no credential: public pages only, no write to the archive,
  the source base or a publisher.
- It never adds an article. A reported post needs a complete source record (the daily
  ingestion then archives it) or an editorial decision to leave it out.
- Editorial decisions are recorded in `tools/archive_exclusions.json`, each with a date and
  a reason: `posts` that stay out, `collections` whose linked posts all stay out, and
  `originals_not_returning` for archived articles whose original will not be restored; their pages then say so instead of linking to it. The
  report counts them as left out by decision and no longer lists them. The file only informs
  this report; it does not stop the ingestion from archiving a record.
- A sitemap or page that cannot be read is reported as unread, never counted as
  "nothing missing".
- It also reports the reverse case: an archived article whose canonical URL its publisher
  no longer lists and that now answers 404 or 410. That article's archive page is `noindex`
  and names the dead URL as canonical, so it cannot be found through search until the
  original is restored or redirected upstream. Canonical URLs in the archive are permanent
  and are not edited to follow a rename.
- With `--route-issue` (for CI) it keeps one issue, `Publisher coverage: the archive and its
  publishers disagree`, in step with the result: opened or refreshed while either list has
  an entry, closed once both are empty.
- `.github/workflows/publisher-coverage.yml` runs it every Monday at 05:43 UTC, after the
  reconciliation, and on manual dispatch. The run stays green when posts are missing: the
  issue is the signal.

## Security

- The Airtable PAT is stored as a GitHub Encrypted Secret — never committed.
- The workflow never logs the PAT or article body content.
- gitleaks is configured to scan for accidental secret commits.
