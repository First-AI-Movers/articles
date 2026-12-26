---
title: "AI Developer Definition of Done: Evidence Before You Merge"
author: "Dr. Hernani Costa"
author_url: "https://drhernanicosta.com"
author_linkedin: "https://www.linkedin.com/in/hernani-costa-ai-ceo-firstaimovers/"
publication: "First AI Movers"
publication_url: "https://firstaimovers.com"
canonical_url: "https://www.firstaimovers.com/p/ai-developer-definition-of-done-2026"
published_date: "2026-11-28"
license: "CC BY 4.0"
---

Treat agent-generated code as a proposed change until the team has evidence that it meets the agreed requirements. A useful definition of done connects the requested behavior, relevant tests, review findings and the exact version being considered for merge. It also names who accepts the remaining risk. An agent finishing its response does not make that decision for you.

Why this matters: a European small business can create changes faster than its team can understand and maintain them. Your CTO needs a defensible merge decision, your Engineering Manager needs a workable review process, and your Head of Operations needs confidence that an internal tool will remain usable. The following checklist is a recommended management approach, not a measured customer result or a promise of fewer incidents.

## Define the Acceptance Decision Before Generation

Start with a concrete change and its intended user. Replace a request such as improve registration with an observable requirement: reject an invalid address, avoid creating a duplicate account and preserve the existing response contract. Explain which behavior must remain unchanged. These are illustrative requirements, not instructions to redesign an authentication system without understanding its context.

The Scrum Guide describes the Definition of Done as a formal description of the state of an increment when it meets the product’s required quality measures. It is not a concept invented for AI tools. Teams can apply their existing quality standard to generated changes while making the evidence and responsibilities more explicit. The guide does not prescribe this article’s particular checklist. (S3)

Separate readiness for review, readiness to merge and readiness to deploy. A change can be coherent enough for another engineer to examine while still needing a security decision or a migration rehearsal. Conversely, a merge may be safe behind a disabled feature without authorizing exposure to users. Write down which decision the checklist supports rather than treating every completed step as permission for the next action.

For each requirement, identify a check capable of detecting failure. A formatting check cannot establish that an access rule is correct. A demonstration of one successful request cannot establish that duplicate requests behave safely. Ask the reviewer what evidence would change their mind. If no plausible failure can be observed, the acceptance statement probably needs more work.

NIST’s Secure Software Development Framework organizes secure development practices that can be integrated into a software lifecycle. It supports considering security throughout development rather than adding a ceremonial scan at the end. It does not certify a particular pull request or guarantee that following a checklist eliminates vulnerabilities. Use it as a reference for your existing engineering responsibilities. (S4)

Keep the task small enough that its requirements and consequences can be understood together. A mixed change that updates dependencies, replaces authentication and reorganizes the application is harder to evaluate than one with a clear purpose. Splitting it is a proposed review technique, not a universal rule about file counts or a claim that small changes are automatically safe.

## Use Tests That Challenge the Proposed Change

Test the required behavior rather than merely reproducing the implementation’s current output. Where the requirement is clear, a failing test before implementation can show that the test detects the missing behavior. This is one useful development technique, not proof that test-first development always produces better results or takes less total time.

Include important negative cases and existing behavior that could be affected. For the hypothetical registration change, the team might check malformed inputs, duplicate requests, permission boundaries and safe failure responses. The selection depends on the actual system. Do not transfer an example into a production authentication service without examining its threat model and established contract.

Read new tests as critically as new code. An assertion that only checks that a response exists may leave the meaningful requirement untested. A mock can remove the very integration behavior that matters. Ask whether a deliberately incorrect implementation would fail the test, then use a focused experiment when that question is worth resolving. Passing tests support a bounded conclusion about the cases tested.

Preserve useful tests, but do not make a nondecreasing test count the definition of quality. Removing redundant cases or replacing brittle implementation assertions can improve a suite. A deletion needs an explanation of the behavior still protected. Conversely, adding many shallow tests does not compensate for one untested access-control failure. Count alone cannot distinguish these situations.

