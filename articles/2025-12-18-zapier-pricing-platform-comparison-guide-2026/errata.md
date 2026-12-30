# Errata

## 2026-12-30 — How Zapier counts tasks, and what n8n costs

Type: correction
Status: published
Editor: First AI Movers

This article counts four tasks for a Zap that watches Gmail, parses data, adds a row to Google Sheets and sends a message in Slack. That is too many. Zapier does not count the trigger, and it does not count the steps of its own Formatter. So this Zap uses two tasks per run, or three if a step that costs one task does the parsing. AI by Zapier has its own rates.

This article says that cloud plans of n8n start at USD 249 a month for 50,000 tasks. On 28 December 2026, they started at EUR 20 a month for 2,500 runs, paid yearly. We have not found the price of December 2025.

This article calls n8n open source and says that managed platforms cannot meet strict rules on data residency. n8n's code is public, but its licence limits the use, so n8n itself calls it "fair-code". And n8n says that its own cloud currently stores the data in the European Union, on Microsoft Azure. It is preparing to add other locations, so check this before you sign.

The article text in this archive is kept unchanged, as part of the archive's record.

Sources: [Zapier, how tasks are counted](https://help.zapier.com/hc/en-us/articles/8496196837261-How-is-task-usage-measured-in-Zapier), [n8n, prices](https://n8n.io/pricing/), [n8n, licence](https://docs.n8n.io/sustainable-use-license/), [n8n, security](https://n8n.io/legal/security/)

Affected section: The statements named above
