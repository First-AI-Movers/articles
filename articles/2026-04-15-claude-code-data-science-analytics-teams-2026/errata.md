# Errata

## 2026-12-27 — Output of scripts is sent to Anthropic, too

Type: correction
Status: published
Editor: First AI Movers

This article says that Claude Code does not send the data in your DataFrames unless it stands in your code files. That is incomplete, and it can mislead you about personal data. The output of a script or a query that Claude Code runs is sent to Anthropic, and so is the saved output in a notebook that it reads. A database connection does not prevent this. Clear the output of notebooks, and work with test data or masked data.

This article also says that Claude Code needs a Claude Max or a team subscription. Anthropic's consumer terms cover individual plans such as Claude Pro and Max. The version for the EEA and Switzerland, effective 8 October 2025, says that you may not use them "for any commercial or business purposes". A help page of Anthropic says "at work and at home" and does not mention this limit. We follow the terms. A company in this region should compare the Team plan, the Enterprise plan and the API.

The article text in this archive is kept unchanged, as part of the archive's record.

Sources: [Claude Code, how it works](https://code.claude.com/docs/en/how-claude-code-works), [Anthropic, consumer terms, version for the EEA and Switzerland](https://www.anthropic.com/legal/consumer-terms), [Anthropic, help page on Claude Code with Pro, Max and Ultra](https://support.claude.com/en/articles/11145838-use-claude-code-with-your-pro-max-or-ultra-plan)

Affected section: The statements named above