When the feature itself uses a language model, ordinary software tests may need task-specific evaluations alongside them. OpenAI’s evaluation guidance recommends defined objectives, representative datasets, scoped metrics and human judgment. It also cautions against vague, impression-based assessment. This is provider guidance about evaluating model behavior, not independent proof that a particular coding workflow reduces defects. (S9)

Keep the test result tied to the version evaluated. Record the relevant commands, environment and outcome, including failures and checks not run. If a later fix changes behavior, rerun the affected evidence rather than citing an earlier green run. The recommended level of detail should help another engineer reproduce the decision, without turning a small documentation correction into an unrelated testing project.

## Review Findings Without Manufacturing Them

Ask a reviewer to examine the diff against the requirements and risks. The reviewer might be a colleague, an AI assistant or both, depending on the team’s existing process. Give an AI reviewer the relevant context and explicit questions, but do not require it to invent at least one issue. Zero findings can mean a limited review, a missed defect or a satisfactory change.

The original temptation is to treat a second opinion as an independent certificate. It is not. Two tools can share the same mistaken assumption, or both can miss a requirement that was never supplied. Review findings need assessment, and an absence of findings needs an honest statement of coverage. More confident prose is not stronger evidence.

GitHub’s responsible-use guidance for agentic features tells users to review and test generated content before merging and warns that syntactically correct code may still be insecure. That supports maintaining engineering review around the tool. It does not establish that a reviewing agent catches a fixed share of defects or that self-review is the cheapest available quality gate. (S6)

Record the disposition of material findings. A genuine issue may be fixed, accepted with a reason, shown to be inapplicable or left open as a blocker. Preserve the explanation when a finding is rejected so another reviewer can understand the decision. Do not reward a tool for producing a particular number of comments, and do not mistake stylistic volume for useful coverage.

GitHub distinguishes comments, approvals and requests for changes in pull-request reviews. The repository’s configured rules determine how those events affect merging. A favorable paragraph in a comment is not necessarily an approval event, and an approval event does not prove that every relevant risk was examined. Check the actual review state and applicable rules. (S8)

For the small business leader, the practical question is whether someone competent can explain the change, its evidence and its remaining limitations. That does not require reciting every line from memory. It does require enough shared understanding to investigate an incident, modify the feature later and recognize when a specialist is needed.

## Make CI Evidence Match the Merge Candidate

Choose automated checks for the changed surface: tests, linting, type checking and security checks where relevant. A green badge means the configured checks reported success for a particular execution. It does not establish that unconfigured checks ran, that skipped jobs passed, or that the production environment has the same behavior.

When a check fails, diagnose the failure before changing code. An unavailable dependency, a flaky test and a reproducible regression need different responses. Do not delete a test, weaken an assertion or suppress a security finding simply to obtain green. An exception should name the evidence, responsible decision-maker and remaining risk under the team’s established procedure.

GitHub’s protected-branch documentation describes controls such as required status checks and pull-request reviews. Their availability depends on repository and plan conditions, and their effectiveness depends on configuration. This article makes no promise that every control is free for every private repository. Verify the settings and current terms that apply to your team. (S7)

Check which revision the result belongs to. A review of an earlier diff or a successful run before a consequential amendment may not support the current merge candidate. Establish which checks need repeating after the change. Avoid both extremes: treating old evidence as current and rerunning unrelated expensive work without a reason.

A practical merge note can identify the requirement, the version, the relevant checks, material findings and the decision owner. It should also state any dependencies still preventing deployment. This is a suggested evidence structure, not a new universal artifact format. Keep it compatible with the team’s existing repository process and avoid scattering conflicting copies across tools.

Treat the agent’s instruction file as helpful context, not a security boundary. A file can describe conventions and permitted behavior, but the runtime still needs appropriate permissions and the code still needs review. A deviation can come from missing context, ambiguous instructions or tool limitations; it should not automatically be diagnosed as a prompt problem.

## Understand the Change and Protect Its Inputs

Thoughtworks’ April 2026 Technology Radar discussion of codebase cognitive debt concerns the gap between implementation and a team’s shared understanding of how and why it works. It warns about losing design intent as change accelerates. This is an expert assessment, not a controlled experiment proving that every AI-assisted team accumulates debt at a particular rate. (S2)

