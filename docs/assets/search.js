// Site search: loads search-index.json, ranks with weighted token scoring.
(function () {
  var form = document.getElementById('search-form');
  var input = document.getElementById('search-q');
  var results = document.getElementById('search-results');
  var status = document.getElementById('search-status');
  var kinds = document.getElementById('search-kinds');
  if (!form || !results) return;
  var index = null, kind = '';

  function tokens(q) {
    return (q.normalize('NFKC').toLocaleLowerCase().match(/[\p{L}\p{N}]+/gu) || []);
  }
  function load() {
    if (index) return Promise.resolve(index);
    return fetch('search-index.json').then(function (r) { return r.json(); }).then(function (d) { index = d; return d; });
  }
  function score(e, q, toks) {
    var t = (e.t || '').toLowerCase(), s = 0;
    if (t === q) s += 100; else if (t.indexOf(q) !== -1) s += 60;
    toks.forEach(function (k) {
      if (t.indexOf(k) !== -1) s += 20;
      if ((e.g || []).some(function (g) { return g.toLowerCase().indexOf(k) !== -1; })) s += 12;
      if ((e.d || '').toLowerCase().indexOf(k) !== -1) s += 5;
      if ((e.x || '').toLowerCase().indexOf(k) !== -1) s += 1;
    });
    var allInTitle = toks.every(function (k) { return t.indexOf(k) !== -1; });
    if (toks.length > 1 && !allInTitle && s < 20) s = Math.min(s, 3);
    return s;
  }
  function el(tag, cls, text) {
    var n = document.createElement(tag);
    if (cls) n.className = cls;
    if (text) n.textContent = text;
    return n;
  }
  function highlight(container, text, toks) {
    var lower = text.toLowerCase(), ranges = [];
    toks.forEach(function (k) {
      var j = lower.indexOf(k);
      while (j !== -1) { ranges.push([j, j + k.length]); j = lower.indexOf(k, j + k.length); }
    });
    ranges.sort(function (a, b) { return a[0] - b[0]; });
    var merged = [];
    ranges.forEach(function (r) {
      var last = merged[merged.length - 1];
      if (last && r[0] <= last[1]) last[1] = Math.max(last[1], r[1]);
      else merged.push([r[0], r[1]]);
    });
    var i = 0;
    merged.forEach(function (r) {
      if (r[0] > i) container.appendChild(document.createTextNode(text.slice(i, r[0])));
      var m = document.createElement('mark');
      m.textContent = text.slice(r[0], r[1]);
      container.appendChild(m); i = r[1];
    });
    if (i < text.length) container.appendChild(document.createTextNode(text.slice(i)));
  }
  var KIND_LABEL = { guide: 'Guide', concept: 'Concept', channel: 'Channel', grammar: 'Grammar', topic: 'Topic' };
  function render(q) {
    var toks = tokens(q);
    results.textContent = '';
    if (!toks.length) {
      if (status) status.textContent = 'Type a word or a phrase. Titles rank first, then topics, then the full text.';
      return;
    }
    load().then(function (data) {
      var hits = data.map(function (e) { return [score(e, q.toLowerCase(), toks), e]; })
        .filter(function (h) { return h[0] > 0 && (!kind || h[1].k === kind); })
        .sort(function (a, b) { return b[0] - a[0] || a[1].t.localeCompare(b[1].t); })
        .slice(0, 60);
      if (status) status.textContent = hits.length
        ? hits.length + (hits.length === 1 ? ' result' : ' results') + ' for \u201c' + q + '\u201d'
        : 'Nothing found for \u201c' + q + '\u201d. Try fewer or different words.';
      hits.forEach(function (h) {
        var e = h[1];
        var a = el('a', 'result'); a.href = e.u;
        a.appendChild(el('span', 'kind-chip', KIND_LABEL[e.k] || e.k));
        var h3 = el('h3'); highlight(h3, e.t, toks); a.appendChild(h3);
        var sub = [e.c].concat(e.g || []).filter(Boolean).join(' \u00b7 ');
        if (sub) a.appendChild(el('p', 'result-meta', sub));
        if (e.d) { var pr = el('p', 'result-snippet'); highlight(pr, e.d, toks); a.appendChild(pr); }
        results.appendChild(a);
      });
    });
  }
  function sync() {
    var q = input.value;
    var u = new URL(location.href);
    if (q) u.searchParams.set('q', q); else u.searchParams.delete('q');
    history.replaceState(null, '', u);
    render(q);
  }
  form.addEventListener('submit', function (ev) { ev.preventDefault(); sync(); });
  input.addEventListener('input', function () { clearTimeout(input._t); input._t = setTimeout(sync, 120); });
  if (kinds) kinds.addEventListener('click', function (ev) {
    var b = ev.target.closest('button'); if (!b) return;
    kind = b.dataset.kind || '';
    Array.prototype.forEach.call(kinds.children, function (x) { x.classList.toggle('is-on', x === b); });
    render(input.value);
  });
  var q0 = new URLSearchParams(location.search).get('q') || '';
  input.value = q0;
  if (q0) render(q0);
})();
