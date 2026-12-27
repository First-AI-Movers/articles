# Errata

## 2026-12-27 — A line in CLAUDE.md does not prevent a migration

Type: correction
Status: published
Editor: First AI Movers

This article says that a line in CLAUDE.md prevents database migrations that nobody approved. It makes them less likely, but it does not stop them. CLAUDE.md is a text with instructions. Claude reads it and usually follows it, but nothing enforces it.

To make Claude Code ask first, add the rules Bash(*makemigrations*) and Bash(*manage.py migrate*) under "permissions" and "ask" in .claude/settings.json. We tested them on 27 December 2026. A script or a make target that starts the command can still pass, and Claude Code can write a migration file itself without this command.

The article text in this archive is kept unchanged, as part of the archive's record.

Sources: [Claude Code, memory, archived page of 16 April 2026](https://web.archive.org/web/20260416200957/https://code.claude.com/docs/en/memory), [Claude Code, permissions](https://code.claude.com/docs/en/permissions)

Affected section: The statements named above
