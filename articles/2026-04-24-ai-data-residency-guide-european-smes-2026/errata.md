# Errata

## 2026-12-27 — Classification duty and dates under the EU AI Act

Type: correction
Status: published
Editor: First AI Movers

This article says that you must classify each AI tool that assists in decisions on hiring, credit or performance under the EU AI Act, and maintain records. That is not exact. Such a tool can be high-risk. The duties for companies that use high-risk systems, such as keeping logs, start on 2 December 2027.

The article text is kept unchanged, as part of the archive's record.

Sources: [Regulation (EU) 2024/1689](https://eur-lex.europa.eu/eli/reg/2024/1689/oj/eng), [Regulation (EU) 2026/1744](https://eur-lex.europa.eu/eli/reg/2026/1744/oj/eng)

Affected section: The statements named above

## 2026-12-27 — Copilot data can be processed outside the EU

Type: correction
Status: published
Editor: First AI Movers

This article calls Copilot for Microsoft 365, set to an EU data location, a straightforward way to keep data in the EU. That was not complete. Microsoft 365 Copilot did belong to Microsoft's EU Data Boundary, but there were exceptions that you should check.

Web search: Copilot can send search queries to Bing. Microsoft says that the EU Data Boundary and its data protection addendum do not apply to these queries. Copilot writes them itself, from the prompt and sometimes from your company data. Microsoft removes user and tenant names, but words from the prompt can still be personal data. If the administrator sets nothing, web search is normally available. Check the policy "Allow web search in Copilot".

Models of Anthropic: in April 2026 they were outside the EU Data Boundary. They were off by default for customers in the EU, but an administrator could switch them on. Check the setting "AI providers operating as Microsoft subprocessors".

Flex routing: since 17 April 2026, a setting allows Microsoft to process prompts, answers and the company data that Copilot uses for them outside the EU, in the United States, Canada or Australia, when demand is very high. It is on by default for customers whose tenant was created after 25 March 2026. Microsoft told customers with an older tenant in a message which default applies to them. For some of them it was on, too. So check the setting in every case: in the Microsoft 365 admin center, under Copilot, Settings, "Flex routing during peak load periods". Choose "Do not allow flex routing" if the processing must stay in the EU.

Update, 9 December 2026: two models of Anthropic, Claude Opus 5.5 and Claude Sonnet 5.5, can now be used inside the EU Data Boundary. If your administrator had switched the models of Anthropic on before that day, the models outside it stay allowed until you choose "Models hosted within the EU". Flex routing applies to these two models as well, so switch it off if all processing must stay in the EU.

The article text in this archive is kept unchanged, as part of the archive's record.

Sources: [Microsoft, privacy of Microsoft 365 Copilot, archived page of 24 April 2026](https://web.archive.org/web/20260424174801/https://learn.microsoft.com/en-us/microsoft-365/copilot/microsoft-365-copilot-privacy), [Microsoft, What is the EU Data Boundary](https://learn.microsoft.com/en-us/privacy/eudb/eu-data-boundary-learn), [Microsoft, web search in Copilot, archived page of 15 April 2026](https://web.archive.org/web/20260415153642/https://learn.microsoft.com/en-us/microsoft-365/copilot/manage-public-web-access), [Microsoft, Anthropic as a subprocessor, archived page of 15 April 2026](https://web.archive.org/web/20260415153642/https://learn.microsoft.com/en-us/microsoft-365/copilot/connect-to-ai-subprocessor), [Microsoft, flex routing, archived page of 6 April 2026](https://web.archive.org/web/20260406093719/https://learn.microsoft.com/en-us/microsoft-365/copilot/copilot-flex-routing), [Microsoft, message MC1269223 of 3 April 2026, copy on another website](https://msmessagecenter.com/MC1269223), [Microsoft, flex routing, current page](https://learn.microsoft.com/en-us/copilot/manage/copilot-flex-routing), [Microsoft, models of Anthropic, current page](https://learn.microsoft.com/en-us/copilot/implement/connect-to-ai-subprocessor)

Affected section: The statements named above
