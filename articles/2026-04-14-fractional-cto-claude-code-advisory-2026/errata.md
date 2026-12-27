# Errata

## 2026-12-27 — Copilot is more than completion

Type: correction
Status: published
Editor: First AI Movers

This article says that GitHub Copilot is a tool for completion in the editor, and it advises Claude Code for complete features and tests. Copilot was more than that when we published this article. In April 2025, Visual Studio Code made the agent mode of Copilot available to all users. It edits files and runs commands in the terminal, inside the editor. GitHub made a coding agent that works on its own available to all paid users in September 2025. In February 2026 it did the same with Copilot CLI, an agent for the command line that edits files and runs commands and tests. The advice on choosing between the two therefore does not hold in this form.

The article text in this archive is kept unchanged, as part of the archive's record.

Sources: [Visual Studio Code, 7 April 2025](https://code.visualstudio.com/blogs/2025/04/07/agentMode), [GitHub, 25 September 2025](https://github.blog/changelog/2025-09-25-copilot-coding-agent-is-now-generally-available/), [GitHub, 25 February 2026](https://github.blog/changelog/2026-02-25-github-copilot-cli-is-now-generally-available/)

Affected section: The statements named above

## 2026-12-27 — CLAUDE.md does not enforce limits, and the price is wrong

Type: correction
Status: published
Editor: First AI Movers

This article says that the file CLAUDE.md defines what Claude Code can access and do. That is wrong, and it can leave a team without real limits. CLAUDE.md is a text with instructions. Anthropic says that Claude treats it as context and that it is not enforced. Limits that Claude Code enforces are set in its settings, with permission rules that allow, ask or deny. Set limits for folders and commands there, and use CLAUDE.md for conventions. These rules have gaps, too. A rule that forbids reading a file stops the file tools of Claude Code, but a script that Claude runs can still open the file. The sandbox for commands adds limits, but it is off until you switch it on, and by default it still lets commands read most files. Anthropic says that it is not a security boundary. Keep passwords, keys and secret files out of the reach of Claude Code, for example by running it in a container or virtual machine that does not contain them.

The price is wrong, too. In April 2026, the Pro plan included Claude Code and cost USD 20 a month, not about EUR 100. USD 100 was the starting price of the Max plan. The costs and the return that the article calculates from it do not hold in this form.

The article text in this archive is kept unchanged, as part of the archive's record.

Sources: [Claude Code, memory, archived page of 16 April 2026](https://web.archive.org/web/20260416200957/https://code.claude.com/docs/en/memory), [Claude Code, permissions](https://code.claude.com/docs/en/permissions), [Claude Code, sandbox](https://code.claude.com/docs/en/sandboxing), [Anthropic, prices, archived page of 11 April 2026](https://web.archive.org/web/20260411004030/https://claude.com/pricing)

Affected section: The statements named above
