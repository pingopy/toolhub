import { MAX_UPLOAD_BYTES } from './config.js';
import { postJSON, pollJob, xhrPost } from './api.js';
import { AppError, GENERIC_MESSAGE, friendly } from './errors.js';
import { addHistory } from './history.js';
import { progressUI } from './progress.js';
import { $, el, ext, fmtBytes, icon, refreshIcons } from './utils.js';

const dialog = $('#tool-dialog');
const dialogBody = $('#dialog-body');
let busy = false;
let fieldSeq = 0;

export function initDialog() {
  $('#dialog-close').addEventListener('click', () => dialog.close());
  dialog.addEventListener('click', (e) => { if (e.target === dialog && !busy) dialog.close(); });
  dialog.addEventListener('cancel', (e) => { if (busy) e.preventDefault(); });
  dialog.addEventListener('close', () => { busy = false; });
}

export function openTool(tool) {
  $('#dialog-title').textContent = tool.title;
  $('#dialog-desc').textContent = tool.desc;
  const iconHost = $('#dialog-icon');
  iconHost.replaceWith(icon(tool.icon));
  dialog.querySelector('.sheet-title > i, .sheet-title > svg').id = 'dialog-icon';
  buildToolUI(tool);
  dialog.showModal();
  refreshIcons();
}

function buildToolUI(tool) {
  dialogBody.replaceChildren();
  const session = { files: [], values: {} };
  for (const f of tool.fields) session.values[f.name] = f.value ?? '';

  const errorBox = el('div', { class: 'form-error', role: 'alert', hidden: true });
  const showFormError = (msg) => {
    errorBox.replaceChildren(icon('circle-alert'), el('span', { text: msg }));
    errorBox.hidden = false; refreshIcons();
  };
  const clearFormError = () => { errorBox.hidden = true; };

  const form = el('form', { class: 'tool-form', novalidate: true });
  const fileListBox = el('div', { class: 'file-list' });

  if (tool.input === 'file') {
    form.append(buildDropzone(tool, session, fileListBox, clearFormError, showFormError), fileListBox);
  }
  for (const f of tool.fields) {
    const node = buildField(f, session);
    if (node) form.append(node);
  }
  const submitBtn = el('button', { type: 'submit', class: 'btn btn-primary' }, icon('play'), tool.submit);
  form.append(errorBox, el('div', { class: 'form-actions' }, submitBtn));

  const progressBox = el('div', { class: 'progress-panel', hidden: true });
  const resultBox = el('div', { hidden: true });

  form.addEventListener('submit', async (e) => {
    e.preventDefault();
    clearFormError();
    const problem = validate(tool, session);
    if (problem) { showFormError(problem); return; }
    await run(tool, session, { form, progressBox, resultBox, showFormError });
  });

  dialogBody.append(form, progressBox, resultBox);
  const first = form.querySelector('input:not([type=hidden]), select');
  if (first && tool.input !== 'file') setTimeout(() => first.focus(), 50);
  refreshIcons();
}

function buildDropzone(tool, session, listBox, clearErr, showErr) {
  const input = el('input', { type: 'file', accept: tool.exts.map((e) => `.${e}`).join(','), multiple: tool.multiple });
  const hint = tool.exts.length > 4 ? 'Vídeos até 2 GB' : `${tool.exts.map((e) => e.toUpperCase()).join(', ')} · até 2 GB`;
  const zone = el('label', { class: 'dropzone' },
    icon('upload'),
    el('strong', { text: tool.dropLabel }),
    el('small', { text: `ou clique para escolher · ${hint}` }),
    input);

  const addFiles = (fileList) => {
    clearErr();
    const incoming = Array.from(fileList);
    const bad = incoming.find((f) => !tool.exts.includes(ext(f.name)));
    if (bad) { showErr(`“${bad.name}” não é um formato suportado. Use: ${tool.exts.map((e) => e.toUpperCase()).join(', ')}.`); return; }
    const tooBig = incoming.find((f) => f.size > MAX_UPLOAD_BYTES);
    if (tooBig) { showErr(`“${tooBig.name}” passa do limite de 2 GB.`); return; }
    session.files = tool.multiple ? [...session.files, ...incoming] : incoming.slice(0, 1);
    renderFileList(tool, session, listBox);
  };

  input.addEventListener('change', () => { addFiles(input.files); input.value = ''; });
  ['dragenter', 'dragover'].forEach((ev) => zone.addEventListener(ev, (e) => { e.preventDefault(); zone.classList.add('is-over'); }));
  ['dragleave', 'drop'].forEach((ev) => zone.addEventListener(ev, (e) => { e.preventDefault(); zone.classList.remove('is-over'); }));
  zone.addEventListener('drop', (e) => addFiles(e.dataTransfer.files));
  return zone;
}

function renderFileList(tool, session, box) {
  box.replaceChildren();
  session.files.forEach((file, i) => {
    const move = (dir) => {
      const j = i + dir;
      if (j < 0 || j >= session.files.length) return;
      [session.files[i], session.files[j]] = [session.files[j], session.files[i]];
      renderFileList(tool, session, box);
    };
    box.append(el('div', { class: 'file-item' },
      icon('file'),
      el('div', { class: 'file-info' },
        el('p', { class: 'file-name', title: file.name, text: file.name }),
        el('p', { class: 'file-size', text: fmtBytes(file.size) })),
      tool.multiple && session.files.length > 1 && el('button', { type: 'button', class: 'icon-btn', 'aria-label': `Mover ${file.name} para cima`, disabled: i === 0, onclick: () => move(-1) }, icon('arrow-up')),
      tool.multiple && session.files.length > 1 && el('button', { type: 'button', class: 'icon-btn', 'aria-label': `Mover ${file.name} para baixo`, disabled: i === session.files.length - 1, onclick: () => move(1) }, icon('arrow-down')),
      el('button', { type: 'button', class: 'icon-btn', 'aria-label': `Remover ${file.name}`, onclick: () => { session.files.splice(i, 1); renderFileList(tool, session, box); } }, icon('trash-2'))));
  });
  refreshIcons();
}

