#!/usr/bin/env python3
"""Text drawn with the theme colours is readable in both themes (WCAG AA, 4.5:1)."""

from __future__ import annotations

import re
from pathlib import Path

import pytest

CSS = (Path(__file__).resolve().parents[2] / "static" / "style.css").read_text(encoding="utf-8")
THEMES = {"light": r":root \{(.*?)\n\}", "dark": r'html\[data-theme="dark"\] \{(.*?)\n\}'}


def _hex(value: str) -> str:
    return value if len(value) == 7 else "#" + "".join(c * 2 for c in value[1:])


def _colours(theme: str) -> dict[str, str]:
    block = re.search(THEMES[theme], CSS, re.S).group(1)
    return {name: _hex(value) for name, value in re.findall(r"--([a-z-]+):\s*(#[0-9a-f]{3,6});", block)}


def _luminance(colour: str) -> float:
    channels = [int(colour[i:i + 2], 16) / 255 for i in (1, 3, 5)]
    linear = [c / 12.92 if c <= 0.03928 else ((c + 0.055) / 1.055) ** 2.4 for c in channels]
    return 0.2126 * linear[0] + 0.7152 * linear[1] + 0.0722 * linear[2]


def _contrast(one: str, two: str) -> float:
    dark, light = sorted((_luminance(one), _luminance(two)))
    return (light + 0.05) / (dark + 0.05)


def _button_text(colours: dict[str, str]) -> str:
    rule = re.search(r"\.ask-form \.btn-primary \{(.*?)\}", CSS, re.S).group(1)
    value = re.search(r"\n\s*color:\s*([^;]+);", rule).group(1)
    return colours[value[len("var(--"):-1]] if value.startswith("var(--") else _hex(value)


@pytest.mark.parametrize("theme", THEMES)
@pytest.mark.parametrize("background", ["link", "link-hover"])
def test_the_ask_button_label_is_readable(theme, background):
    colours = _colours(theme)
    assert _contrast(_button_text(colours), colours[background]) >= 4.5


@pytest.mark.parametrize("theme", THEMES)
@pytest.mark.parametrize("text", ["text", "muted", "link"])
def test_page_text_is_readable(theme, text):
    colours = _colours(theme)
    assert _contrast(colours[text], colours["bg"]) >= 4.5
