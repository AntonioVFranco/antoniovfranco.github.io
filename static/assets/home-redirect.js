(() => {
  'use strict';
  const link = document.querySelector('a[data-home-destination]');
  if (!link) return;
  const target = new URL(link.href, location.href);
  target.search = location.search;
  target.hash = location.hash;
  link.href = target.href;
  location.replace(target.href);
})();
