# Architecture

This document describes the system architecture of the First AI Movers article archive.

## Overview

The archive is a static-site generator built in Python. Articles are stored as Markdown + JSON metadata in `articles/YYYY-MM-DD-slug/`. A build pipeline normalizes tags, rebuilds derived artifacts (index, sitemap, feeds, LLM corpus), renders HTML via Jinja2, and deploys to GitHub Pages.

## Dataflow

```mermaid
flowchart TD
    subgraph Ingestion
        A[Make.com webhook] --> B[articles/ folder]
        C[Airtable cron E20a] --> D[ingest_airtable.py]
        D --> B
        E[External dispatch E18] --> F[ingest_article.py]
        F --> B
    end

    subgraph Build
        B --> G[normalize_tags.py]
        G --> H[rebuild_local.py]
        H --> I[index.json sitemap.xml feed.xml llms.txt]
        H --> J[site/ HTML]
    end

    subgraph Deploy
        J --> K[GitHub Pages]
        I --> K
    end

    subgraph Testing
        L[pytest unit tests] --> H
        M[Playwright E2E] --> J
    end
```

## Ingestion Flows

### Flow A — Make.com (legacy, still active)
Make.com receives a Beehiiv webhook, pushes article Markdown + metadata to this repository via GitHub API. Commits land on `main` and trigger `build-and-deploy.yml`.

### Flow B — External `repository_dispatch` (E18)
External systems POST to `repos/{owner}/{repo}/dispatches` with `event_type: new-article`. `.github/workflows/ingest-article.yml` validates the payload, runs `ingest_article.py`, normalizes tags, rebuilds, runs tests, and opens a PR. Never pushes directly to `main`.

### Flow C — Airtable cron (E20a, dry-run validated)
`.github/workflows/ingest-airtable.yml` runs daily at 06:17 UTC. `ingest_airtable.py` fetches records modified in the last 72 h, validates against `article_schema.json`, and opens a PR. Write mode is disabled pending a controlled single-record write test.

## Build Pipeline

### Tag normalization (`normalize_tags.py`)
Maps raw article `tags` to canonical `topics` using `tools/topic_mapping.json`. Also cleans string fields (title, slug, canonical_url, folder). Runs before every rebuild.

### Rebuild (`rebuild_local.py`)
The main orchestrator:
1. Scans `articles/*/metadata.json` to build `index.json`
2. Patches `README.md` and `llms.txt` with current stats
3. Generates `sitemap.xml`, `feed.xml`, `feed.json`
4. Generates `llms-full.txt` and `llms-recent.txt` (LLM corpus)
5. Renders the entire static site into `site/` using Jinja2 templates
6. Copies raw data mirrors into `site/` (index.json, feed.xml, etc.)

### Site generation
Jinja2 templates in `templates/`:
- `home.html.j2` — homepage with latest articles
- `topic.html.j2` — per-topic hub pages (≥5 articles)
- `topics_index.html.j2` — topics directory
- `article.html.j2` — per-article page with TOC, reading time, related articles
- `about.html.j2` — about page
- `base.html.j2` — shared layout (dark mode, nav, search)

Static assets in `static/` are copied verbatim.

### Machine view (per-article Markdown)
The same loop that renders each English article page writes `site/articles/<slug>/index.md`
(`tools/machine_view.py`). It is a build output under `site/`, so nothing extra is committed,
and GitHub Pages serves it as `text/markdown; charset=utf-8`.

- **Source:** `article.md` and `metadata.json` only. The front matter is an explicit
  allow-list (`machine_view.ALLOWED_KEYS`); the Airtable record id, `publication_receipt`
  and every other internal field stay out by construction.
- **Body:** the `article.md` body, unchanged, followed only by the published corrections and
  the in-archive references when the HTML page shows them.
- **Authority:** `canonical_url` is the off-site original and stays authoritative; the archive
  HTML page is `noindex` and canonicalises there. The sidecar states both and its own URL.
- **Discovery:** each page carries `<link rel="alternate" type="text/markdown">` and an
  "Open .md" link; `index.json` entries carry `archive_url` and `markdown_url`; `llms-index.txt`
  rows carry a `Markdown:` line; `llms.txt` describes the URL pattern. The sitemap lists no
  article page and no `.md` file.
