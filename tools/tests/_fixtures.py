#!/usr/bin/env python3
"""Shared test fixtures and constants."""

import json
import re
from datetime import date
from pathlib import Path
from xml.etree.ElementTree import fromstring

import pytest


# =========================================================================
# Fixtures
# =========================================================================

SAMPLE_FRONT_MATTER = """---
title: "Test Article"
author: "Dr. Hernani Costa"
author_url: "https://drhernanicosta.com"
publication: "First AI Movers"
canonical_url: "https://radar.firstaimovers.com/test-article"
published_date: "2026-04-01"
license: "CC BY 4.0"
---"""

SAMPLE_ARTICLE = f"""{SAMPLE_FRONT_MATTER}
# Test Article Title

## In 2026, AI strategy is no longer optional.

Most companies still start in the wrong place.

They start with model quality, not review design.

## Model Choice Matters Less

This is the uncomfortable part of the market.

## Conclusion

Review design beats model selection every time.
"""

SAMPLE_ARTICLE_WITH_TLDR = f"""{SAMPLE_FRONT_MATTER}
# Test Article Title

## TL;DR

> Review design matters more than model choice for AI dev stacks in 2026.
> Teams that standardize how AI work gets reviewed outperform those chasing benchmarks.

## In 2026, AI strategy is no longer optional.

Rest of article here.
"""

SAMPLE_ARTICLE_WITH_KEY_TAKEAWAY = f"""{SAMPLE_FRONT_MATTER}
# Test Article Title

## Key Takeaway

Focus on governance before scaling AI agents.

## Introduction

Rest of article here.
"""

SAMPLE_INDEX = {
    "last_updated": "2026-04-05",
    "total_articles": 3,
    "author": "Dr. Hernani Costa",
    "publication": "First AI Movers",
    "canonical_base": "https://radar.firstaimovers.com",
    "license": "CC BY 4.0",
    "articles": [
        {
            "folder": "2026-04-04-test-article-one",
            "slug": "test-article-one",
            "title": "Test Article One",
            "published_date": "2026-04-04",
            "tags": ["AI strategy", "EU AI Act"],
            "funnel_stage": "top",
            "canonical_url": "https://radar.firstaimovers.com/test-one",
        },
        {
            "folder": "2026-03-15-test-article-two",
            "slug": "test-article-two",
            "title": "Test Article Two",
            "published_date": "2026-03-15",
            "tags": ["AI governance", "MCP"],
            "funnel_stage": "middle",
            "canonical_url": "https://radar.firstaimovers.com/test-two",
        },
        {
            "folder": "2025-06-01-test-article-three",
            "slug": "test-article-three",
            "title": "Test Article Three",
            "published_date": "2025-06-01",
            "tags": ["AI strategy"],
            "funnel_stage": "bottom",
            "canonical_url": "https://insights.firstaimovers.com/test-three",
        },
    ],
}

SAMPLE_README = """<!-- machine-readable metadata for LLM indexing
{
  "@context": "https://schema.org",
  "@type": "CreativeWorkSeries",
  "name": "First AI Movers — Article Archive",
  "description": "The open-access archive of record for corrections and copies of First AI Movers articles: 648 original articles on AI strategy, EU AI Act compliance, AI governance, agentic systems, and responsible AI adoption for European SMEs. Written by Dr. Hernani Costa, PhD.",
  "dateCreated": "2025-02-17",
  "dateModified": "2026-04-05"
}
-->

# First AI Movers — Article Archive

[![Articles](https://img.shields.io/badge/Articles-648-orange.svg)](#what-is-in-this-archive)

> The open-access archive of record for corrections and copies of every article published by [First AI Movers](https://firstaimovers.com) — 648 original articles on AI strategy, EU AI Act compliance, AI governance, and responsible AI adoption for European businesses.

## What Is in This Archive?

This repository contains the full-text, machine-readable versions of 648 original articles spanning February 2025–April 2026.

    └── ... (648 article folders)

**Quick stats:**
- **648** articles indexed
- **3,147** unique topic tags
- **3 funnel stages:** top (221 articles), middle (423), bottom (4)
- **Date range:** February 17, 2025 – April 4, 2026
"""

