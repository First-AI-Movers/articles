# Errata

## 2026-12-27 — EU AI Act dates corrected

Type: correction
Status: published
Editor: First AI Movers

This article says that enforcement of the EU AI Act began in January 2026. That is wrong: no part of the Act started to apply then. The Act applies in stages: prohibited practices since 2 February 2025, general-purpose AI models since 2 August 2025, transparency duties since 2 August 2026, and high-risk rules from 2 December 2027 (Annex III) and 2 August 2028 (AI in products such as medical devices).

The article text is kept unchanged, as part of the archive's record.

Sources: [Regulation (EU) 2024/1689](https://eur-lex.europa.eu/eli/reg/2024/1689/oj/eng), [Regulation (EU) 2026/1744](https://eur-lex.europa.eu/eli/reg/2026/1744/oj/eng)

Affected section: All statements about the dates, duties and fines of the EU AI Act named above

## 2026-12-27 — AI literacy duty and Copilot description corrected

Type: correction
Status: published
Editor: First AI Movers

This article says that the compliance work for internal use of Claude Code is only about the GDPR. That is incomplete. The duty to support the AI literacy of your staff under the EU AI Act applies as well.

This article describes GitHub Copilot as a tool that only completes code in the editor. That is incomplete. Copilot also has agent features.

The article text is kept unchanged, as part of the archive's record.

Sources: [Regulation (EU) 2024/1689](https://eur-lex.europa.eu/eli/reg/2024/1689/oj/eng), [Regulation (EU) 2026/1744](https://eur-lex.europa.eu/eli/reg/2026/1744/oj/eng), [GitHub Copilot features](https://docs.github.com/en/copilot/get-started/features)

Affected section: The statements named above

## 2026-12-27 — The API terms do not allow training by default

Type: correction
Status: published
Editor: First AI Movers

This article says that the default API terms allow Anthropic to use your data to improve its models. That is wrong. Under the commercial terms, which cover the API and the Team and Enterprise plans, Anthropic does not train on this data unless the customer has chosen to share it. For the Free, Pro and Max plans, each user decides in a privacy setting. Zero data retention is about how long data is stored, not about training.

The article also says that potentially destructive commands need the approval of a person by default. Update, 27 December 2026. This was right when we published it. It has changed since. Sessions in the terminal and in VS Code now normally start in "auto" mode. This applies since version 2.1.283 of 25 September 2026, and on the Pro, Max and Team plans it started even earlier. Runs with claude -p or the Agent SDK still start in the mode that asks. In this mode, Claude Code changes files in the project without asking, and a second model checks riskier actions instead of you. If a person should approve changes and commands, set "defaultMode" to "default" under "permissions" in your own settings file, ~/.claude/settings.json.

The article text in this archive is kept unchanged, as part of the archive's record.

Sources: [Claude Code, data usage, archived page of 14 April 2026](https://web.archive.org/web/20260414191057/https://code.claude.com/docs/en/data-usage), [Claude Code, permission modes](https://code.claude.com/docs/en/permission-modes), [Claude Code, version 2.1.283](https://github.com/anthropics/claude-code/releases/tag/v2.1.283)

Affected section: The statements named above
