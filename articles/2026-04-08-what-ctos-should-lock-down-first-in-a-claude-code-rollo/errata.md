# Errata

## 2026-12-28 — The network settings in this article are not those of Claude Code

Type: correction
Status: published
Editor: First AI Movers

This article says that on Team and Enterprise plans, network access is disabled by default in several configurations, and that disabling it keeps data in Claude's sandboxed environment. These settings belong to another function: code execution and file creation in the Claude apps. They do not protect Claude Code.

Claude Code runs commands on the developer's computer. By default, these commands can connect to any server that the developer can reach. A limit needs the sandbox of Claude Code or a network rule of your own. Check this now if you relied on the article.

For the function in the apps, the defaults have changed as well. On 28 December 2026, Anthropic says that network access is on for package managers by default on the Team plan, and off by default on the Enterprise plan. Even when it is off, connectors and artifacts can still send data.

The article text in this archive is kept unchanged, as part of the archive's record.

Sources: [Claude Code, sandbox](https://code.claude.com/docs/en/sandboxing), [Anthropic, create and edit files with Claude](https://support.claude.com/en/articles/12111783-create-and-edit-files-with-claude)

Affected section: The statements named above
