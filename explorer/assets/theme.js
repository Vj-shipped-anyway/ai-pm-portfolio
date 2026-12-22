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
