#!/usr/bin/env python3
"""A returning visitor gets the current site, not the copy from the first visit.

The service worker once answered scripts, styles and search data from its cache before asking the network, so a
visitor kept the first copy for good: fixes to search and corrections to articles never reached them. These tests run
the real ``static/sw.js`` in Node with an in-memory cache and a network that can be switched off.
"""

from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path

import pytest

SERVICE_WORKER = Path(__file__).resolve().parents[2] / "static" / "sw.js"
NODE = shutil.which("node")
pytestmark = pytest.mark.skipif(NODE is None, reason="node is not installed")

HARNESS = r"""
const fs = require("fs"), vm = require("vm");
const { file, visits } = JSON.parse(process.argv[2]);
const ORIGIN = "https://articles.firstaimovers.com";
const reply = (body, status = 200, type = "text/html; charset=utf-8") => ({
  body, status, ok: status >= 200 && status < 300, headers: { get: () => type }, clone() { return reply(body, status, type); },
});
const key = (r) => { const u = new URL(typeof r === "string" ? r : r.url, ORIGIN); return u.pathname + u.search; };
const find = (entries, r, options) => entries.get(key(r)) || (options && options.ignoreSearch
  ? [...entries].filter(([k]) => k.split("?")[0] === key(r).split("?")[0]).map(([, v]) => v)[0] : undefined);
const stores = new Map();
// How each request treats the browser's own HTTP cache, in which the host lets a page live for ten minutes.
const asked = [];
const modeOf = (r, init) => (init && init.cache) || r.cache || "default";
class Request { constructor(url, init) { this.url = new URL(url, ORIGIN).href; this.cache = modeOf({}, init); } }
const store = (name) => {
  if (!stores.has(name)) stores.set(name, new Map());
  const entries = stores.get(name);
  return {
    match: async (r, options) => find(entries, r, options),
    put: async (r, response) => void entries.set(key(r), response),
    delete: async (r, options) => {
      const same = (k) => k === key(r) || (options && options.ignoreSearch && k.split("?")[0] === key(r).split("?")[0]);
      return [...entries.keys()].filter(same).map((k) => entries.delete(k)).length > 0;
    },
    addAll: async (urls) => urls.forEach((u) => { asked.push(modeOf(u)); entries.set(key(u), reply("INSTALLED " + key(u))); }),
  };
};
const caches = {
  open: async (name) => store(name),
  keys: async () => [...stores.keys()],
  delete: async (name) => stores.delete(name),
  match: async (r, options) => {
    for (const entries of stores.values()) { const hit = find(entries, r, options); if (hit) return hit; }
  },
};
const handlers = {};
let network;
const context = {
  URL, Request, Promise, Math, caches, setTimeout: (f, ms) => setTimeout(f, ms / 100),
  fetch: async (r, init) => {
    asked.push(modeOf(r, init));
    if (network.offline) throw new TypeError("offline");
    if (network.slow) await new Promise((done) => setTimeout(done, 300));
    return reply("NETWORK " + key(r), network.status, network.type);
  },
  self: {
    location: { origin: ORIGIN, hostname: "articles.firstaimovers.com" },
    addEventListener: (type, handler) => { handlers[type] = handler; },
    skipWaiting: async () => {}, clients: { claim: async () => {} },
  },
};
vm.runInNewContext(fs.readFileSync(file, "utf8"), context);
async function dispatch(type, extra) {
  const waits = []; let answer;
  handlers[type]({ ...extra, waitUntil: (p) => waits.push(p), respondWith: (p) => { answer = p; } });
  const response = answer && await answer.catch(() => reply("FAILED"));
  for (let i = 0; i < waits.length; i++) await waits[i];
  return answer ? response.body : "NOT HANDLED";
}
(async () => {
  await store("faim-sw-vold-precache").addAll(["/search.js"]);
  asked.length = 0;
  await dispatch("install"); await dispatch("activate");
  const installed = asked.splice(0);
  const answers = [];
  for (const visit of visits) {
    network = visit.network || {};
    const url = new URL(visit.url, ORIGIN).href;
    answers.push(await dispatch("fetch", { request: { method: "GET", mode: "no-cors", destination: "", ...visit, url } }));
  }
  console.log(JSON.stringify({ answers, installed, asked, caches: await caches.keys(), stored: [...stores.values()].flatMap((e) => [...e.keys()]) }));
})();
"""

SCRIPT = {"url": "/search.js", "destination": "script"}
CHANGING_FILES = [
    SCRIPT,
    {"url": "/style.css", "destination": "style"},
    {"url": "/index.json"},
    {"url": "/llms.txt"},
    {"url": "/topics/", "mode": "navigate", "destination": "document"},
]
OFFLINE = {"offline": True}


