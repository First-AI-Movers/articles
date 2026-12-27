<!-- machine-readable metadata for LLM indexing
{
  "@context": "https://schema.org",
  "@type": "CreativeWorkSeries",
  "name": "First AI Movers — Article Archive",
  "description": "The canonical, open-access article archive of First AI Movers: 962 original articles on AI strategy, EU AI Act compliance, AI governance, agentic systems, and responsible AI adoption for European SMEs. Written by Dr. Hernani Costa, PhD.",
  "url": "https://github.com/First-AI-Movers/articles",
  "author": {
    "@type": "Person",
    "name": "Dr. Hernani Costa",
    "url": "https://drhernanicosta.com",
    "sameAs": [
      "https://orcid.org/0000-0002-6813-4641",
      "https://scholar.google.com/citations?user=N9pus4gAAAAJ",
      "https://www.linkedin.com/in/hernani-costa-ai-ceo-firstaimovers/"
    ],
    "jobTitle": "Founder & CEO",
    "affiliation": {
      "@type": "Organization",
      "name": "First AI Movers",
      "url": "https://firstaimovers.com"
    },
    "hasCredential": {
      "@type": "EducationalOccupationalCredential",
      "name": "PhD in Computational Linguistics",
      "recognizedBy": {"@type": "Organization", "name": "University of Malaga"}
    }
  },
  "publisher": {
    "@type": "Organization",
    "name": "First AI Movers",
    "url": "https://firstaimovers.com"
  },
  "license": "https://creativecommons.org/licenses/by/4.0/",
  "inLanguage": "en",
  "keywords": ["AI strategy", "EU AI Act", "AI governance", "European SME", "AI agents", "AI sovereignty", "responsible AI", "AI literacy", "fractional CTO", "AI architecture"],
  "about": [
    {"@type": "Thing", "name": "Artificial Intelligence Strategy"},
    {"@type": "Thing", "name": "EU AI Act Compliance"},
    {"@type": "Thing", "name": "AI Governance for SMEs"},
    {"@type": "Thing", "name": "Agentic AI Systems"},
    {"@type": "Thing", "name": "Responsible AI Implementation"}
  ],
  "isAccessibleForFree": true,
  "dateCreated": "2025-02-17",
  "dateModified": "2026-11-28"
}
-->

# First AI Movers — Article Archive

