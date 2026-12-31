/**
 * Everyday themes for Ask, without a model.
 *
 * People ask "can I put customer details into ChatGPT"; the article that helps is called
 * "How to Write an AI Use Policy European Employees Will Actually Follow". No word matching
 * finds that. Each theme therefore names the words people use and the articles that help,
 * chosen by hand from each article's opening, section headings and correction notes.
 * Articles that were withdrawn, or whose note says not to rely on them, are left out.
 *
 * A theme without a good article is not listed: Ask then says that it found nothing.
 */
export interface Theme {
  name: string;
  /** Every pattern must be in the question. */
  words: RegExp[];
  /** Slugs, the most useful first. */
  articles: string[];
  /** The words are clear enough without "AI" or a tool's name in the question. */
  clear?: boolean;
  /** People ask this about "it" and mean AI: "how much does it cost per month". */
  aboutIt?: boolean;
}

export const THEMES: Theme[] = [
  // Narrow subjects first: the first article of an earlier theme is shown first.
  {
    name: "translating company texts",
    words: [/\b(?:translat\w+|multilingual)\b/i, /^(?!.*\b(?:jira|tickets?)\b)/i],
    articles: ["ai-translation-tools-multilingual-european-smes-2026"],
  },
  {
    name: "translating company texts, no tool named",
    words: [
      /\btranslat(?:e|es|ed|ing|ions?)\b/i,
      /\b(?:web ?sites?|web ?shop|manuals?|brochures?|menus?|catalogues?|contracts?|offers?|quotes?|e-?mails?|product \w+|descriptions?|customers?|clients?|guests?|suppliers?|company|business|marketing)\b/i,
      /^(?!.*\b(?:certified|sworn|birth|marriage|divorce|passport|visa|court|songs?|poems?|tattoos?|lyrics|degree|diploma)\b)/i,
    ],
    articles: ["ai-translation-tools-multilingual-european-smes-2026"],
    clear: true,
  },
  {
    name: "in-house legal work",
    words: [/\b(?:in.house (?:counsel|lawyers?|legal)|general counsel|legal (?:team|department|operations)|review(?:ing)? (?:\w+ ){0,3}(?:contracts?|ndas?|agreements?)|(?:contracts?|ndas?) review)\b/i],
    articles: ["ai-tools-for-legal-operations-european-smes-2026", "ai-governance-legal-smes-eu-ai-act-2026"],
  },
  {
    name: "law firms and confidential files",
    words: [/\b(?:privileged?|law (?:firms?|office|practice)|lawyers?|solicitors?|attorneys?|barristers?|notar(?:y|ies)|paralegals?|(?:bar association|bar council)|professional secrecy|legal (?:work|research|files?|documents?|advice))\b/i],
    articles: [
      "ai-governance-legal-smes-eu-ai-act-2026",
      "shadow-ai-legal-governance-european-smes-2026",
      "ai-tools-for-legal-operations-european-smes-2026",
    ],
  },
  {
    name: "text from scans, photos and handwriting",
    words: [
      /\b(?:ocr|scan(?:s|ned|ning)?|hand.?writ\w+|digiti[sz]\w+|(?:photos?|pictures?|photographs?) of|photographed|paper (?:files?|forms?|documents?|records?|archives?|notes?))\b/i,
      /^(?!.*\b(?:invoices?|receipts?|vulnerabilit\w+|security|malware|virus|code|qr|repos?|medical|brain|mri|x.?rays?)\b)/i,
    ],
    articles: ["open-source-ocr-dots-ocr-multilingual-automation", "ai-tools-finance-accounting-european-smes-2026"],
  },
  {
    name: "text from scans, no tool named",
    words: [
      /\b(?:ocr|scan(?:s|ned|ning)?|hand.?written|(?:photos?|pictures?|photographs?) of|photographed)\b/i,
      /\b(?:text|data|excel|spreadsheets?|searchable|computer|system|database|digital|ocr)\b/i,
      /\b(?:read|get(?:ting)?|extract\w*|turn(?:ing)?|convert\w*|pull(?:ing)?|typ(?:e|ing)|cop(?:y|ying)|mak(?:e|ing)|put(?:ting)?|recogni[sz]\w+|ocr)\b/i,
      /^(?!.*\b(?:invoices?|receipts?|vulnerabilit\w+|security|malware|virus|code|qr|medical|brain|mri|ct|x.?rays?|hospital|doctor|passport|airport)\b)/i,
    ],
    articles: ["open-source-ocr-dots-ocr-multilingual-automation", "ai-tools-finance-accounting-european-smes-2026"],
    clear: true,
  },
  {
    name: "a machine that answers the phone",
    words: [
      /\b(?:(?:answer\w*|pick(?:s|ing)? up|handl(?:e|es|ing)) (?:\w+ ){0,3}(?:phones?|telephones?|calls?)|(?:take|takes|taking) (?:(?:our|my|the|incoming|phone|customer) ){0,3}calls?|phone (?:calls?|lines?|agents?|bots?|assistants?|system)|voice (?:ai|agents?|bots?|assistants?)|missed calls?|voicemail|by phone|phone answering|call cent(?:re|er)s?|(?:ai|virtual|digital) receptionists?)\b/i,
      /^(?!.*\b(?:scam\w*|fake|fraud\w*|notes?|transcri\w+|summar\w+|minutes)\b)/i,
    ],
    articles: ["ai-tools-customer-service-helpdesk-european-smes-2026", "lindy-ai-agents-automation-guide-2026"],
  },
  {
    name: "a machine that answers the phone, no tool named",
    words: [
      /\b(?:it|robots?|bots?|computers?|machines?|software|system|something|automatic\w*|automated?|virtual|voice (?:agents?|bots?|assistants?))\b(?: \w+){0,4} (?:answer\w*|pick(?:s|ing)? up|handl(?:e|es|ing)|take|takes) (?:(?:our|my|the|incoming|phone|telephone|customer|all) ){0,3}(?:phones?|telephones?|calls?)\b/i,
      /^(?!.*\b(?:scam\w*|fake|fraud\w*|voicemail|iphone|android|samsung)\b)/i,
    ],
    articles: ["ai-tools-customer-service-helpdesk-european-smes-2026", "lindy-ai-agents-automation-guide-2026"],
    clear: true,
  },
  {
    name: "customer data in AI tools",
    words: [
      /\b(?:customers?|clients?|guests?|donors?|members?|personal|confidential|sensitive|private|company|patients?)(?:'s|s')?(?: \w+)? (?:data|details?|information|info|documents?|files?|e-?mails?|names|records?|contracts?|drawings?|invoices?)\b/i,
      /\b(?:put(?:ting)?|past(?:e|ing)|upload(?:ing)?|enter(?:ing)?|typ(?:e|ing)|copy(?:ing)?|shar(?:e|ing)|giv(?:e|ing)|feed(?:ing)?|safe(?:ly)?|allowed|legal|use|using)\b/i,
    ],
    articles: [
      "ai-use-policy-template-european-employees-2026",
      "ai-data-governance-framework-european-smes-2026",
      "shadow-ai-detection-governance-european-smes-2026",
    ],
  },
  {
    name: "what the vendor does with our data",
    words: [
      /\b(?:data|information|chats?|inputs?|documents?)\b/i,
      /\b(?:train(?:s|ed|ing)?|stored?|stores|storage|kept|servers?|where (?:is|does|do|are))\b/i,
      /\b(?:our|my|your|their|company|companies|vendors?|providers?)\b/i,
    ],
    articles: [
      "ai-vendor-contract-template-gdpr-european-smes-2026",
      "ai-data-governance-framework-european-smes-2026",
      "local-ai-for-european-smes-privacy-sovereignty",
    ],
  },
  {
    name: "GDPR",
    words: [/\b(?:gdpr|data protection|privacy (?:law|rules?))\b/i],
    articles: [
      "ai-data-governance-framework-european-smes-2026",
      "ai-vendor-contract-template-gdpr-european-smes-2026",
      "ai-use-policy-template-european-employees-2026",
    ],
  },
  {
    name: "staff using their own AI tools",
    words: [
      /\b(?:staff|employees?|team|colleagues?|workers?|people|associates|lawyers)\b/i,
      /\b(?:on their own|own (?:phones?|accounts?|tools?|devices?|laptops?)|secretly|without (?:asking|telling|permission|approval)|already us(?:e|ing)|unapproved|free (?:ai|versions?|accounts?|tools?)|behind)\b/i,
    ],
    articles: [
      "shadow-ai-detection-governance-european-smes-2026",
      "shadow-ai-escalation-framework-european-smes",
      "ai-use-policy-template-european-employees-2026",
    ],
  },
  {
    name: "rules for staff",
    words: [
      /\b(?:polic(?:y|ies)|rules?|guidelines?|allowed to|do'?s and don'?ts)\b/i,
      /\b(?:staff|employees?|team|office|company|business|workers?|people|template|simple|write|set|colleagues?)\b/i,
      /^(?!.*\b(?:eu|europe|european|law|act)\b)/i,
    ],
    articles: [
      "ai-use-policy-template-european-employees-2026",
      "ai-acceptable-use-policy-engineering-teams",
      "ai-governance-framework-european-sme-2026",
    ],
  },
  {
    name: "governance",
    words: [/\b(?:govern(?:s|ed|ing|ance)?|oversight|who (?:is|should be) responsible|in charge of|keep control)\b/i],
    articles: [
      "ai-governance-framework-european-sme-2026",
      "ai-use-policy-template-european-employees-2026",
      "ai-data-governance-framework-european-smes-2026",
    ],
  },
  {
    name: "EU AI Act",
    words: [/\b(?:(?:eu |european )?ai act|(?:european|eu|new) (?:\w+ )?ai (?:law|rules?|regulations?)|(?:eu|european) (?:law|laws|rules?|regulations?) (?:on|for|about) ai|ai (?:law|laws|regulations?)|legally (?:have|need|required))\b/i],
    articles: [
      "eu-ai-act-august-2026-what-european-smes-must-do-now",
      "eu-ai-act-operational-checklist-belgian-smes-2026",
      "ai-governance-framework-european-sme-2026",
    ],
    clear: true,
  },
  {
    name: "telling clients that we use AI",
    words: [/\b(?:tell(?:ing)?|inform|disclose)\b/i, /\b(?:customers?|clients?|guests?|patients?)\b/i, /\b(?:we|i|our)\b.*\b(?:use|using|used)\b/i],
    articles: ["ai-use-policy-template-european-employees-2026", "ai-tools-customer-service-helpdesk-european-smes-2026"],
  },
  {
    name: "safe to use at work",
    words: [/\b(?:safe(?:ly)?|secure|risky|dangerous|risks?)\b/i, /\b(?:chat ?gpt|copilot|claude|gemini|ai(?: tools?)?)\b/i, /\b(?:staff|work|office|company|business|employees|team|documents?)\b/i, /^(?!.*\b(?:code|coding|agents?|developers?)\b)/i],
    articles: [
      "ai-use-policy-template-european-employees-2026",
      "shadow-ai-detection-governance-european-smes-2026",
      "ai-data-governance-framework-european-smes-2026",
    ],
  },
  {
    name: "telling people that they talk to a machine",
    words: [
      /\b(?:tell(?:ing)?|inform|disclos(?:e|ure|ing)|label|admit|say|know|mention)\b/i,
      /\b(?:chat ?bots?|robots?|bots?|talking to|chatting with|written by ai|made (?:with|by) ai|ai.generated)\b/i,
      /\b(?:customers?|people|visitors?|clients?|guests?|they|users?|everyone|website|have to|need to|must)\b/i,
    ],
    articles: [
      "ai-tools-customer-service-helpdesk-european-smes-2026",
      "ai-use-policy-template-european-employees-2026",
    ],
    clear: true,
  },
  {
    name: "training people",
    words: [
      /\b(?:train(?:ing)?|teach(?:ing)?|learn(?:ing)?|courses?|literacy|upskill(?:ing)?|workshops?|skills?)\b/i,
      /\b(?:staff|employees?|team|people|colleagues?|workers?|myself|we|literacy|everyone)\b/i,
      /^(?!.*\btrain (?:its|their|the|an?|ai)\b)(?!.*\b(?:our|my|company) data\b)/i,
    ],
    articles: [
      "ai-literacy-the-ultimate-sme-playbook-for-building-future-ready-teams-in-2025",
      "ai-literacy-eu-ai-act-article-4-smb-guide",
      "building-your-sme-ai-literacy-program-complete-step-by-step-framework-for-2025",
    ],
  },
  {
    name: "where to start",
    words: [
      /\b(?:(?:where|how|what)\b.*\b(?:start|begin|first)|first (?:steps?|project|thing|task)|get(?:ting)? started|start(?:ing)? with ai|new to ai|adoption|introduce ai|roadmap)\b/i,
      /^(?!.*\b(?:cost|price|pay|budget)\b)/i,
    ],
    articles: [
      "first-90-days-ai-adoption-checklist-european-smes-2026",
      "before-you-automate-a-workflow-7-questions",
      "ai-use-cases-pay-for-themselves-90-days-european-smes-2026",
    ],
  },
  {
    name: "what it costs",
    words: [/\b(?:costs?|prices?|pric(?:ey|ing)|budget|expensive|cheap(?:er|est)?|spend(?:ing)?|subscriptions?|(?:how much|expect to|have to|gonna) (?:\w+ ){0,3}pay|per month|each month|worth paying)\b/i],
    articles: [
      "ai-vendor-tco-hidden-costs-european-smes-2026",
      "ai-spend-audit-checklist-european-smes-2026",
      "ai-use-cases-pay-for-themselves-90-days-european-smes-2026",
    ],
    aboutIt: true,
  },
  {
    name: "whether it pays off",
    words: [/\b(?:roi|return on investment|pa(?:y|ys|id|ying) off|payback|worth (?:it|the money)|business case|sav(?:e|es|ing) (?:\w+ ){0,3}(?:time|money|hours)|waste of money)\b/i],
    articles: [
      "ai-roi-business-case-european-smes-2026",
      "ai-use-cases-pay-for-themselves-90-days-european-smes-2026",
      "ai-spend-audit-checklist-european-smes-2026",
    ],
    aboutIt: true,
  },
  {
    name: "invoices and bookkeeping",
    words: [/\b(?:invoices?|invoicing|book ?keeping|accounting|accountants?|receipts?|expenses|vat returns?|accounts payable|late pay\w+|late.paying|cash.?flow|book ?keepers?)\b/i],
    articles: [
      "ai-tools-finance-accounting-european-smes-2026",
      "ai-use-cases-pay-for-themselves-90-days-european-smes-2026",
    ],
  },
  {
    name: "typing invoices by hand",
    words: [/\b(?:invoices?|receipts?)\b/i, /\b(?:by hand|typ(?:e|ing)|automat\w+|scan\w*|read)\b/i],
    articles: [
      "ai-tools-finance-accounting-european-smes-2026",
      "open-source-ocr-dots-ocr-multilingual-automation",
      "ai-use-cases-pay-for-themselves-90-days-european-smes-2026",
    ],
    clear: true,
  },
  {
    name: "worried or sceptical people",
    words: [
      /\b(?:sceptic\w*|skeptic\w*|afraid|scared|fears?|worr(?:y|ied|ies)|resist\w*|refus\w+|hates?|replac(?:e|ed|ing)|los(?:e|ing) (?:\w+ )?jobs?|take (?:\w+ ){0,3}jobs?|jobs? (?:safe|at risk|gone)|actually use it|get (?:my|our|the) (?:\w+ )?(?:staff|team|colleagues?|people|employees|guys) to|(?:won'?t|don'?t want to) use|on board)\b/i,
      /\b(?:staff|team|colleagues?|people|employees|workers?|jobs?|they|we|i|my)\b/i,
    ],
    articles: [
      "ai-change-management-european-sme-teams-2026",
      "ai-adoption-fears-european-sme-leaders-honest-guide-2026",
    ],
    aboutIt: true,
  },
  {
    name: "telling staff about AI",
    words: [/\btell(?:ing)?\b/i, /\b(?:staff|team|employees|colleagues)\b/i, /\b(?:start(?:ing)?|using|use|introduc\w+)\b/i],
    articles: ["ai-change-management-european-sme-teams-2026", "ai-use-policy-template-european-employees-2026"],
  },
  {
    name: "planning and operations",
    words: [/\b(?:rotas?|rosters?|shifts?|schedul\w+|planning|forecast\w*|predict\w*|guess how|stock|inventory|operations|paperwork|purchas\w+|orders)\b/i, /^(?!.*\b(?:claude code|cash.?flow|social media|posts?)\b)/i],
    articles: ["ai-for-operations-managers-european-smes-2026", "before-you-automate-a-workflow-7-questions"],
  },
  {
    name: "marketing",
    words: [/\b(?:marketing|social media|instagram|facebook|linkedin posts?|posts|advert(?:s|ising)?|newsletters?|product (?:texts?|descriptions?)|seo|blog)\b/i],
    articles: ["ai-tools-for-marketing-european-smes-2026"],
  },
  {
    name: "shops and food",
    words: [/\b(?:bakery|bakeries|bake|baker|bread|shops?|web ?shop|retail\w*|restaurants?|caf(?:e|é)s?|store)\b/i],
    articles: ["ai-tools-european-retail-ecommerce-smes-2026", "ai-use-cases-pay-for-themselves-90-days-european-smes-2026"],
  },
  {
    name: "transport and logistics",
    words: [/\b(?:logistics|transport\w*|fleets?|drivers?|route planning|routes?|shipments?|deliver(?:y|ies)|warehouses?|hauliers?|trucks?|freight)\b/i],
    articles: ["ai-consulting-malmo-logistics-smes-2026", "ai-for-operations-managers-european-smes-2026"],
  },
  {
    name: "data in poor order",
    words: [/\bdata\b/i, /\b(?:mess(?:y)?|clean(?:ing|ed)?|quality|spread (?:over|across)|all over|in order|ready|duplicates?|fix)\b/i],
    articles: ["ai-data-quality-framework-european-smes-2026", "before-you-automate-a-workflow-7-questions"],
    clear: true,
  },
  {
    name: "Copilot in the office programs",
    words: [/\bcopilot\b/i, /\b(?:excel|word|outlook|teams|office|sharepoint|365|microsoft)\b/i],
    articles: ["microsoft-365-copilot-sme-evaluation-guide-2026", "microsoft-365-copilot-governance-european-smes-2026"],
  },
  {
    name: "answering customers",
    words: [
      /\b(?:customer (?:service|support|questions?|e-?mails?|enquir\w+|inquir\w+)|help ?desk|support tickets?|(?:answer\w*|repl(?:y|ies|ying)|respond\w*) (?:\w+ ){0,3}(?:e-?mails?|customers?|messages|enquiries|calls|phone)|answer the phone)\b/i,
    ],
    articles: [
      "ai-tools-customer-service-helpdesk-european-smes-2026",
      "ai-use-cases-pay-for-themselves-90-days-european-smes-2026",
    ],
  },
  {
    name: "chatbot on the website",
    words: [/\bchat ?bots?\b/i, /\b(?:website|site|customers?|shop|web ?shop)\b/i],
    articles: ["ai-tools-customer-service-helpdesk-european-smes-2026"],
  },
  {
    name: "meeting notes",
    words: [/\b(?:meetings?|calls?)\b/i, /\b(?:take (?:the )?(?:notes?|minutes)|minutes from|ai notes?|notes? (?:of|from|in)|record(?:ing|ed)?|transcri\w+|summar\w+|write (?:the|up) (?:notes?|minutes))\b/i],
    articles: [
      "ai-meeting-assistants-fintech-compliance-2025",
      "ai-meeting-notes-business-roi-2025",
      "ai-use-policy-template-european-employees-2026",
    ],
    clear: true,
  },
  {
    name: "job applications",
    words: [/\b(?:job (?:applica\w+|candidates?|interviews?)|applicants?|candidates?|cvs?|resumes?|recruit\w*|hiring|hire (?:people|staff|someone))\b/i],
    articles: ["ai-tools-for-hr-european-smes-2026", "eu-ai-act-hr-software-compliance-2026-sme-guide-dr-hernani-costa-oumze"],
  },
  {
    name: "choosing a vendor",
    words: [
      /\b(?:choos(?:e|ing)|pick(?:ing)?|select(?:ing)?|compar(?:e|ing)|evaluat(?:e|ing)|trust|check|promis(?:e|es|ed|ing)|claims?|demo|questions? (?:to|should|do))\b/i,
      /\b(?:vendors?|suppliers?|providers?|partners?|consultants?|agency|agencies)\b/i,
    ],
    articles: [
      "how-to-choose-ai-vendor-european-smes-2026",
      "ai-vendor-evaluation-scorecard-european-smes-2026",
      "ai-vendor-lock-in-assessment-framework-european-smes-2026",
    ],
  },
  {
    name: "depending on one vendor",
    words: [/\b(?:lock(?:ed)?.?in|depend(?:s|ent|ing|ence)? on|switch(?:ing)?|(?:put|raise|increase)\w* (?:\w+ ){0,2}prices?|goes? (?:bust|bankrupt|out of business)|shuts? down|one ai (?:company|vendor|provider))\b/i],
    articles: [
      "ai-vendor-lock-in-assessment-framework-european-smes-2026",
      "ai-vendor-tco-hidden-costs-european-smes-2026",
      "ai-vendor-contract-template-gdpr-european-smes-2026",
    ],
  },
  {
    name: "build or buy",
    words: [/\b(?:build(?:ing)?|custom|our own|develop)\b/i, /\b(?:buy(?:ing)?|off.the.shelf|saas|subscribe|ready.made)\b/i],
    articles: [
      "ai-build-vs-buy-tool-decision-european-smes-2026",
      "ai-vendor-tco-hidden-costs-european-smes-2026",
      "should-you-build-internal-ai-knowledge-base-2026",
    ],
  },
  {
    name: "which assistant",
    words: [
      /\b(?:which|what|best|better|choose|difference between|versus|vs)\b/i,
      /\b(?:ai (?:assistants?|tools?|chat ?bots?|models?|subscriptions?)|(?:chat ?gpt|claude|copilot|gemini)\b.*\b(?:or|and|vs|versus)\b.*\b(?:chat ?gpt|claude|copilot|gemini))\b/i,
      /\b(?:best|better|should|worth|choose|office|small|business|company|or|vs|versus)\b/i,
      /^(?!.*\b(?:code|coding|developers?|engineers?|programm\w+|github)\b)/i,
    ],
    articles: [
      "ai-model-comparison-guide-smbs-2026-chatgpt-claude-gemini-part-1",
      "microsoft-365-copilot-sme-evaluation-guide-2026",
      "how-to-choose-ai-vendor-european-smes-2026",
    ],
  },
  {
    name: "questions to our own documents",
    words: [
      /\b(?:manuals?|handbooks?|price lists?|documents?|files|knowledge base|procedures|intranet|wiki)\b/i,
      /\b(?:ask(?:s|ing)?|search(?:ing)?|find(?:ing)?|answers?|questions?|knowledge base|look up|chat with)\b/i,
    ],
    articles: ["should-you-build-internal-ai-knowledge-base-2026", "microsoft-365-copilot-sme-evaluation-guide-2026"],
  },
  {
    name: "building an app without code",
    words: [
      /\b(?:app|apps|tool|program|software|website|something)\b/i,
      /\b(?:can'?t code|cannot code|not (?:code|a (?:programmer|developer))|no.code|without (?:coding|code|programming|a (?:developer|programmer))|don'?t (?:code|know how to code)|non.technical|asking ai to)\b/i,
    ],
    articles: ["claude-ai-no-code-app-revolution-2025", "building-apps-lightning-speed-how-lovabledev-empowers-costa-oi9ve"],
  },
  {
    name: "automating routine work",
    words: [
      /\b(?:automat\w+|by themselves|by itself|send themselves|by hand|copy(?:ing)? (?:\w+ ){1,3}(?:from|into)|repetitive|routine tasks?|every (?:friday|week|day|month) )\b/i,
      /\b(?:work|workflows?|tasks?|process(?:es)?|orders?|quotes?|reminders?|spreadsheets?|business|company|things?|time|first|begin|start|office|jobs?|emails?|reports?)\b/i,
      /^(?!.*\b(?:claude code|ci|pipelines?|deploy\w*|gdpr)\b)/i,
    ],
    articles: [
      "before-you-automate-a-workflow-7-questions",
      "smb-automation-platform-comparison-guide-2026",
      "ai-agents-vs-workflow-automation-sme-guide-2026",
    ],
    clear: true,
  },
  {
    name: "agents, chatbots and automation",
    words: [/\bagents?\b/i, /\b(?:chat ?bots?|differ\w*|automation|versus|vs|what (?:is|are)(?: an?)? ai agents?)\b/i],
    articles: [
      "ai-agents-vs-workflow-automation-sme-guide-2026",
      "ai-workflow-automation-maturity-ladder-smes",
    ],
  },
  {
    name: "AI makes things up",
    words: [/\b(?:made up|mak(?:e|es|ing) (?:things |stuff |it |facts )?up|hallucinat\w+|wrong answers?|mistakes?|(?:trust|check|verify) (?:\w+ ){0,3}(?:answers?|says|output|results?)|mak(?:e|es|ing) (?:stuff|things) up)\b/i],
    articles: ["ai-incident-response-playbook-european-smes-2026", "ai-use-policy-template-european-employees-2026"],
    aboutIt: true,
  },
];

