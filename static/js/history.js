import { FILE_TTL_MS, HISTORY_KEY, MAX_HISTORY } from './config.js';
import { TOOL_BY_ID } from './tools.js';
import { $, el, fmtAgo, icon, refreshIcons } from './utils.js';

export function loadHistory() {
  try { return JSON.parse(localStorage.getItem(HISTORY_KEY)) || []; } catch { return []; }
}

export function saveHistory(list) {
  try { localStorage.setItem(HISTORY_KEY, JSON.stringify(list.slice(0, MAX_HISTORY))); } catch { /* sem storage */ }
}

export function addHistory(entry) {
  saveHistory([entry, ...loadHistory()]);
  renderRecents();
}

export function renderRecents() {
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
