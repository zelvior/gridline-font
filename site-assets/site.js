(() => {
  const byId = id => document.getElementById(id);
  const input = byId('type-input');
  const controls = ['size', 'width', 'slant'].map(name => byId(`${name}-range`));
  const caps = byId('small-caps');
  const defaults = { size: 64, width: 100, slant: 0, text: 'The future is\nlooking sharp.' };
  function updateTester() {
    const [size, width, slant] = controls.map(el => Number(el.value));
    input.style.fontSize = `${size}px`;
    input.style.fontVariationSettings = `'wdth' ${width}, 'slnt' ${slant}`;
    input.style.fontFeatureSettings = caps.checked ? "'smcp' 1, 'c2sc' 1" : 'normal';
    byId('size-output').value = `${size} PX`;
    byId('width-output').value = `${width}%`;
    byId('slant-output').value = `${slant}°`;
  }
  [...controls, caps].forEach(el => el.addEventListener('input', updateTester));
  byId('reset-test').addEventListener('click', () => {
    controls.forEach(el => { el.value = defaults[el.id.split('-')[0]]; });
    caps.checked = false; input.value = defaults.text; updateTester(); input.focus();
  });
  // Keep immutable GitHub-backed URLs pinned to an already published font commit.
  const revision = '6cecdd38cd4da73d47a7ca3323980512dfb245fc';
  const sources = {
    jsdelivr: [`https://cdn.jsdelivr.net/gh/zelvior/gridline-font@${revision}/cdn/gridline.css`, 'PINNED TO A DEVELOPMENT COMMIT'],
    githack: [`https://rawcdn.githack.com/zelvior/gridline-font/${revision}/cdn/gridline.css`, 'PINNED TO A DEVELOPMENT COMMIT'],
    pages: ['https://zelvior.github.io/gridline-font/cdn/gridline.css', 'FOLLOWS MAIN · AVAILABLE AFTER DEPLOYMENT']
  };
  const code = byId('cdn-code');
  const status = byId('copy-status');
  document.querySelectorAll('.provider').forEach(button => button.addEventListener('click', () => {
    document.querySelectorAll('.provider').forEach(item => {
      const active = item === button;
      item.classList.toggle('active', active);
      item.setAttribute('aria-pressed', String(active));
    });
    const [url, note] = sources[button.dataset.provider];
    code.textContent = `<link rel="stylesheet" href="${url}">`;
    byId('cdn-note').textContent = note;
    status.textContent = '';
  }));
  byId('copy-code').addEventListener('click', async () => {
    try {
      if (!navigator.clipboard || !window.isSecureContext) throw new Error('Clipboard unavailable');
      await navigator.clipboard.writeText(code.textContent);
      status.textContent = 'Copied to clipboard.';
    } catch {
      status.textContent = 'Copy unavailable here. Select and copy the code above.';
    }
  });
  updateTester();
})();
