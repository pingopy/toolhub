import { CATEGORIES, INPUTS, TOOLS } from './tools.js';
import { openTool } from './dialog.js';
import { $, el, icon, norm, refreshIcons } from './utils.js';

const state = { cat: 'all', input: 'any', q: '' };
const searchInput = $('#search');
const searchClear = $('#search-clear');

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

export function render() {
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

function syncSearchUI() {
  const has = searchInput.value.length > 0;
  searchClear.hidden = !has;
  searchInput.parentElement.classList.toggle('has-value', has);
}

export function initCatalog() {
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
  syncSearchUI();
  render();
}