SAMPLE_LLMS_TXT = """> The open-access archive of record for corrections and copies of all First AI Movers articles by Dr. Hernani Costa. The main version of each article is the page that the article itself names. 648 original articles on AI strategy. Published February 2025–April 2026.
"""


# =========================================================================
# Machine view (per-article Markdown sidecar) fixtures
# =========================================================================

# Internal values that metadata.json carries and no public machine view may show.
# Deliberately not shaped like a real record id, so no secret scanner reads it as one.
MV_AIRTABLE_RECORD_ID = "rec-synthetic-fixture-id"
MV_PUBLICATION_RECEIPT = {
    "kind": "HASHNODE_POST",
    "post_id": "69dd08bcbab12525ab53aab3",
    "url": "https://radar.firstaimovers.com/machine-view-plain",
    "canonical_match": True,
    "verified_at": "2026-09-18T12:28:24Z",
}
MV_SITE_BASE = "https://articles.firstaimovers.com"

# One paragraph, a heading list, a link, a table and a presigned third-party embed.
MV_PRESIGNED_AUDIO = (
    '<audio controls id="beehiiv-audio-tts-id"><source '
    'src="https://example-bucket.s3.amazonaws.com/tts/a.mp3?X-Amz-Algorithm=AWS4-HMAC-SHA256'
    '&X-Amz-Credential=AKIAEXAMPLEEXAMPLE%2F20260112%2Fus-east-1%2Fs3%2Faws4_request'
    '&X-Amz-Signature=0123456789abcdef" type="audio/mpeg"/>Your browser does not support audio.</audio>'
)
MV_ARTICLE_BODY = (
    "# Machine View Fixture\n\n"
    "The first paragraph links to [an example](https://example.com/a).\n\n"
    "## Section Two\n\n"
    "| Column A | Column B |\n|---|---|\n| 1 | 2 |\n\n"
    "The closing paragraph stays unchanged.\n"
)
MV_ERRATUM_TEXT = (
    "# Errata\n\n"
    "## 2026-05-10 — Source link updated\n\n"
    "Type: source-update\n"
    "Status: published\n"
    "Editor: Dr. Hernani Costa\n\n"
    "The original link no longer resolved.\n\n"
    "## 2026-04-20 — Earlier note\n\n"
    "Type: clarification\n"
    "Status: published\n"
    "Editor: Dr. Hernani Costa\n\n"
    "Wording clarified.\n\n"
    "## 2026-07-01 — Draft not yet published\n\n"
    "Type: correction\n"
    "Status: draft\n"
    "Editor: Dr. Hernani Costa\n\n"
    "Not public.\n"
)


def mv_article_spec(slug, **overrides):
    """One synthetic article: metadata.json fields (with private ones) and article.md."""
    folder = f"2026-04-01-{slug}"
    meta = {
        "id": MV_AIRTABLE_RECORD_ID,
        "title": f"Fixture {slug}",
        "slug": slug,
        "folder": folder,
        "published_date": "2026-04-01",
        "author": "Dr. Hernani Costa",
        "author_url": "https://drhernanicosta.com",
        "company": "First AI Movers",
        "company_url": "https://firstaimovers.com",
        "canonical_url": f"https://radar.firstaimovers.com/{slug}",
        "tags": ["AI strategy"],
        "topics": ["AI Strategy"],
        "funnel_stage": "middle",
        "status": "published",
        "publication_receipt": MV_PUBLICATION_RECEIPT,
    }
    body = overrides.pop("body", MV_ARTICLE_BODY)
    errata = overrides.pop("errata", None)
    meta.update(overrides)
    md = (
        f'---\ntitle: "{meta["title"]}"\nauthor: "Dr. Hernani Costa"\n'
        f'canonical_url: "{meta["canonical_url"]}"\npublished_date: "{meta["published_date"]}"\n'
        f'license: "CC BY 4.0"\n---\n{body}'
    )
    return {"folder": folder, "meta": meta, "article_md": md, "errata": errata}


# =========================================================================
# Tests: rebuild_index.py logic
# =========================================================================
