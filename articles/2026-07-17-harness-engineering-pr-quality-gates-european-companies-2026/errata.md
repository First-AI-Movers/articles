# Errata

## 2026-12-29 — Which article of the EU AI Act gives a right to an explanation

Type: correction
Status: published
Editor: First AI Movers

This article says that any AI-assisted decision must be explainable and names Article 13 of the EU AI Act. That is wrong. Article 13 is about high-risk systems only: the provider must make them clear enough for the companies that use them, and give instructions. The right of a person to an explanation is in Article 86. It covers certain decisions made on the basis of high-risk systems in Annex III, not every decision.

Article 13 applies from 2 December 2027 to the uses in Annex III, and from 2 August 2028 to AI in regulated products. Good records of decisions are still useful before that.

The article text in this archive is kept unchanged, as part of the archive's record.

Sources: [AI Act, Article 13](https://ai-act-service-desk.ec.europa.eu/en/ai-act/article-13), [AI Act, Article 86](https://ai-act-service-desk.ec.europa.eu/en/ai-act/article-86), [AI Act, Article 113](https://ai-act-service-desk.ec.europa.eu/en/ai-act/article-113)

Affected section: The statements named above

## 2026-12-29 — The security scan in the workflow does not stop a pull request

Type: correction
Status: published
Editor: First AI Movers

Do not use the security scan in the workflow of this article to decide whether code may be merged. The article says that the scan blocks a pull request when it finds a problem. The printed command, `semgrep scan .`, does not do that: without the option `--error`, Semgrep reports success even when it has found problems, so the check stays green.

If you copied the workflow, let a second person review the security of each change, also of those already merged, until you have corrected and tested your scan. Two things are needed:

- Add the option: `semgrep scan --error .`
- Make the check a required one in the branch rules of GitHub. A red check alone does not stop a merge. By default, these rules do not apply to administrators.

Also with these changes, a scan finds only what its rules cover. A green check does not prove that the code is safe.

The article text in this archive is kept unchanged, as part of the archive's record.

Sources: [Semgrep, CLI reference: exit codes](https://semgrep.dev/docs/cli-reference), [GitHub, about protected branches](https://docs.github.com/en/repositories/configuring-branches-and-merges-in-your-repository/managing-protected-branches/about-protected-branches)

Affected section: Step 2, the workflow; the statements that a finding of the security scan blocks a pull request
