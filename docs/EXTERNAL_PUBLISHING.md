# External Publishing

This document describes the generic external content-push path (Flow B) for adding articles to the archive from external publishing platforms.

## Overview

External platforms can push new articles to this repository via GitHub's `repository_dispatch` event. The payload is validated, files are written, artifacts are rebuilt, and a pull request is opened for owner review. **No direct push to `main` ever occurs.**

## Relationship to other ingestion paths

| Path | Trigger | Scope |
|---|---|---|
| **E18 Flow B** (this doc) | Generic `repository_dispatch` with `new-article` type | Any external platform that can POST to GitHub API with a full article payload |
| **E20a** | Airtable cron polling | Scheduled batch ingestion from Airtable (safety net) |
| **E20b** | Airtable automation → `repository_dispatch` with `airtable-record-updated` type | Single-record push from Airtable (fast path). Reuses E20a's fetch/validate/PR logic; does **not** accept a full payload here. |
| **Manual PR** | Human contributor | Direct Git-based contribution |

### E18 vs E20b: when to use which dispatch path

| | E18 (`new-article`) | E20b (`airtable-record-updated`) |
|---|---|---|
| **Payload** | Full article JSON (`title`, `slug`, `article_markdown`, etc.) | Single `record_id` string |
| **Sender** | Any external platform (Radar, Hashnode, custom CMS) | Airtable automation only |
| **Recipient workflow** | `.github/workflows/ingest-article.yml` | `.github/workflows/ingest-airtable-dispatch.yml` |
| **Validation** | Schema validation against `tools/article_schema.json` | Fetch from Airtable, then schema validation |
| **Use case** | Platforms that already have the full article and want to push it | Airtable is the source of truth; trigger ingestion on row change |

Do not send full article payloads to the E20b endpoint, and do not send bare record IDs to the E18 endpoint. They are separate plumbing for separate sources.

## Payload schema

Articles must conform to `tools/article_schema.json`:

```json
{
  "title": "string (required)",
  "slug": "string, lowercase alphanumeric with hyphens (required)",
  "published_date": "YYYY-MM-DD (required)",
  "canonical_url": "URI (required)",
  "article_markdown": "string (required)",
  "author": "string (default: Dr. Hernani Costa)",
  "author_url": "URI (default: https://drhernanicosta.com)",
  "company": "string (default: First AI Movers)",
  "company_url": "URI (default: https://firstaimovers.com)",
  "tags": ["array", "of", "strings"],
  "funnel_stage": "top | middle | bottom",
  "first_ai_movers_services": ["array", "of", "strings"],
  "status": "published | ready | approved",
  "word_count": 1234,
  "read_time_minutes": 5,
  "license": "CC BY 4.0",
  "pictures_checked": "YYYY-MM-DD",
  "independent_reader": "model, maker, date, GO",
  "sources_checked": [
    {
      "statement": "the exact words of the article",
      "source": "https://the-page-that-carries-it",
      "read": "YYYY-MM-DD",
      "checked_by": "who compared both, never the writer"
    }
  ]
}
```

See [`tools/article_schema.json`](../tools/article_schema.json) for the authoritative schema.

## Rules for new articles

An article published on or after 1 January 2027 is refused when:

1. a percentage or an amount of money has no outside link in the same paragraph, list or table. The same number with a link elsewhere in the article is enough. Call your own example what it is ("assume", "hypothetical");
2. a price has no date (month and year) in the same paragraph, list or table;
3. it has a partner link, but no line at the top that says "partner link" or "affiliate link";
4. it has pictures, but no `pictures_checked`: the date on which a person looked at each picture for adverts and private data;
5. it sets Claude or Anthropic next to a competitor in its title, address or headings, but has no `independent_reader`: a reader of another model family, with GO;
6. it has no `sources_checked`: the list of its statements on law, price, product function, security and health. The list may be empty when a reader found no such statement. Each entry needs its four parts, the words must stand in the article, the source must be an outside page (for "our price", our own page counts), and it must have been read in the 14 days before publication. The list is public, so `checked_by` names a role and never a private name.

