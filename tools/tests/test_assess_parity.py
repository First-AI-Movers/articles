#!/usr/bin/env python3
"""Locale parity of the /assess/ assessment: the retained regression.

The English page's scoring was frozen from the pre-localization `static/assess.js`
(commit 81ab5729) into `fixtures/assess_baseline_en.json`: for every one of the
3**6 = 729 complete answer patterns the verdict, the ordered reason ids, a hash of
the English reason text and a hash of the downloaded record; and for the 63
incomplete patterns the verdict, unanswered list and text. Question 7 is a line the
reader writes by hand, not a choice, so 729 and not 2187 is the whole space.

This runs the *real* browser script (`static/assess.js`, under Node) for each of
the eight locales and asserts that every pattern reproduces the baseline's verdict
and reason ids, and that no locale ships an empty, unfilled or untranslated reason.
It is split into the four journeys a visitor takes: incomplete, clear,
change-language and download.

Reuse on the next run: edit a rule, a choice or any language file, then run this
file. A drift names the locale, journey and pattern; roll that language back by
setting its `"status": "withheld"` (see test_assess_locales.py) and fix forward.
To add a language or region, add its file and a regional fixture; this test picks
it up from the catalog with no edit.
"""

from __future__ import annotations

import json
import shutil
import subprocess
from pathlib import Path

import pytest

import assess_locales as al

REPO_ROOT = Path(__file__).resolve().parents[2]
BASELINE = Path(__file__).resolve().parent / "fixtures" / "assess_baseline_en.json"
NODE = shutil.which("node")

RUNNER = r"""
const fs = require('fs'), crypto = require('crypto');
const [, , repo, baselinePath, outPath] = process.argv;
const A = require(repo + '/static/assess.js');
const model = JSON.parse(fs.readFileSync(repo + '/templates/assess_i18n/model.json', 'utf8'));
const base = JSON.parse(fs.readFileSync(baselinePath, 'utf8'));
const catalog = { revision: 'test', languages: {} };
for (const l of ['en', 'es', 'pt', 'fr']) {
  const d = JSON.parse(fs.readFileSync(repo + '/templates/assess_i18n/' + l + '.json', 'utf8'));
  catalog.languages[l] = { default_region: d.default_region, regions: d.regions, strings: d.strings };
}
const locales = [];
for (const [l, d] of Object.entries(catalog.languages)) for (const r of Object.keys(d.regions)) locales.push([l, r]);
const h = s => crypto.createHash('sha256').update(s).digest('hex').slice(0, 16);
const answersOf = (key, dash) => { const a = {}; key.split('|').forEach((v, i) => { if (!(dash && v === '-')) a['q' + (i + 1)] = v; }); return a; };
const out = { patterns: Object.keys(base.complete).length, incompletePatterns: Object.keys(base.incomplete).length, locales: locales.map(x => x[1]),
  incomplete: {}, clear: {}, change_language: {}, download: {}, pairs: 0, english: { reasons: 0, record: 0 } };
const fail = (bucket, tag, msg) => { (out[bucket][tag] = out[bucket][tag] || []).push(msg); };
const parseData = text => {
  const tail = text.split('\n## ')[text.split('\n## ').length - 1];  // the last section is the record data
  const get = k => (tail.split('\n').find(l => l.startsWith(k + ': ')) || '').slice(k.length + 2);
  return { locale: get('locale'), verdict: get('verdict'), reasons: get('reasons'), answers: get('answers') };
};
const resolved = {};
for (const [l, r] of locales) resolved[r] = A.resolveStrings(catalog, l, r);
for (const [l, r] of locales) { out.incomplete[r] = []; out.clear[r] = []; out.download[r] = []; }

for (const [l, r] of locales) {
  const S = resolved[r];
  // incomplete: 63 patterns with at least one unanswered question
  for (const [key, exp] of Object.entries(base.incomplete)) {
    const res = A.assess(model, answersOf(key, true));
    const text = A.reasonTexts(S, res)[0];
    if (res.verdict !== exp.v) fail('incomplete', r, key + ' verdict ' + res.verdict);
    if (JSON.stringify(res.unanswered) !== JSON.stringify(exp.u)) fail('incomplete', r, key + ' unanswered');
    if (!text || /[{}]/.test(text)) fail('incomplete', r, key + ' unfilled text');
    if (res.unanswered.some(n => !text.includes(String(n)))) fail('incomplete', r, key + ' text lacks a question number');
    if (l === 'en' && r === 'en-GB' && text !== exp.text) fail('incomplete', r, key + ' English text changed');
  }
  // clear: every complete pattern reproduces the English verdict and reason ids
  for (const [key, exp] of Object.entries(base.complete)) {
    const ans = answersOf(key, false);
    const res = A.assess(model, ans);
    const texts = A.reasonTexts(S, res);
    if (res.verdict !== exp.v) fail('clear', r, key + ' verdict ' + res.verdict + ' != ' + exp.v);
    if (JSON.stringify(res.reasonIds) !== JSON.stringify(exp.r)) fail('clear', r, key + ' reason ids');
    if (texts.length !== exp.r.length || texts.some(t => !t || /[{}]/.test(t))) fail('clear', r, key + ' reason text');
    if (r === 'en-GB' && h(texts.join('\n')) !== exp.rs) fail('clear', r, key + ' English reason text changed');
    if (r === 'en-GB') out.english.reasons++;
    // download: the record carries the same ids and the English body is byte-identical
    const rec = A.buildRecord(model, S, { answers: ans, evidence: {} }, res, { date: '2026-12-20', locale: r, revision: 'test' });
    const data = parseData(rec);
    if (data.verdict !== exp.v || data.reasons !== exp.r.join(', ') || data.locale !== r) fail('download', r, key + ' record data');
    const wantAnswers = Object.keys(ans).map(q => q + '=' + ans[q]).join('; ');
    if (data.answers !== wantAnswers) fail('download', r, key + ' record answers');
    if (/[{}]/.test(rec)) fail('download', r, key + ' unfilled placeholder in record');
    if (r === 'en-GB') { if (h(rec.split('\n## Record data')[0]) !== exp.rec) fail('download', r, key + ' English record changed'); out.english.record++; }
  }
  // download of an incomplete record keeps the unanswered choice empty
  const incRec = A.buildRecord(model, S, { answers: { q1: 'useful' }, evidence: { q1: 'x' } }, A.assess(model, { q1: 'useful' }), { date: '2026-12-20', locale: r, revision: 'test' });
  if (parseData(incRec).verdict !== 'INSUFFICIENT_EVIDENCE' || !parseData(incRec).answers.includes('q2=;')) fail('download', r, 'incomplete record data');
}
// change-language: the same answers shown in locale A then B keep verdict and reason ids, and B's words are B's
for (const [la, ra] of locales) for (const [lb, rb] of locales) {
  if (ra === rb) continue;
  out.pairs++;
  for (const [key, exp] of Object.entries(base.complete)) {
    const res = A.assess(model, answersOf(key, false));
    const a = A.reasonTexts(resolved[ra], res), b = A.reasonTexts(resolved[rb], res);
    if (res.verdict !== exp.v || JSON.stringify(res.reasonIds) !== JSON.stringify(exp.r)) fail('change_language', ra + '>' + rb, key + ' ids moved');
    if (la !== lb && a.some((t, i) => t === b[i])) fail('change_language', ra + '>' + rb, key + ' reason text not retranslated');
  }
}
fs.writeFileSync(outPath, JSON.stringify(out));
"""


