import { CATEGORIES, INPUTS, TOOLS, TOOL_BY_ID } from './tools.js';
import { postJSON, pollJob } from './api.js';
import { friendly } from './errors.js';
import { addHistory } from './history.js';
import { el, icon, refreshIcons } from './utils.js';

const SHAPES = [
  ['square', 'Quadrado'], ['rounded', 'Arredondado'], ['circle', 'Círculo'],
  ['gapped', 'Quadrados com espaço'], ['vbars', 'Barras verticais'], ['hbars', 'Barras horizontais'],
];
const SVG_SHAPES = ['square', 'circle', 'gapped'];
const GRADIENTS = [
  ['none', 'Sem degradê'], ['horizontal', 'Horizontal'], ['vertical', 'Vertical'],
  ['radial', 'Radial (do centro para fora)'], ['square', 'Quadrado (do centro para fora)'],
];
const SIZES = [['small', 'Pequeno'], ['medium', 'Médio'], ['large', 'Grande'], ['xlarge', 'Extra grande']];
const PRESETS = [
  { label: 'Clássico', fg: '#000000', bg: '#ffffff', fg2: '#444444' },
  { label: 'Oceano', fg: '#0b3d91', bg: '#ffffff', fg2: '#0e7490' },
  { label: 'Floresta', fg: '#14532d', bg: '#f0fdf4', fg2: '#4d7c0f' },
  { label: 'Vinho', fg: '#7f1d1d', bg: '#fff7ed', fg2: '#be185d' },
  { label: 'Noite', fg: '#1e1b4b', bg: '#eef2ff', fg2: '#7c3aed' },
];
const MAX_LOGO_BYTES = 500 * 1024;
const MIN_CONTRAST = 3;
const WARN_CONTRAST = 4.5;
const PREVIEW_DELAY_MS = 250;

export function luminance(hex) {
  const [r, g, b] = [1, 3, 5].map((i) => parseInt(hex.slice(i, i + 2), 16) / 255)
    .map((c) => (c <= 0.03928 ? c / 12.92 : ((c + 0.055) / 1.055) ** 2.4));
  return 0.2126 * r + 0.7152 * g + 0.0722 * b;
}

export function contrastRatio(a, b) {
  const [hi, lo] = [luminance(a), luminance(b)].sort((x, y) => y - x);
  return (hi + 0.05) / (lo + 0.05);
}

// Mesmas regras do servidor (toolhub/qr_style.py); o servidor continua sendo a palavra final.
export function checkColors(fg, bg, fg2) {
  const colors = fg2 ? [fg, fg2] : [fg];
  if (colors.some((c) => luminance(c) >= luminance(bg))) {
    return { level: 'error', text: 'O QR Code precisa ser mais escuro que o fundo. QR Codes claros sobre fundo escuro não são lidos por todos os aparelhos.' };
  }
  const worst = Math.min(...colors.map((c) => contrastRatio(c, bg)));
  if (worst < MIN_CONTRAST) return { level: 'error', text: 'O contraste entre as cores é baixo demais para o QR Code ser lido. Escolha cores mais distantes.' };
  if (worst < WARN_CONTRAST) return { level: 'warn', text: 'O contraste entre as cores está baixo. Teste a leitura com o celular antes de usar.' };
  return { level: 'ok', text: 'Contraste bom para leitura.' };
}

export function initQr() {
  if (!document.querySelector('link[data-qr-editor]')) {
    const sheet = document.createElement('link');
    sheet.rel = 'stylesheet';
    sheet.href = new URL('../css/qr-editor.css', import.meta.url).href;
    sheet.dataset.qrEditor = '';
    document.head.append(sheet);
  }
  CATEGORIES.push({ id: 'qr', label: 'QR Code', icon: 'qr-code', note: 'Transforme texto ou link em QR Code.' });
  INPUTS.push({ id: 'text', label: 'Texto ou link' });
  const tool = { id: 'qr-generate', category: 'qr', input: 'text', icon: 'qr-code', title: 'Gerar QR Code', desc: 'Crie um QR Code de texto ou link e baixe em PNG ou SVG.', tags: ['qr', 'qrcode', 'gerar', 'texto', 'link', 'personalizar', 'cores', 'logo'], open: openQr };
  TOOLS.push(tool);
  TOOL_BY_ID[tool.id] = tool;
}

