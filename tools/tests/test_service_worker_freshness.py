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
const [file, request, online] = [process.argv[2], JSON.parse(process.argv[3]), process.argv[4] === "online"];
const ORIGIN = "https://articles.firstaimovers.com";
const reply = (body) => ({ ok: true, body, clone() { return reply(body); } });
const stores = new Map();
const store = (name) => {
  if (!stores.has(name)) stores.set(name, new Map());
  const entries = stores.get(name);
  const key = (r) => new URL(typeof r === "string" ? r : r.url, ORIGIN).pathname;
  return {
    match: async (r) => entries.get(key(r)),
    put: async (r, response) => void entries.set(key(r), response),
    addAll: async (urls) => urls.forEach((u) => entries.set(u, reply("INSTALLED " + u))),
  };
};
const caches = {
  open: async (name) => store(name),
  keys: async () => [...stores.keys()],
  delete: async (name) => stores.delete(name),
  match: async (r) => {
    for (const name of stores.keys()) { const hit = await store(name).match(r); if (hit) return hit; }
  },
};
const handlers = {};
let up = true;
const context = {
  URL, Promise, Math, caches,
  fetch: async (r) => { if (!up) throw new TypeError("offline"); return reply("NETWORK " + new URL(r.url).pathname); },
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
  const response = answer && await answer;
  await Promise.all(waits);
  return answer ? response.body : "NOT HANDLED";
}
(async () => {
  await store("faim-sw-vold-precache").addAll(["/search.js"]);
  await dispatch("install"); await dispatch("activate");
  const r = { method: "GET", mode: "no-cors", destination: "", ...request, url: new URL(request.url, ORIGIN).href };
  const answers = [];
  if (!online) { if (request.seen) answers.push(await dispatch("fetch", { request: r })); up = false; }
  answers.push(await dispatch("fetch", { request: r }));
  console.log(JSON.stringify({ answers, caches: await caches.keys() }));
})();
"""

CHANGING_FILES = [
    {"url": "/search.js", "destination": "script"},
    {"url": "/style.css", "destination": "style"},
    {"url": "/index.json"},
    {"url": "/llms.txt"},
    {"url": "/topics/", "mode": "navigate", "destination": "document"},
]


def _run(request: dict, network: str) -> dict:
    result = subprocess.run(
        [NODE, "-", str(SERVICE_WORKER), json.dumps(request), network],
        input=HARNESS, capture_output=True, text=True, timeout=30, check=False,
    )
    assert result.returncode == 0, result.stderr
    return json.loads(result.stdout)


@pytest.mark.parametrize("request_", CHANGING_FILES, ids=lambda r: r["url"])
def test_the_network_wins_over_the_copy_from_the_first_visit(request_):
    assert _run(request_, "online")["answers"] == [f"NETWORK {request_['url']}"]


@pytest.mark.parametrize("request_", CHANGING_FILES, ids=lambda r: r["url"])
def test_offline_the_most_recent_copy_is_used(request_):
    path = request_["url"]
    assert _run(request_, "offline")["answers"] == [f"INSTALLED {path}"]
    assert _run({**request_, "seen": True}, "offline")["answers"] == [f"NETWORK {path}"] * 2


def test_an_unknown_page_offline_shows_the_offline_page():
    page = {"url": "/articles/never-opened/", "mode": "navigate", "destination": "document"}
    assert _run(page, "offline")["answers"] == ["INSTALLED /offline/"]


def test_fonts_still_come_from_the_cache_first():
    font = {"url": "/fonts/inter/Inter-Regular.woff2", "destination": "font"}
    assert _run(font, "online")["answers"] == ["INSTALLED /fonts/inter/Inter-Regular.woff2"]


def test_a_request_that_sends_data_is_left_alone():
    assert _run({"url": "/index.json", "method": "POST"}, "online")["answers"] == ["NOT HANDLED"]


def test_caches_of_an_older_version_are_removed():
    assert "faim-sw-vold-precache" not in _run({"url": "/index.json"}, "online")["caches"]
