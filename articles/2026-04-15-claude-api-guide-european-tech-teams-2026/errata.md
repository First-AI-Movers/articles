# Errata

## 2026-12-31 — Tokens per minute, retired models, and Claude in the EU

Type: correction
Status: published
Editor: First AI Movers

This article says that 200 documents an hour with 5,000 tokens each need 1,000,000 tokens per minute. That is wrong. It is 1,000,000 tokens per hour, or about 16,700 per minute.

The Claude 3 models that this article names are retired in Anthropic's API. Calls to them fail. Use a model from the present list.

This article sends companies that must process data in the EU to other models. Claude can also be used this way: Amazon Bedrock offers inference that stays within a region such as the EU.

The article text in this archive is kept unchanged, as part of the archive's record.

Sources: [Anthropic, retired models](https://platform.claude.com/docs/en/about-claude/model-deprecations), [Amazon Bedrock, inference within a region](https://docs.aws.amazon.com/bedrock/latest/userguide/geographic-cross-region-inference.html), [Amazon Bedrock, Claude Sonnet 4.6](https://docs.aws.amazon.com/bedrock/latest/userguide/model-card-anthropic-claude-sonnet-4-6.html)

Affected section: The statements named above
