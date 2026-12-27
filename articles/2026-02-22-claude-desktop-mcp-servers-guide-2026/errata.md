# Errata

## 2026-12-27 — Local servers do not keep your data local

Type: correction
Status: published
Editor: First AI Movers

This article calls MCP servers "privacy-first" because everything runs on your computer. That is misleading. The servers can run on your computer, but the model does not. What a server returns to Claude, for example the content of a file or a database, goes to the provider of the model, normally Anthropic, for processing. Several servers in this article also contact other services, for example GitHub, Slack, Brave Search and Google Maps. Connect only data that you may share in this way.

The article text in this archive is kept unchanged, as part of the archive's record.

Sources: [Model Context Protocol, build a server for Claude Desktop](https://modelcontextprotocol.io/docs/develop/build-server), [Model Context Protocol, architecture](https://modelcontextprotocol.io/docs/learn/architecture)

Affected section: The statements named above
