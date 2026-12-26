---
title: "Agentic coding agents: July 2026 momentum and the MCP spec revision"
author: "Dr. Hernani Costa"
author_url: "https://drhernanicosta.com"
author_linkedin: "https://www.linkedin.com/in/hernani-costa-ai-ceo-firstaimovers/"
publication: "First AI Movers"
publication_url: "https://firstaimovers.com"
canonical_url: "https://radar.firstaimovers.com/agentic-coding-agents-july-2026-momentum-mcp-spec-revision"
published_date: "2026-07-25"
license: "CC BY 4.0"
---

> **TL;DR:** July 2026 shipped a wave of agentic coding releases and the largest MCP spec revision since launch. What changed and why it matters.

Two things happened in July 2026 that belong in the same conversation. Agentic coding tools shipped a dense run of releases, and the Model Context Protocol, the connective tissue many of those tools rely on, reached the largest revision of its specification since launch.

## The release wave

The clearest way to see the momentum is to line up what shipped in a single window. OpenAI announced GPT-5.6 on June 26 and made it generally available on July 9 across ChatGPT, Codex, and the API. Anthropic shipped Claude Sonnet 5 on June 30, and Claude Fable 5 came back online on July 1. OpenAI's Codex CLI reached version 0.145.0 on July 21, stabilizing its multi-agent V2 mode and adding MCP authentication elicitation alongside Bedrock support.

A daily discovery scan of public GitHub activity on July 25 tells the same story from the other side. Out of 170 repositories discovered and 141 normalized that day, the standout clusters were AI tooling, agent frameworks, and MCP servers: fast-moving projects such as cc-switch, superpowers, hermes-agent, dify, and TradingAgents. These repositories are evidence of where builder attention is going, not endorsements of any single project.

## The MCP revision

The second event is structural. The Agentic AI Foundation's walkthrough of the MCP 2026-07-28 release candidate describes the largest revision of the protocol since launch. The specification is being redesigned around a stateless core, so the protocol works equally well on a developer's laptop and behind an enterprise API gateway. It introduces MCP Apps and Tasks, and it aligns authorization with OAuth.

The ecosystem context makes this more than a standards footnote. The protocol's maintainers announced the release candidate with beta SDKs already shipping, and press coverage this week puts the ecosystem past 10,000 published servers. When the wiring standard changes at that scale, every tool built on it feels it.

## Why it matters for tool evaluation

If your team is evaluating agentic coding tools this quarter, the July wave changes the baseline of what to test. Multi-agent orchestration is no longer a demo feature; it shipped in a stable CLI release this week. And if your stack touches MCP, directly or through a vendor, the 2026-07-28 revision is the migration event to plan around: a stateless core, new application primitives, and an OAuth-aligned authorization model.

The practical takeaway is not to chase every release. It is to re-run your evaluation criteria against a market that moved twice in one month: once in the tools, and once in the protocol underneath them.

## Read further

- [How to Run an AI Pilot to Production](https://radar.firstaimovers.com/how-to-run-ai-pilot-to-production-european-smes-2026)
- [AI Governance Framework for European SMEs](https://radar.firstaimovers.com/ai-governance-framework-european-sme-2026)
- [AI Readiness Assessment for European SMEs](https://radar.firstaimovers.com/ai-readiness-assessment)

