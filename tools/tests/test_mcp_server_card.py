"""MCP Server Card at /.well-known/mcp/server-card.json stays in sync with server.json and mcp-server."""
from __future__ import annotations

import json
import re
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[2]
SERVER_CARD_PATH = REPO_ROOT / "static" / ".well-known" / "mcp" / "server-card.json"
SERVER_JSON_PATH = REPO_ROOT / "server.json"
MCP_INDEX_TS_PATH = REPO_ROOT / "mcp-server" / "src" / "index.ts"


def _load_json(path: Path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def test_server_card_matches_server_json_identity_and_endpoint():
    card = _load_json(SERVER_CARD_PATH)
    registry = _load_json(SERVER_JSON_PATH)

    info = card["serverInfo"]
    assert info["name"] == registry["name"]
    assert info["title"] == registry["title"]
    assert info["version"] == registry["version"]
    assert card["websiteUrl"] == registry["websiteUrl"]
    assert card["repository"] == registry["repository"]

    remote = registry["remotes"][0]
    assert card["transport"]["type"] == remote["type"]
    assert card["transport"]["endpoint"] == remote["url"]
    assert card["authentication"]["required"] is False
    assert card["authentication"]["schemes"] == []


def test_server_card_tools_and_resources_match_mcp_worker():
    card = _load_json(SERVER_CARD_PATH)
    worker_src = MCP_INDEX_TS_PATH.read_text(encoding="utf-8")

    worker_tools = re.findall(r'server\.tool\(\s*"([a-z0-9_]+)"', worker_src)
    card_tools = [t["name"] for t in card["tools"]]
    assert card_tools == worker_tools
    assert len(card_tools) >= 5

    worker_resources = re.findall(r'server\.resource\(\s*"([a-z0-9_]+)",\s*(?:new ResourceTemplate\()?"([^"]+)"', worker_src)
    card_resources = [
        (r["name"], r.get("uri") or r.get("uriTemplate"))
        for r in card["resources"]
    ]
    assert card_resources == worker_resources


def test_server_card_contains_no_local_paths_or_secrets():
    raw = SERVER_CARD_PATH.read_text(encoding="utf-8")
    assert "/Users/" not in raw
    assert "/home/" not in raw
    assert "Bearer " not in raw
    assert "api_key" not in raw.lower()
