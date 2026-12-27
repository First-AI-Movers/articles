# Errata

## 2026-12-27 — The hook examples do not work as described

Type: correction
Status: published
Editor: First AI Movers

Most examples in this article use variables that do not exist, such as CLAUDE_TOOL_NAME and CLAUDE_TOOL_INPUT_PATH. That was our mistake. Hooks receive the name of the tool and the path of the file as JSON on standard input. We ran the examples with Claude Code 2.1.358 on Linux on 27 December 2026.

Audit log: its lines hold no name of a tool, no file and no command. It is not a record of what Claude did. Do not use its entries as evidence. We also know of no rule in the EU AI Act that requires such a log for an ordinary coding assistant.

Lint before a write: with "|| true", the hook does nothing useful, because the path is empty. Without it, the hook blocked every write. A check of the new text must run after the write, as PostToolUse. With exit code 2, its errors go to Claude.

Formatting after a write: with the empty path, Prettier formatted the whole project, and Black did nothing. Do not only repair the variable: the example runs Black on every file, and Black can break JSON files.

Tests after an edit: the tests ran, but Claude did not see that they failed. For this, the hook must write the result to standard error and end with exit code 2.

Slack message: the name of the project is missing, because CLAUDE_PROJECT_NAME does not exist. CLAUDE_PROJECT_DIR holds the path of the project. The example also puts no quotation marks around the address. If the address is not set, the command ends with code 2, and in our test Claude worked on instead of stopping.

The article says that hooks have no time limit and run in the order of the list. Both are wrong. A command hook has a limit of 600 seconds by default, and all matching hooks of an event run at the same time. The matcher "Write" does not catch edits; "Write|Edit" catches both.

The article text in this archive is kept unchanged, as part of the archive's record.

Sources: [Claude Code, hooks, archived page of 19 April 2026](https://web.archive.org/web/20260419055638/https://code.claude.com/docs/en/hooks), [Claude Code, hooks](https://code.claude.com/docs/en/hooks)

Affected section: The statements and examples named above
