// Library filtering: search + channel select.
(function () {
  var q = document.getElementById('q');
  var chan = document.getElementById('chan');
  var cat = document.getElementById('cat');
  var count = document.getElementById('count');
  var empty = document.getElementById('empty');
  if (!q || !chan) return;
  var cards = Array.prototype.slice.call(document.querySelectorAll('.concept-card'));
  function apply() {
    var text = (q.value || '').toLowerCase().trim();
    var channel = chan.value;
    var want = cat ? cat.value : '';
    var shown = 0;
    cards.forEach(function (card) {
      var cats = (card.dataset.cats || '').split(' ');
      var ok = (!text || (card.dataset.hay || '').indexOf(text) !== -1) &&
               (!channel || card.dataset.channel === channel) &&
               (!want || cats.indexOf(want) !== -1);
      card.hidden = !ok;
      if (ok) shown++;
    });
    if (count) count.textContent = shown + (shown === 1 ? ' concept' : ' concepts');
    if (empty) empty.hidden = shown !== 0;
  }
  q.addEventListener('input', apply);
  chan.addEventListener('change', apply);
  if (cat) cat.addEventListener('change', apply);
})();
