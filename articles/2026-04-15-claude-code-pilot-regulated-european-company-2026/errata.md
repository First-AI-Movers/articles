# Errata

## 2026-12-27 — EU AI Act dates corrected

Type: correction
Status: published
Editor: First AI Movers

This article says that enforcement of the EU AI Act began in January 2026. That is wrong: no part of the Act started to apply then. The Act applies in stages: prohibited practices since 2 February 2025, general-purpose AI models since 2 August 2025, transparency duties since 2 August 2026, and high-risk rules from 2 December 2027 (Annex III) and 2 August 2028 (AI in products such as medical devices).

The article text is kept unchanged, as part of the archive's record.

Sources: [Regulation (EU) 2024/1689](https://eur-lex.europa.eu/eli/reg/2024/1689/oj/eng), [Regulation (EU) 2026/1744](https://eur-lex.europa.eu/eli/reg/2026/1744/oj/eng)

Affected section: All statements about the dates, duties and fines of the EU AI Act named above

## 2026-12-27 — GDPR records and AI Act duties corrected

Type: correction
Status: published
Editor: First AI Movers

This article says that the company that uses an AI system must document its purpose and set up human oversight. That mixes two roles. From 2 December 2027, for a high-risk system in Annex III, the company that offers the system under its own name, or builds it for its own use, must document it. The company that uses it must assign human oversight, monitor the system and keep the logs under its control. It must also tell the people concerned when the system is used in decisions about them, and inform the affected workers and their representatives before it uses the system at work. For AI in regulated products, the date is 2 August 2028.

The article says that the code generation tool must be part of the technical record under the EU AI Act. That is right only for a high-risk AI system. Its provider must describe in the technical documentation, where relevant, which tools of others it used in development and how. For other software, a record of the tool is good practice.

The article says that every codebase that processes personal data needs an updated data protection impact assessment. That is too broad. If an assessment exists, review it if the new AI processor changes the risk. If there is none, you need one where the processing is likely to result in a high risk to people.

The article says that GDPR Article 30 requires records from organisations with more than 250 employees, or with personal data as a core activity. That is not the rule. Article 30 requires the records in general, with a narrow exemption for organisations with fewer than 250 employees. It holds only if the processing is occasional, is not likely to be a risk for people, and includes no sensitive data, such as health data or data on criminal offences.

The article calls the instructions in CLAUDE.md a control that limits what Claude Code may do. That is wrong. The file guides Claude Code, but its instructions are not enforced. Use permission settings and hooks for hard limits.

Updated on 27 December 2026, after we compared this correction with the official text of the law: we corrected our statement that we have no source for the technical record, described the narrow GDPR exemption exactly, and added more duties of the company that uses the system.

The article text is kept unchanged, as part of the archive's record.

Sources: [Regulation (EU) 2024/1689](https://eur-lex.europa.eu/eli/reg/2024/1689/oj/eng), [Regulation (EU) 2026/1744](https://eur-lex.europa.eu/eli/reg/2026/1744/oj/eng), [GDPR, Regulation (EU) 2016/679](https://eur-lex.europa.eu/eli/reg/2016/679/oj/eng), [Claude Code documentation](https://code.claude.com/docs/en/memory)

Affected section: The statements named above

## 2026-12-27 — CLAUDE.md is not a compliance control

Type: correction
Status: published
Editor: First AI Movers

This article calls the file CLAUDE.md a compliance control for regulated companies, and says that it constrains what Claude Code is permitted to do. That is wrong. CLAUDE.md is a text with instructions. Anthropic says that Claude treats it as context and that it is not enforced. It cannot prove to an auditor that a limit was in force.

The real control is a permission rule in the file .claude/settings.json, under "permissions" and "deny", for example Read(**/.env), Read(**/.env.*) and Read(**/secrets/**). With ** at the start, a rule also covers subfolders. A company can also set such rules centrally, in managed settings. A developer cannot lift them in their own settings. A developer with administrator rights on the computer can still change the managed file.

This rule has gaps, too. It stops the file tools of Claude Code, but a script, or a command that reads files without naming them, can still read a denied file. So switch on the sandbox as well. It applies the same Read rules to commands. It is off by default, and it has two gaps of its own: if it cannot start, commands run without it, and Claude can repeat a blocked command outside it. Set "failIfUnavailable" to true and "allowUnsandboxedCommands" to false under "sandbox" to close them. On Windows, the sandbox needs WSL2. These rules cover the folder where you start Claude Code, so start it in the top folder of the project. In a subfolder, it does not load this file. The setting "blockReadsOutsideWorkingDirectories" under "permissions" keeps the file tools out of your other folders. With the sandbox on, commands cannot read your home folder either, but they can still read some folders, for example /tmp. The setting needs version 2.1.257 or later. Other gaps remain, too: Claude Code can still read a secret that was committed to Git, and commands can read secrets in environment variables. Even then, Anthropic does not call it a security boundary. The safest way is to run Claude Code where these files do not exist, for example in a container that does not hold them.

Update: 25 September 2026: since version 2.1.283, sessions in the terminal and in VS Code normally start in "auto" mode, on some plans even earlier. In this mode, Claude Code changes files in the project, and reads files outside it, without asking you. Deny rules still apply. If you want to be asked, set "defaultMode" to "default" under "permissions" in your own settings file, ~/.claude/settings.json. To stop its file tools from reading outside the project, set "blockReadsOutsideWorkingDirectories" to true there.

The article text in this archive is kept unchanged, as part of the archive's record.

Sources: [Claude Code, memory, archived page of 16 April 2026](https://web.archive.org/web/20260416200957/https://code.claude.com/docs/en/memory), [Claude Code, permissions](https://code.claude.com/docs/en/permissions), [Claude Code, settings](https://code.claude.com/docs/en/settings), [Claude Code, sandbox](https://code.claude.com/docs/en/sandboxing), [Claude Code, managed settings](https://code.claude.com/docs/en/managed-settings), [Claude Code, permission modes](https://code.claude.com/docs/en/permission-modes)

Affected section: The statements named above
