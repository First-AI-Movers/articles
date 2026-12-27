# Errata

## 2026-12-27 — The file .claudeignore has no effect: check your protection now

Type: correction
Status: published
Editor: First AI Movers

This article tells you to protect secrets with a file named .claudeignore, and says that Claude Code will not read the files listed there. That was our mistake. Anthropic says that this file has no effect. If you followed this advice, your files are not protected by it.

The real control is a set of deny rules in the file .claude/settings.json, under "permissions", for example Read(**/.env), together with the sandbox. Deny rules alone have gaps: in our test, a script still read the denied files. Gaps remain with the sandbox, too: Claude Code can still read a secret that was committed to Git, and commands can read secrets in environment variables. These rules cover the folder where you start Claude Code, so start it in the top folder of the project. In a subfolder, it does not load this file. The setting blockReadsOutsideWorkingDirectories keeps the file tools out of other folders. With the sandbox on, commands cannot read your home folder either, but they can still read some folders, for example /tmp. It needs version 2.1.257 or later. The safest way is to keep real secrets off the computer or container where Claude Code runs.

The audit log in this article does not work as described. It uses two variables that do not exist, so its lines hold a time, but no tool and no result. It cannot serve as evidence. Hooks receive these details as JSON on standard input.

The article says that you must request and sign a data processing agreement. For the API and the Team and Enterprise plans, the agreement is part of Anthropic's commercial terms. Free, Pro, Max and Ultra accounts are under the consumer terms, and there each user decides in a privacy setting whether chats and code may be used to train models. The article says that the promise not to train covers Claude Code in general. That is not right for these accounts.

The article says that Amazon Bedrock keeps the processing in EU regions. Choosing a region in the EU is not enough. With cross-region inference, Amazon can process a request in other regions. An EU inference profile keeps it in Amazon's EU regions.

What to do now: replace .claudeignore with deny rules and the sandbox, and test them with a file that contains no real secret. If real secrets were within the reach of Claude Code, replace them.

The article text in this archive is kept unchanged, as part of the archive's record.

Sources: [Claude Code, permissions](https://code.claude.com/docs/en/permissions), [Claude Code, list of settings](https://code.claude.com/docs/en/settings-reference), [Claude Code, sandbox](https://code.claude.com/docs/en/sandboxing), [Claude Code, hooks, archived page of 19 April 2026](https://web.archive.org/web/20260419055638/https://code.claude.com/docs/en/hooks), [Claude Code, data usage, archived page of 14 April 2026](https://web.archive.org/web/20260414191057/https://code.claude.com/docs/en/data-usage), [Anthropic, commercial terms, archived page of 17 April 2026](https://web.archive.org/web/20260417023458/https://www.anthropic.com/legal/commercial-terms), [Amazon Bedrock, inference profiles, archived page of 23 April 2026](https://web.archive.org/web/20260423073830/https://docs.aws.amazon.com/bedrock/latest/userguide/inference-profiles-support.html)

Affected section: The statements named above
