#!/usr/bin/env python3
"""Tests for <MODULE>."""

import json
import re
import shutil
import sys
from datetime import date
from pathlib import Path
from xml.etree.ElementTree import fromstring

import pytest

class TestTopicIntros:
    """Loader + content contract for tools/topic_intros.json."""

    REQUIRED_TOP_10 = [
        "European SME AI", "AI Strategy", "AI Governance", "AI Productivity Tools",
        "EU AI Act", "AI Workflow Automation", "AI Agents", "Healthcare AI",
        "B2B SaaS Growth", "GDPR & Data Privacy",
    ]

    def _mod(self):
        import rebuild_local
        return rebuild_local

    def test_real_file_loads_with_top_10_topics(self):
        """The committed topic_intros.json covers every top-10 roadmap topic."""
        intros = self._mod()._load_topic_intros()
        for topic in self.REQUIRED_TOP_10:
            assert topic in intros, f"missing intro for {topic}"

    def test_real_file_entries_have_required_fields(self):
        """Each intro must have non-empty lede + at least 3 key themes + why_it_matters."""
        intros = self._mod()._load_topic_intros()
        for topic, obj in intros.items():
            assert obj["lede"], f"empty lede for {topic}"
            assert len(obj["key_themes"]) >= 3, f"need >=3 themes for {topic}"
            assert obj["why_it_matters"], f"empty why_it_matters for {topic}"

    def test_real_file_keys_are_canonical_topics(self):
        """Every topic key must exist in canonical_topics.json — guards against typos."""
        from pathlib import Path as P
        canonical = set(json.loads(
            (P(__file__).resolve().parents[1] / "canonical_topics.json").read_text()
        )["topics"])
        intros = self._mod()._load_topic_intros()
        unknown = set(intros) - canonical
        assert not unknown, f"intros reference non-canonical topics: {unknown}"

    def test_real_file_gives_the_ai_act_dates_in_force(self):
        """Regulation (EU) 2024/1689, Article 113, as amended by Regulation (EU) 2026/1744.

        2 August 2026 is the date of the transparency duties only. General-purpose AI models came a year
        earlier, and the high-risk rules come later. A sentence that names August 2026 has to say so.
        """
        intros = self._mod()._load_topic_intros()
        assert "2 December 2027" in intros["EU AI Act"]["lede"]
        assert "2 August 2028" in intros["EU AI Act"]["lede"]
        wrong = []
        for topic, obj in intros.items():
            for text in [obj["lede"], *obj["key_themes"], obj["why_it_matters"]]:
                for sentence in re.split(r"(?<=[.!?])\s+", text):
                    if "August 2026" in sentence and "transparency duties" not in sentence:
                        wrong.append((topic, sentence))
                    if re.search(r"January 2026|August 2027", sentence):
                        wrong.append((topic, sentence))
        assert not wrong, wrong

    def test_missing_file_returns_empty_dict(self, monkeypatch, tmp_path):
        """A missing intros file degrades silently — site still builds."""
        m = self._mod()
        monkeypatch.setattr(m, "TOPIC_INTROS_PATH", tmp_path / "does-not-exist.json")
        assert m._load_topic_intros() == {}

    def test_malformed_file_returns_empty_dict(self, monkeypatch, tmp_path, capsys):
        """Malformed JSON produces a warning to stderr but does not raise."""
        m = self._mod()
        bad = tmp_path / "bad.json"
        bad.write_text("{not valid json")
        monkeypatch.setattr(m, "TOPIC_INTROS_PATH", bad)
        assert m._load_topic_intros() == {}
        captured = capsys.readouterr()
        assert "malformed" in captured.err

    def test_loader_skips_non_dict_entries(self, monkeypatch, tmp_path):
        """Defensive: an intros entry that is not an object is dropped, not crashed on."""
        m = self._mod()
        path = tmp_path / "intros.json"
        path.write_text(json.dumps({
            "version": 1,
            "intros": {
                "Good": {"lede": "ok", "key_themes": ["a"], "why_it_matters": "b"},
                "Bad": "not a dict",
            },
        }))
        monkeypatch.setattr(m, "TOPIC_INTROS_PATH", path)
        result = m._load_topic_intros()
        assert "Good" in result
        assert "Bad" not in result

    def test_loader_normalizes_missing_optional_fields(self, monkeypatch, tmp_path):
        """Missing fields default to empty values rather than raising KeyError."""
        m = self._mod()
        path = tmp_path / "intros.json"
        path.write_text(json.dumps({
            "intros": {"Skeleton": {"lede": "only lede here"}},
        }))
        monkeypatch.setattr(m, "TOPIC_INTROS_PATH", path)
        result = m._load_topic_intros()
        assert result["Skeleton"]["lede"] == "only lede here"
        assert result["Skeleton"]["key_themes"] == []
        assert result["Skeleton"]["why_it_matters"] == ""


# =========================================================================
# Tests: rebuild_local.py llms-recent.txt (30-day slice)
# =========================================================================