Use that concern to ask specific questions. Which existing component owns the behavior? What dependency or assumption changed? How would another engineer undo or replace the implementation? A short explanation can reveal a missing architectural decision, but a one-sentence summary alone cannot demonstrate that the code is understood or safe.

Keep the review’s input boundary explicit. Source files, error reports and test fixtures can contain credentials, personal data or confidential business information. Sending them to a coding assistant is a separate data-handling decision from whether the resulting code works. Start with authorized material and avoid copying an entire production database to make a small test convenient.

The EDPB’s small-business security guidance calls for technical and organizational measures appropriate to risk. Apply that thinking to development logs and review artifacts as well as the deployed application. Restrict access, consider retention and involve the responsible adviser where personal-data processing arrangements are uncertain. This checklist does not determine legal compliance or transfer obligations. (S11)

OWASP’s Secrets Management Cheat Sheet addresses controls across the secret lifecycle, including access, storage and rotation. The relevant engineering principle is to use the team’s approved secret-handling mechanism rather than placing a credential in generated source or a prompt. A scanner is helpful evidence within its coverage; a passing scan does not establish that no sensitive material exists. (S12)

Distinguish tools that inspect application security from controls that limit an agent’s own actions. OpenAI’s Codex Security documentation explicitly points readers elsewhere for the permissions and sandbox controls governing Codex itself. Buying or enabling a scanning capability should not be treated as proof that the coding agent has narrowly scoped access. Verify each boundary separately. (S10)

## Measure the Workflow Without Arbitrary Quality Scores

METR’s July 10, 2025 randomized study examined 16 experienced open-source developers across 246 tasks in repositories they knew. With the early-2025 tools in that setting, participants took 19% longer when AI use was allowed. That is a historical, scoped result, not a forecast for your 2026 team. The source page also points to later data, so it should not be presented as the latest productivity estimate. (S1)

The study does not justify attributing all of the slowdown to reviewing and correcting generated code. Nor does it establish a fixed review duration, an ideal number of self-review findings or a universal rework target. It is useful here because perceived speed and observed task time differed, which supports measuring the complete workflow rather than assuming an impressive demonstration predicts delivery performance.

Choose metrics that answer a management question. You might examine accepted changes, review effort, escaped defects, time spent correcting problems and time waiting for dependencies. Define the observation window and categories before comparing results. These are proposed measures, not industry benchmarks or evidence that any particular threshold separates good teams from bad ones.

For a hypothetical comparison, one team could record active engineering effort separately from elapsed time between opening and merging a change. Waiting overnight for a colleague is not the same as eight hours of employee work. A shorter merge interval can improve responsiveness without releasing equivalent staff capacity, and released capacity does not automatically reduce payroll.

Interpret rework carefully. A follow-up commit can be a new requirement rather than a defect. Changes to the same files can be unrelated. Preserve a category for uncertain cases instead of counting every later edit as a failed delivery. A metric that cannot distinguish these causes may create incentives to hide useful maintenance.

Use the results to adjust the checklist, not to punish disclosure. If a review finds an important defect, record that useful interception without requiring future reviewers to match the same count. If a check never detects relevant failures and is expensive to maintain, investigate its value. Do not remove a protection solely because a quiet period produced no incidents.

## Keep Merge, Deployment and Operating Responsibility Distinct

Before exposing a change to users, identify the operating owner and a practical recovery path. Depending on the change, that may involve a feature switch, restoring a previous version or a separately tested data migration procedure. A rollback plan is a proposed safeguard, not proof that every change can be reversed without loss.

NIST’s voluntary AI Risk Management Framework Core emphasizes contextual mapping, measurement and management. It can structure questions about the behavior of an AI-enabled service over time. It does not replace software security practices, certify a release or supply an automatic regulatory exemption. The 2023 framework is also under revision, so check the version appropriate to your work. (S5)

For an internal reporting tool, the operations leader might need to know who investigates an incorrect report and how staff continue working while it is unavailable. For a customer-facing feature, the business owner may need a staged exposure decision. These are illustrative considerations rather than claims that a particular deployment approach is universally required.

Make the initial checklist usable on one existing change. Identify the decision it supports, select relevant checks and ask a reviewer whether the resulting evidence is sufficient. Keep failed findings visible until their disposition is clear. A pilot can reveal that the workflow needs less ceremony in one area and more specialist scrutiny in another.

