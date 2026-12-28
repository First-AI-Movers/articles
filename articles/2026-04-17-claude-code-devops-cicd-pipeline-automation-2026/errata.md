# Errata

## 2026-12-27 — Copilot is more than completion

Type: correction
Status: published
Editor: First AI Movers

This article says that Copilot is an autocomplete tool that predicts the next line, and that it is better for changes in one file, while Claude Code is better for work across several files. Copilot was more than that when we published this article. In April 2025, Visual Studio Code made the agent mode of Copilot available to all users. It edits files and runs commands in the terminal, inside the editor. GitHub made a coding agent that works on its own available to all paid users in September 2025. In February 2026 it did the same with Copilot CLI, an agent for the command line that edits files and runs commands and tests. The comparison for infrastructure work therefore does not hold in this form.

The article text in this archive is kept unchanged, as part of the archive's record.

Sources: [Visual Studio Code, 7 April 2025](https://code.visualstudio.com/blogs/2025/04/07/agentMode), [GitHub, 25 September 2025](https://github.blog/changelog/2025-09-25-copilot-coding-agent-is-now-generally-available/), [GitHub, 25 February 2026](https://github.blog/changelog/2026-02-25-github-copilot-cli-is-now-generally-available/)

Affected section: The statements named above

## 2026-12-27 — Claude Code has no offline mode

Type: correction
Status: published
Editor: First AI Movers

This article advises an "offline or local mode" of Claude Code for Terraform and Kubernetes files that describe your internal network. Please do not follow this advice. The documentation of Anthropic describes no such mode. Claude Code runs on your computer, but it sends all prompts to the provider of the model over the network. This includes the content of files that it reads for a task. If files must not leave your company, keep them out of the reach of Claude Code, unless your agreement with the provider covers this. The safest way is to run Claude Code in a container or virtual machine that does not contain these files. A deny rule for Read in the settings helps, but it is not enough: it stops the file tools of Claude Code, while a script or an MCP server can still open the file. The sandbox for commands is off until you switch it on, and by default it still lets commands read most files. Block these files there as well.

The article text in this archive is kept unchanged, as part of the archive's record.

Sources: [Claude Code, data usage, archived page of 14 April 2026](https://web.archive.org/web/20260414191057/https://code.claude.com/docs/en/data-usage), [Claude Code, permissions](https://code.claude.com/docs/en/permissions), [Claude Code, sandbox](https://code.claude.com/docs/en/sandboxing)

Affected section: The statements named above

## 2026-12-27 — Claude Code can change infrastructure

Type: correction
Status: published
Editor: First AI Movers

This article says that Claude Code does not run `terraform apply` or `kubectl apply` unless you tell it to. Do not rely on this. Claude Code can run shell commands. In December 2026, new sessions in the terminal normally start in a mode in which a second model checks many actions, and Claude Code does not ask you each time. Anthropic says that this does not guarantee safety. A push to the main branch is allowed by default. If your pipeline deploys after such a push, protect the branch and require the approval of a person. Do not give the session keys for production.

This article also says that you can sign in with a Claude Max plan. Anthropic's consumer terms cover individual plans such as Claude Pro and Max. The version for the EEA and Switzerland, effective 8 October 2025, says that you may not use them "for any commercial or business purposes". A help page of Anthropic says "at work and at home" and does not mention this limit. We follow the terms. For an automated pipeline, use an API key.

The article text in this archive is kept unchanged, as part of the archive's record.

Sources: [Claude Code, permission modes](https://code.claude.com/docs/en/permission-modes), [Claude Code, GitHub Actions](https://code.claude.com/docs/en/github-actions), [Anthropic, consumer terms, version for the EEA and Switzerland](https://www.anthropic.com/legal/consumer-terms), [Anthropic, help page on Claude Code with Pro, Max and Ultra](https://support.claude.com/en/articles/11145838-use-claude-code-with-your-pro-max-or-ultra-plan)

Affected section: The statements named above
