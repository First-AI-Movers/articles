# Errata

## 2026-12-27 — No Anthropic source for the 150 instructions, and two studies were joined

Type: correction
Status: published
Editor: First AI Movers

This article credits Anthropic with guidance that Claude follows about 150 instructions reliably. The Claude Code documentation on this subject does not say this, and we found no statement by Anthropic with this number. The documentation advises to keep each CLAUDE.md file under 200 lines. The company HumanLayer published a figure of about 150 to 200 instructions for leading models.

This article also joins two different studies. The study of 2,303 instruction files, from November 2025, describes what the files contain and how they change. The figures of 29% less running time and 17% fewer output tokens come from another study. It looked at 10 repositories and 124 pull requests.

This article also says that research by ETH Zurich found where such files bring the highest return. The study does not measure a return. It found that the files do not generally improve the success rate, and that they raise the cost by more than 20% on average. The present version of the study does say that they are useful for specifying non-standard coding practices. We read only the abstract of this study.

The article text in this archive is kept unchanged, as part of the archive's record.

Sources: [Claude Code documentation on memory](https://code.claude.com/docs/en/memory), [HumanLayer](https://www.humanlayer.dev/blog/writing-a-good-claude-md), [Study of 2,303 files](https://arxiv.org/abs/2511.12884), [Study of 124 pull requests](https://arxiv.org/abs/2601.20404), [ETH Zurich study](https://arxiv.org/abs/2602.11988)

Affected section: The statements named above

## 2026-12-27 — Boundaries in AGENTS.md and CLAUDE.md are guidance

Type: correction
Status: published
Editor: First AI Movers

This article presents the boundaries in AGENTS.md and CLAUDE.md as permissions. They are guidance. The agent usually follows them, but nothing enforces them. Set the hard limits in the permission settings of your tool.

The article text in this archive is kept unchanged, as part of the archive's record.

Sources: [Claude Code, memory, archived page of 16 April 2026](https://web.archive.org/web/20260416200957/https://code.claude.com/docs/en/memory), [Claude Code, permissions](https://code.claude.com/docs/en/permissions)

Affected section: The statements named above