First AI Movers can help a founder-led company frame these responsibilities and decide where an existing delivery process needs attention. Begin with the [AI Readiness Assessment](https://radar.firstaimovers.com/page/ai-readiness-assessment) to connect the engineering questions with the business decision. No checklist or advisory engagement can promise that generated code will be defect-free.

## Frequently Asked Questions

### Q: Does every AI-generated change need new tests?

It needs evidence appropriate to the changed behavior. A new feature or corrected bug often needs a focused test, while a prose correction may not. Explain what is protected, what was checked and why the evidence is sufficient. Adding tests that merely mirror the implementation can create activity without improving confidence.

### Q: Should a self-review always find an issue?

No. Requiring a positive finding count encourages manufactured comments and unnecessary edits. Specify the review questions and inspect whether the reviewer examined the relevant evidence. Preserve actual findings and their disposition. An empty result is limited evidence, not automatic proof of either perfection or a failed review.

### Q: Is test-first development always faster with coding agents?

This article does not establish that. Test-first development can clarify expected behavior and demonstrate that a check detects a missing requirement. Its value depends on the task and quality of the tests. Measure the complete delivery workflow, including review and correction, rather than promising a universal speed improvement.

### Q: How long should a human review take?

There is no universal duration supported here. Scope, familiarity, complexity and risk matter. A short review of a small familiar change can be appropriate; an access-control redesign may need specialist examination. Use review effort as a question to investigate, not a fixed target that encourages rushed approvals.

### Q: Does a green CI result authorize deployment?

Only the team’s established procedure can determine that. Check the relevant revision, required checks, review state and remaining operating decisions. A passing build does not prove that a data migration is reversible or that user exposure is authorized. Keep the merge decision distinct from the deployment and operating responsibilities.

## Related Reading and Evidence

For adjacent decisions, read [verifier agents and their limits](https://radar.firstaimovers.com/verifier-agents-trustworthy-ai-output-sme-2026), the [honest AI adoption guide](https://radar.firstaimovers.com/ai-adoption-fears-european-sme-leaders-honest-guide-2026) and [cost optimization before scaling](https://radar.firstaimovers.com/ai-cost-first-approach-expensive-sme-2026). Those articles address output review, adoption and workflow economics; this checklist concerns the acceptance of a code change.

Sources were checked on November 28, 2026. Twelve references represent eight publisher groups, not twelve independent experiments. METR provides historical empirical evidence, Thoughtworks an expert assessment, standards bodies and OWASP guidance, and vendors documentation of their own systems. The recommended checklist is editorial analysis, not a validated scoring instrument.

- S1: [METR, early-2025 developer productivity study, July 10, 2025](https://metr.org/blog/2025-07-10-early-2025-ai-experienced-os-dev-study/).
- S2: [Thoughtworks, codebase cognitive debt, April 2026](https://www.thoughtworks.com/radar/techniques/codebase-cognitive-debt).
- S3: [The Scrum Guide, 2020](https://scrumguides.org/scrum-guide.html).
- S4: [NIST, Secure Software Development Framework](https://csrc.nist.gov/projects/ssdf).
- S5: [NIST, AI RMF Core](https://airc.nist.gov/airmf-resources/airmf/5-sec-core/).
- S6: [GitHub, responsible use of agentic features](https://docs.github.com/en/copilot/responsible-use/agents).
- S7: [GitHub, protected branches](https://docs.github.com/en/repositories/configuring-branches-and-merges-in-your-repository/managing-protected-branches/about-protected-branches).
- S8: [GitHub, pull-request reviews](https://docs.github.com/en/pull-requests/reference/pull-request-reviews).
- S9: [OpenAI, evaluation best practices](https://developers.openai.com/api/docs/guides/evaluation-best-practices).
- S10: [OpenAI, Codex Security](https://learn.chatgpt.com/docs/security).
- S11: [EDPB, secure personal data](https://www.edpb.europa.eu/sme/be-compliant/secure-personal-data_en).
- S12: [OWASP, Secrets Management Cheat Sheet](https://cheatsheetseries.owasp.org/cheatsheets/Secrets_Management_Cheat_Sheet.html).