@pytest.fixture(scope="module")
def results(tmp_path_factory):
    if NODE is None:
        pytest.fail("node is required: this is the proof that the shipped browser script is language-independent")
    tmp = tmp_path_factory.mktemp("assess-parity")
    runner = tmp / "runner.js"
    runner.write_text(RUNNER, encoding="utf-8")
    out = tmp / "out.json"
    proc = subprocess.run(
        [NODE, str(runner), str(REPO_ROOT), str(BASELINE), str(out)],
        capture_output=True, text=True, timeout=300,
    )
    assert proc.returncode == 0, proc.stderr[-2000:]
    return json.loads(out.read_text(encoding="utf-8"))


LOCALES = tuple(tag for data in al.load_languages().values() for tag in data["regions"])


def test_the_pattern_space_is_729_complete_and_63_incomplete_patterns(results):
    assert results["patterns"] == 3 ** 6 == 729
    assert results["incompletePatterns"] == 2 ** 6 - 1 == 63
    assert sorted(results["locales"]) == sorted(LOCALES) and len(LOCALES) == 8
    assert results["patterns"] * len(LOCALES) == 5832


def test_the_english_baseline_is_unchanged_for_all_729_patterns(results):
    """Verdict, reason ids, English reason text and the record body, byte for byte."""
    assert results["english"] == {"reasons": 729, "record": 729}
    assert results["clear"]["en-GB"] == [] and results["download"]["en-GB"] == []


@pytest.mark.parametrize("locale", LOCALES)
def test_incomplete_journey(results, locale):
    assert results["incomplete"][locale] == []


@pytest.mark.parametrize("locale", LOCALES)
def test_clear_journey_matches_the_english_verdict_and_reason_ids(results, locale):
    assert results["clear"][locale] == []


@pytest.mark.parametrize("locale", LOCALES)
def test_download_journey_carries_the_english_ids(results, locale):
    assert results["download"][locale] == []


def test_change_language_journey_keeps_verdict_and_reason_ids_across_all_locale_pairs(results):
    drift = {k: v[:3] for k, v in results["change_language"].items() if v}
    assert drift == {}, drift
    assert results["pairs"] == len(LOCALES) * (len(LOCALES) - 1) == 56


def test_the_baseline_fixture_covers_every_rule_once(results):
    base = json.loads(BASELINE.read_text(encoding="utf-8"))
    model = al.load_model()
    ids = {r["id"] for r in model["rules"]} | {model["build_reason"]}
    assert set(base["reason_texts_en"]) == ids
    fired = {i for p in base["complete"].values() for i in p["r"]}
    assert fired == ids, "every reason id must fire in some pattern"
