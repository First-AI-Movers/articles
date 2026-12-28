/*
 * Workflow automation assessment (Issue #508 §5), localized.
 *
 * Runs entirely in the browser. It makes NO network request, calls no model,
 * and persists nothing: no fetch/XMLHttpRequest/sendBeacon, no localStorage,
 * sessionStorage, IndexedDB or cookie. The downloaded record is built from a
 * Blob in memory. `tools/tests/test_assess_page.py` asserts that absence, and
 * `tests-e2e/specs/assess.spec.ts` asserts it in a browser, so a future edit
 * that adds a call fails the suite rather than quietly changing what the page
 * promises its visitors.
 *
 * Two inputs are embedded in the page as inline JSON, so changing language
 * never needs a request:
 *   #assess-model  the language-neutral rule table (templates/assess_i18n/model.json)
 *   #assess-i18n   every published language's strings (templates/assess_i18n/<lang>.json)
 *
 * The verdict is a pure function of the six scored choice ids. Language only
 * changes the words shown for those ids, never which verdict or reason ids fire.
 * Every rule is traceable to the published article,
 * articles/2026-09-27-before-you-automate-a-workflow-7-questions/article.md:
 * there are no weights and no arithmetic, because the article defines verdicts
 * by conditions, not by a score. Precedence: STOP, REPAIR_FIRST, DEFER, BUILD.
 */
