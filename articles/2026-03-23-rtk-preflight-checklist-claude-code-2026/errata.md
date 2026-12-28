# Errata

## 2026-12-28 — Two commands do not do what this article says

Type: correction
Status: published
Editor: First AI Movers

This article calls rtk init -g --no-patch a careful first look that only prints a snippet. The option leaves the file settings.json alone, but the command still writes files. In version 0.31.0 of March 2026, it writes a hook script and the file RTK.md and changes CLAUDE.md. Make a copy of your folder ~/.claude first.

The way back in this article is wrong, too. The uninstall command first copies settings.json, still with the hook, to settings.json.bak and then removes the hook. If you copy settings.json.bak back afterwards, as the article says, the hook entry returns. Run only rtk init -g --uninstall, and then check that settings.json has no RTK hook. We read this in the source code of version 0.31.0. We did not run it.

The article text in this archive is kept unchanged, as part of the archive's record.

Sources: [RTK, source code of version 0.31.0](https://github.com/rtk-ai/rtk/blob/v0.31.0/src/init.rs)

Affected section: The statements named above
