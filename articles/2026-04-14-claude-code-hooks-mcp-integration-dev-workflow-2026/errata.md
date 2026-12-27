# Errata

## 2026-12-27 — Wrong variable for hooks and wrong file for MCP servers

Type: correction
Status: published
Editor: First AI Movers

The example in this article uses the variable CLAUDE_TOOL_INPUT_FILE_PATH. It does not exist. Hooks receive the path of the file as JSON on standard input, in the field tool_input.file_path. With the empty path, Prettier formats nothing and reports an error.

The article says that MCP servers are configured in settings.json. That is wrong. Servers for a project belong in the file .mcp.json, and personal ones in ~/.claude.json. The file settings.json only holds rules about which servers are allowed.

The article presents hooks as enforcement. A hook stops an action only if it runs before the action and ends with exit code 2 or a "deny" answer. A log on the computer of a developer can be changed, so it is not proof by itself. A developer can also turn hooks off in their own settings. Checks that must hold belong in CI and in branch protection, too.

The article says that Stop runs when a session ends. It runs each time Claude finishes its answer.

The article text in this archive is kept unchanged, as part of the archive's record.

Sources: [Claude Code, hooks, archived page of 19 April 2026](https://web.archive.org/web/20260419055638/https://code.claude.com/docs/en/hooks), [Claude Code, hooks](https://code.claude.com/docs/en/hooks), [Claude Code, MCP](https://code.claude.com/docs/en/mcp)

Affected section: The statements named above
