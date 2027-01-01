# Errata

## 2026-12-27 — Local servers do not keep your data local

Type: correction
Status: published
Editor: First AI Movers

This article calls MCP servers "privacy-first" because everything runs on your computer. That is misleading. The servers can run on your computer, but the model does not. What a server returns to Claude, for example the content of a file or a database, goes to the provider of the model, normally Anthropic, for processing. Several servers in this article also contact other services, for example GitHub, Slack, Brave Search and Google Maps. Connect only data that you may share in this way.

The article text in this archive is kept unchanged, as part of the archive's record.

Sources: [Model Context Protocol, build a server for Claude Desktop](https://modelcontextprotocol.io/docs/develop/build-server), [Model Context Protocol, architecture](https://modelcontextprotocol.io/docs/learn/architecture)

Affected section: The statements named above

## 2027-01-01 — Seven of the ten servers are no longer maintained or cannot be installed as shown

Type: correction
Status: published
Editor: First AI Movers

Do not install the servers in this article just because it lists them. On 1 January 2027, the npm registry marks six of the ten packages as no longer supported or no longer maintained: GitHub, Brave Search, PostgreSQL, Puppeteer, Slack and Google Maps. The project behind them has archived these servers. It says that they get no security updates and that it gives no security guarantees. Five of them ask for a key or for access to a database.

The package for the time server does not exist in the npm registry, so that command fails. The time server is a Python program with the name mcp-server-time.

The packages for the file system, memory and sequential thinking were not marked in this way on that day.

If you use one of the six, look for a server that is still maintained, for example from the provider of the service itself, and replace the old one. Then make a new key and delete the old one.

The article text in this archive is kept unchanged, as part of the archive's record.

Sources: [Model Context Protocol, archived servers](https://github.com/modelcontextprotocol/servers-archived), [Model Context Protocol, current servers](https://github.com/modelcontextprotocol/servers), [npm registry, server-github](https://registry.npmjs.org/@modelcontextprotocol%2fserver-github), [PyPI, mcp-server-time](https://pypi.org/project/mcp-server-time/)

Affected section: The list of the ten servers and the complete configuration
