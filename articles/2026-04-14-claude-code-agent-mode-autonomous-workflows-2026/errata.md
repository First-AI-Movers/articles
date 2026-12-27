# Errata

## 2026-12-27 — CLAUDE.md does not enforce limits

Type: correction
Status: published
Editor: First AI Movers

This article says that the file CLAUDE.md defines which folders Claude Code can access and which commands it can run, and it advises to set the least privilege there. That is wrong, and it can leave a team without real limits. CLAUDE.md is a text with instructions. Anthropic says that Claude treats it as context and that it is not enforced. Limits that Claude Code enforces are set in its settings, with permission rules that allow, ask or deny. Set limits for folders and commands there, and use CLAUDE.md for conventions. These rules have gaps, too. A rule that forbids reading a file stops the file tools of Claude Code, but a script that Claude runs can still open the file. The sandbox for commands adds limits, but it is off until you switch it on, and by default it still lets commands read most files. Anthropic says that it is not a security boundary. Keep passwords, keys and secret files out of the reach of Claude Code, for example by running it in a container or virtual machine that does not contain them.

The article text in this archive is kept unchanged, as part of the archive's record.

Sources: [Claude Code, memory, archived page of 16 April 2026](https://web.archive.org/web/20260416200957/https://code.claude.com/docs/en/memory), [Claude Code, permissions](https://code.claude.com/docs/en/permissions), [Claude Code, sandbox](https://code.claude.com/docs/en/sandboxing)

Affected section: The statements named above
