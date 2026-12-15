(() => {
  'use strict';
  const widget = document.querySelector('[data-opening-signal]');
  if (!widget) return;
  const form = widget.querySelector('form');
  const chart = widget.querySelector('.hr-opening-chart');
  const legend = widget.querySelector('.hr-opening-legend');
  const get = name => form.elements.namedItem(name);
  const axis = widget.querySelector('.axis');
  const reference = widget.querySelector('.reference');
  const observed = widget.querySelector('.observation');
  const status = widget.querySelector('[data-status]');
  const signatures = [
    [1,1,-1,-1,1,1,-1,-1],
    [1,-1,1,-1,-1,1,-1,1],
    [1,1,1,-1,-1,-1,-1,1],
    [1,-1,-1,1,-1,1,1,-1]
  ];
  let seed = 2463534242;
  let sample = 1;
  function noise(count) {
    let x = seed;
    return Array.from({length: count}, () => {
      x ^= x << 13; x ^= x >>> 17; x ^= x << 5;
      return (x >>> 0) / 2147483648 - 1;
    });
  }
  function path(data) {
    return data.map((v,i) => (i ? 'L' : 'M') + (12 + i * 616 / (data.length - 1)).toFixed(2) + ',' +
                  (95 - v * 32).toFixed(2)).join(' ');
  }
  function draw() {
    const target = Math.max(0, 'ABCD'.indexOf(get('target').value));
    const a = Number(get('amplitude').value) / 100;
    const n = Number(get('noise').value) / 100;
    const signal = get('signal').checked;
    const interference = get('interference').checked;
    const pattern = Array.from({length: 32}, (_,i) => signatures[target][Math.floor(i/4)]);
    const jitter = noise(pattern.length);
    const data = pattern.map((v,i) => (signal ? a * v : 0) +
      n * jitter[i] + (interference ? .52 * pattern[(i + 1) % pattern.length] : 0));
    for (const key of ['amplitude','noise']) {
      const out = widget.querySelector('[data-output="' + key + '"]');
      const input = get(key);
      out.value = input.value + '%';
      input.style.setProperty('--opening-range', out.value);
      input.setAttribute('aria-valuetext', out.value);
    }
    axis.setAttribute('d', 'M12,95L628,95');
    reference.setAttribute('d', path(pattern.map(v => .8 * v)));
    observed.setAttribute('d', path(data));
    status.textContent = [
      widget.dataset.sampleLabel + ' ' + sample,
      widget.dataset.targetLabel + ' ' + get('target').value,
      signal ? widget.dataset.signalOn : widget.dataset.signalOff,
      widget.dataset.amplitudeLabel + ' ' + get('amplitude').value + '%',
      widget.dataset.noiseLabel + ' ' + get('noise').value + '%',
      interference ? widget.dataset.interferenceOn : widget.dataset.interferenceOff
    ].join(' · ');
  }
  form.addEventListener('input', draw);
  form.addEventListener('submit', e => {
    e.preventDefault();
    seed = (seed * 1664525 + 1013904223) >>> 0;
    sample++;
    draw();
  });
  draw();
  form.hidden = false;
  form.before(chart, legend);
  chart.removeAttribute('hidden');
})();
