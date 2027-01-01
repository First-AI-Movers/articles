/**
 * Client-side archive search over index.json.
 *
 * Fetches the article catalog, indexes it in memory, and filters
 * results on input.  Links to local archive article pages.
 */
(function() {
  var input = document.getElementById('archive-search');
  var resultsEl = document.getElementById('search-results');
  if (!input || !resultsEl) return;

  var indexUrl = '/index.json';

  var articles = null;
  var loadFailed = false;
  var pageSize = 25;

  function normalize(s) {
    return (s || '').toLowerCase().normalize('NFD').replace(/[\u0300-\u036f]/g, '');
  }

  function hostLabel(url) {
    try {
      var u = new URL(url);
      var map = {
        'radar.firstaimovers.com': 'Radar',
        'www.firstaimovers.com': 'First AI Movers',
        'firstaimovers.com': 'First AI Movers',
        'insights.firstaimovers.com': 'Insights',
        'voices.firstaimovers.com': 'Voices',
        'www.linkedin.com': 'LinkedIn',
        'linkedin.com': 'LinkedIn',
        'medium.com': 'Medium'
      };
      return map[u.hostname] || u.hostname;
    } catch (e) {
      return 'source';
    }
  }

  function search(query) {
    var q = normalize(query).trim();
    if (!q) return [];
    var terms = q.split(/\s+/);
    var out = [];
    for (var i = 0; i < articles.length; i++) {
      var a = articles[i];
      var hay = normalize([
        a.title,
        (a.topics || []).join(' '),
        (a.tags || []).join(' '),
        a.canonical_url || ''
      ].join(' '));
      var match = true;
      for (var j = 0; j < terms.length; j++) {
        if (hay.indexOf(terms[j]) === -1) { match = false; break; }
      }
      if (match) out.push(a);
    }
    return out;
  }

  function append(parent, tag, className) {
    var el = document.createElement(tag);
    if (className) el.className = className;
    return parent.appendChild(el);
  }

  function appendResult(list, a) {
    var article = append(list, 'article', 'search-result');
    var link = append(append(article, 'h3'), 'a');
    link.href = '/articles/' + (a.slug || a.folder || '') + '/';
    link.textContent = a.title || 'Untitled';
    var topics = (a.topics || []).slice(0, 3).join(', ');
    append(article, 'p', 'search-meta').textContent = (a.published_date || '') +
      (topics ? ' · ' + topics : '') + ' · ' + hostLabel(a.canonical_url || '');
  }

  function render() {
    resultsEl.textContent = '';
    if (!input.value.trim()) return;
    if (!articles) {
      append(resultsEl, 'p', 'search-empty').textContent =
        loadFailed ? 'Search unavailable.' : 'Loading...';
      return;
    }

    var results = search(input.value);
    if (!results.length) {
      append(resultsEl, 'p', 'search-empty').textContent = 'No articles found.';
      return;
    }

    var count = append(resultsEl, 'p', 'search-meta');
    var list = append(resultsEl, 'div');
    var shown = 0;
    var more;
    function showNext() {
      var end = Math.min(shown + pageSize, results.length);
      for (; shown < end; shown++) appendResult(list, results[shown]);
      count.textContent = shown + ' of ' + results.length + ' shown';
      if (more && shown === results.length) more.remove();
    }

    showNext();
    if (shown < results.length) {
      more = append(resultsEl, 'button');
      more.type = 'button';
      more.textContent = 'Show more';
      more.addEventListener('click', showNext);
    }
  }

  var debounce;
  input.addEventListener('input', function() {
    clearTimeout(debounce);
    if (!input.value.trim() || !articles) render();
    else debounce = setTimeout(render, 150);
  });

  fetch(indexUrl)
    .then(function(r) { return r.json(); })
    .then(function(data) {
      articles = data.articles || [];
      render();
    })
    .catch(function(e) {
      console.error('[search] Failed to load index.json', e);
      loadFailed = true;
      render();
    });
})();
