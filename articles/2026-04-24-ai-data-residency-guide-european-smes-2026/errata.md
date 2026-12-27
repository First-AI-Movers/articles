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

## 2026-12-27 — Withdrawn: wrong about where four providers store data

Type: retraction
Status: published
Editor: First AI Movers
Description: Withdrawn. This guide described the storage and location of data at four AI providers wrongly.

For Microsoft 365 Copilot, see the separate note on this page. We withdraw this guide. Do not use it to decide where personal data may go. It covers OpenAI, Anthropic, Google and Microsoft. Check the current pages of your provider and your contract instead. These statements were wrong when we published it in April 2026:

OpenAI API: the article says that nothing is stored by default and that OpenAI itself offers no location in the EU. By default, OpenAI kept logs for up to 30 days to detect abuse, and longer if the law required it. Some functions stored more: the Responses API kept answers for at least 30 days by default, and other functions kept data until it was deleted. Storing nothing needed the approval of OpenAI, and did not work with every function. OpenAI did offer storage and processing in Europe through its own API, also after approval and only for certain models and functions. Data about accounts and use could still be stored elsewhere.

ChatGPT Enterprise: the article says that prompts and answers are not stored after the session. Conversations were stored in the workspace. Storage in Europe was offered to new Enterprise and Edu workspaces. Running the model in Europe was a separate option for eligible customers, and other processing steps could still take place outside Europe.

Claude Free and Pro: the article says that prompts and answers are kept for 30 days. The 30 days start only when the user deletes a chat. Anthropic then removes it from its storage systems within 30 days. There are exceptions: if the user allows the use of chats to improve the models, Anthropic can keep them for up to 5 years in a form without direct identification. Chats that its systems mark as a breach of its rules can be kept for up to 2 years.

Claude Team and API: these work differently. In Claude Team, chats also stay in the product, and are removed within 30 days after deletion. For the API, Anthropic deletes prompts and answers within 30 days, unless another period is agreed, a function stores data for longer, or the law or its rules require it. The exception of 2 years applies here too.

These statements were not complete:

Claude on Amazon Bedrock: choosing a region in the EU is not enough. With cross-region inference, Amazon can process a request in other regions, and a global profile includes regions worldwide. An EU profile keeps the processing in the EU regions of Amazon, but not always in the region that you chose. The answer in the FAQ that prompts are processed in the selected region is therefore not complete.

Azure OpenAI: the region alone does not decide. A global deployment can process data in any Azure region. A regional deployment in an EU region or an EU data zone keeps the processing of prompts in the EU. An EU data zone can use any EU member state. Batch jobs are also global, unless you choose the data zone type.

Google Workspace: the location depends on the edition. Business Starter offered no choice of region. Business Standard, Business Plus and Enterprise Standard offered it for storage only. The choice of a region for processing needed Enterprise Plus or an extra package. The prompts and answers of Gemini in Workspace were on the list of covered data.

Google Vertex AI: choose an endpoint for the EU. With the global endpoint, you cannot control where the request is processed.

The article says that OpenAI uses the EU-US Data Privacy Framework for transfers. On 27 December 2026, we found no active entry for OpenAI in the list of this framework. We did not check what the list showed in April 2026.

The article also needs these corrections on the GDPR. The GDPR does not require you to keep personal data in the EU. Article 44 and the following articles allow a transfer to another country under conditions. Another law, a contract or a client can ask for more. Health data, and biometric data used to identify a person, may not be processed unless an exception in Article 9(2) applies; financial data is not in this group. You are the controller because you decide why and how the data is processed, with or without a contract. If the vendor processes the data for you and there is no contract, that is a separate breach of Article 28(3). The record under Article 30 must also name the groups of people concerned, the recipients and the transfers to other countries. The GDPR protects all people whose data your company in the EU processes, not only residents of the EU.

The article text in this archive is kept unchanged, as part of the archive's record.

Sources: [Data Privacy Framework, list of participants, read on 27 December 2026](https://www.dataprivacyframework.gov/list), [OpenAI, your data, archived page of 24 April 2026](https://web.archive.org/web/20260424064348/https://developers.openai.com/api/docs/guides/your-data), [OpenAI, location of ChatGPT data, archived page of 4 April 2026](https://web.archive.org/web/20260404094118/https://help.openai.com/en/articles/9903489-data-residency-and-inference-residency-for-chatgpt), [Anthropic, how long data is stored, archived page of 14 April 2026](https://web.archive.org/web/20260414191145/https://privacy.claude.com/en/articles/10023548-how-long-do-you-store-my-data), [Amazon Bedrock, inference profiles, archived page of 23 April 2026](https://web.archive.org/web/20260423073830/https://docs.aws.amazon.com/bedrock/latest/userguide/inference-profiles-support.html), [Microsoft, deployment types, archived page of 26 April 2026](https://web.archive.org/web/20260426163819/https://learn.microsoft.com/en-us/azure/foundry/foundry-models/concepts/deployment-types), [Google Workspace, data regions, archived page of 10 May 2026](https://web.archive.org/web/20260510013010/https://knowledge.workspace.google.com/admin/compliance/data-covered-by-data-regions), [Google Workspace, editions compared, archived page of 10 May 2026](https://web.archive.org/web/20260510012943/https://knowledge.workspace.google.com/admin/compliance/compare-data-region-features-across-google-workspace-editions), [Google Vertex AI, locations, archived page of 21 April 2026](https://web.archive.org/web/20260421062319/https://docs.cloud.google.com/vertex-ai/generative-ai/docs/learn/locations), [Microsoft, flex routing, archived page of 6 April 2026](https://web.archive.org/web/20260406093719/https://learn.microsoft.com/en-us/microsoft-365/copilot/copilot-flex-routing), [Microsoft 365 Copilot, privacy, archived page of 20 April 2026](https://web.archive.org/web/20260420064520/https://learn.microsoft.com/en-us/microsoft-365/copilot/microsoft-365-copilot-privacy), [Microsoft, Anthropic as a subprocessor, archived page of 19 May 2026](https://web.archive.org/web/20260519232732/https://learn.microsoft.com/en-us/microsoft-365/copilot/connect-to-ai-subprocessor), [Amazon Bedrock, inference within a geography, archived page of 23 April 2026](https://web.archive.org/web/20260423073830/https://docs.aws.amazon.com/bedrock/latest/userguide/geographic-cross-region-inference.html), [Anthropic, how long data of organisations is stored, archived page of 23 April 2026](https://web.archive.org/web/20260423061003/https://privacy.claude.com/en/articles/7996866-how-long-do-you-store-my-organization-s-data), [GDPR, Regulation (EU) 2016/679](https://eur-lex.europa.eu/eli/reg/2016/679/oj/eng)

Affected section: Whole article
