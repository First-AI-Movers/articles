# Errata

## 2026-12-27 — The setting denyPaths does not exist: check your protection now

Type: correction
Status: published
Editor: First AI Movers

This article tells you in several places to protect secrets and personal data with a setting named denyPaths. That was our mistake: this setting does not exist. We did not find it in the documentation of Anthropic, neither today nor in the pages of April 2026, nor in the published list of settings, nor in the list of changes. An older setting had a similar purpose, but another name: ignorePatterns. Deny rules replaced it in 2025. A file named .claudeignore has no effect either. If you followed this advice, your files are not protected by it.

The real control is a permission rule in the file .claude/settings.json, under "permissions" and "deny", for example Read(**/.env), Read(**/.env.*) and Read(**/secrets/**). With ** at the start, a rule also covers subfolders. Without such a rule, Claude Code can read every file in the project without asking you.

This rule has gaps, too. It stops the file tools of Claude Code, but a script, or a command that reads files without naming them, can still read a denied file. So switch on the sandbox as well. It applies the same Read rules to commands. It is off by default, and it has two gaps of its own: if it cannot start, commands run without it, and Claude can repeat a blocked command outside it. Set "failIfUnavailable" to true and "allowUnsandboxedCommands" to false under "sandbox" to close them. On Windows, the sandbox needs WSL2. These rules cover the folder where you start Claude Code, so start it in the top folder of the project. In a subfolder, it does not load this file. The setting "blockReadsOutsideWorkingDirectories" under "permissions" keeps the file tools out of your other folders. With the sandbox on, commands cannot read your home folder either, but they can still read some folders, for example /tmp. The setting needs version 2.1.257 or later. Other gaps remain, too: Claude Code can still read a secret that was committed to Git, and commands can read secrets in environment variables. Even then, Anthropic does not call it a security boundary. The safest way is to run Claude Code where these files do not exist, for example in a container that does not hold them.

This article also says that patterns in .gitignore keep files away from Claude Code, and that a rule in CLAUDE.md is a hard rule. Both are wrong. A .gitignore file keeps files out of some searches and suggestions, but Claude Code can still open them. CLAUDE.md is a text with instructions. Anthropic says that Claude treats it as context and that it is not enforced.

The article says that Claude Code edits the files that you have opened without asking. In the default mode of April 2026, it asked before it changed a file. The article also says that Claude Code never deletes files or pushes code without your approval. That is not a fixed block. It depends on the permission mode and on your rules.

What to do now: replace denyPaths with permission rules. Test them with a file that contains no real secret: ask Claude Code to open it, and then to read it with a command. Block the mode without permission checks, too: set "disableBypassPermissionsMode" to "disable" under "permissions". If real secrets were within the reach of Claude Code, change them.

Update: 25 September 2026: since version 2.1.283, sessions in the terminal and in VS Code normally start in "auto" mode, on some plans even earlier. In this mode, Claude Code changes files in the project, and reads files outside it, without asking you. Deny rules still apply. If you want to be asked, set "defaultMode" to "default" under "permissions" in your own settings file, ~/.claude/settings.json. To stop its file tools from reading outside the project, set "blockReadsOutsideWorkingDirectories" to true there.

We tested this on 27 December 2026 with Claude Code 2.1.358 on Linux and files that hold no real secret. With denyPaths, every file was readable. With deny rules alone, a script still read the files. With deny rules, the sandbox and the setting for other folders, all were blocked. It was one test on one system. The test files are in the folder protection-test next to this note.

The article text in this archive is kept unchanged, as part of the archive's record.

Sources: [Claude Code, settings](https://code.claude.com/docs/en/settings), [Claude Code, permissions](https://code.claude.com/docs/en/permissions), [the same page, archived in April 2026](https://web.archive.org/web/20260417081056/https://code.claude.com/docs/en/permissions), [Claude Code, sandbox](https://code.claude.com/docs/en/sandboxing), [Claude Code, permission modes](https://code.claude.com/docs/en/permission-modes), [Claude Code, list of settings](https://code.claude.com/docs/en/settings-reference), [Claude Code, tools](https://code.claude.com/docs/en/tools-reference), [Claude Code, changes](https://github.com/anthropics/claude-code/blob/main/CHANGELOG.md), [Claude Code, memory, archived page of 16 April 2026](https://web.archive.org/web/20260416200957/https://code.claude.com/docs/en/memory)

Affected section: The statements named above