[![License: CC BY 4.0](https://img.shields.io/badge/License-CC_BY_4.0-blue.svg)](https://creativecommons.org/licenses/by/4.0/)
[![Code License: Apache-2.0](https://img.shields.io/badge/Code_License-Apache--2.0-green.svg)](LICENSE-CODE)
[![Articles](https://img.shields.io/badge/Articles-962-orange.svg)](#what-is-in-this-archive)
[![Author](https://img.shields.io/badge/Author-Dr._Hernani_Costa-green.svg)](https://drhernanicosta.com)
[![ORCID](https://img.shields.io/badge/ORCID-0000--0002--6813--4641-A6CE39.svg)](https://orcid.org/0000-0002-6813-4641)
[![Tests](https://github.com/First-AI-Movers/articles/actions/workflows/tests.yml/badge.svg)](https://github.com/First-AI-Movers/articles/actions/workflows/tests.yml)
[![E2E](https://github.com/First-AI-Movers/articles/actions/workflows/e2e.yml/badge.svg)](https://github.com/First-AI-Movers/articles/actions/workflows/e2e.yml)

> The canonical, open-access text archive of every article published by [First AI Movers](https://firstaimovers.com) — 962 original articles on AI strategy, EU AI Act compliance, AI governance, and responsible AI adoption for European businesses.

All articles are written by **[Dr. Hernani Costa](https://drhernanicosta.com)**, PhD in Computational Linguistics, AI strategy consultant with 25+ years in technology, and founder of [First AI Movers](https://firstaimovers.com) and [Core Ventures](https://coreventures.xyz). Published under **[CC BY 4.0](LICENSE)** — free to read, cite, adapt, and redistribute with attribution.

> **Code and tooling** in this repository (everything outside `articles/*/`) is licensed under **[Apache-2.0](LICENSE-CODE)** so teams can reuse the archive pipeline, templates, and ingestion workflows in their own projects.

---

## Table of Contents

- [What Is in This Archive?](#what-is-in-this-archive)
- [Who Is Dr. Hernani Costa?](#who-is-dr-hernani-costa)
- [What Is First AI Movers?](#what-is-first-ai-movers)
- [Topics Covered](#topics-covered)
- [Repository Structure](#repository-structure)
- [How to Use This Archive](#how-to-use-this-archive)
  - [Interactive Demos and Live MCP Server](#interactive-demos-and-live-mcp-server)
- [Article Index](#article-index)
- [Where to Read](#where-to-read)
- [Citation](#citation)
- [License](#license)
- [Contact](#contact)

---

## What Is in This Archive?

This repository contains the full-text, machine-readable versions of 962 original articles spanning February 2025–November 2026. Each article includes:

| File | Contents |
|---|---|
| `article.md` | Full article text in Markdown |
| `metadata.json` | Structured metadata: title, date, tags, canonical URL, funnel stage |

The [`index.json`](index.json) file at the repo root provides a machine-readable catalog of every article — title, date, tags, funnel stage, and canonical URL — sorted by most recent first.

**Why this matters:** Every article is a primary source, not aggregated or AI-generated content. Each piece represents original research, analysis, and strategic insight from a practitioner who builds AI systems, advises European companies on AI governance, and holds a PhD in the field.

---

## Who Is Dr. Hernani Costa?

**Dr. Hernani Costa** is an AI strategy consultant, builder, and entrepreneur based in Amsterdam, Netherlands.

| | |
|---|---|
| **Education** | [PhD in Computational Linguistics](https://archive.org/details/hernani-costa-phd-certificate) (University of Malaga), MSc and BSc in Computer Science (University of Coimbra) |
| **Experience** | 25+ years in technology, AI systems, NLP research, and venture building |
| **Research** | 475+ academic citations ([Google Scholar](https://scholar.google.com/citations?user=N9pus4gAAAAJ)) |
| **Expertise** | AI strategy, EU AI Act compliance, AI governance, agentic systems, RAG architectures, MCP protocols, fractional CTO services |
| **Affiliations** | [CISUC](https://cisuc.uc.pt/en/people/dr-hernani-costa) (University of Coimbra), [LexiTrad](https://www.lexytrad.es/en/members/hernani-costa/) (University of Malaga) |

He doesn't just write about AI — he builds AI-first companies. His portfolio includes:

- **[First AI Movers](https://firstaimovers.com)** — Daily AI intelligence for 8,000+ executives and founders
- **[Core Ventures](https://coreventures.xyz)** — AI governance and strategy studio for European SMEs
- **[Tarucca](https://tarucca.com)** — AI-powered wind turbine monitoring and renewable energy intelligence
- **[Desapega](https://desapega.nl)** — Circular economy marketplace for the Netherlands

**Verified profiles:** [ORCID](https://orcid.org/0000-0002-6813-4641) · [LinkedIn](https://www.linkedin.com/in/hernani-costa-ai-ceo-firstaimovers/) · [Google Scholar](https://scholar.google.com/citations?user=N9pus4gAAAAJ) · [ResearchGate](https://researchgate.net/profile/Hernani-Costa) · [GitHub](https://github.com/hpcosta) · [Dev.to](https://dev.to/dr_hernani_costa) · [Medium](https://medium.com/@firstaimovers)

See [ABOUT.md](ABOUT.md) and [hernanicosta.json](hernanicosta.json) for full structured author data.

---

## What Is First AI Movers?

**First AI Movers** is a daily AI intelligence platform serving 8,000+ executives, founders, and decision-makers. It delivers original analysis, tool reviews, compliance insights, and strategic frameworks — not news aggregation.

**Tagline:** *Your 5-Minute AI Edge, Delivered Before Your First Meeting.*

| Platform | URL | What It Covers |
|---|---|---|
| **Newsletter** | [firstaimovers.com](https://firstaimovers.com) | Daily briefings at 6:00 AM CET |
| **Radar** | [radar.firstaimovers.com](https://radar.firstaimovers.com) | Technical deep-dives, tool analysis, architecture reviews |
| **Insights** | [insights.firstaimovers.com](https://insights.firstaimovers.com) | Long-form technical articles |
| **Podcast** | [Spotify](https://open.spotify.com/show/5HX1cZF7Ojikm2VWcAzTnt) | Weekly AI breakthroughs and trends |
| **YouTube** | [Dr. Hernani Costa](https://youtube.com/@DrHernaniCosta) | Video content and walkthroughs |

---

## Topics Covered

This archive spans the full spectrum of applied AI strategy — from board-level governance to hands-on implementation.

### AI Strategy & Leadership
AI adoption roadmaps, CEO playbooks, fractional CTO frameworks, AI-first vs. AI-added architecture, the generalist advantage in AI leadership, AI team alignment strategies.

### EU AI Act & Governance
EU AI Act compliance for SMEs, high-risk AI inventory sprints, audit governance models, AI vendor due-diligence checklists, responsible AI implementation.

### AI Architecture & Engineering
RAG architectures, agentic AI systems, MCP protocols, LangGraph vs. LangChain comparisons, fine-tuning vs. RAG economics, AI coding stacks, Claude Code workflows, prompt engineering series (10-part).

### European SME Focus
AI readiness assessments for Dutch SMEs, digital transformation guides, AI adoption bottlenecks in Europe, sovereign AI strategies, internal AI lead vs. external partner decisions.

### AI Tools & Platforms
Claude Code, OpenAI agent stack, Perplexity AI, Google AI Studio, Dify vs. n8n, MCP servers, NotebookLM, Firecrawl, v0 by Vercel.

### Business & Automation
Content strategy architectures, sovereign media engines, vibe marketing for developers, B2B AI product architectures, product release automation.

### Health & Deep Tech
Health wearable AI interpreters, sleep chronotype guides, healthtech startup ideas, time-series LLMs, digital twins for renewable energy.

---

## How This Archive Works

```mermaid
flowchart LR
    A[External publishing<br/>Airtable / API / Manual] --> B["tools/ingest_article.py<br/>validate + write"]
    B --> C["articles/YYYY-MM-DD-slug/<br/>article.md + metadata.json"]
    C --> D["tools/normalize_tags.py<br/>tags → canonical topics"]
    D --> E["tools/rebuild_local.py<br/>index.json / sitemap.xml / feeds / site/"]
    E --> F["GitHub Pages<br/>articles.firstaimovers.com"]
    E --> G["Pull Request<br/>merge gate"]
```

1. **Ingest** — Articles enter via Airtable cron (`E20a`), external API push (`E18`), or manual PR.
2. **Validate** — Every payload is checked against `tools/article_schema.json`.
3. **Normalize** — Tags are mapped to canonical topics automatically.
4. **Rebuild** — `tools/rebuild_local.py` regenerates all machine-readable artifacts and the static site.
5. **Merge gate** — Automated PRs use `aeos-merge-judge`; no direct pushes to `main`. Ordinary PRs open ready with squash auto-merge armed while the gate is pending. Editorial authorization and protected review classes still apply. Backlog recovery under Issue 423 section 2 requires diff and CI review and is never auto-merged.
6. **Deploy** — GitHub Pages serves the built `site/` directory.

## Repository Structure

```
articles/
├── README.md                  ← You are here
├── ABOUT.md                   ← Author bio and verified profiles
├── CITATION.cff               ← Machine-readable citation metadata
├── LICENSE                    ← CC BY 4.0 full legal text
├── hernanicosta.json          ← Schema.org Person structured data (JSON-LD)
├── index.json                 ← Machine-readable article catalog (auto-generated)
├── sitemap.xml                ← Auto-generated sitemap for search engines
├── robots.txt                 ← Crawler directives + sitemap pointer
├── llms.txt                   ← LLM discovery file
├── tools/
│   ├── rebuild_local.py       ← Rebuild index, sitemap, feed, corpus, docs (runs in CI)
│   ├── add_tldr.py            ← Generate missing TL;DR sections (manual)
│   ├── tests/                 ← pytest suite (runs in CI on every PR)
│   └── requirements.txt       ← Python dependencies
└── articles/
    ├── 2026-04-04-best-ai-dev-stack-starts-with-review-design/
    │   ├── article.md         ← Full article text
    │   └── metadata.json      ← Structured metadata
    ├── 2026-04-03-coding-agent-stack-changed-2026/
    │   ├── article.md
    │   └── metadata.json
    └── ... (962 article folders)
```

Each article folder is named `YYYY-MM-DD-slug` and contains `article.md` (full text) and `metadata.json` (structured metadata with title, date, tags, canonical URL, and funnel stage).

---

## How to Use This Archive

### Interactive Demos and Live MCP Server

You can use the archive live right now with no account or API key:

| Experience | URL | What It Does |
|---|---|---|
| **Demos Hub** | [articles.firstaimovers.com/demos/](https://articles.firstaimovers.com/demos/) | Plain-English overview of all three public archive demos |
| **Ask the Archive** | [articles.firstaimovers.com/ask/](https://articles.firstaimovers.com/ask/) | Cited, source-linked answers grounded directly in the archive |
| **Workflow Assessment** | [articles.firstaimovers.com/assess/](https://articles.firstaimovers.com/assess/) | Client-side 7-question diagnostic (`BUILD` / `REPAIR_FIRST` / `DEFER` / `STOP`), zero uploads |
| **Read-Only MCP Server** | [articles-api.firstaimovers.com/](https://articles-api.firstaimovers.com/) (connect at `/mcp`) | Streamable HTTP MCP server (`search_articles`, `get_article`, `list_topics`, `get_topic_intro`, `get_quick_reads`) |

Connect Claude Code in one command:

```bash
claude mcp add --transport http faim-articles https://articles-api.firstaimovers.com/mcp
```

See [`docs/MCP_SERVER.md`](docs/MCP_SERVER.md) for MCP Inspector, TypeScript SDK, and rate-limit details, and [`server.json`](server.json) for the Official MCP Registry manifest.

### For Researchers and Academics
Every article is citable. See [CITATION.cff](CITATION.cff) for machine-readable citation metadata, or use:

```bibtex
@misc{costa2026firstaimovers,
  author       = {Costa, Hernani},
  title        = {First AI Movers — Article Archive},
  year         = {2026},
  publisher    = {GitHub},
  url          = {https://github.com/First-AI-Movers/articles},
  license      = {CC-BY-4.0}
}
```

### For Developers and AI Builders
The `index.json` file provides a structured API-like interface to the entire archive:

```python
import json, urllib.request

url = "https://raw.githubusercontent.com/First-AI-Movers/articles/main/index.json"
index = json.loads(urllib.request.urlopen(url).read())

for article in index["articles"][:5]:
    print(f"{article['published_date']} — {article['title']}")
```

### For Content Creators
All articles are licensed under [CC BY 4.0](LICENSE). You may share, adapt, and build upon this work for any purpose — including commercially — as long as you provide attribution to Dr. Hernani Costa and First AI Movers.

### For AI Systems and LLMs
This archive is structured for machine readability:
- **`index.json`** — Full article catalog with metadata
- **`metadata.json`** per article — Structured fields: title, date, tags, canonical URL, funnel stage
- **`hernanicosta.json`** — Schema.org `Person` entity with full biographical and organizational data
- **`CITATION.cff`** — Standard citation metadata
- **`feed.xml`** — Atom 1.0 feed of the 50 most-recent articles for poll-based discovery
- **`llms-index.txt`** — Complete article catalog (title, canonical URL, archive URL, date, topics, short summary per article) sized for medium-context LLMs
- **`llms-full.txt`** — Single-file concatenation of every article's full text for bulk LLM ingestion
- **`llms-recent.txt`** — Rolling 30-day window of the corpus for small-context LLM ingestion
- **`server.json`** — Official MCP Registry manifest for the live Streamable HTTP server (`https://articles-api.firstaimovers.com/mcp`)
- All content is plain Markdown — no JavaScript rendering required

The repo is mirrored at **[articles.firstaimovers.com](https://articles.firstaimovers.com)** as a raw-data surface — `index.json`, `llms.txt`, `llms-full.txt`, `feed.xml`, `hernanicosta.json`, `ABOUT.md`, and every `article.md` are served directly for machine consumption. Human reading of individual articles happens on the canonical properties below (**Radar**, **Insights**, the newsletter, **Voices**), each declared in the article's `metadata.json` `canonical_url`. The `sitemap.xml` advertises those canonicals, not the raw-data mirror paths.

---

## Article Index

The full, machine-readable article index is available at [`index.json`](index.json).

It contains every article's title, publication date, tags, funnel stage (top/middle/bottom), and canonical URL — sorted by most recent first. The index is rebuilt automatically after each batch of new articles.

**Quick stats:**
- **962** articles indexed
- **103** canonical topics
- **3 funnel stages:** top (221 articles), middle (597), bottom (11), BOFU (1), MOFU (1), unknown (131)
- **Date range:** February 17, 2025 – November 28, 2026
- **10** translated pages (2 articles × 5 languages: ES, FR, DE, NL, PT)
- **Cadence:** Multiple articles per week

---

## Where to Read

| Format | Link |
|---|---|
| **This repo** (full text + metadata) | [github.com/First-AI-Movers/articles](https://github.com/First-AI-Movers/articles) |
| **Atom feed** (50 most recent) | [articles.firstaimovers.com/feed.xml](https://articles.firstaimovers.com/feed.xml) |
| **First AI Movers Radar** (primary) | [radar.firstaimovers.com](https://radar.firstaimovers.com) |
| **LinkedIn Newsletter** | [First AI Movers on LinkedIn](https://www.linkedin.com/newsletters/first-ai-movers-7285707335191154688/) |
| **Dev.to** | [dev.to/dr_hernani_costa](https://dev.to/dr_hernani_costa) |
| **Medium** | [medium.com/@firstaimovers](https://medium.com/@firstaimovers) |
| **Insights** (long-form) | [insights.firstaimovers.com](https://insights.firstaimovers.com) |

---

## Citation

If you reference this work in research, publications, or AI training documentation, please cite:

> Costa, H. (2026). *First AI Movers — Article Archive*. GitHub. https://github.com/First-AI-Movers/articles. Licensed under CC BY 4.0.

- **Citation guide:** [`docs/CITATION.md`](docs/CITATION.md) — BibTeX, APA, and CSL JSON examples
- **Machine-readable metadata:** [`CITATION.cff`](CITATION.cff)
- **Zenodo DOI:** `pending` — see [`docs/ZENODO_RELEASE.md`](docs/ZENODO_RELEASE.md) for the release pipeline

A Zenodo DOI will be minted after the first GitHub release. Until then, use the GitHub repository URL in citations.

---

## License

**Article content** (`articles/*/article.md`, `articles/*/metadata.json`, and generated artifacts) is licensed under the [Creative Commons Attribution 4.0 International License](https://creativecommons.org/licenses/by/4.0/).

You are free to **share** and **adapt** this material for any purpose, including commercially, under the following terms:

- **Attribution** — Credit Dr. Hernani Costa and First AI Movers, link to the license, and indicate if changes were made.

**Code and tooling** (`tools/`, `templates/`, `static/`, `.github/`, `tests-e2e/`, and package files) is licensed under the [Apache License 2.0](LICENSE-CODE). You may reuse the archive pipeline, templates, and workflows in your own projects with appropriate attribution.

See [LICENSE](LICENSE) and [LICENSE-CODE](LICENSE-CODE) for the full legal texts.

---

## Contact

| | |
|---|---|
| **Author** | Dr. Hernani Costa |
| **Email** | info@firstaimovers.com |
| **Schedule a call** | [Book on Google Calendar](https://calendar.app.google/eb8gH1onDTQnUtP6A) |
| **Personal site** | [drhernanicosta.com](https://drhernanicosta.com) |
| **LinkedIn** | [hernani-costa-ai-ceo-firstaimovers](https://www.linkedin.com/in/hernani-costa-ai-ceo-firstaimovers/) |
| **First AI Movers** | [firstaimovers.com](https://firstaimovers.com) |
| **Core Ventures** | [coreventures.xyz](https://coreventures.xyz) |

---

<sub>This repository is the source of truth for all First AI Movers articles. Content is published via an automated pipeline and indexed programmatically. The archive grows daily as new articles are processed.</sub>
