# Errata

## 2026-12-30 — Private repositories: merge queue and required reviewers need GitHub Enterprise

Type: correction
Status: published
Editor: First AI Movers

This article says that the documentation of the merge queue names no plan. It does: for private repositories, the merge queue is available only to organizations with GitHub Enterprise Cloud. Public repositories of an organization can use it, too.

This article also says that environments in private repositories work with Pro, Team or Enterprise. That is true for the environments themselves. But on Pro and Team, a private repository cannot use required reviewers or wait timers. If you count on a person to approve each deployment, check this first: without this rule, the deployment does not wait.

The article text in this archive is kept unchanged, as part of the archive's record.

Sources: [GitHub, merge queue](https://docs.github.com/en/repositories/configuring-branches-and-merges-in-your-repository/configuring-pull-request-merges/managing-a-merge-queue), [GitHub, deployments and environments](https://docs.github.com/en/actions/reference/workflows-and-actions/deployments-and-environments)

Affected section: The statements named above