function openEditor(current) {
  const isPng = current.format === 'png';
  const state = { shape: 'square', fg: '#000000', bg: '#ffffff', fg2: '#444444', gradient: 'none', size: 'medium', logo: '', frameText: '' };
  const controls = {};
  let timer = 0;
  let controller = null;
  let version = 0;
  let blob = null;
  let blobUrl = '';
  let busy = false;
  let invalid = false;
  const safeName = (current.name || 'qr-code').replace(/[\\/:*?"<>|]+/g, '-').trim().slice(0, 85) || 'qr-code';
  const fileName = `${safeName}-personalizado.${current.format}`;

  const field = (label, id, control, hint) => el('div', { class: 'field' }, el('label', { for: id, text: label }), control, hint ? el('span', { class: 'hint', text: hint }) : undefined);
  const select = (id, options, key) => {
    const node = el('select', { id }, options.map(([value, text]) => el('option', { value, text, selected: value === state[key] })));
    node.addEventListener('change', () => { state[key] = node.value; update(); });
    controls[key] = node;
    return node;
  };
  const color = (id, key) => {
    const node = el('input', { id, type: 'color', value: state[key] });
    node.addEventListener('input', () => { state[key] = node.value; update(); });
    controls[key] = node;
    return node;
  };

  const presets = el('div', { class: 'qr-presets', role: 'group', 'aria-label': 'Combinações de cores prontas' }, PRESETS.map((preset) => {
    const button = el('button', { type: 'button', class: 'btn btn-secondary', text: preset.label });
    button.addEventListener('click', () => {
      Object.assign(state, { fg: preset.fg, bg: preset.bg, fg2: preset.fg2 });
      controls.fg.value = preset.fg; controls.bg.value = preset.bg;
      if (controls.fg2) controls.fg2.value = preset.fg2;
      update();
    });
    return button;
  }));

  const shapes = SHAPES.filter(([value]) => isPng || SVG_SHAPES.includes(value));
  const nodes = [
    field('Formato dos pontos', 'qr-c-shape', select('qr-c-shape', shapes, 'shape'), isPng ? '' : 'No SVG só estas formas estão disponíveis.'),
    el('div', { class: 'field' }, el('span', { class: 'qr-label', text: 'Combinações prontas' }), presets),
    el('div', { class: 'qr-color-row' },
      field('Cor do QR Code', 'qr-c-fg', color('qr-c-fg', 'fg')),
      field('Cor do fundo', 'qr-c-bg', color('qr-c-bg', 'bg'))),
    field('Tamanho da imagem', 'qr-c-size', select('qr-c-size', SIZES, 'size')),
  ];

  let gradientField = null;
  if (isPng) {
    gradientField = field('Segunda cor do degradê', 'qr-c-fg2', color('qr-c-fg2', 'fg2'));
    gradientField.hidden = true;
    const logoInput = el('input', { id: 'qr-c-logo', type: 'file', accept: 'image/png,image/jpeg,image/webp' });
    const logoStatus = el('span', { class: 'hint', role: 'status' });
    const removeLogo = el('button', { type: 'button', class: 'btn btn-secondary', text: 'Remover logo', hidden: true });
    const setLogo = (data, name, message) => {
      state.logo = data;
      logoStatus.textContent = message || (name ? `Logo: ${name}. Com logo o QR Code usa a correção de erro máxima e comporta menos texto.` : '');
      removeLogo.hidden = !name;
      update();
    };
    logoInput.addEventListener('change', () => {
      const file = logoInput.files[0];
      if (!file) return;
      if (!['image/png', 'image/jpeg', 'image/webp'].includes(file.type)) { logoInput.value = ''; setLogo('', '', 'O logo precisa ser PNG, JPG ou WEBP.'); return; }
      if (file.size > MAX_LOGO_BYTES) { logoInput.value = ''; setLogo('', '', 'O logo é grande demais. Use uma imagem de até 500 KB.'); return; }
      const reader = new FileReader();
      reader.addEventListener('load', () => setLogo(String(reader.result), file.name));
      reader.addEventListener('error', () => setLogo('', '', 'Não foi possível ler o logo.'));
      reader.readAsDataURL(file);
    });
    removeLogo.addEventListener('click', () => { logoInput.value = ''; setLogo('', ''); });
    const frame = el('input', { id: 'qr-c-frame', type: 'text', maxlength: 40, placeholder: 'Ex.: Escaneie para abrir', autocomplete: 'off' });
    frame.addEventListener('input', () => { state.frameText = frame.value; update(); });
    nodes.push(
      field('Degradê', 'qr-c-gradient', select('qr-c-gradient', GRADIENTS, 'gradient')),
      gradientField,
      field('Logo no centro (opcional)', 'qr-c-logo', logoInput, 'PNG, JPG ou WEBP, até 500 KB.'),
      el('div', { class: 'qr-logo-actions' }, removeLogo, logoStatus),
      field('Texto da moldura (opcional)', 'qr-c-frame', frame, 'Cria uma moldura colorida com o texto embaixo do QR Code.'),
    );
  } else {
    nodes.push(el('p', { class: 'qr-note', text: 'Degradê, logo e moldura estão disponíveis só no PNG. Gere o QR Code em PNG para usá-los.' }));
  }

  const image = el('img', { alt: 'Pré-visualização do QR Code personalizado', hidden: true });
  const preview = el('div', { class: 'qr-preview' }, image);
  const message = el('p', { class: 'qr-note', role: 'status', 'aria-live': 'polite' });
  const error = el('p', { class: 'inline-error', role: 'alert', hidden: true });
  const download = el('button', { type: 'button', class: 'btn btn-primary', text: `Baixar ${current.format.toUpperCase()}`, disabled: true });
  const done = el('button', { type: 'button', class: 'btn btn-secondary', text: 'Fechar' });
  const side = el('div', { class: 'qr-editor-side' }, el('h3', { text: 'Pré-visualização' }), preview, message, error, el('div', { class: 'qr-actions' }, download, done));

  const close = el('button', { type: 'button', class: 'icon-btn', 'aria-label': 'Fechar', onclick: () => dialog.close() }, icon('x'));
  const dialog = el('dialog', { class: 'sheet sheet-wide', 'aria-labelledby': 'qr-c-title' });
  dialog.append(
    el('header', { class: 'sheet-header' }, el('div', { class: 'sheet-title' }, icon('palette'), el('div', {}, el('h2', { id: 'qr-c-title', text: 'Personalizar QR Code' }), el('p', { class: 'sheet-desc', text: 'As mudanças aparecem na pré-visualização ao lado.' }))), close),
    el('div', { class: 'sheet-body' }, el('div', { class: 'qr-editor' }, el('div', { class: 'qr-editor-controls' }, ...nodes), side)),
  );

  function syncDownload() { download.disabled = invalid || busy || !blob; }

  function schedule() {
    window.clearTimeout(timer);
    timer = window.setTimeout(render, PREVIEW_DELAY_MS);
  }

  function update() {
    const useGradient = isPng && state.gradient !== 'none';
    if (gradientField) gradientField.hidden = !useGradient;
    const verdict = checkColors(state.fg, state.bg, useGradient ? state.fg2 : null);
    invalid = verdict.level === 'error';
    message.textContent = verdict.text;
    message.classList.toggle('qr-note-error', invalid);
    syncDownload();
    if (!invalid) schedule();
  }

  function currentStyle() {
    const style = { shape: state.shape, fg: state.fg, bg: state.bg, size: state.size };
    if (isPng) {
      if (state.gradient !== 'none') { style.gradient = state.gradient; style.fg2 = state.fg2; }
      if (state.logo) style.logo = state.logo;
      if (state.frameText.trim()) style.frame_text = state.frameText;
    }
    return style;
  }

  async function render() {
    if (invalid) return;
    if (controller) controller.abort();
    controller = new AbortController();
    const mine = ++version;
    busy = true;
    preview.setAttribute('aria-busy', 'true');
    syncDownload();
    try {
      const response = await fetch('/qr/preview', {
        method: 'POST',
        headers: { 'Content-Type': 'application/json' },
        body: JSON.stringify({ text: current.text, format: current.format, style: currentStyle() }),
        signal: controller.signal,
      });
      if (!response.ok) {
        let reason = 'Não foi possível gerar a pré-visualização.';
        try { const data = await response.json(); if (data.error) reason = data.error; } catch (ignored) { /* resposta sem JSON */ }
        throw new Error(reason);
      }
      const next = await response.blob();
      if (mine !== version) return;
      if (blobUrl) URL.revokeObjectURL(blobUrl);
      blob = next;
      blobUrl = URL.createObjectURL(next);
      image.src = blobUrl;
      image.hidden = false;
      error.hidden = true;
    } catch (err) {
      if (err.name === 'AbortError' || mine !== version) return;
      blob = null;
      image.hidden = true;
      error.textContent = err instanceof TypeError ? 'Não foi possível falar com o servidor. Verifique se ele está rodando.' : err.message;
      error.hidden = false;
    } finally {
      if (mine === version) { busy = false; preview.removeAttribute('aria-busy'); syncDownload(); }
    }
  }

  download.addEventListener('click', () => {
    if (!blob) return;
    const link = document.createElement('a');
    link.href = blobUrl;
    link.download = fileName;
    document.body.append(link);
    link.click();
    link.remove();
  });
  done.addEventListener('click', () => dialog.close());
  dialog.addEventListener('close', () => {
    window.clearTimeout(timer);
    if (controller) controller.abort();
    if (blobUrl) URL.revokeObjectURL(blobUrl);
    dialog.remove();
  });

  document.body.append(dialog);
  dialog.showModal();
  update();
  refreshIcons();
  const first = dialog.querySelector('select, input');
  if (first) first.focus();
}

function resultNodes(job, format, extraActions) {
  const image = el('img', { src: job.download_url, alt: 'Pré-visualização do QR Code gerado', width: 320, height: 320 });
  image.style.cssText = 'display:block;max-width:100%;height:auto;background:white;margin:16px auto';
  const note = el('p', { class: 'qr-note', role: 'status', hidden: true });
  image.addEventListener('error', () => { image.hidden = true; note.textContent = 'Arquivo pronto. Pré-visualização indisponível; use o botão de download.'; note.hidden = false; });
  if (job.note) { note.textContent = job.note; note.hidden = false; }
  const link = el('a', { class: 'btn btn-primary', href: job.download_url, download: job.title || `qr-code.${format}`, text: `Baixar ${format.toUpperCase()}` });
  return [image, el('div', { class: 'qr-actions' }, link, ...extraActions), note];
}

function openQr() {
  const dialog = el('dialog', { class: 'sheet', 'aria-labelledby': 'qr-title' });
  const close = el('button', { type: 'button', class: 'icon-btn', 'aria-label': 'Fechar', onclick: () => dialog.close() }, icon('x'));
  const text = el('textarea', { id: 'qr-text', rows: 4, placeholder: 'Digite um texto ou cole um link', required: true });
  text.style.cssText = 'width:100%;padding:12px;border:1px solid var(--color-border);border-radius:var(--radius-md);background:var(--color-surface-2);color:inherit;font:inherit;resize:vertical';
  const format = el('select', { id: 'qr-format' }, el('option', { value: 'png', text: 'PNG' }), el('option', { value: 'svg', text: 'SVG' }));
  const name = el('input', { id: 'qr-name', type: 'text', maxlength: 100, placeholder: 'qr-code' });
  const field = (label, id, control) => el('div', { class: 'field' }, el('label', { for: id, text: label }), control);
  const submit = el('button', { type: 'submit', class: 'btn btn-primary', text: 'Gerar QR Code' });
  const status = el('p', { role: 'status', 'aria-live': 'polite' });
  const error = el('p', { role: 'alert', hidden: true });
  const result = el('section', { hidden: true, 'aria-label': 'QR Code gerado' });
  const form = el('form', { class: 'tool-form' }, field('Texto ou link', 'qr-text', text), field('Formato de saída', 'qr-format', format), field('Nome do arquivo (opcional)', 'qr-name', name), submit, status, error, result);
  let active = false;
  form.addEventListener('submit', async (event) => {
    event.preventDefault();
    error.hidden = true;
    if (!text.value.trim()) { error.textContent = 'Informe um texto ou link.'; error.hidden = false; return; }
    if (new TextEncoder().encode(text.value).length > 2300) { error.textContent = 'O conteúdo é muito longo. Reduza o texto ou use um link menor.'; error.hidden = false; return; }
    active = true;
    submit.disabled = true;
    close.disabled = true;
    result.hidden = true;
    status.textContent = 'Iniciando…';
    const current = { text: text.value, format: format.value, name: name.value.trim() };
    try {
      const started = await postJSON('/qr/generate', { text: current.text, format: current.format, output_name: current.name });
      const job = await pollJob(started.job_id, (update) => { status.textContent = update.stage || 'Gerando…'; });
      const personalize = el('button', { type: 'button', class: 'btn btn-secondary' }, icon('palette'), 'Deseja personalizar?');
      personalize.addEventListener('click', () => openEditor(current));
      result.replaceChildren(...resultNodes(job, current.format, [personalize]));
      result.hidden = false;
      status.textContent = 'QR Code pronto. Confira a leitura com a câmera do celular.';
      addHistory({ tool: 'qr-generate', name: job.title || job.filename, url: job.download_url, ts: Date.now() });
      refreshIcons();
    } catch (err) { error.textContent = friendly(err); error.hidden = false; status.textContent = ''; }
    finally { active = false; submit.disabled = false; close.disabled = false; }
  });
  dialog.addEventListener('cancel', (event) => { if (active) event.preventDefault(); });
  dialog.addEventListener('close', () => dialog.remove());
  dialog.append(el('header', { class: 'sheet-header' }, el('h2', { id: 'qr-title', text: 'Gerar QR Code' }), close), el('div', { class: 'sheet-body' }, el('p', { text: 'O conteúdo é codificado diretamente. Links não são acessados pelo servidor. SVG mantém o desenho vetorial; PNG é uma imagem.' }), form));
  document.body.append(dialog);
  dialog.showModal();
  text.focus();
  refreshIcons();
}
