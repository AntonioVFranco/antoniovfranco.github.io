(() => {
  'use strict';
  const root = document.documentElement;
  const params = new URLSearchParams(location.search);
  const picker = document.querySelector('details.language');
  const choices = [...(picker?.querySelectorAll('a[data-lang-choice]') || [])];
  const languagePaths = new Map(choices.map(link => [link, link.href]));
  const theme = document.querySelector('.theme-switch');

  function selectTheme(value) {
    root.dataset.theme = value;
    theme?.setAttribute('aria-pressed', String(value === 'light'));
    document.querySelector('meta[name="theme-color"]')?.setAttribute('content', value === 'light' ? '#ffffff' : '#000000');
  }
  selectTheme(root.dataset.theme);
  theme?.addEventListener('click', () => {
    const value = root.dataset.theme === 'light' ? 'dark' : 'light';
    try { localStorage.setItem('hw-editorial-theme', value); } catch (_) {}
    selectTheme(value);
  });
  window.addEventListener('storage', event => {
    if (event.key === 'hw-editorial-theme') selectTheme(event.newValue === 'light' ? 'light' : 'dark');
  });

  function saveLanguage(code) {
    try { localStorage.setItem('hw-language', code); } catch (_) {}
    if (location.protocol === 'https:') {
      try {
        document.cookie = 'hw-language=' + code + '; Max-Age=31536000; Path=/; SameSite=Lax; Secure';
      } catch (_) {} // A blocked preference must never interfere with navigation.
    }
  }
  function targetFor(link, { userSwitch = false } = {}) {
    const target = new URL(languagePaths.get(link));
    const query = new URLSearchParams(location.search);
    query.delete('lang');
    const currentLanguage = root.lang.toLowerCase().split('-')[0];
    const differentLanguage = currentLanguage !== link.dataset.langChoice;
    if (userSwitch && differentLanguage && document.querySelector('.home-feed #article-search')) {
      query.delete('search');
    }
    target.search = query.toString();
    target.hash = location.hash;
    return target;
  }
  let saved;
  try { saved = localStorage.getItem('hw-language'); } catch (_) {}
  if (document.body.hasAttribute('data-language-entry')) {
    const requested = choices.find(link => link.dataset.langChoice === params.get('lang'));
    const choice = requested || choices.find(link => link.dataset.langChoice === saved);
    if (choice && (choice.dataset.langChoice !== 'en' || requested)) {
      if (requested) saveLanguage(choice.dataset.langChoice);
      location.replace(targetFor(choice));
      return;
    }
  }
  // Prepare native link destinations before activation (touch, keyboard or new tab).
  function refreshLanguageLinks() {
    for (const link of choices) link.href = targetFor(link, { userSwitch: true });
  }
  refreshLanguageLinks();
  window.addEventListener('hashchange', refreshLanguageLinks);
  window.addEventListener('popstate', refreshLanguageLinks);
  for (const link of choices) {
    link.addEventListener('click', event => {
      if (event.defaultPrevented || event.button !== 0 ||
          event.metaKey || event.ctrlKey || event.shiftKey || event.altKey) return;
      saveLanguage(link.dataset.langChoice);
    });
  }
  document.addEventListener('click', event => {
    if (picker?.open && !picker.contains(event.target)) picker.open = false;
  });
  document.addEventListener('keydown', event => {
    if (picker?.open && event.key === 'Escape') {
      picker.open = false;
      picker.querySelector('summary').focus();
    }
  });

  const search = document.querySelector('#article-search');
  if (search) {
    const buttons = [...document.querySelectorAll('[data-category-filter]')];
    const stories = [...document.querySelectorAll('[data-category]')];
    const normalize = text => text.toLocaleLowerCase(root.lang).normalize('NFD').replace(/([\p{Script=Latin}\p{Script=Greek}])\p{M}+/gu, '$1');
    const filters = buttons.map(button => button.dataset.categoryFilter);
    let category = filters.includes(params.get('topic')) ? params.get('topic') : 'all';

    function applyFilters(syncUrl = false) {
      const query = normalize(search.value.trim());
      let visible = 0;
      for (const story of stories) {
        const matches = (category === 'all' || story.dataset.category === category) && normalize(story.textContent).includes(query);
        story.hidden = !matches;
        if (matches) visible += 1;
      }
      for (const button of buttons) button.setAttribute('aria-pressed', String(button.dataset.categoryFilter === category));
      document.querySelector('.empty-state').hidden = visible > 0;
      if (syncUrl && location.protocol !== 'file:') {
        const current = new URL(location.href);
        if (search.value.trim()) current.searchParams.set('search', search.value.trim());
        else current.searchParams.delete('search');
        if (category !== 'all') current.searchParams.set('topic', category);
        else current.searchParams.delete('topic');
        history.replaceState(null, '', current);
        refreshLanguageLinks();
      }
    }
    search.value = params.get('search') || '';
    search.addEventListener('input', () => applyFilters(true));
    for (const button of buttons) {
      button.addEventListener('click', () => {
        category = button.dataset.categoryFilter;
        applyFilters(true);
      });
    }
    applyFilters();
  }

  const share = document.querySelector('[data-share-url]');
  if (share) {
    share.addEventListener('click', async () => {
      const url = share.dataset.shareUrl;
      try {
        await navigator.clipboard.writeText(url);
        share.querySelector('span').textContent = share.dataset.copied;
        document.querySelector('#share-status').textContent = share.dataset.copied;
      } catch (_) {
        let field = document.querySelector('.share-fallback');
        if (!field) {
          field = document.createElement('input');
          field.className = 'share-fallback';
          field.readOnly = true;
          field.value = url;
          field.setAttribute('aria-label', share.dataset.copyLabel);
          share.parentElement.append(field);
        }
        field.focus();
        field.select();
      }
    });
  }

  const toc = document.querySelector('.toc details');
  if (toc) {
    const links = [...toc.querySelectorAll('a')];
    function highlightTarget() {
      for (const link of links) {
        if (link.hash === location.hash) {
          link.setAttribute('aria-current', 'location');
          toc.open = true;
        }
        else link.removeAttribute('aria-current');
      }
    }
    window.addEventListener('hashchange', highlightTarget);
    highlightTarget();
  }
})();
