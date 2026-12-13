(() => {
  'use strict';
  for (const form of document.querySelectorAll('.study-ui [data-study-quiz]')) {
    const card = form.closest('.study-ui');
    const result = card.querySelector('[data-study-result]');
    const outcome = result?.querySelector('[data-study-outcome]');
    const fallback = card.querySelector('[data-study-fallback]');
    const check = form.querySelector('button[type="submit"]');
    if (!outcome || !fallback || !check) continue;

    const selectedAnswer = () => new FormData(form).get('study-base');
    const valid = (answer) => answer === 'initial' || answer === 'final';
    form.reset();
    check.disabled = !valid(selectedAnswer());
    if (card.id) {
      result.id = result.id || `${card.id}-result`;
      check.setAttribute('aria-controls', result.id);
    }
    form.addEventListener('change', () => {
      check.disabled = !valid(selectedAnswer());
      result.hidden = true;
      outcome.textContent = '';
    });
    form.addEventListener('submit', (event) => {
      event.preventDefault();
      const answer = selectedAnswer();
      if (!valid(answer)) return;
      const correct = answer === 'initial';
      result.dataset.tone = correct ? 'blue' : 'negative';
      result.hidden = false;
      outcome.textContent = correct ? outcome.dataset.correct : outcome.dataset.incorrect;
    });
    form.hidden = false;
    fallback.hidden = true;
  }
})();
