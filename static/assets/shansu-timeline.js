(() => {
  'use strict';
  document.querySelectorAll('[data-shansu-timeline]').forEach(card => {
    const radios = card.querySelector('fieldset');
    const live = card.querySelector('[data-shansu-live]');
    const panels = Array.from(card.querySelectorAll('[data-shansu-panel]'));
    if (!radios || !live || panels.length !== 2) return;
    function sync(announce) {
      const selected = radios.querySelector('input:checked');
      if (!selected) return;
      const panel = panels.find(el => el.dataset.shansuPanel === selected.value);
      if (!panel) return;
      panels.forEach(el => { el.hidden = panel !== el; });
      if (announce) live.textContent = panel.dataset.shansuAnnouncement;
    }
    radios.addEventListener('change', () => sync(true));
    sync(false);
    radios.hidden = false;
  });
})();
