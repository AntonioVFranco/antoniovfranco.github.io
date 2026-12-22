(() => {
  'use strict';
  function solve(percent) {
    if (!Number.isInteger(percent) || percent < 0 || percent > 100) throw new RangeError('p');
    const best = (k,t) => k === t ? 'tie' : k > t ? 'a' : 'b';
    return [percent / 100, percent / 20, 2, percent / 40, best(percent, 40), best(percent, 80)];
  }
  if (typeof module === 'object' && module.exports) module.exports = {solve};
  if (typeof document === 'undefined') return;
  for (const card of document.querySelectorAll('[data-oez-threshold]')) {
    const slider = card.querySelector('input');
    const fmt = new Intl.NumberFormat(card.lang, {maximumFractionDigits:3});
    const update = () => {
      for (const [i,value] of solve(Number(slider.value)).entries()) {
        card.querySelector('[data-oez-value="'+i+'"]').textContent =
          typeof value === 'string' ? card.dataset[value] : fmt.format(value);
      }
    };
    slider.addEventListener('input', update);
    update();
    slider.closest('[hidden]').hidden = false;
  }
})();
