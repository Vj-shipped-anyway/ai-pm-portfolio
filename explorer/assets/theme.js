// Light and dark mode: follows the device by default; the header button overrides it and is remembered.
(function () {
  var b = document.getElementById('theme-btn');
  if (!b) return;
  var root = document.documentElement;
  function current() {
    return root.dataset.theme || (matchMedia('(prefers-color-scheme: dark)').matches ? 'dark' : 'light');
  }
  function label() {
    var dark = current() === 'dark';
    b.textContent = dark ? 'Light mode' : 'Dark mode';
    b.setAttribute('aria-pressed', dark ? 'true' : 'false');
  }
  b.addEventListener('click', function () {
    root.dataset.theme = current() === 'dark' ? 'light' : 'dark';
    try { localStorage.setItem('theme', root.dataset.theme); } catch (x) {}
    label();
  });
  label();
})();


// Home page tour: mark the stop being read on the small map and the stop bar.
(function () {
  if (!('IntersectionObserver' in window)) return;
  var marks = document.querySelectorAll('.town-mini [data-stop], .tour-bar [data-stop]');
  if (!marks.length) return;
  var ids = [];
  marks.forEach(function (m) { var id = m.getAttribute('data-stop'); if (ids.indexOf(id) < 0) ids.push(id); });
  var obs = new IntersectionObserver(function (entries) {
    entries.forEach(function (en) {
      if (!en.isIntersecting) return;
      marks.forEach(function (m) { m.classList.toggle('on', m.getAttribute('data-stop') === en.target.id); });
    });
  }, { rootMargin: '-45% 0px -50% 0px' });
  ids.forEach(function (id) { var el = document.getElementById(id); if (el) obs.observe(el); });
})();

// Goal lanes: switch between how a process works today and with AI.
document.addEventListener('click', function (ev) {
  var b = ev.target.closest && ev.target.closest('.js-btn');
  if (!b) return;
  var sec = b.closest('.journey');
  sec.querySelector('.lane').setAttribute('data-mode', b.getAttribute('data-mode'));
  sec.querySelectorAll('.js-btn').forEach(function (x) { x.setAttribute('aria-pressed', x === b ? 'true' : 'false'); });
});
// Reveal on scroll (skipped when the reader prefers less motion).
(function () {
  var els = document.querySelectorAll('.rv');
  if (!els.length) return;
  if (!('IntersectionObserver' in window) || window.matchMedia('(prefers-reduced-motion: reduce)').matches) {
    els.forEach(function (x) { x.classList.add('seen'); }); return;
  }
  document.documentElement.classList.add('rv-on');
  var o = new IntersectionObserver(function (en) {
    en.forEach(function (x) { if (x.isIntersecting) { x.target.classList.add('seen'); o.unobserve(x.target); } });
  }, { rootMargin: '0px 0px -10% 0px' });
  els.forEach(function (x) { o.observe(x); });
})();
