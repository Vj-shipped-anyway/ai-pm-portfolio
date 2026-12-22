// Filters and sorts the cards already rendered in catalog.html. With JavaScript off, every card still shows.
(function () {
  const grid = document.getElementById('grid');
  if (!grid) return;
  const cards = Array.from(grid.children);
  const total = cards.length;
  const $ = (id) => document.getElementById(id);
  const fields = ['category', 'kind', 'tag', 'verification', 'inference'];
  const q = $('q'), sort = $('f-sort'), count = $('result-count'), empty = $('empty');
  const params = new URLSearchParams(location.search);
  if (params.get('q')) q.value = params.get('q');
  fields.forEach((f) => { const v = params.get(f); if (v) $('f-' + f).value = v; });

  function apply() {
    const terms = q.value.toLowerCase().trim().split(/\s+/).filter(Boolean);
    const want = {};
    fields.forEach((f) => { want[f] = $('f-' + f).value; });
    let shown = 0;
    cards.forEach((c) => {
      const d = c.dataset;
      const ok = terms.every((t) => d.search.includes(t)) &&
        (!want.category || d.category === want.category) &&
        (!want.kind || d.kind === want.kind) &&
        (!want.tag || d.tags.split('|').includes(want.tag)) &&
        (!want.verification || d.verification === want.verification) &&
        (!want.inference || d.inference === want.inference);
      c.hidden = !ok;
      if (ok) shown++;
    });
    const key = sort.value;
    const val = (c) => key === 'name' ? c.querySelector('h3').textContent.toLowerCase()
      : key === 'category' ? c.dataset.category + c.dataset.id : c.dataset.id;
    cards.slice().sort((a, b) => val(a).localeCompare(val(b))).forEach((c) => grid.appendChild(c));
    count.textContent = shown === total ? `Showing all ${total} projects.` : `Showing ${shown} of ${total} projects.`;
    empty.hidden = shown !== 0;
    const p = new URLSearchParams();
    if (q.value) p.set('q', q.value);
    fields.forEach((f) => { if (want[f]) p.set(f, want[f]); });
    history.replaceState(null, '', (p.toString() ? '?' + p : location.pathname) + location.hash);
  }
  q.addEventListener('input', apply);
  [sort, ...fields.map((f) => $('f-' + f))].forEach((el) => el.addEventListener('change', apply));
  $('reset').addEventListener('click', () => {
    q.value = ''; fields.forEach((f) => { $('f-' + f).value = ''; }); sort.value = 'id'; apply(); q.focus();
  });
  apply();
})();
