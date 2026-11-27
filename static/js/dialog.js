import { MAX_UPLOAD_BYTES } from './config.js';
import { postJSON, pollJob, xhrPost } from './api.js';
import { AppError, GENERIC_MESSAGE, friendly } from './errors.js';
import { addHistory } from './history.js';
import { readImageSize, resolutionOptions } from './imageInfo.js';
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

export function betaBadge() {
  const badge = el('span', { class: 'tag', text: 'BETA', title: 'Ferramenta em teste' });
  badge.style.cssText = 'margin-left:0.5rem;font-size:0.7rem;font-weight:700;letter-spacing:0.05em;vertical-align:middle';
  return badge;
}

export function openTool(tool) {
  const title = $('#dialog-title');
  title.textContent = tool.title;
  if (tool.beta) title.append(betaBadge());
  $('#dialog-desc').textContent = tool.desc;
  const iconHost = $('#dialog-icon');
  iconHost.replaceWith(icon(tool.icon));
  dialog.querySelector('.sheet-title > i, .sheet-title > svg').id = 'dialog-icon';
  buildToolUI(tool);
  dialog.showModal();
  refreshIcons();
}

function buildNotice(notice) {
  const list = el('ul', {}, notice.items.map((text) => el('li', { text })));
  list.style.cssText = 'margin:0.35rem 0 0;padding-left:1.1rem;display:grid;gap:0.25rem';
  const box = el('div', { class: 'form-notice', role: 'note' }, el('strong', { text: notice.title }), list);
  box.style.cssText = 'padding:0.75rem 0.9rem;border:1px solid var(--color-border, rgba(128,128,128,.35));border-radius:0.75rem;font-size:0.875rem;color:var(--color-text-muted)';
  return box;
}

function buildToolUI(tool) {
  dialogBody.replaceChildren();
  const session = {
    files: [], values: {}, meta: null, pdfInfo: null, pdfError: null, analyzing: false, refreshers: [],
  };
  for (const f of tool.fields) session.values[f.name] = f.value ?? '';

  const errorBox = el('div', { class: 'form-error', role: 'alert', hidden: true });
  const showFormError = (msg) => {
    errorBox.replaceChildren(icon('circle-alert'), el('span', { text: msg }));
    errorBox.hidden = false; refreshIcons();
  };
  const clearFormError = () => { errorBox.hidden = true; };

  const form = el('form', { class: 'tool-form', novalidate: true });
  const fileListBox = el('div', { class: 'file-list' });

  session.rerender = () => renderFileList(tool, session, fileListBox);
  session.onFilesChanged = async () => {
    session.meta = null;
    session.pdfInfo = null;
    session.pdfError = null;
    session.analyzing = false;
    const file = session.files[0];
    session.refreshers.forEach((fn) => fn());
    if (tool.probe === 'image' && file) {
      const meta = await readImageSize(file).catch(() => null);
      if (session.files[0] === file) session.meta = meta;
      session.refreshers.forEach((fn) => fn());
    }
    if (tool.probe === 'pdf' && file) {
      session.analyzing = true;
      session.refreshers.forEach((fn) => fn());
      const fd = new FormData();
      fd.append('file', file);
      try {
        const info = await xhrPost('/pdf/analyze', fd, () => {}, () => {});
        if (session.files[0] === file) session.pdfInfo = info;
      } catch (err) {
        if (session.files[0] === file) session.pdfError = friendly(err);
      } finally {
        if (session.files[0] === file) session.analyzing = false;
      }
      session.refreshers.forEach((fn) => fn());
    }
    session.rerender();
  };

  if (tool.notice) form.append(buildNotice(tool.notice));

  if (tool.input === 'file') {
    form.append(buildDropzone(tool, session, fileListBox, clearFormError, showFormError), fileListBox);
  }

  const conditional = [];
  for (const f of tool.fields) {
    const node = buildField(f, session);
    if (!node) continue;
    form.append(node);
    if (f.showWhen || f.needsFile) conditional.push({ node, rule: f.showWhen, needsFile: f.needsFile });
  }
  const refreshConditional = () => {
    for (const { node, rule, needsFile } of conditional) {
      const byRule = !rule || session.values[rule.name] === rule.value;
      const byFile = !needsFile || session.files.length > 0;
      const show = byRule && byFile;
      node.hidden = !show;
      node.style.display = show ? '' : 'none';
    }
  };
  session.refreshers.push(refreshConditional);
  form.addEventListener('change', refreshConditional);
  refreshConditional();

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
  const limitLabel = tool.limitLabel || '2 GB';
  const maxBytes = tool.maxBytes || MAX_UPLOAD_BYTES;
  const hint = tool.exts.length > 4 ? 'Vídeos até 2 GB' : `${tool.exts.map((e) => e.toUpperCase()).join(', ')} · até ${limitLabel}`;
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
    const tooBig = incoming.find((f) => f.size > maxBytes);
    if (tooBig) { showErr(`“${tooBig.name}” passa do limite de ${limitLabel}.`); return; }
    session.files = tool.multiple ? [...session.files, ...incoming] : incoming.slice(0, 1);
    renderFileList(tool, session, listBox);
    session.onFilesChanged();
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
    const dims = i === 0 && session.meta ? ` · ${session.meta.width}×${session.meta.height} px` : '';
    box.append(el('div', { class: 'file-item' },
      icon('file'),
      el('div', { class: 'file-info' },
        el('p', { class: 'file-name', title: file.name, text: file.name }),
        el('p', { class: 'file-size', text: `${fmtBytes(file.size)}${dims}` })),
      tool.multiple && session.files.length > 1 && el('button', { type: 'button', class: 'icon-btn', 'aria-label': `Mover ${file.name} para cima`, disabled: i === 0, onclick: () => move(-1) }, icon('arrow-up')),
      tool.multiple && session.files.length > 1 && el('button', { type: 'button', class: 'icon-btn', 'aria-label': `Mover ${file.name} para baixo`, disabled: i === session.files.length - 1, onclick: () => move(1) }, icon('arrow-down')),
      el('button', { type: 'button', class: 'icon-btn', 'aria-label': `Remover ${file.name}`, onclick: () => { session.files.splice(i, 1); renderFileList(tool, session, box); session.onFilesChanged(); } }, icon('trash-2'))));
  });
  refreshIcons();
}

