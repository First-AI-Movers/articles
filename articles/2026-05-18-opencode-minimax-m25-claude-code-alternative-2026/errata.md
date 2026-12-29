# Errata

## 2026-12-28 — Do not run the two commands with @anthropic packages; prices and scores are wrong

Type: correction
Status: published
Editor: First AI Movers

This article tells you to start two tools with the npm packages @anthropic/mcp-filesystem and @anthropic/mcp-github. On 28 December 2026, neither exists in the npm registry. Do not use these lines: if somebody publishes a package under such a name, your computer would run it. If you copied them into a configuration file, take them out. The official file system server has the name @modelcontextprotocol/server-filesystem.

The install command with https://opencode.ai/install.sh does not work either: the address was not found on 28 December 2026. The other install commands belong to the project opencode-ai/opencode. It is archived and no longer maintained, and it continues under the name Crush.

The comparison is wrong, too. The article gives Claude Opus 4.7 a score of about 80.8% on SWE-Bench Verified. That is the score of Opus 4.6. A report on Anthropic's figures gives 87.6% for Opus 4.7, so MiniMax M2.5 with 80.2% is about 7 points behind, not 0.6. The article also gives a price of $0.10 per million output tokens for MiniMax M2.5. MiniMax named $2.40 for the fast version and half of that for the standard version.

The article text in this archive is kept unchanged, as part of the archive's record.

Sources: [npm registry, @anthropic/mcp-filesystem](https://registry.npmjs.org/@anthropic%2fmcp-filesystem), [Official file system server](https://github.com/modelcontextprotocol/servers/blob/main/src/filesystem/README.md), [opencode-ai/opencode, archived](https://github.com/opencode-ai/opencode), [MiniMax, M2.5](https://www.minimax.io/news/minimax-m25), [Vellum, report on Claude Opus 4.7](https://www.vellum.ai/blog/claude-opus-4-7-benchmarks-explained)

Affected section: The statements named above

## 2026-12-29 — MiniMax M2.5 is not only available through an API

Type: correction
Status: published
Editor: First AI Movers

The table in this article says that MiniMax M2.5 is not open and is available through the API only. That is wrong. MiniMax has published the model weights on Hugging Face under a modified MIT licence. A company can download them and run the model on its own servers. Check first whether the licence allows your use.

The article text in this archive is kept unchanged, as part of the archive's record.

Sources: [MiniMax M2.5 on Hugging Face](https://huggingface.co/MiniMaxAI/MiniMax-M2.5)

Affected section: The statements named above