(function () {
  'use strict';

  function matches(rule, answers) {
    for (var key in rule.when) {
      if (answers[key] !== rule.when[key]) { return false; }
    }
    return true;
  }

  function firing(model, tier, answers) {
    var out = [];
    for (var i = 0; i < model.rules.length; i++) {
      var rule = model.rules[i];
      if (rule.verdict === tier && matches(rule, answers)) { out.push(rule.id); }
    }
    return out;
  }

  /* Pure: choice ids -> { verdict, reasonIds, unanswered }. No language involved. */
  function assess(model, answers) {
    var unanswered = [];
    for (var i = 0; i < model.questions.length; i++) {
      if (!answers[model.questions[i].id]) { unanswered.push(i + 1); }
    }
    if (unanswered.length) {
      return { verdict: 'INSUFFICIENT_EVIDENCE', reasonIds: [model.insufficient_reason], unanswered: unanswered };
    }
    for (var p = 0; p < model.verdict_precedence.length; p++) {
      var tier = model.verdict_precedence[p];
      var ids = firing(model, tier, answers);
      if (ids.length) { return { verdict: tier, reasonIds: ids, unanswered: [] }; }
    }
    return { verdict: 'BUILD', reasonIds: [model.build_reason], unanswered: [] };
  }

  function fill(template, values) {
    return template.replace(/\{(\w+)\}/g, function (all, name) {
      return Object.prototype.hasOwnProperty.call(values, name) ? values[name] : all;
    });
  }

  /* Plain objects merged key by key; arrays and strings are replaced. */
  function deepMerge(base, over) {
    var out = {};
    var k;
    for (k in base) { out[k] = base[k]; }
    for (k in over) {
      var o = over[k];
      if (o && typeof o === 'object' && !Array.isArray(o) && out[k] && typeof out[k] === 'object' && !Array.isArray(out[k])) {
        out[k] = deepMerge(out[k], o);
      } else {
        out[k] = o;
      }
    }
    return out;
  }

  /* The strings of one region: the language's strings with the region's overrides on top. */
  function resolveStrings(catalog, lang, region) {
    var language = catalog.languages[lang];
    var regionEntry = language.regions[region] || language.regions[language.default_region];
    return deepMerge(language.strings, regionEntry.overrides || {});
  }

  function reasonTexts(strings, result) {
    var out = [];
    for (var i = 0; i < result.reasonIds.length; i++) {
      var id = result.reasonIds[i];
      if (id === 'INSUFFICIENT_UNANSWERED') {
        var items = [];
        for (var n = 0; n < result.unanswered.length; n++) {
          items.push(fill(strings.unanswered_item, { n: result.unanswered[n] }));
        }
        out.push(fill(strings.reasons[id], { list: items.join(strings.unanswered_join) }));
      } else {
        out.push(strings.reasons[id]);
      }
    }
    return out;
  }

  /* Pure: builds the downloadable record. `opts.date` is the ISO date stamp. */
  function buildRecord(model, strings, state, result, opts) {
    var rec = strings.record;
    var verdict = strings.verdicts[result.verdict];
    var lines = [rec.title, '', fill(rec.date, { date: opts.date }), rec.method, rec.source, '',
      fill(rec.recommendation, { verdict: result.verdict }), '', verdict.gloss, ''];
    for (var p = 0; p < rec.provisional.length; p++) { lines.push(rec.provisional[p]); }
    lines.push('', rec.why, '');
    var reasons = reasonTexts(strings, result);
    for (var r = 0; r < reasons.length; r++) { lines.push('- ' + reasons[r]); }
    lines.push('', rec.next, '', verdict.next, '', rec.answers, '');
    for (var i = 0; i < model.questions.length; i++) {
      var q = model.questions[i];
      var qs = strings.questions[q.id];
      var picked = state.answers[q.id];
      lines.push((i + 1) + '. ' + qs.text);
      lines.push(fill(rec.answer, { text: picked ? qs.choices[picked].record : rec.unanswered }));
      if (state.evidence[q.id]) { lines.push(fill(rec.evidence, { text: state.evidence[q.id] })); }
      lines.push('');
    }
    lines.push(rec.q7, rec.verdict_of_record, rec.decided_by, '', rec.talk, '');
    // Machine-readable tail: ids only, so a record can be checked against the
    // English baseline without reading any translated word.
    var picks = [];
    for (var a = 0; a < model.questions.length; a++) {
      picks.push(model.questions[a].id + '=' + (state.answers[model.questions[a].id] || ''));
    }
    lines.push(rec.data_h, '', 'locale: ' + opts.locale, 'catalog-revision: ' + opts.revision,
      'verdict: ' + result.verdict, 'reasons: ' + result.reasonIds.join(', '), 'answers: ' + picks.join('; '), '');
    return lines.join('\n');
  }

  var api = {
    assess: assess, fill: fill, deepMerge: deepMerge, resolveStrings: resolveStrings,
    reasonTexts: reasonTexts, buildRecord: buildRecord
  };
  if (typeof module !== 'undefined' && module.exports) { module.exports = api; }
  if (typeof window !== 'undefined') { window.ASSESS = api; }

  if (typeof document === 'undefined') { return; }

  /* ---------- browser wiring ---------- */

  function readJson(id) {
    var node = document.getElementById(id);
    return node ? JSON.parse(node.textContent) : null;
  }

  function lookup(strings, path) {
    var cur = strings;
    var parts = path.split('.');
    for (var i = 0; i < parts.length; i++) {
      if (cur == null) { return undefined; }
      cur = cur[parts[i]];
    }
    return cur;
  }

  function readAnswers(form, model) {
    var answers = {}, evidence = {};
    for (var i = 0; i < model.questions.length; i++) {
      var q = model.questions[i];
      var picked = form.querySelector('input[name="' + q.id + '"]:checked');
      if (picked) { answers[q.id] = picked.value; }
      var box = form.querySelector('#' + q.evidence);
      if (box && box.value.trim()) { evidence[q.id] = box.value.trim(); }
    }
    return { answers: answers, evidence: evidence };
  }

  document.addEventListener('DOMContentLoaded', function () {
    var form = document.getElementById('assess-form');
    var model = readJson('assess-model');
    var catalog = readJson('assess-i18n');
    if (!form || !model || !catalog) { return; }

    var pageLanguage = catalog.languages[catalog.page_language];
    var htmlLang = document.documentElement.getAttribute('lang');
    // The page is rendered in its language's default region; <html lang> says which.
    var current = { lang: catalog.page_language,
                    region: pageLanguage.regions[htmlLang] ? htmlLang : pageLanguage.default_region };
    var last = null;   // the state a result was last shown for, or null

    function strings() { return resolveStrings(catalog, current.lang, current.region); }

    function setText(node, value) {
      if (node.tagName === 'TEXTAREA' && node.hasAttribute('data-i18n-value')) {
        if (node.value !== value) { node.value = value; }
      } else {
        node.textContent = value;
      }
    }

    function applyStrings() {
      var s = strings();
      var nodes = document.querySelectorAll('[data-i18n]');
      for (var i = 0; i < nodes.length; i++) {
        var v = lookup(s, nodes[i].getAttribute('data-i18n'));
        if (typeof v === 'string') { setText(nodes[i], v); }
      }
      var attrs = document.querySelectorAll('[data-i18n-attr]');
      for (var j = 0; j < attrs.length; j++) {
        var pairs = attrs[j].getAttribute('data-i18n-attr').split(';');
        for (var k = 0; k < pairs.length; k++) {
          var pair = pairs[k].split(':');
          var text = lookup(s, pair[1]);
          if (typeof text === 'string') { attrs[j].setAttribute(pair[0], text); }
        }
      }
      var tag = current.region;
      document.documentElement.setAttribute('lang', tag);
      document.title = s.title;
      var meta = document.querySelector('meta[name="description"]');
      if (meta) { meta.setAttribute('content', s.description); }
      var select = document.getElementById('assess-region');
      if (select) { select.value = current.region; }
      var links = document.querySelectorAll('#assess-langnav a[data-lang]');
      for (var m = 0; m < links.length; m++) {
        if (links[m].getAttribute('data-lang') === current.lang) { links[m].setAttribute('aria-current', 'page'); }
        else { links[m].removeAttribute('aria-current'); }
      }
      if (last) { renderResult(); }
    }

    function rebuildRegionOptions() {
      var select = document.getElementById('assess-region');
      if (!select) { return; }
      var regions = catalog.languages[current.lang].regions;
      while (select.firstChild) { select.removeChild(select.firstChild); }
      for (var tag in regions) {
        var opt = document.createElement('option');
        opt.value = tag;
        opt.textContent = regions[tag].label + ' (' + tag + ')';
        select.appendChild(opt);
      }
      select.value = current.region;
    }

    function renderResult() {
      var s = strings();
      var result = last.result;
      var verdict = document.getElementById('assess-verdict');
      verdict.textContent = result.verdict;
      verdict.setAttribute('data-verdict', result.verdict);
      document.getElementById('assess-verdict-name').textContent = s.verdicts[result.verdict].name;
      document.getElementById('assess-verdict-gloss').textContent = s.verdicts[result.verdict].gloss;
      var ul = document.getElementById('assess-reasons');
      while (ul.firstChild) { ul.removeChild(ul.firstChild); }
      var texts = reasonTexts(s, result);
      for (var i = 0; i < texts.length; i++) {
        var li = document.createElement('li');
        li.textContent = texts[i];
        li.setAttribute('data-reason-id', result.reasonIds[i]);
        ul.appendChild(li);
      }
      document.getElementById('assess-next').textContent = s.verdicts[result.verdict].next;
    }

    function showResult() {
      var box = document.getElementById('assess-result');
      renderResult();
      box.hidden = false;
      box.scrollIntoView({ behavior: 'smooth', block: 'start' });
    }

    function switchTo(lang, region) {
      current.lang = lang;
      current.region = region;
      rebuildRegionOptions();
      // Answers stay where they are: the radios hold choice ids, not words.
      applyStrings();
    }

    var langLinks = document.querySelectorAll('#assess-langnav a[data-lang]');
    for (var l = 0; l < langLinks.length; l++) {
      langLinks[l].addEventListener('click', function (ev) {
        var lang = this.getAttribute('data-lang');
        if (!catalog.languages[lang]) { return; }
        ev.preventDefault();
        switchTo(lang, catalog.languages[lang].default_region);
        // Same-origin address-bar update only; nothing is requested.
        history.replaceState(null, '', this.getAttribute('href'));
      });
    }

    var regionSelect = document.getElementById('assess-region');
    if (regionSelect) {
      regionSelect.addEventListener('change', function () { switchTo(current.lang, regionSelect.value); });
    }

    form.addEventListener('submit', function (ev) {
      ev.preventDefault();
      var state = readAnswers(form, model);
      last = { state: state, result: assess(model, state.answers) };
      showResult();
    });

    var reset = document.getElementById('assess-reset');
    if (reset) {
      reset.addEventListener('click', function () {
        form.reset();
        last = null;
        document.getElementById('assess-result').hidden = true;
      });
    }

    var download = document.getElementById('assess-download');
    if (download) {
      download.addEventListener('click', function () {
        if (!last) { return; }
        var s = strings();
        var stamp = new Date().toISOString().slice(0, 10);
        var text = buildRecord(model, s, last.state, last.result,
          { date: stamp, locale: current.region, revision: catalog.revision });
        var blob = new Blob([text], { type: 'text/markdown;charset=utf-8' });
        var url = URL.createObjectURL(blob);
        var a = document.createElement('a');
        a.href = url;
        a.download = fill(s.record.filename, { date: stamp });
        document.body.appendChild(a);
        a.click();
        document.body.removeChild(a);
        URL.revokeObjectURL(url);
      });
    }

    var print = document.getElementById('assess-print');
    if (print) { print.addEventListener('click', function () { window.print(); }); }

    var copy = document.getElementById('assess-message-copy');
    var message = document.getElementById('assess-message');
    var status = document.getElementById('assess-message-status');
    if (copy && message) {
      copy.addEventListener('click', function () {
        var s = strings();
        message.focus();
        message.select();
        var done = function () { if (status) { status.textContent = s.message_copied; } };
        var fallback = function () { if (status) { status.textContent = s.message_select; } };
        if (navigator.clipboard && navigator.clipboard.writeText) {
          navigator.clipboard.writeText(message.value).then(done, fallback);
        } else { fallback(); }
      });
    }

    rebuildRegionOptions();

    // The page ships with the button off, so that no answer is sent before this script is ready.
    document.getElementById('assess-submit').disabled = false;
  });
})();