function estimatedPdfSize(info, ratio) {
  const t = Number(ratio) / 100;
  return Math.round(info.size - (info.size - info.min_size) * t);
}

function safeRatio(info) {
  const span = info.size - info.min_size;
  if (!info.safe_size || span <= 0) return 0;
  const safe = Math.min(info.size, Math.max(info.min_size, info.safe_size));
  return (info.size - safe) / span * 100;
}

function buildPdfSizeField(f, session) {
  const id = `f-${++fieldSeq}`;
  const control = el('input', {
    id, type: 'range', name: f.name, min: 0, max: 100, value: f.value,
    'aria-valuemin': '0', 'aria-valuemax': '100',
  });
  const output = el('output', { for: id });
  const meter = el('div');
  meter.style.cssText = 'position:relative';
  const tick = el('span', { 'aria-hidden': 'true' });
  tick.style.cssText = 'position:absolute;top:1.05rem;width:2px;height:0.85rem;background:var(--color-text);transform:translateX(-50%);pointer-events:none';
  const mark = el('span', { text: 'sem perda' });
  mark.style.cssText = 'position:absolute;top:-0.15rem;transform:translateX(-50%);font-size:0.75rem;font-weight:700;color:var(--color-text-muted);pointer-events:none;white-space:nowrap';
  meter.append(control, tick, mark);
  const scale = el('div', { class: 'size-scale' }, el('span'), el('span'));
  scale.style.cssText = 'display:flex;justify-content:space-between;gap:12px;font-variant-numeric:tabular-nums';
  const hint = el('span', { class: 'hint' });
  const hideLimit = () => { tick.hidden = true; mark.hidden = true; output.style.color = ''; };
  const paint = () => {
    const info = session.pdfInfo;
    if (session.analyzing) {
      control.disabled = true;
      scale.hidden = true;
      hideLimit();
      output.textContent = 'Analisando…';
      hint.textContent = 'Calculando até onde o PDF pode diminuir sem perder qualidade.';
      return;
    }
    if (session.pdfError) {
      control.disabled = true;
      scale.hidden = true;
      hideLimit();
      output.textContent = '';
      hint.textContent = session.pdfError;
      return;
    }
    if (!info || !info.can_reduce) {
      control.disabled = true;
      control.value = '0';
      session.values[f.name] = '0';
      scale.hidden = true;
      hideLimit();
      output.textContent = info ? fmtBytes(info.size) : '';
      hint.textContent = info
        ? 'Não foi possível reduzir este PDF. Se o Ghostscript não estiver instalado, a ferramenta não consegue baixar a qualidade.'
        : 'Selecione um PDF para ver até onde ele pode diminuir.';
      return;
    }
    scale.hidden = false;
    control.disabled = false;
    const estimate = estimatedPdfSize(info, control.value);
    const limit = safeRatio(info);
    const past = Number(control.value) > limit + 0.5 && info.safe_size > info.min_size;
    session.values[f.name] = control.value;
    output.textContent = `cerca de ${fmtBytes(estimate)}`;
    output.style.color = past ? 'var(--color-warning, #964219)' : '';
    control.setAttribute('aria-valuetext', fmtBytes(estimate));
    scale.firstChild.textContent = fmtBytes(info.size);
    scale.lastChild.textContent = fmtBytes(info.min_size);
    tick.hidden = false;
    mark.hidden = false;
    tick.style.left = `${limit}%`;
    mark.style.left = `${Math.min(88, Math.max(12, limit))}%`;
    hint.textContent = past
      ? `Passou de ${fmtBytes(info.safe_size)}. Abaixo disso a imagem pode perder qualidade.`
      : `Até ${fmtBytes(info.safe_size)} a imagem não muda. Depois da marca “sem perda”, a qualidade pode cair.`;
  };
  control.addEventListener('input', () => {
    session.values[f.name] = control.value;
    paint();
  });
  session.refreshers.push(paint);
  paint();
  return el('div', { class: 'field' },
    el('label', { for: id }, f.label, output),
    meter,
    scale,
    hint);
}

