(() => {
  'use strict';
  for (const group of document.querySelectorAll('[data-ua-modes], [data-ua-views]')) {
    const buttons = Array.from(group.querySelectorAll('button[aria-controls]'));
    const panels = buttons.map(button => document.getElementById(button.getAttribute('aria-controls')));
    if (!buttons.length || panels.some(panel => !panel || !group.parentElement.contains(panel))) continue;
    const select = selected => {
      buttons.forEach((button, i) => {
        const current = button === selected;
        button.setAttribute('aria-pressed', current ? 'true' : 'false');
        panels[i].hidden = !current;
      });
    };
    for (const button of buttons) button.addEventListener('click', () => select(button));
    select(buttons.find(button => button.getAttribute('aria-pressed') === 'true') || buttons[0]);
    group.hidden = false;
  }
  for (const chart of document.querySelectorAll('#ua-chart')) {
    const object = chart.querySelector('[data-ua-object]');
    const metric = chart.querySelector('[data-ua-metric]:is(select)');
    const result = chart.querySelector('[data-ua-result]');
    const points = Array.from(chart.querySelectorAll('[data-ua-point]'));
    if (!object || !metric || !result || !points.length) continue;
    const updateChart = () => {
      const current = points[Number(object.value)];
      for (const item of points) {
        item.toggleAttribute('data-ua-selected', item === current);
        for (const row of item.querySelectorAll('[data-ua-metric]')) {
          row.hidden = row.dataset.uaMetric !== metric.value;
          if (item === current && !row.hidden) {
            const caption = document.createElement('span');
            caption.className = 'ua-metric-caption';
            caption.textContent = item.querySelector('strong').textContent + ':';
            const measurement = document.createElement('strong');
            measurement.className = 'ua-metric-value';
            measurement.dir = 'auto';
            measurement.textContent = row.querySelector('b').textContent;
            result.replaceChildren(caption, document.createTextNode(' '), measurement);
          }
        }
      }
    };
    object.addEventListener('change', updateChart);
    metric.addEventListener('change', updateChart);
    updateChart();
    const chartButton = chart.parentElement.querySelector('button[aria-controls="ua-chart"]');
    if (chartButton) chartButton.click();
  }
})();
