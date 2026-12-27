# Errata

## 2026-12-27 — CLAUDE.md does not enforce limits, and the price is wrong

Type: correction
Status: published
Editor: First AI Movers

This article calls the file CLAUDE.md the boundary for what the AI can do in your code. That is wrong, and it can leave a team without real limits. CLAUDE.md is a text with instructions. Anthropic says that Claude treats it as context and that it is not enforced. Limits that Claude Code enforces are set in its settings, with permission rules that allow, ask or deny. Set limits for folders and commands there, and use CLAUDE.md for conventions. These rules have gaps, too. A rule that forbids reading a file stops the file tools of Claude Code, but a script that Claude runs can still open the file. The sandbox for commands adds limits, but it is off until you switch it on, and by default it still lets commands read most files. Anthropic says that it is not a security boundary. Keep passwords, keys and secret files out of the reach of Claude Code, for example by running it in a container or virtual machine that does not contain them. Ask your technical lead for these permission rules, not only for CLAUDE.md.

The price is wrong, too. In April 2026, the Pro plan included Claude Code and cost USD 20 a month, not about EUR 100. USD 100 was the starting price of the Max plan. The amounts for teams of 5 and 10 people are therefore wrong for the Pro plan.

The article text in this archive is kept unchanged, as part of the archive's record.

Sources: [Claude Code, memory, archived page of 16 April 2026](https://web.archive.org/web/20260416200957/https://code.claude.com/docs/en/memory), [Claude Code, permissions](https://code.claude.com/docs/en/permissions), [Claude Code, sandbox](https://code.claude.com/docs/en/sandboxing), [Anthropic, prices, archived page of 11 April 2026](https://web.archive.org/web/20260411004030/https://claude.com/pricing)

Affected section: The statements named above

## 2026-12-27 — Claude Code does use the network

Type: correction
Status: published
Editor: First AI Movers

This article says that Claude Code does not access external systems and has no internet access by default. That is wrong. It sends your instructions and the code that it reads to the model over the network. It also has tools for the web, and it can run commands that use the network. In April 2026, it asked for your approval before it used these tools. Today, sessions normally start in "auto" mode, where a second model decides instead of you. The network limit of the sandbox is off until you switch it on.

The article text in this archive is kept unchanged, as part of the archive's record.

Sources: [Claude Code, security, archived page of 16 April 2026](https://web.archive.org/web/20260416183201/https://code.claude.com/docs/en/security), [Claude Code, data usage, archived page of 14 April 2026](https://web.archive.org/web/20260414191057/https://code.claude.com/docs/en/data-usage)

Affected section: The statements named above

## 2026-12-27 — Individual Claude plans are not for company work in the EEA and Switzerland

Type: correction
Status: published
Editor: First AI Movers

This article names individual licences, where engineers use their own Claude Pro plan, as one way for a company. Anthropic's consumer terms cover individual plans such as Claude Pro and Max. The version for the EEA and Switzerland, effective 8 October 2025, says that you may not use them "for any commercial or business purposes". A help page of Anthropic says "at work and at home" and does not mention this limit. We follow the terms. A company in this region should compare the Team plan, the Enterprise plan and the API.

The article text in this archive is kept unchanged, as part of the archive's record.

Sources: [Anthropic, consumer terms, version for the EEA and Switzerland](https://www.anthropic.com/legal/consumer-terms), [Anthropic, help page on Claude Code with Pro, Max and Ultra](https://support.claude.com/en/articles/11145838-use-claude-code-with-your-pro-max-or-ultra-plan)

Affected section: The statements named above