function buildResolutionField(f, session) {
  const id = `f-${++fieldSeq}`;
  const control = el('select', { id, name: f.name });
  const hint = el('span', { class: 'hint' });
  control.addEventListener('change', () => { session.values[f.name] = control.value; });
  const refresh = () => {
    const opts = session.meta ? resolutionOptions(session.meta) : [];
    control.replaceChildren(...opts.map((o) => el('option', { value: String(o.height), text: o.label })));
    const preferred = opts.find((o) => o.height === 720) || opts[0];
    if (preferred) control.value = String(preferred.height);
    session.values[f.name] = preferred ? String(preferred.height) : '';
    control.disabled = !opts.length;
    if (!session.meta) hint.textContent = 'Selecione uma imagem para ver as resoluções disponíveis.';
    else if (!opts.length) hint.textContent = 'Esta imagem já é pequena. Use “Por qualidade (%)”.';
    else hint.textContent = `Original: ${session.meta.width}×${session.meta.height}. Só aparecem resoluções menores que a original.`;
  };
  session.refreshers.push(refresh);
  refresh();
  return el('div', { class: 'field' },
    el('label', { for: id, text: f.label }),
    control,
    hint);
}

function buildField(f, session) {
  if (f.type === 'hidden') return null;
  if (f.type === 'resolution') return buildResolutionField(f, session);
  if (f.type === 'pdf-size') return buildPdfSizeField(f, session);
  const id = `f-${++fieldSeq}`;
  let control;
  if (f.type === 'select') {
    control = el('select', { id, name: f.name }, f.options.map(([v, l]) => el('option', { value: v, selected: v === f.value, text: l })));
    control.addEventListener('change', () => { session.values[f.name] = control.value; });
  } else if (f.type === 'range') {
    control = el('input', { id, type: 'range', name: f.name, min: f.min, max: f.max, value: f.value });
  } else {
    control = el('input', { id, type: f.type, name: f.name, placeholder: f.placeholder, min: f.min, max: f.max, value: f.value, autocomplete: 'off', inputmode: f.type === 'number' ? 'numeric' : false });
    if (f.maxlength) control.maxLength = f.maxlength;
    control.addEventListener('input', () => { session.values[f.name] = control.value; });
    if (f.followFileName) {
      session.refreshers.push(() => {
        const file = session.files[0];
        control.placeholder = file ? file.name.replace(/\.[^.]+$/, '') : (f.placeholder || '');
      });
    }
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
  if (session.values.mode === 'resolution' && !session.values.target_height) {
    return 'Escolha uma resolução ou use “Por qualidade (%)”.';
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
      const values = { ...session.values };
      if (values.mode === 'quality' && 'target_height' in values) values.target_height = '';
      const fd = new FormData();
      session.files.forEach((f) => fd.append(tool.fieldName, f));
      for (const [k, v] of Object.entries(values)) fd.append(k, v);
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
  if (job.width_before != null && job.width_after != null) {
    const before = `${job.width_before}×${job.height_before}`;
    const after = `${job.width_after}×${job.height_after}`;
    if (before === after) stats.push(['Resolução', after]);
    else stats.push(['Resolução original', before], ['Resolução final', after]);
  }

  const displayName = job.title || job.filename;
  resultBox.replaceChildren(el('div', { class: 'result', role: 'status' },
    el('div', { class: 'result-head' }, icon('circle-check'), job.note ? 'Processamento concluído.' : 'Pronto! Seu arquivo está disponível.'),
    el('p', { class: 'result-file', text: displayName }),
    job.note && el('p', { class: 'result-note', text: job.note }),
    stats.length && el('div', { class: 'result-stats' }, stats.map(([k, v]) => el('span', {}, el('strong', { text: v }), k))),
    el('div', { class: 'form-actions' },
      el('a', { class: 'btn btn-primary', href: job.download_url, download: '' }, icon('download'), 'Baixar arquivo'),
      el('button', { type: 'button', class: 'btn btn-secondary', onclick: () => { resultBox.hidden = true; buildToolUI(tool); } }, 'Processar outro'))));
  resultBox.hidden = false;
  refreshIcons();

  addHistory({ tool: tool.id, name: displayName, url: job.download_url, ts: Date.now() });
}
