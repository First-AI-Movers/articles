# Errata

## 2026-12-27 — Update: Claude Code now starts in auto mode

Type: editorial-note
Status: published
Editor: First AI Movers

The article says that Claude Code asks for explicit permission before it changes files or runs commands. Update, 27 December 2026. This was right when we published it. It has changed since. Sessions in the terminal and in VS Code now normally start in "auto" mode. This applies since version 2.1.283 of 25 September 2026, and on the Pro, Max and Team plans it started even earlier. Runs with claude -p or the Agent SDK still start in the mode that asks. In this mode, Claude Code changes files in the project without asking, and a second model checks riskier actions instead of you. If a person should approve changes and commands, set "defaultMode" to "default" under "permissions" in your own settings file, ~/.claude/settings.json.

The article text in this archive is kept unchanged, as part of the archive's record.

Sources: [Claude Code, permission modes](https://code.claude.com/docs/en/permission-modes), [Claude Code, version 2.1.283](https://github.com/anthropics/claude-code/releases/tag/v2.1.283)

Affected section: The statements named above
