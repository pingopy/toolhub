import { CATEGORIES, INPUTS, TOOLS, TOOL_BY_ID } from './tools.js';
import { postJSON, pollJob } from './api.js';
import { friendly } from './errors.js';
import { addHistory } from './history.js';
import { el, icon, refreshIcons } from './utils.js';

export function initQr() {
  CATEGORIES.push({ id: 'qr', label: 'QR Code', icon: 'qr-code', note: 'Transforme texto ou link em QR Code.' });
  INPUTS.push({ id: 'text', label: 'Texto ou link' });
  const tool = { id: 'qr-generate', category: 'qr', input: 'text', icon: 'qr-code', title: 'Gerar QR Code', desc: 'Crie um QR Code de texto ou link e baixe em PNG ou SVG.', tags: ['qr', 'qrcode', 'gerar', 'texto', 'link'], open: openQr };
  TOOLS.push(tool);
  TOOL_BY_ID[tool.id] = tool;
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
    const chosenFormat = format.value;
    try {
      const started = await postJSON('/qr/generate', { text: text.value, format: chosenFormat, output_name: name.value });
      const job = await pollJob(started.job_id, (update) => { status.textContent = update.stage || 'Gerando…'; });
      const image = el('img', { src: job.download_url, alt: 'Pré-visualização do QR Code gerado', width: 320, height: 320 });
      image.style.cssText = 'display:block;max-width:100%;height:auto;background:white;margin:16px auto';
      image.addEventListener('error', () => { image.hidden = true; status.textContent = 'Arquivo pronto. Pré-visualização indisponível; use o botão de download.'; });
      result.replaceChildren(image, el('a', { class: 'btn btn-primary', href: job.download_url, download: job.title || `qr-code.${chosenFormat}`, text: `Baixar ${chosenFormat.toUpperCase()}` }));
      result.hidden = false;
      status.textContent = 'QR Code pronto. Confira a leitura com a câmera do celular.';
      addHistory({ tool: 'qr-generate', name: job.title || job.filename, url: job.download_url, ts: Date.now() });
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
