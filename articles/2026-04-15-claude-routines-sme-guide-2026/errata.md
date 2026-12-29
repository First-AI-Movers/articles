# Errata

## 2026-12-29 — Withdrawn: wrong about what Claude routines are

Type: retraction
Status: published
Editor: First AI Movers
Description: Withdrawn. This guide described Claude routines wrongly: they are automations, not saved instructions.

We withdraw this guide. It says that Claude routines are saved instructions, that they do not run on a schedule or react to events, and that they do not fetch data. The opposite is true.

A routine is an automation in Claude Code. It normally runs in Anthropic's cloud: on a schedule, when another program calls it, or when something happens in a GitHub repository. Nobody has to start each run. Anthropic now calls it a cloud scheduled task. On 28 December 2026, it was still a research preview.

A routine can read from connected services and write to them. When you create one, all your connected services are included by default. If you use routines, open each one and remove every connection that it does not need. Owners of Team and Enterprise plans can switch the function off for everybody.

Do not use the other advice in this guide on plans, sharing and set-up either. Read Anthropic's page.

The article text in this archive is kept unchanged, as part of the archive's record.

Sources: [Anthropic, scheduled tasks in the cloud, formerly routines](https://code.claude.com/docs/en/routines)

Affected section: The statements named above
