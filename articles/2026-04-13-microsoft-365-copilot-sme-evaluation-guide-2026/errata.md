# Errata

## 2026-12-27 — EU AI Act dates corrected

Type: correction
Status: published
Editor: First AI Movers

This article says that enforcement of the EU AI Act began in January 2026. That is wrong: no part of the Act started to apply then. The Act applies in stages: prohibited practices since 2 February 2025, general-purpose AI models since 2 August 2025, transparency duties since 2 August 2026, and high-risk rules from 2 December 2027 (Annex III) and 2 August 2028 (AI in products such as medical devices).

The date that this article gives for the rules on high-risk AI systems is wrong or out of date. The dates above are the current ones, set by Regulation (EU) 2026/1744 of July 2026.

The article text is kept unchanged, as part of the archive's record.

Sources: [Regulation (EU) 2024/1689](https://eur-lex.europa.eu/eli/reg/2024/1689/oj/eng), [Regulation (EU) 2026/1744](https://eur-lex.europa.eu/eli/reg/2026/1744/oj/eng)

Affected section: All statements about the dates, duties and fines of the EU AI Act named above

## 2026-12-27 — Copilot availability, data boundary and savings corrected

Type: correction
Status: published
Editor: First AI Movers

This article says that Microsoft removed the minimum of 300 seats for Copilot in late 2025. That is wrong. Microsoft removed it in January 2024.

The article says that the EU Data Boundary was complete in 2024 and that all data stays in the EU and EFTA region. That is wrong. Microsoft completed it in February 2025. Customer data and pseudonymised personal data are stored and processed in the region, but in limited security cases Microsoft can still transfer data out of it.

The article says that independent research has broadly confirmed the time savings of Copilot. We have no source for that. In a Microsoft survey of early users from 2023, 70% said that Copilot made them more productive, and the average time saved was 14 minutes per day. These are the users' own estimates.

The article values the recovered time at £100 to £133 per user per week. That is a calculation error. With 15 to 20 minutes per day at £40 per hour, it is £50 to £67.

The article says that use of Copilot for HR decisions would require a conformity assessment. For the company that uses a high-risk system, the duties from 2 December 2027 are others, such as human oversight and logs. A company that changes the purpose of a general tool in this way can also become its provider, with many more duties.

The article text is kept unchanged, as part of the archive's record.

Sources: [Regulation (EU) 2024/1689](https://eur-lex.europa.eu/eli/reg/2024/1689/oj/eng), [Regulation (EU) 2026/1744](https://eur-lex.europa.eu/eli/reg/2026/1744/oj/eng), [Microsoft survey, 2023](https://www.microsoft.com/en-us/worklab/work-trend-index/copilots-earliest-users-teach-us-about-generative-ai-at-work), [Microsoft on the seat minimum, January 2024](https://blogs.microsoft.com/blog/2024/01/15/bringing-the-full-power-of-copilot-to-more-people-and-businesses/), [Microsoft on the EU Data Boundary, February 2025](https://blogs.microsoft.com/on-the-issues/2025/02/26/microsoft-completes-landmark-eu-data-boundary-offering-enhanced-data-residency-and-transparency/)

Affected section: The statements named above

## 2026-12-27 — Copilot data can be processed outside the EU

Type: correction
Status: published
Editor: First AI Movers

This article says that Microsoft processes the data of Copilot within the EU and EFTA for European customers. That was not complete. Microsoft 365 Copilot did belong to Microsoft's EU Data Boundary, but there were exceptions that you should check. Our correction above names only one exception, for security cases. There are more.

Web search: Copilot can send search queries to Bing. Microsoft says that the EU Data Boundary and its data protection addendum do not apply to these queries. Copilot writes them itself, from the prompt and sometimes from your company data. Microsoft removes user and tenant names, but words from the prompt can still be personal data. If the administrator sets nothing, web search is normally available. Check the policy "Allow web search in Copilot".

Models of Anthropic: in April 2026 they were outside the EU Data Boundary. They were off by default for customers in the EU, but an administrator could switch them on. Check the setting "AI providers operating as Microsoft subprocessors".

Flex routing: on 3 April 2026, Microsoft had already announced a setting that allows it to process prompts, answers and the company data that Copilot uses for them outside the EU, in the United States, Canada or Australia, when demand is very high. It took effect on 17 April 2026, after this article.

Update, 17 April 2026: flex routing took effect. It is on by default for customers whose tenant was created after 25 March 2026. Microsoft told customers with an older tenant in a message which default applies to them. For some of them it was on, too. So check the setting in every case: in the Microsoft 365 admin center, under Copilot, Settings, "Flex routing during peak load periods". Choose "Do not allow flex routing" if the processing must stay in the EU.

Update, 9 December 2026: two models of Anthropic, Claude Opus 5.5 and Claude Sonnet 5.5, can now be used inside the EU Data Boundary. If your administrator had switched the models of Anthropic on before that day, the models outside it stay allowed until you choose "Models hosted within the EU". Flex routing applies to these two models as well, so switch it off if all processing must stay in the EU.

The article text in this archive is kept unchanged, as part of the archive's record.

Sources: [Microsoft, What is the EU Data Boundary](https://learn.microsoft.com/en-us/privacy/eudb/eu-data-boundary-learn), [Microsoft, web search in Copilot, archived page of 10 April 2026](https://web.archive.org/web/20260410154429/https://learn.microsoft.com/en-us/microsoft-365/copilot/manage-public-web-access), [Microsoft, Anthropic as a subprocessor, archived page of 15 April 2026](https://web.archive.org/web/20260415153642/https://learn.microsoft.com/en-us/microsoft-365/copilot/connect-to-ai-subprocessor), [Microsoft, flex routing, archived page of 6 April 2026](https://web.archive.org/web/20260406093719/https://learn.microsoft.com/en-us/microsoft-365/copilot/copilot-flex-routing), [Microsoft, message MC1269223 of 3 April 2026, copy on another website](https://msmessagecenter.com/MC1269223), [Microsoft, flex routing, current page](https://learn.microsoft.com/en-us/copilot/manage/copilot-flex-routing), [Microsoft, models of Anthropic, current page](https://learn.microsoft.com/en-us/copilot/implement/connect-to-ai-subprocessor)

Affected section: The statements named above
