"""The answer service keeps no log, its own messages hold no question, and the Ask page says so."""

import re
from pathlib import Path

import machine_view

REPO_ROOT = Path(__file__).resolve().parents[2]
SERVICE = REPO_ROOT / "mcp-server"
WORDS = "We keep no log of single requests. Cloudflare, which runs this service for us, processes your IP address to deliver and protect it."


def test_the_log_is_off_and_both_views_of_the_page_say_so():
    config = (SERVICE / "wrangler.jsonc").read_text(encoding="utf-8")
    block = re.search(r'"observability": \{(.*?)\n  \}', config, re.DOTALL).group(1)
    assert "true" not in block and block.count("false") == 3
    assert WORDS in (REPO_ROOT / "templates" / "ask.html.j2").read_text(encoding="utf-8")
    assert WORDS in machine_view.build_ask_sidecar()


def test_a_message_of_our_code_names_the_class_of_an_error_only():
    for path in (SERVICE / "src").glob("*.ts"):
        text = path.read_text(encoding="utf-8")
        for call in re.finditer(r"console\.\w+\((.*?)\);", text):
            assert set(re.findall(r"\$\{(\w+)\}", call.group(1))) <= {"err"}, (path.name, call.group(0))
        for value in re.findall(r"const err = (.*);", text):
            assert value == 'e instanceof Error ? e.name : "unknown"', path.name
