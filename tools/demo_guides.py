#!/usr/bin/env python3
"""The step-by-step guides shown on /demos/: one PDF and one captioned video per product.

``tools/demo_guides.json`` lists the guides. The files live in ``static/guides/<slug>/``, and the manifest of the
release they came from in ``tools/guide_manifests/<slug>.json``. The build stops unless every file is the exact one
that release names: a page must never link to a missing, damaged or rehearsal guide.
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

REPO_ROOT = Path(__file__).resolve().parents[1]
LIST_PATH = REPO_ROOT / "tools" / "demo_guides.json"
MANIFEST_DIR = REPO_ROOT / "tools" / "guide_manifests"
GUIDES_DIR = REPO_ROOT / "static" / "guides"

FIELDS = ("slug", "title", "summary", "made_from", "made_from_url", "made_on")
# File name -> its entry in the release manifest and the largest size served from this repository, in bytes.
FILES = {
    "guide.pdf": ("pdf", 2_000_000),
    "walkthrough.mp4": ("video", 5_000_000),
    "walkthrough.vtt": ("subtitles_vtt", 100_000),
}
POSTER = "poster.png"
POSTER_LIMIT = 500_000


class GuideError(ValueError):
    """A guide is not fit to be linked from a public page."""


# What a visitor sees and uses on /demos/, /ask/ and /assess/. Not in here: the list of guides, because listing a
# guide must not change the state it was made from; and the archive totals in the page foot, which change every week.
DEMO_PAGE_SOURCES = (
    "templates/base.html.j2", "templates/demos.html.j2", "templates/ask.html.j2", "templates/assess.html.j2",
    "templates/assess_i18n/model.json", "templates/assess_i18n/en.json", "templates/assess_i18n/es.json",
    "templates/assess_i18n/fr.json", "templates/assess_i18n/pt.json", "templates/partials/demos_version.html.j2",
    "templates/partials/page_policy.html.j2", "tools/assess_locales.py",
    "static/ask.js", "static/assess.js", "static/style.css",
    "static/fonts/inter/Inter-Bold.woff2",
    "static/fonts/inter/Inter-Regular.woff2",
    "static/fonts/inter/Inter-SemiBold.woff2",
    "static/fonts/jetbrains-mono/JetBrainsMono-Bold.woff2",
    "static/fonts/jetbrains-mono/JetBrainsMono-Regular.woff2",
    "static/fonts/jetbrains-mono/JetBrainsMono-SemiBold.woff2",
)


def demo_pages_version(root: Path = REPO_ROOT) -> tuple[str, str]:
    """The version of the public service and a fingerprint of the demo pages.

    The pages name both, so that a guide can say exactly which state it shows.
    """
    digest = hashlib.sha256()
    for name in DEMO_PAGE_SOURCES:
        digest.update(hashlib.sha256((root / name).read_bytes()).digest())
    version = json.loads((root / "server.json").read_text(encoding="utf-8"))["version"]
    return version, digest.hexdigest()[:12]


def size_label(size: int) -> str:
    return f"{size / 1_000_000:.1f} MB" if size >= 100_000 else f"{max(1, round(size / 1000))} KB"


def duration_label(seconds: float) -> str:
    minutes, rest = divmod(round(seconds), 60)
    if not minutes:
        return f"{rest} seconds"
    label = f"{minutes} minute" + ("s" if minutes > 1 else "")
    return f"{label} {rest} seconds" if rest else label


def _read(folder: Path, name: str, limit: int) -> bytes:
    path = folder / name
    if not path.is_file():
        raise GuideError(f"{folder.name}: {name} is missing")
    data = path.read_bytes()
    if not 0 < len(data) <= limit:
        raise GuideError(f"{folder.name}: {name} has {len(data)} bytes, the limit is {limit}")
    return data


def _load(entry: dict, guides_dir: Path, manifest_dir: Path) -> dict:
    slug = entry.get("slug", "?")
    missing = [field for field in FIELDS if not entry.get(field)]
    if missing:
        raise GuideError(f"{slug}: missing {', '.join(missing)}")
    if not entry["made_from_url"].startswith("https://"):
        raise GuideError(f"{slug}: made_from_url is not an https address")
    manifest_path = manifest_dir / f"{slug}.json"
    if not manifest_path.is_file():
        raise GuideError(f"{slug}: the release manifest is missing")
    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    if manifest.get("customer_ready") is not True:
        raise GuideError(f"{slug}: the release manifest does not say customer_ready")
    folder = guides_dir / slug
    sizes = {}
    for name, (artifact, limit) in FILES.items():
        data = _read(folder, name, limit)
        released = manifest.get("artifacts", {}).get(artifact, {}).get("sha256")
        if hashlib.sha256(data).hexdigest() != released:
            raise GuideError(f"{slug}: {name} is not the released file")
        sizes[name] = len(data)
    extra = sorted({path.name for path in folder.iterdir()} - {*FILES, POSTER})
    if extra:
        raise GuideError(f"{slug}: files that do not belong to the guide: {', '.join(extra)}")
    poster = _read(folder, POSTER, POSTER_LIMIT)
    if not poster.startswith(b"\x89PNG\r\n"):
        raise GuideError(f"{slug}: {POSTER} is not a PNG image")
    return {
        **entry,
        "path": f"guides/{slug}/",
        # Browsers keep images, so a new poster needs a new address.
        "poster": f"{POSTER}?v={hashlib.sha256(poster).hexdigest()[:10]}",
        "pdf_size": size_label(sizes["guide.pdf"]),
        "video_size": size_label(sizes["walkthrough.mp4"]),
        "duration": duration_label(manifest["video_duration_s"]),
    }


def load_guides(list_path: Path = LIST_PATH, guides_dir: Path = GUIDES_DIR,
                manifest_dir: Path = MANIFEST_DIR) -> list[dict]:
    """Return the guides ready to show, or raise ``GuideError`` naming the first problem."""
    guides = [_load(entry, guides_dir, manifest_dir) for entry in json.loads(list_path.read_text(encoding="utf-8"))]
    # Everything under static/ is served, listed or not.
    on_disk = {path.name for path in guides_dir.iterdir()} if guides_dir.is_dir() else set()
    unlisted = sorted(on_disk - {guide["slug"] for guide in guides})
    if unlisted:
        raise GuideError(f"static/guides/ has entries that are not listed: {', '.join(unlisted)}")
    return guides