- **`dateModified` is real or absent.** Its only sources are the newest published erratum date
  and an optional `updated_date` (`YYYY-MM-DD`) in `metadata.json`. Never a git or build date.
- **Public text:** every public representation reads the source through
  `rebuild_local._read_public_article`, which removes third-party pre-signed URLs (the Beehiiv
  audio embed) so the page, sidecar, feeds and llms corpus agree and none republishes one.
- **Topic hubs:** the build also writes `site/topics/index.md` and one
  `site/topics/<slug>/index.md` per hub page (`machine_view.build_topic_sidecar`): the topic's
  introduction and every article in it, each with its archive page, its Markdown sidecar and
  its canonical original. Each hub page links its sidecar with `rel="alternate"`, and `llms.txt`
  names `/topics/index.md` as the entry point, so the archive can be walked by subject in
  Markdown alone. The front matter is a fixed list of public fields, built from the index.
- **Translated pages:** each published translation gets `site/<lang>/articles/<slug>/index.md`
  (`machine_view.build_translation_sidecar`) and the same Human/Machine control. The translated
  page is its own canonical, so the sidecar's `canonical_url` and `archive_url` name it and
  `language` is the translation's; `translation_of` gives the English original,
  `original_markdown_url` its Markdown, and `ai_translated: true` repeats the notice shown on
  machine-translated pages. A translated page never links the English sidecar as its own.

## CI/CD Workflows

| Workflow | Trigger | Purpose |
|---|---|---|
| `tests.yml` | PR, push to `main` | Python unit + integration tests |
| `e2e.yml` | PR, push to `main`, nightly | Playwright browser tests |
| `build-and-deploy.yml` | Push to `main` touching content/tools/templates | Normalize, rebuild, commit artifacts, deploy to Pages |
| `gitleaks.yml` | PR, push to `main` | Secret scanning |
| `ingest-airtable.yml` | Schedule (daily), `workflow_dispatch` | Airtable cron ingestion (dry-run) |
| `ingest-article.yml` | `repository_dispatch`, `workflow_dispatch` | External article ingestion |

## Testing Layers

### Unit / integration tests (`tools/tests/`)
303 tests covering ingestion, validation, tag normalization, sitemap generation, feed generation, LLM corpus, search, SEO metadata, governance, and E2E contract tests. 13 optional `TestAddTldr` tests require `openai` and `python-dotenv`.

### E2E tests (`tests-e2e/`)
32 Playwright browser tests running against the built `site/` served by a local static server. Covers home, topics, article pages, search, feeds/sitemap, and accessibility semantics.

## Directory Structure

```
articles/
  YYYY-MM-DD-slug/
    article.md          # Full article text
    metadata.json       # Structured metadata
tools/
  rebuild_local.py      # Main build orchestrator
  normalize_tags.py     # Tag → topic normalization
  ingest_airtable.py    # Airtable ingestion (E20a)
  ingest_article.py     # External payload ingestion (E18)
  check_duplicate_titles.py
  submit_indexnow.py    # SEO ping
  scrub_presigned_urls.py
  tests/                # Pytest suite
templates/
  *.html.j2             # Jinja2 templates
static/
  style.css             # Custom CSS
  search.js             # Client-side search
  sitemap.xsl           # Styled sitemap
docs/
  ARCHITECTURE.md       # This file
  OPERATIONS.md         # Runbooks
  CHANGELOG.md          # Release history
  EXTERNAL_PUBLISHING.md
  BRANCH_PROTECTION.md
  airtable-ingestion.md
  search-visibility-monitoring.md
site/                   # Generated static site (gitignored)
```

## Key Design Decisions

- **Static site, not SSR:** Every page is pre-rendered HTML. No runtime server needed.
- **Markdown + JSON, not a database:** Articles are plain files. Git is the version history.
- **Jinja2, not a JS framework:** Simple, fast, no build-time JS dependencies.
- **Dual license:** Article content is CC BY 4.0; code/tooling is Apache-2.0.
- **Never push directly to `main` from automation:** All ingestion flows open PRs for human review.
