(() => {
  'use strict';

  /* ------------------------------------------------------------------ config */
  const FILE_TTL_MS = 2 * 60 * 60 * 1000; // mesmo valor de FILE_TTL_SECONDS no backend
  const MAX_UPLOAD_BYTES = 2 * 1024 * 1024 * 1024;
  const HISTORY_KEY = 'toolhub.history';
  const THEME_KEY = 'toolhub.theme';
  const MAX_HISTORY = 20;

  const CATEGORIES = [
    { id: 'all', label: 'Todas', icon: 'layout-grid', note: '' },
    { id: 'pdf', label: 'PDF', icon: 'file-text', note: 'Organize e reduza documentos.' },
    { id: 'video', label: 'Vídeo', icon: 'clapperboard', note: 'Baixe, converta e extraia áudio.' },
    { id: 'image', label: 'Imagem', icon: 'image', note: 'Otimize para web ou troque o formato.' },
  ];
  const INPUTS = [
    { id: 'any', label: 'Qualquer entrada' },
    { id: 'file', label: 'Arquivo' },
    { id: 'link', label: 'Link' },
  ];

  const VIDEO_EXTS = ['mp4', 'mkv', 'avi', 'mov', 'webm', 'flv', 'wmv', 'm4v', 'mpg', 'mpeg', '3gp'];
  const IMAGE_EXTS = ['jpg', 'jpeg', 'png', 'webp'];

  const TOOLS = [
    {
      id: 'pdf-compress', category: 'pdf', input: 'file', icon: 'file-down',
      title: 'Compactar PDF', desc: 'Reduz o tamanho do arquivo mantendo o conteúdo intacto.',
      tags: ['reduzir', 'comprimir', 'tamanho', 'leve'],
      endpoint: '/pdf/compress', fieldName: 'file', exts: ['pdf'], multiple: false,
      dropLabel: 'Arraste um PDF aqui', fields: [], submit: 'Compactar PDF',
    },
    {
      id: 'pdf-merge', category: 'pdf', input: 'file', icon: 'files',
      title: 'Mesclar PDFs', desc: 'Junta vários PDFs em um só, na ordem que você escolher.',
      tags: ['unir', 'juntar', 'combinar', 'merge'],
      endpoint: '/pdf/merge', fieldName: 'files', exts: ['pdf'], multiple: true, minFiles: 2,
      dropLabel: 'Arraste 2 ou mais PDFs aqui', fields: [], submit: 'Mesclar PDFs',
    },
    {
      id: 'youtube', category: 'video', input: 'link', icon: 'youtube',
      title: 'Baixar do YouTube', desc: 'Salve um vídeo em MP4 ou apenas o áudio em MP3.',
      tags: ['download', 'baixar', 'mp3', 'mp4', 'música', 'youtube'],
      endpoint: '/youtube/download', submit: 'Baixar',
      fields: [
        { name: 'url', label: 'Link do vídeo', type: 'url', placeholder: 'https://www.youtube.com/watch?v=…', value: '' },
        { name: 'format', label: 'Formato', type: 'select', value: 'mp4',
          options: [['mp4', 'Vídeo (MP4)'], ['mp3', 'Somente áudio (MP3)']] },
      ],
    },
    {
      id: 'video-convert', category: 'video', input: 'file', icon: 'film',
      title: 'Converter vídeo', desc: 'Troque o formato do vídeo entre MP4, WEBM, AVI, MOV e MKV.',
      tags: ['formato', 'mp4', 'webm', 'avi', 'mov', 'mkv', 'ffmpeg'],
      endpoint: '/video/convert', fieldName: 'file', exts: VIDEO_EXTS, multiple: false,
      dropLabel: 'Arraste um vídeo aqui', submit: 'Converter vídeo',
      fields: [{ name: 'format', label: 'Converter para', type: 'select', value: 'mp4',
        options: [['mp4', 'MP4'], ['webm', 'WEBM'], ['mkv', 'MKV'], ['mov', 'MOV'], ['avi', 'AVI']] }],
    },
    {
      id: 'video-audio', category: 'video', input: 'file', icon: 'audio-lines',
      title: 'Extrair áudio de vídeo', desc: 'Gera um MP3 a partir de qualquer vídeo, sem recodificar o vídeo.',
      tags: ['mp3', 'áudio', 'música', 'extrair'],
      endpoint: '/video/convert', fieldName: 'file', exts: VIDEO_EXTS, multiple: false,
      dropLabel: 'Arraste um vídeo aqui', submit: 'Extrair MP3',
      fields: [{ name: 'format', type: 'hidden', value: 'mp3' }],
    },
    {
      id: 'image-compress', category: 'image', input: 'file', icon: 'image-down',
      title: 'Compactar imagem', desc: 'Diminui o peso da imagem mantendo o formato original.',
      tags: ['reduzir', 'comprimir', 'jpg', 'png', 'webp', 'otimizar'],
      endpoint: '/image/convert', fieldName: 'file', exts: IMAGE_EXTS, multiple: false,
      dropLabel: 'Arraste uma imagem aqui', submit: 'Compactar imagem',
      fields: [
        { name: 'format', type: 'hidden', value: 'original' },
        { name: 'quality', label: 'Qualidade', type: 'range', min: 30, max: 100, value: 75, suffix: '%',
          hint: 'Menor qualidade gera arquivos menores. PNG ignora este ajuste.' },
        { name: 'max_width', label: 'Largura máxima (px)', type: 'number', min: 0, max: 20000, value: '',
          placeholder: 'Opcional, ex.: 1920', hint: 'Deixe vazio para manter o tamanho original.' },
      ],
    },
    {
      id: 'image-convert', category: 'image', input: 'file', icon: 'image-play',
      title: 'Converter imagem', desc: 'Converta entre JPG, PNG e WEBP.',
      tags: ['formato', 'jpg', 'png', 'webp', 'converter'],
      endpoint: '/image/convert', fieldName: 'file', exts: IMAGE_EXTS, multiple: false,
      dropLabel: 'Arraste uma imagem aqui', submit: 'Converter imagem',
      fields: [
        { name: 'format', label: 'Converter para', type: 'select', value: 'webp',
          options: [['webp', 'WEBP'], ['jpg', 'JPG'], ['png', 'PNG']] },
        { name: 'quality', label: 'Qualidade', type: 'range', min: 30, max: 100, value: 85, suffix: '%',
          hint: 'Vale para JPG e WEBP.' },
      ],
    },
  ];
  const TOOL_BY_ID = Object.fromEntries(TOOLS.map((t) => [t.id, t]));

  /* ------------------------------------------------------------------ utils */
  const $ = (sel, root = document) => root.querySelector(sel);
  const norm = (s) => String(s).normalize('NFD').replace(/[\u0300-\u036f]/g, '').toLowerCase();

  function el(tag, attrs = {}, ...children) {
    const node = document.createElement(tag);
    for (const [k, v] of Object.entries(attrs)) {
      if (v === false || v == null) continue;
      if (k === 'class') node.className = v;
      else if (k === 'text') node.textContent = v;
      else if (k.startsWith('on')) node.addEventListener(k.slice(2), v);
      else node.setAttribute(k, v === true ? '' : v);
    }
    for (const c of children.flat()) {
      if (c == null || c === false) continue;
      node.append(c.nodeType ? c : document.createTextNode(c));
    }
    return node;
  }
  const icon = (name, cls) => el('i', { 'data-lucide': name, class: cls, 'aria-hidden': 'true' });
  const refreshIcons = () => { if (window.lucide) window.lucide.createIcons(); };

  function fmtBytes(n) {
    if (n == null || isNaN(n)) return '';
    const units = ['B', 'KB', 'MB', 'GB'];
    let i = 0;
    while (n >= 1024 && i < units.length - 1) { n /= 1024; i++; }
    return `${n.toFixed(n >= 100 || i === 0 ? 0 : 1)} ${units[i]}`;
  }
  function fmtAgo(ts) {
    const min = Math.floor((Date.now() - ts) / 60000);
    if (min < 1) return 'agora mesmo';
    if (min < 60) return `há ${min} min`;
    const h = Math.floor(min / 60);
    return `há ${h} h`;
  }
  const sleep = (ms) => new Promise((r) => setTimeout(r, ms));
  const ext = (name) => (name.split('.').pop() || '').toLowerCase();

  /* ------------------------------------------------------------------ erros amigaveis */
  class AppError extends Error {}

  const HTTP_MESSAGES = {
    400: 'Não foi possível processar o pedido. Confira os dados e tente novamente.',
    404: 'Recurso não encontrado. Recarregue a página e tente de novo.',
    413: 'O arquivo é grande demais. O limite é de 2 GB.',
    429: 'Muitas tentativas seguidas. Aguarde um instante e tente de novo.',
    500: 'O servidor encontrou um problema. Tente novamente em instantes.',
    502: 'O servidor está indisponível no momento. Tente novamente em instantes.',
    503: 'O servidor está indisponível no momento. Tente novamente em instantes.',
  };
  const NETWORK_MESSAGE = 'Não conseguimos falar com o servidor. Verifique sua conexão e tente novamente.';
  const GENERIC_MESSAGE = 'Algo deu errado. Tente novamente.';

  function friendly(err) {
    if (err instanceof AppError) return err.message;
    console.error(err);
    return err instanceof TypeError ? NETWORK_MESSAGE : GENERIC_MESSAGE;
  }

  function parseJSON(text) {
    try { return JSON.parse(text); } catch { return null; }
  }

  function errorFromResponse(status, data) {
    const known = data && typeof data.error === 'string' ? data.error : null;
    return new AppError(known || HTTP_MESSAGES[status] || GENERIC_MESSAGE);
  }

  /* ------------------------------------------------------------------ rede */
  function xhrPost(url, formData, onUploadProgress, onUploadDone) {
    return new Promise((resolve, reject) => {
      const xhr = new XMLHttpRequest();
      xhr.open('POST', url);
      xhr.responseType = 'text';
      xhr.upload.onprogress = (e) => {
        if (e.lengthComputable) onUploadProgress(Math.round((e.loaded / e.total) * 100));
      };
      xhr.upload.onload = () => onUploadDone && onUploadDone();
      xhr.onload = () => {
        const data = parseJSON(xhr.responseText);
        if (xhr.status >= 200 && xhr.status < 300 && data) resolve(data);
        else reject(errorFromResponse(xhr.status, data));
      };
      xhr.onerror = () => reject(new AppError(NETWORK_MESSAGE));
      xhr.ontimeout = () => reject(new AppError(NETWORK_MESSAGE));
      xhr.send(formData);
    });
  }

  async function postJSON(url, body) {
    let res;
    try {
      res = await fetch(url, { method: 'POST', headers: { 'Content-Type': 'application/json' }, body: JSON.stringify(body) });
    } catch { throw new AppError(NETWORK_MESSAGE); }
    const data = parseJSON(await res.text());
    if (!res.ok || !data) throw errorFromResponse(res.status, data);
    return data;
  }

  async function pollJob(jobId, onUpdate) {
    let failures = 0;
    for (;;) {
      await sleep(700);
      let res;
      try {
        res = await fetch(`/api/jobs/${encodeURIComponent(jobId)}`, { cache: 'no-store' });
        failures = 0;
      } catch {
        if (++failures >= 5) throw new AppError('Perdemos a conexão com o servidor durante o processamento. Tente novamente.');
        continue;
      }
      const job = parseJSON(await res.text());
      if (!res.ok || !job) throw errorFromResponse(res.status, job);
      if (job.status === 'error') throw new AppError(job.error || GENERIC_MESSAGE);
      onUpdate(job);
      if (job.status === 'done') return job;
    }
  }

  /* ------------------------------------------------------------------ historico */
  function loadHistory() {
    try { return JSON.parse(localStorage.getItem(HISTORY_KEY)) || []; } catch { return []; }
  }
  function saveHistory(list) {
    try { localStorage.setItem(HISTORY_KEY, JSON.stringify(list.slice(0, MAX_HISTORY))); } catch { /* sem storage */ }
  }
  function addHistory(entry) {
    saveHistory([entry, ...loadHistory()]);
    renderRecents();
  }

  function renderRecents() {
    const list = loadHistory();
    const section = $('#recents');
    const ul = $('#recent-list');
    section.hidden = list.length === 0;
    ul.replaceChildren();
    for (const item of list) {
      const tool = TOOL_BY_ID[item.tool];
      const expired = Date.now() - item.ts > FILE_TTL_MS;
      ul.append(el('li', { class: 'recent-item' },
        icon(tool ? tool.icon : 'file'),
        el('div', { class: 'recent-info' },
          el('p', { class: 'recent-name', title: item.name, text: item.name }),
          el('p', { class: 'recent-sub', text: `${tool ? tool.title : 'Arquivo'} · ${fmtAgo(item.ts)}` })),
        expired
          ? el('span', { class: 'recent-expired', text: 'Expirado' })
          : el('a', { class: 'btn btn-secondary', href: item.url, download: '' }, icon('download'), 'Baixar')));
    }
    refreshIcons();
  }

  /* ------------------------------------------------------------------ catalogo */
  const state = { cat: 'all', input: 'any', q: '' };

  function matches(tool, { ignoreCat = false } = {}) {
    if (!ignoreCat && state.cat !== 'all' && tool.category !== state.cat) return false;
    if (state.input !== 'any' && tool.input !== state.input) return false;
    if (state.q) {
      const catLabel = CATEGORIES.find((c) => c.id === tool.category).label;
      const hay = norm([tool.title, tool.desc, tool.tags.join(' '), catLabel].join(' '));
      return norm(state.q).split(/\s+/).filter(Boolean).every((w) => hay.includes(w));
    }
    return true;
  }

  function renderChips() {
    const catBox = $('#category-chips');
    catBox.replaceChildren(...CATEGORIES.map((c) => {
      const count = TOOLS.filter((t) => matches(t, { ignoreCat: true }) && (c.id === 'all' || t.category === c.id)).length;
      return el('button', {
        type: 'button', class: 'chip', 'aria-pressed': String(state.cat === c.id),
        onclick: () => { state.cat = c.id; render(); },
      }, icon(c.icon), c.label, el('span', { class: 'chip-count', text: String(count) }));
    }));
    const inBox = $('#input-chips');
    inBox.replaceChildren(...INPUTS.map((i) => el('button', {
      type: 'button', class: 'chip', 'aria-pressed': String(state.input === i.id),
      onclick: () => { state.input = i.id; render(); },
    }, i.label)));
  }

  function toolCard(tool) {
    return el('button', { type: 'button', class: 'card', onclick: () => openTool(tool) },
      el('span', { class: 'card-icon' }, icon(tool.icon)),
      el('h3', { text: tool.title }),
      el('p', { text: tool.desc }),
      el('span', { class: 'card-meta' },
        el('span', { class: 'tag', text: tool.input === 'file' ? 'Arquivo' : 'Link' }),
        el('span', { class: 'tag', text: CATEGORIES.find((c) => c.id === tool.category).label })));
  }

  function render() {
    renderChips();
    const box = $('#tools');
    const list = TOOLS.filter((t) => matches(t));
    const filtering = state.cat !== 'all' || state.input !== 'any' || state.q;
    const meta = $('#results-meta');
    box.replaceChildren();

    if (!list.length) {
      meta.textContent = 'Nenhuma ferramenta encontrada.';
      box.append(el('div', { class: 'empty' },
        icon('search-x'),
        el('h2', { text: 'Nada por aqui ainda' }),
        el('p', { text: 'Tente outra palavra, como “pdf”, “mp3” ou “reduzir”, ou limpe os filtros.' }),
        el('button', { type: 'button', class: 'btn btn-secondary', onclick: resetFilters }, 'Limpar filtros')));
    } else if (!filtering) {
      meta.textContent = '';
      for (const cat of CATEGORIES.filter((c) => c.id !== 'all')) {
        const tools = list.filter((t) => t.category === cat.id);
        if (!tools.length) continue;
        box.append(el('section', { class: 'tool-section', 'aria-labelledby': `sec-${cat.id}` },
          el('div', { class: 'section-head' }, el('h2', { id: `sec-${cat.id}`, text: cat.label })),
          el('p', { class: 'section-note', text: cat.note }),
          el('div', { class: 'grid' }, tools.map(toolCard))));
      }
    } else {
      meta.textContent = `${list.length} ${list.length === 1 ? 'ferramenta encontrada' : 'ferramentas encontradas'}`;
      box.append(el('div', { class: 'grid' }, list.map(toolCard)));
    }
    refreshIcons();
  }

  function resetFilters() {
    state.cat = 'all'; state.input = 'any'; state.q = '';
    searchInput.value = ''; syncSearchUI();
    render();
  }

  /* ------------------------------------------------------------------ busca */
  const searchInput = $('#search');
  const searchClear = $('#search-clear');
  function syncSearchUI() {
    const has = searchInput.value.length > 0;
    searchClear.hidden = !has;
    searchInput.parentElement.classList.toggle('has-value', has);
  }
  searchInput.addEventListener('input', () => { state.q = searchInput.value.trim(); syncSearchUI(); render(); });
  searchClear.addEventListener('click', () => { searchInput.value = ''; state.q = ''; syncSearchUI(); render(); searchInput.focus(); });
  searchInput.addEventListener('keydown', (e) => {
    if (e.key === 'Escape' && searchInput.value) { e.preventDefault(); searchClear.click(); }
  });
  document.addEventListener('keydown', (e) => {
    const typing = /^(INPUT|TEXTAREA|SELECT)$/.test(document.activeElement.tagName);
    const dialogOpen = $('#tool-dialog').open;
    if (dialogOpen) return;
    if ((e.key === '/' && !typing) || ((e.ctrlKey || e.metaKey) && e.key.toLowerCase() === 'k')) {
      e.preventDefault(); searchInput.focus(); searchInput.select();
    }
  });

  /* ------------------------------------------------------------------ tema */
  const themeBtn = $('#theme-toggle');
  function syncThemeIcon() {
    const dark = document.documentElement.getAttribute('data-theme') === 'dark';
    themeBtn.replaceChildren(icon(dark ? 'sun' : 'moon'));
    themeBtn.setAttribute('aria-label', dark ? 'Mudar para tema claro' : 'Mudar para tema escuro');
    refreshIcons();
  }
  themeBtn.addEventListener('click', () => {
    const next = document.documentElement.getAttribute('data-theme') === 'dark' ? 'light' : 'dark';
    document.documentElement.setAttribute('data-theme', next);
    try { localStorage.setItem(THEME_KEY, next); } catch { /* ignore */ }
    syncThemeIcon();
  });

  /* ------------------------------------------------------------------ dialog da ferramenta */
  const dialog = $('#tool-dialog');
  const dialogBody = $('#dialog-body');
  let busy = false;

  $('#dialog-close').addEventListener('click', () => dialog.close());
  dialog.addEventListener('click', (e) => { if (e.target === dialog && !busy) dialog.close(); });
  dialog.addEventListener('cancel', (e) => { if (busy) e.preventDefault(); });
  dialog.addEventListener('close', () => { busy = false; });

  function openTool(tool) {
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

  let fieldSeq = 0;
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

  /* ------------------------------------------------------------------ execucao + progresso */
  function progressUI(box) {
    const step = el('span', { class: 'progress-step' });
    const pct = el('span', { class: 'progress-pct' });
    const label = el('p', { class: 'progress-label' });
    const bar = el('div', { class: 'progress-bar' });
    const track = el('div', { class: 'progress-track', role: 'progressbar', 'aria-valuemin': '0', 'aria-valuemax': '100', 'aria-label': 'Progresso' }, bar);
    const detail = el('p', { class: 'progress-detail' });
    box.replaceChildren(el('div', { class: 'progress-head' }, step, pct), label, track, detail);
    box.setAttribute('aria-live', 'polite');
    return {
      set({ stepText, text, percent, detailText }) {
        step.textContent = stepText || '';
        label.textContent = text || '';
        detail.textContent = detailText || '';
        if (percent == null) {
          bar.classList.add('indeterminate'); bar.style.width = '';
          pct.textContent = ''; track.removeAttribute('aria-valuenow');
        } else {
          bar.classList.remove('indeterminate');
          const p = Math.max(0, Math.min(100, Math.round(percent)));
          bar.style.width = `${p}%`; pct.textContent = `${p}%`; track.setAttribute('aria-valuenow', String(p));
        }
      },
    };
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
    const { form, progressBox, resultBox } = ui;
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

  /* ------------------------------------------------------------------ init */
  $('#clear-history').addEventListener('click', () => { saveHistory([]); renderRecents(); });
  syncThemeIcon();
  syncSearchUI();
  render();
  renderRecents();
  window.addEventListener('load', refreshIcons);
})();
