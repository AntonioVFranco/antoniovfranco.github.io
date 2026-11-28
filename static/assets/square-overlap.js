/* Geometry and plot calculations use integer hundredths. */
(() => {
  'use strict';

  const lang = document.documentElement.lang || 'en';
  const numberFormat = new Intl.NumberFormat(lang, {
    minimumFractionDigits: 2,
    maximumFractionDigits: 2,
    numberingSystem: lang === 'fa' ? 'arabext' : 'latn'
  });
  const format = value => numberFormat.format(value / 100);
  const namespace = 'http://www.w3.org/2000/svg';

  function svg(tag, attributes, label) {
    const node = document.createElementNS(namespace, tag);
    Object.entries(attributes).forEach(([name, value]) => node.setAttribute(name, value));
    if (label !== undefined) node.textContent = label;
    return node;
  }

  const rect = (x, y, width, height, type) => svg('rect', {x, y, width, height, class: type});
  const line = (x1, y1, x2, y2, type) => svg('line', {x1, y1, x2, y2, class: type});
  const text = (x, y, label, anchor = 'middle', type = 'sq-label') =>
    svg('text', {x, y, 'text-anchor': anchor, class: type}, label);

  function plot(displacement, area) {
    const x = value => 48 + (value + 10) * 13.6;
    const y = value => 167 - value * 12;
    const grid = [0, 5, 10].flatMap(value => [
      line(x(-10), y(value), x(10), y(value), 'sq-grid'),
      text(38, y(value) + 4, format(value), 'end', 'sq-axis-label')
    ]);
    const ticks = [-10, -5, 0, 5, 10].map(value =>
      text(x(value), 190, format(value), 'middle', 'sq-axis-label')
    );

    return [
      ...grid,
      ...ticks,
      line(x(0), y(11), x(0), y(0), 'sq-guide'),
      line(x(-10), y(11), x(-10), y(0), 'sq-axis'),
      line(x(-10), y(0), x(10), y(0), 'sq-axis'),
      svg('polyline', {
        points: `${x(-10)},${y(10)} ${x(0)},${y(0)} ${x(10)},${y(0)}`,
        class: 'sq-curve'
      }),
      line(x(displacement), y(0), x(displacement), y(area), 'sq-guide'),
      svg('circle', {cx: x(displacement), cy: y(area), r: 5.5, class: 'sq-dot'})
    ];
  }

  function geometry(displacement, area, detailLabel) {
    const position = 100 + displacement;
    const a = 68;
    const b = a + position;
    const detailEdge = 180 + displacement * 10;

    // The detail shows a 0.30 by 0.08 unit crop at 1000 px per unit on both axes.
    const elements = [
      rect(a, 22, 100, 100, 'sq-edge'),
      rect(b, 22, 100, 100, 'sq-edge'),
      text(a + 50, 78, 'A'),
      text(b + 50, 78, 'B'),
      rect(153, 58, 30, 8, 'sq-guide'),
      line(153, 66, 30, 166, 'sq-guide'),
      line(183, 66, 330, 166, 'sq-guide'),
      text(180, 156, detailLabel),
      rect(30, 166, 300, 80, 'sq-panel')
    ];
    if (area) {
      elements.unshift(rect(b, 22, area, 100, 'sq-fill'));
      elements.push(rect(detailEdge, 166, area * 10, 80, 'sq-fill'));
    }

    elements.push(
      line(180, 166, 180, 246, 'sq-edge'),
      text(180, 263, 'x = 1', 'middle', 'sq-axis-label')
    );
    if (displacement !== 0) {
      const isOverlap = displacement < 0;
      // At the range limits the caption fits by pointing inward toward the crop.
      const anchor = Math.abs(displacement) >= 8 ? (isOverlap ? 'start' : 'end') : (isOverlap ? 'end' : 'start');
      const labelX = detailEdge + (anchor === 'end' ? -5 : 5);
      elements.push(
        line(detailEdge, 166, detailEdge, 246, 'sq-edge'),
        text(labelX, 184, 'x = ' + format(position), anchor, 'sq-axis-label')
      );
    }
    return elements;
  }

  document.querySelectorAll('[data-square-widget]').forEach(card => {
    const slider = card.querySelector('input[type="range"]');
    const canvas = card.querySelector('svg');
    const positionOutput = card.querySelector('[data-output="position"]');
    const areaOutput = card.querySelector('[data-output="area"]');
    const stateOutput = card.querySelector('[data-output="state"]');
    const announcement = card.querySelector('[role="status"]');
    const presets = card.querySelectorAll('[data-preset]');
    const isGraph = card.dataset.squareWidget === 'graph';

    function update() {
      const value = slider.valueAsNumber;
      const displacement = isGraph ? value : value - 100;
      const area = Math.max(0, -displacement);
      const state = displacement < 0 ? 'overlap' : displacement === 0 ? 'contact' : 'separation';
      const stateLabel = card.dataset[state];
      const positionText = format(value);
      const areaText = format(area);
      const result = `${stateLabel}. ${card.dataset.areaLabel}: ${areaText}`;

      card.dataset.state = state;
      positionOutput.textContent = positionText;
      areaOutput.textContent = areaText;
      stateOutput.textContent = stateLabel;
      slider.setAttribute('aria-valuetext', `${positionText}. ${result}`);
      const progress = (value - Number(slider.min)) / (Number(slider.max) - Number(slider.min));
      slider.style.setProperty('--sq-progress', `${progress * 100}%`);
      presets.forEach(button => button.setAttribute('aria-pressed', String(Number(button.dataset.preset) === value)));

      canvas.replaceChildren(...(isGraph ? plot(displacement, area) : geometry(displacement, area, card.dataset.detail)));
      canvas.setAttribute('aria-label', result);
      return result;
    }

    slider.addEventListener('input', update);
    presets.forEach(button => button.addEventListener('click', () => {
      slider.value = button.dataset.preset;
      announcement.textContent = update();
    }));

    update();
    slider.closest('.sq-position').hidden = false;
    card.querySelector('.sq-presets').hidden = false;
  });
})();