/** Words that belong to any question of a small company, and to the themes about "it". */
const PLAIN =
  /^(?:actually|really|year|month|monthly|yearly|week|tiny|small|big|size|person|people|staff|employees?|team|firm|company|business|office|shop|time|money|hours|cost|costs|price|budget|pay|pays|paying|spend|expect|subscription|worth|saving|saves|save|trust|says|say|stuff|things|answers?|make|made|makes|wrong|check|know|whole|again|roughly|average|older|sales|guys|actualy|realy|gonna|whats|place|start|stop|happening|colleagues?|board|won't)$/i;

/** "It" or "this" with no other subject in the question: on this site that is AI. */
function isAboutIt(question: string): boolean {
  if (!/\b(?:it|it's|its|this)\b/i.test(question)) return false;
  return (question.match(/[a-z']{4,}/gi) ?? []).every((w) => PLAIN.test(w) || FILLER.test(w));
}

const FILLER =
  /^(?:what|when|where|which|whether|does|doing|done|could|should|would|will|have|having|with|without|from|that|this|these|those|than|then|there|they|them|been|just|much|many|like|need|want|even|ever|very|also|about|into|over|after|before|each|every|some|only|your|yours|ours|it's|don't|doesn't|isn't|can't|we're|we've|i'm)$/i;

/** The themes of a question. `inField`: the question names AI, or a tool or law of the archive. */
export function themesOf(question: string, inField: boolean): Theme[] {
  const aboutIt = !inField && isAboutIt(question);
  return THEMES.filter(
    (t) => (inField || t.clear || (aboutIt && t.aboutIt)) && t.words.every((w) => w.test(question))
  );
}
