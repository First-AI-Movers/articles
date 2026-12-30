"""Check repository links in the README and documentation."""

import re
from pathlib import Path
from urllib.parse import unquote

LINK = re.compile(
    r'(?:\[[^\]]*\]\(\s*|^\s*\[[^\]]+\]:\s*)'
    r'(?:<([^>]*)>|((?:[^\s()]|\([^()]*\))+))'
)
INLINE_CODE = re.compile(r'(?<!`)(`+)(?!`).*?(?<!`)\1(?!`)')


def dead_links(root):
    root = root.resolve()
    dead = []
    for page in [root / "README.md", *sorted((root / "docs").rglob("*.md"))]:
        if not page.is_file():
            continue
        fence = None
        for number, line in enumerate(page.read_text(encoding="utf-8").splitlines(), 1):
            if fence:
                if re.fullmatch(rf"\s*{fence}{fence[0]}*\s*", line):
                    fence = None
                continue
            if opening := re.match(r"\s*(`{3,}|~{3,})", line):
                fence = opening[1]
                continue
            for match in LINK.finditer(INLINE_CODE.sub(" ", line)):
                target = match[1] or match[2]
                if not target or re.match(r"[a-zA-Z][a-zA-Z0-9+.-]*:", target):
                    continue
                path = unquote(re.split(r"[?#]", target, maxsplit=1)[0])
                base = root if path.startswith("/") else page.parent
                dest = (base / path.lstrip("/")).resolve()
                if not dest.is_relative_to(root) or not dest.exists():
                    dead.append(f"{page.relative_to(root)}:{number}: {target}")
    return dead


def test_docs_links():
    dead = dead_links(Path(__file__).resolve().parents[2])
    assert not dead, "\n" + "\n".join(dead)


def test_dead_links(tmp_path):
    docs = tmp_path / "docs" / "guide"
    docs.mkdir(parents=True)
    (tmp_path / "README.md").write_text('[guide](<docs/guide/start.md> "Guide")\n')
    (docs / "start.md").write_text(
        "[home](/README.md#top)\n"
        "```md\n[example](ignored.md)\n```\n"
        "[home]: ../../README.md\n"
        "`[example](ignored.md)` ![missing](missing.png)\n"
    )
    assert dead_links(tmp_path) == ["docs/guide/start.md:6: missing.png"]
