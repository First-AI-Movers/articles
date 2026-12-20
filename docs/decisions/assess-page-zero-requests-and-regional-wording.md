# ADR:assess-page-zero-requests-and-regional-wording — The /assess/ pages: zero requests, no persistence, one URL per language

- **Decision ID:** ADR:assess-page-zero-requests-and-regional-wording
- **Status:** Accepted
- **Date:** 2026-12-20
- **Deciders:** the admitted locale-lane mission (Programme #4150); archive maintainers (mechanism)

## Context

`/assess/` is a browser-only tool: six scored questions of three choices each, a
seventh line the reader fills in by hand, and a downloadable record. Its copy
promised "no network requests" and "stores nothing", but the served page loaded the
GoatCounter script from a third-party host and the theme toggle wrote to
`localStorage`. The tool script was clean; the page around it was not.

It is now offered in English, Spanish, Portuguese and French, with regional wording
for United States/United Kingdom, Spain/Mexico, Portugal/Brazil and France/Canada.

## Decisions

1. **Fix the page, not the claim.** The assessment pages render with
   `privacy_strict` (`templates/base.html.j2`): no analytics script, no read or
   write of device storage, no third-party host. Every other page keeps its
   analytics and theme preference. The page also does not load the site's `pwa.js`, so it registers no service worker
   and fills no Cache Storage at load. The copy now also says the page loads no
   third-party script. Asserted in `tools/tests/test_assess_page.py` on the rendered
   documents and in `tests-e2e/specs/assess-locales.spec.ts` in a browser (zero
   off-origin requests, zero requests while the tool is used, empty local storage,
   session storage, cookies and IndexedDB).
2. **The pattern space is 3^6 = 729, not 3^7.** Question 7 ("what is the decision
   today?") is a line the reader writes, not a choice. Eight locales are 5,832
   complete patterns, plus 63 incomplete ones per locale that abstain with
   `INSUFFICIENT_EVIDENCE`. There are no profiles.
3. **Ids are the contract; words are free.** `templates/assess_i18n/model.json`
   holds the rule table with stable choice ids and reason ids and the fixed
   precedence STOP, REPAIR_FIRST, DEFER, BUILD. Language files hold only words. A
   language may never change which verdict or reason ids a set of choices yields.
4. **One URL per language; a region is a wording overlay on that URL.** `/assess/`,
   `/es/assess/`, `/pt/assess/`, `/fr/assess/` are equivalent pages and carry
   reciprocal `hreflang` plus `x-default` (the English page) per
   [Google's localized-versions guidance](https://developers.google.com/search/docs/specialty/international/localized-versions).
   `en-GB`/`en-US`, `es-ES`/`es-MX`, `pt-PT`/`pt-BR` and `fr-FR`/`fr-CA` are chosen
   with a visible selector on the page and override a minority of strings; they have
   no URL of their own, so there is no thin regional copy and no regional `hreflang`.
   A region exists only with a fixture in `tools/tests/fixtures/assess_regional_fixtures.json`.
5. **Roll-back is per language.** Setting `"status": "withheld"` in a language file
   removes its page, its sitemap entry, its selector entry, its words from every
   page's embedded catalog and every sibling's `hreflang` link, in one rebuild.
   English is the reference and `x-default` and cannot be withheld.
6. **Review status is recorded, not implied.** Spanish, Portuguese and French were
   drafted from the English reference and checked by a blind back-mapping of every
   choice (a reviewer sees target-language text and English options with no ids and
   says which is meant). That is not a native human review; each language file
   records this in `review`, and a native read remains open.
7. **The site chrome is out of scope.** The archive's header, footer and theme
   toggle stay English on every page and are marked `lang="en"` on the assessment
   pages so assistive technology reads them correctly.
8. **No contact is composed for the visitor.** The optional three-line message is
   plain text to copy. It carries no answer, no verdict and no address, and the
   page has no `mailto:` link.

## The retained regression, and how the next run reuses it

`tools/tests/fixtures/assess_baseline_en.json` freezes the pre-localization English
page: the verdict, ordered reason ids, reason-text hash and downloaded-record hash
for all 729 patterns, and the 63 incomplete ones. `tools/tests/test_assess_parity.py`
runs the shipped `static/assess.js` under Node for every locale and reports any
drift by locale, journey (incomplete, clear, change-language, download) and pattern.
A change to a rule, a choice or any language file is proved by running that file; a
new language or region needs only its file (and a regional fixture) and is picked up
from the catalog. On drift, withhold the language (decision 5), then fix forward.
