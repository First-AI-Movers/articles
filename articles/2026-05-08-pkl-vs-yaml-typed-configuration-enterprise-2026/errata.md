# Errata

## 2026-12-30 — A Pkl file can load modules from the network

Type: correction
Status: published
Editor: First AI Movers

This article says that a Pkl file cannot make network requests. That is wrong. By default, Pkl can load modules over HTTPS and read environment variables. Pkl also starts other programs if external readers are set up, on the command line or in the project's own `PklProject` file.

Before you evaluate a file that you do not trust, for example in a build pipeline, use `--no-project` so that Pkl ignores the settings in the project, limit what it may load with `--allowed-modules` and `--allowed-resources`, and keep secrets out of the environment.

The article text in this archive is kept unchanged, as part of the archive's record.

Sources: [Pkl, command line](https://pkl-lang.org/main/current/pkl-cli/index.html), [Pkl, external readers](https://pkl-lang.org/main/current/language-reference/index.html#external-readers)

Affected section: The statements named above
