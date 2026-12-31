# Errata

## 2026-12-31 — Do not write an API key into .mcp.json

Type: correction
Status: published
Editor: First AI Movers

This article says that an API key is safer in the configuration of an MCP server. That is true only if the key itself is not in a file that you share. In Claude Code, the file `.mcp.json` of a project is meant for version control. Write a reference to an environment variable there, for example `${CRM_API_KEY}`, and never the key itself.

The article text in this archive is kept unchanged, as part of the archive's record.

Sources: [Anthropic, MCP in Claude Code](https://code.claude.com/docs/en/mcp)

Affected section: The statements named above