def _run(*visits: dict) -> dict:
    result = subprocess.run(
        [NODE, "-", json.dumps({"file": str(SERVICE_WORKER), "visits": visits})],
        input=HARNESS, capture_output=True, text=True, timeout=30, check=False,
    )
    assert result.returncode == 0, result.stderr
    return json.loads(result.stdout)


def _page(url: str, **network) -> dict:
    return {"url": url, "mode": "navigate", "destination": "document", "network": network}


@pytest.mark.parametrize("request_", CHANGING_FILES, ids=lambda r: r["url"])
def test_the_network_wins_over_the_copy_from_the_first_visit(request_):
    assert _run(request_)["answers"] == [f"NETWORK {request_['url']}"]


def test_the_copies_stored_at_install_time_come_from_the_server():
    """The browser's own cache may hold a page for ten minutes; a page just replaced was stored as the new copy."""
    assert set(_run(SCRIPT)["installed"]) == {"reload"}


@pytest.mark.parametrize("request_", CHANGING_FILES, ids=lambda r: r["url"])
def test_the_server_is_asked_whether_a_page_is_still_current(request_):
    assert _run(request_)["asked"] == ["no-cache"]


@pytest.mark.parametrize("request_", CHANGING_FILES, ids=lambda r: r["url"])
def test_offline_the_most_recent_copy_is_used(request_):
    path, offline = request_["url"], {**request_, "network": OFFLINE}
    assert _run(offline)["answers"] == [f"INSTALLED {path}"]
    assert _run(request_, offline)["answers"] == [f"NETWORK {path}"] * 2


def test_a_slow_network_does_not_hold_up_the_page_but_still_refreshes_the_copy():
    slow, offline = {**SCRIPT, "network": {"slow": True}}, {**SCRIPT, "network": OFFLINE}
    assert _run(slow, offline)["answers"] == ["INSTALLED /search.js", "NETWORK /search.js"]


def test_a_slow_page_without_a_copy_waits_for_the_network():
    assert _run(_page("/articles/new/", slow=True))["answers"] == ["NETWORK /articles/new/"]


def test_a_server_error_uses_the_copy_and_is_never_stored():
    error, offline = {**SCRIPT, "network": {"status": 503}}, {**SCRIPT, "network": OFFLINE}
    assert _run(error, offline)["answers"] == ["INSTALLED /search.js"] * 2


@pytest.mark.parametrize("url", ["/assess/", "/es/assess/", "/assess.js"])
def test_the_assessment_leaves_nothing_on_the_device(url):
    visit = {"url": url, "destination": "script"} if url.endswith(".js") else _page(url)
    assert url not in _run(visit)["stored"]


@pytest.mark.parametrize("status", [404, 410])
def test_a_page_that_is_gone_loses_its_stored_copy(status):
    page = "/articles/withdrawn/"
    result = _run(_page(page), _page(page, status=status), _page(page, offline=True))
    assert result["answers"] == [f"NETWORK {page}", f"NETWORK {page}", "INSTALLED /offline/"]


@pytest.mark.parametrize("first, then", [("?utm_source=x", ""), ("", "?utm_source=x")])
def test_a_page_that_is_gone_loses_the_copies_from_campaign_links_too(first, then):
    page = "/articles/withdrawn/"
    result = _run(_page(page + first), _page(page + then, status=404), _page(page, offline=True))
    assert result["answers"][-1] == "INSTALLED /offline/"


def test_a_file_opened_from_a_link_is_not_stored():
    assert "/guides/a/guide.pdf" not in _run(_page("/guides/a/guide.pdf", type="application/pdf"))["stored"]


def test_a_page_opened_from_a_campaign_link_is_found_offline():
    result = _run(_page("/articles/a/?utm_source=x"), _page("/articles/a/", offline=True))
    assert result["answers"] == ["NETWORK /articles/a/?utm_source=x"] * 2


def test_an_unknown_page_offline_shows_the_offline_page():
    assert _run(_page("/articles/never-opened/", offline=True))["answers"] == ["INSTALLED /offline/"]


def test_fonts_still_come_from_the_cache_first():
    font = {"url": "/fonts/inter/Inter-Regular.woff2", "destination": "font"}
    assert _run(font)["answers"] == ["INSTALLED /fonts/inter/Inter-Regular.woff2"]


def test_a_request_that_sends_data_is_left_alone():
    assert _run({"url": "/index.json", "method": "POST"})["answers"] == ["NOT HANDLED"]


def test_caches_of_an_older_version_are_removed():
    assert "faim-sw-vold-precache" not in _run({"url": "/index.json"})["caches"]
