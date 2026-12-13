(() => {
  'use strict';
  for (const form of document.querySelectorAll('.study-ui [data-study-quiz]')) {
    const card = form.closest('.study-ui');
    const result = card.querySelector('[data-study-result]');
    const outcome = result.querySelector('[data-study-outcome]');
    const fallback = card.querySelector('[data-study-fallback]');
    if (!outcome || !fallback) continue;
    form.reset();
    form.addEventListener('change', () => {
      result.hidden = true;
      outcome.textContent = '';
    });
    form.addEventListener('submit', (event) => {
      event.preventDefault();
      const answer = new FormData(form).get('study-base');
      if (answer !== 'initial' && answer !== 'final') return;
      result.dataset.tone = answer === 'initial' ? 'blue' : 'negative';
      result.hidden = false;
      outcome.textContent = answer === 'initial' ? outcome.dataset.correct : outcome.dataset.incorrect;
    });
    form.hidden = false;
    fallback.hidden = true;
  }
})();
