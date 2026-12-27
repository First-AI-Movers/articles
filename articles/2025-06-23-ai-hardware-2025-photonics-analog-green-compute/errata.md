# Errata

## 2026-12-27 — The carbon-aware scheduler does not start jobs, and has no measured saving

Type: correction
Status: published
Editor: First AI Movers

This article says that you can put a carbon-aware scheduler into Kubernetes, that it moves jobs to cleaner hours automatically, and that it cut CO₂ by about 30% in pilot tests, without a change of code. The linked project has no published version, its instructions cover Google Cloud only, and its files do not mention Kubernetes. Its code calculates a good time for a job, but does not start the job: it only prints a message. You would have to write that part yourself. The project gives no pilot tests and no measured saving. We withdraw these statements.

The article text in this archive is kept unchanged, as part of the archive's record.

Sources: [Electricity Maps, carbon-aware scheduler](https://github.com/electricitymaps/carbon-aware-scheduler)

Affected section: The statements named above
