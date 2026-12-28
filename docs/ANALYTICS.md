# Analytics

The archive counts no visitors. No page loads an analytics script, a tracking pixel or a visitor counter, and the site sets no cookies.

The visitor counter is removed: it counts nothing.

`tools/tests/test_analytics.py` fails if a counter or a known tracker comes back, in the templates or in a built page. The content security policy in `templates/partials/page_policy.html.j2` names the hosts that a page may contact.

Adding a counter needs an explicit privacy review first (see [`CONTRIBUTING.md`](../CONTRIBUTING.md)).
