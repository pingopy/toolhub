import { TOOL_BY_ID } from './tools.js';
import { el, icon } from './utils.js';

// Único lugar para editar: ferramenta concluída -> ferramentas sugeridas.
export const SUGGESTIONS = {
  'image-compress': ['image-convert'],
  'image-convert': ['image-compress'],
  'pdf-compress': ['pdf-merge'],
  'pdf-merge': ['pdf-compress'],
  'youtube': ['video-audio', 'video-convert'],
  'video-convert': ['video-audio'],
  'video-audio': ['video-convert'],
};

export function renderSuggestions(toolId, onPick) {
  const tools = (SUGGESTIONS[toolId] || []).map((id) => TOOL_BY_ID[id]).filter(Boolean);
  if (!tools.length) return null;

  const items = tools.map((t) => el('li', {},
    el('button', { type: 'button', class: 'suggestion-btn', onclick: () => onPick(t) },
      icon(t.icon),
      el('span', { text: t.title }))));

  return el('section', { class: 'suggestions', 'aria-labelledby': 'suggestions-title' },
    el('h3', { id: 'suggestions-title', class: 'suggestions-title', text: 'Quer fazer mais alguma coisa?' }),
    el('ul', { class: 'suggestion-grid', role: 'list' }, items));
}
