# Errata

## 2026-12-27 — CLAUDE.md does not enforce limits

Type: correction
Status: published
Editor: First AI Movers

This article says that the file CLAUDE.md defines which folders Claude Code can access and which commands it can run. That is wrong. CLAUDE.md is a text with instructions. Anthropic says that Claude treats it as context and that it is not enforced. The real control is a permission rule in the file .claude/settings.json, under "permissions" and "deny", for example Read(**/.env), Read(**/.env.*) and Read(**/secrets/**). With ** at the start, a rule also covers subfolders.

This rule has gaps, too. It stops the file tools of Claude Code, but a script, or a command that reads files without naming them, can still read a denied file. So switch on the sandbox as well. It applies the same Read rules to commands. It is off by default, and it has two gaps of its own: if it cannot start, commands run without it, and Claude can repeat a blocked command outside it. Set "failIfUnavailable" to true and "allowUnsandboxedCommands" to false under "sandbox" to close them. On Windows, the sandbox needs WSL2. These rules cover the folder where you start Claude Code, so start it in the top folder of the project. In a subfolder, it does not load this file. The setting "blockReadsOutsideWorkingDirectories" under "permissions" keeps the file tools out of your other folders. With the sandbox on, commands cannot read your home folder either, but they can still read some folders, for example /tmp. The setting needs version 2.1.257 or later. Other gaps remain, too: Claude Code can still read a secret that was committed to Git, and commands can read secrets in environment variables. Even then, Anthropic does not call it a security boundary. The safest way is to run Claude Code where these files do not exist, for example in a container that does not hold them.

Update: 25 September 2026: since version 2.1.283, sessions in the terminal and in VS Code normally start in "auto" mode, on some plans even earlier. In this mode, Claude Code changes files in the project, and reads files outside it, without asking you. Deny rules still apply. If you want to be asked, set "defaultMode" to "default" under "permissions" in your own settings file, ~/.claude/settings.json. To stop its file tools from reading outside the project, set "blockReadsOutsideWorkingDirectories" to true there.

The article text in this archive is kept unchanged, as part of the archive's record.

Sources: [Claude Code, memory, archived page of 16 April 2026](https://web.archive.org/web/20260416200957/https://code.claude.com/docs/en/memory), [Claude Code, permissions](https://code.claude.com/docs/en/permissions), [Claude Code, sandbox](https://code.claude.com/docs/en/sandboxing), [Claude Code, permission modes](https://code.claude.com/docs/en/permission-modes)

Affected section: The statements named above

## 2026-12-27 — The price per developer is wrong

Type: correction
Status: published
Editor: First AI Movers

This article says that Claude Code costs about 90 to 100 euros per developer and month, and names the Pro plan. That is wrong. In April 2026, the Pro plan cost USD 20 a month. The higher amount fits the Max plan, which started at USD 100. For a company, the Team plan fits better: a standard seat cost USD 25 a month, or 20 with annual payment. For 15 developers, that is USD 375 a month, not 1,350 to 1,500 euros. Seats with more usage cost more.

The article text in this archive is kept unchanged, as part of the archive's record.

Sources: [Anthropic, prices, archived page of 11 April 2026](https://web.archive.org/web/20260411004030/https://claude.com/pricing), [Anthropic, Claude Code in the Team plan, archived page of 6 April 2026](https://web.archive.org/web/20260406131348/https://support.claude.com/en/articles/11845131-use-claude-code-with-your-team-or-enterprise-plan)

Affected section: The statements named above

## 2026-12-27 — Individual Claude plans are not for company work in the EEA and Switzerland

Type: correction
Status: published
Editor: First AI Movers

This article calculates the cost for a development team with Claude Pro. Anthropic's consumer terms cover individual plans such as Claude Pro and Max. The version for the EEA and Switzerland, effective 8 October 2025, says that you may not use them "for any commercial or business purposes". A help page of Anthropic says "at work and at home" and does not mention this limit. We follow the terms. A company in this region should compare the Team plan, the Enterprise plan and the API.

The article text in this archive is kept unchanged, as part of the archive's record.

Sources: [Anthropic, consumer terms, version for the EEA and Switzerland](https://www.anthropic.com/legal/consumer-terms), [Anthropic, help page on Claude Code with Pro, Max and Ultra](https://support.claude.com/en/articles/11145838-use-claude-code-with-your-pro-max-or-ultra-plan)

Affected section: The statements named above
