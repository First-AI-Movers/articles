# Errata

## 2026-12-30 — keepUnusedDataFor does not remove data that is in use

Type: correction
Status: published
Editor: First AI Movers

This article recommends short values of `keepUnusedDataFor` for sensitive data, even while a component uses the data. That does not work. The time starts only when the last component that uses the data is gone. Until then, the data stays in the cache unless your code removes it.

To remove sensitive data, for example when a user signs out, end its use in the components and clear the cache with `resetApiState`.

The article text in this archive is kept unchanged, as part of the archive's record.

Sources: [Redux Toolkit, cache behavior](https://redux.js.org/toolkit/rtk-query/usage/cache-behavior)

Affected section: The statements named above