function buildField(f, session) {
  if (f.type === 'hidden') return null;
  const id = `f-${++fieldSeq}`;
  let control;
  if (f.type === 'select') {
    control = el('select', { id, name: f.name }, f.options.map(([v, l]) => el('option', { value: v, selected: v === f.value, text: l })));
    control.addEventListener('change', () => { session.values[f.name] = control.value; });
  } else if (f.type === 'range') {
    control = el('input', { id, type: 'range', name: f.name, min: f.min, max: f.max, value: f.value });
  } else {
    control = el('input', { id, type: f.type, name: f.name, placeholder: f.placeholder, min: f.min, max: f.max, value: f.value, autocomplete: 'off', inputmode: f.type === 'number' ? 'numeric' : false });
    control.addEventListener('input', () => { session.values[f.name] = control.value; });
  }
  let output = null;
  if (f.type === 'range') {
    output = el('output', { for: id, text: `${f.value}${f.suffix || ''}` });
    control.addEventListener('input', () => {
      session.values[f.name] = control.value;
      output.textContent = `${control.value}${f.suffix || ''}`;
    });
  }
  return el('div', { class: 'field' },
    el('label', { for: id }, f.label, output),
    control,
    f.hint && el('span', { class: 'hint', text: f.hint }));
}

function validate(tool, session) {
  if (tool.input === 'file') {
    const min = tool.minFiles || 1;
    if (session.files.length < min) {
      return tool.multiple ? `Selecione pelo menos ${min} arquivos para continuar.` : 'Selecione um arquivo para continuar.';
    }
  } else {
    const url = (session.values.url || '').trim();
    if (!url) return 'Cole o link do vídeo para continuar.';
    let host = '';
    try { host = new URL(url).hostname; } catch { return 'Esse link não parece válido. Copie o endereço completo do navegador.'; }
    if (!/(^|\.)(youtube\.com|youtu\.be)$/i.test(host)) return 'Use um link do YouTube (youtube.com ou youtu.be).';
    session.values.url = url;
  }
  if ('max_width' in session.values && session.values.max_width !== '') {
    const w = Number(session.values.max_width);
    if (!Number.isInteger(w) || w < 1 || w > 20000) return 'A largura máxima deve ser um número entre 1 e 20000.';
  }
  return null;
}

async function run(tool, session, ui) {
  const { form, progressBox, resultBox, showFormError } = ui;
  busy = true;
  form.hidden = true; resultBox.hidden = true; progressBox.hidden = false;
  const prog = progressUI(progressBox);
  const isFile = tool.input === 'file';
  const total = isFile ? 2 : 1;

  try {
    let started;
    if (isFile) {
      const fd = new FormData();
      session.files.forEach((f) => fd.append(tool.fieldName, f));
      for (const [k, v] of Object.entries(session.values)) fd.append(k, v);
      prog.set({ stepText: `Etapa 1 de ${total}`, text: 'Enviando arquivo…', percent: 0 });
      started = await xhrPost(tool.endpoint, fd,
        (p) => prog.set({ stepText: `Etapa 1 de ${total}`, text: 'Enviando arquivo…', percent: p }),
        () => prog.set({ stepText: `Etapa 2 de ${total}`, text: 'Aguardando o servidor…', percent: null }));
    } else {
      prog.set({ stepText: 'Etapa 1 de 1', text: 'Iniciando…', percent: null });
      started = await postJSON(tool.endpoint, session.values);
    }
    if (!started.job_id) throw new AppError(GENERIC_MESSAGE);

    const stepText = `Etapa ${total} de ${total}`;
    const job = await pollJob(started.job_id, (j) => prog.set({
      stepText, text: j.stage || 'Processando…', percent: j.progress, detailText: j.detail,
    }));
    showResult(tool, job, ui);
  } catch (err) {
    progressBox.hidden = true;
    form.hidden = false;
    showFormError(friendly(err));
  } finally {
    busy = false;
  }
}

function showResult(tool, job, ui) {
  const { progressBox, resultBox } = ui;
  progressBox.hidden = true;

  const stats = [];
  if (job.size_before != null && job.size_after != null) {
    stats.push(['Antes', fmtBytes(job.size_before)], ['Depois', fmtBytes(job.size_after)]);
    const saved = Math.round((1 - job.size_after / job.size_before) * 100);
    if (saved > 0) stats.push(['Economia', `${saved}%`]);
  } else if (job.size_after != null) {
    stats.push(['Tamanho', fmtBytes(job.size_after)]);
  }

  const displayName = job.title || job.filename;
  resultBox.replaceChildren(el('div', { class: 'result', role: 'status' },
    el('div', { class: 'result-head' }, icon('circle-check'), 'Pronto! Seu arquivo está disponível.'),
    el('p', { class: 'result-file', text: displayName }),
    stats.length && el('div', { class: 'result-stats' }, stats.map(([k, v]) => el('span', {}, el('strong', { text: v }), k))),
    el('div', { class: 'form-actions' },
      el('a', { class: 'btn btn-primary', href: job.download_url, download: '' }, icon('download'), 'Baixar arquivo'),
      el('button', { type: 'button', class: 'btn btn-secondary', onclick: () => { resultBox.hidden = true; buildToolUI(tool); } }, 'Processar outro'))));
  resultBox.hidden = false;
  refreshIcons();

  addHistory({ tool: tool.id, name: displayName, url: job.download_url, ts: Date.now() });
}
