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

