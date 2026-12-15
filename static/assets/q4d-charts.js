(() => {
  'use strict';
  document.querySelectorAll('[data-q4d-chart]').forEach(chart => {
    const controls = chart.querySelector('[data-q4d-controls]');
    const panels = [...chart.querySelectorAll('[data-q4d-panel]')];
    const live = chart.querySelector('[data-q4d-live]');
    if (!controls || !panels.length || !live) return;
    const show = announce => {
      const key = [...controls.querySelectorAll('input:checked')].map(x => x.value).join('-');
      const active = panels.find(x => x.dataset.q4dPanel === key);
      if (!active) return;
      panels.forEach(x => { x.hidden = x !== active; });
      if (announce) live.textContent = active.dataset.q4dSummary;
    };
    controls.addEventListener('change', event => {
      if (event.target.matches('input[type="radio"][data-q4d-key]')) show(true);
    });
    show(false);
    controls.hidden = false;
  });
})();