Rule 6 does not apply yet to articles whose canonical address is on `radar.firstaimovers.com`, because the publisher there cannot write the list so far.

In Airtable, the list is JSON in a text field named `Sources Checked`.

The rules are in [`tools/new_article_rules.py`](../tools/new_article_rules.py). Both intake tools use them, and the test suite applies them to every article in `articles/`, so an article added by hand is held to them too. To see each passage before you send an article:

```bash
python3 tools/new_article_rules.py --payload-file my-payload.json
```

A tool sees that a link is there. It does not see that the page opens or says the same as the article: a reader still compares them.

## Example `repository_dispatch` call

```bash
curl -X POST \
  -H "Authorization: token <sender-pat>" \
  -H "Accept: application/vnd.github+json" \
  -H "X-GitHub-Api-Version: 2022-11-28" \
  https://api.github.com/repos/First-AI-Movers/articles/dispatches \
  -d '{
    "event_type": "new-article",
    "client_payload": {
      "title": "Example Article Title",
      "slug": "example-article-title",
      "published_date": "2026-04-28",
      "canonical_url": "https://firstaimovers.com/example-article",
      "article_markdown": "# Example\n\nThis is the article body.",
      "tags": ["AI strategy", "European SME"],
      "funnel_stage": "top"
    }
  }'
```

## Sender token requirements

The sender needs a **fine-grained personal access token** or **GitHub App token** with:

- Repository access: `First-AI-Movers/articles` only
- Permissions:
  - `contents:read` — to verify the repo
  - `actions:write` — to trigger `repository_dispatch`

Do **not** use a classic PAT with broad `repo` scope if you can avoid it.

## Recipient workflow behavior

`.github/workflows/ingest-article.yml` handles the dispatch:

1. Receives `repository_dispatch` event type `new-article`.
2. Writes `client_payload` to a temporary JSON file.
3. Runs `tools/ingest_article.py --payload-file <file> --write`.
4. Runs `tools/normalize_tags.py`.
5. Runs `tools/rebuild_local.py`.
6. Runs `tools/check_duplicate_titles.py`.
7. Runs `python3 -m pytest tools/tests -v`.
8. Opens a PR via `peter-evans/create-pull-request`.

The PR title includes the article slug. The PR body includes:
- Source: `repository_dispatch`
- Validation summary
- A reminder not to merge until CI is green and the diff is reviewed

## Review and merge process

1. Owner receives the automated PR.
2. Review the diff (article text, metadata, generated artifacts).
3. Verify CI passes.
4. Merge if acceptable.

## Rollback

If an incorrect article is ingested:

1. Close the PR without merging — no files are changed.
2. If already merged, open a **new** PR that removes the article folder. Article text is immutable, but accidental folders can be removed before they are indexed by search engines.

## Security notes

- **No secrets in payload.** Never pass `AIRTABLE_PAT`, `GITHUB_TOKEN`, or other secrets inside `client_payload`.
- **Secrets live in GitHub Encrypted Secrets only.**
- **Ingestion PRs are opened with a short-lived App token, so CI does run on them.** `ingest-article.yml` mints an installation token in-run from the `Articles Automation` App (~1 h lifetime) and passes it to the PR-creating step. This matters because a PR opened with the default `GITHUB_TOKEN` does *not* trigger downstream workflows, so it would reach the required `aeos-merge-judge` gate with no CI evidence. **Do not provision a long-lived PAT for this** — the former `ARTICLE_INGESTION_PR_TOKEN` is retired and is read by no workflow; adding one back would put an elevated standing credential in the repository for no effect.
- **Validation happens before PR creation.** Invalid payloads are rejected without creating files.

## Local testing

Test the ingester locally with the fixture payload:

```bash
python3 tools/ingest_article.py \
  --payload-file tools/fixtures/external_article_payload.json \
  --dry-run
```

To test with a custom payload:

```bash
python3 tools/ingest_article.py \
  --payload-file my-payload.json \
  --dry-run
```

Use `--write` only when you intend to create files.
