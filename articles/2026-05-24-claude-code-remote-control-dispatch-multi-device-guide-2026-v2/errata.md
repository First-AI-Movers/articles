# Errata

## 2026-12-27 — Code can pass through Remote Control

Type: correction
Status: published
Editor: First AI Movers

This article says that your code stays local, and that the relay handles the chat messages, not your codebase. That gives false comfort. The files stay on your computer, but the code that Claude Code reads is sent to Anthropic for processing, as in every session. A connected device shows the conversation, and the conversation can contain code. Today, Anthropic also stores the record of the session on its servers while Remote Control is connected: your messages, the answers and the activity of the tools.

The article text in this archive is kept unchanged, as part of the archive's record.

Sources: [Claude Code, remote control](https://code.claude.com/docs/en/remote-control), [Claude Code, data usage, archived page of 14 April 2026](https://web.archive.org/web/20260414191057/https://code.claude.com/docs/en/data-usage)

Affected section: The statements named above
