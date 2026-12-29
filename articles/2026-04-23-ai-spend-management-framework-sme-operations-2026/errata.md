# Errata

## 2026-12-29 — A budget in Azure does not stop the spending by itself

Type: correction
Status: published
Editor: First AI Movers

This article says that Anthropic, OpenAI and Azure support monthly caps that cut off access. For Azure budgets, that is wrong. An Azure budget does not stop your spending by itself: Microsoft says that your resources are not affected and your consumption is not stopped when a budget is exceeded. A budget can also start actions, for example one that switches off virtual machines, but you have to set these up and test them. They can come a day or more late, because Azure needs 8 to 24 hours for its cost data and checks a budget every 24 hours. Switching off a machine does not by itself stop the use of an AI service.

At OpenAI, a spend alert does not stop requests either. On 28 December 2026, a monthly spend limit for an organization or a project stops them only if you turn on "Enforce a hard limit". Even then, the spending can go slightly over the limit. A hard limit can also stop a live product.

For Anthropic, the statement is right: when an organization reaches the monthly spend cap of its tier, its use of the API pauses until the next month, unless it gets a higher limit. You can also set a lower limit of your own, which stops requests, too. Organizations on the Custom tier have no such cap.

The article text in this archive is kept unchanged, as part of the archive's record.

Sources: [Microsoft, budgets in Azure](https://learn.microsoft.com/en-us/azure/cost-management-billing/costs/tutorial-acm-create-budgets), [Microsoft, actions at a budget threshold](https://learn.microsoft.com/en-us/azure/cost-management-billing/manage/cost-management-budget-scenario), [OpenAI, spend limits of projects](https://help.openai.com/en/articles/9186755-managing-projects-in-the-api-platform), [OpenAI, usage and spend limits](https://help.openai.com/en/articles/6614457-why-am-i-getting-an-error-message-stating-that-ive-reached-my-usage-limit), [Anthropic, spend limits](https://platform.claude.com/docs/en/api/rate-limits)

Affected section: The statements named above
