import { TOOL_BY_ID } from './tools.js';
import { el, ext, icon } from './utils.js';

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

// Ferramentas que aceitam o resultado de um job como entrada (sem novo upload).
export const JOB_INPUT_TOOLS = new Set([
  'image-compress', 'image-convert',
  'pdf-compress', 'pdf-merge',
  'video-convert', 'video-audio',
]);

export function renderSuggestions(tool, job, onPick) {
  const resultExt = ext(job.filename || '');
  const tools = (SUGGESTIONS[tool.id] || [])
    .map((id) => TOOL_BY_ID[id])
    .filter((t) => t && t.category === tool.category && (t.input !== 'file' || t.exts.includes(resultExt)));
  if (!tools.length) return null;

  const source = {
    jobId: job.id,
    name: job.title || job.filename,
    size: job.size_after,
    url: job.download_url,
  };

  const items = tools.map((t) => el('li', {},
    el('button', { type: 'button', class: 'suggestion-btn', onclick: () => onPick(t, JOB_INPUT_TOOLS.has(t.id) ? source : null) },
      icon(t.icon),
      el('span', { text: t.title }))));

  return el('section', { class: 'suggestions', 'aria-labelledby': 'suggestions-title' },
    el('h3', { id: 'suggestions-title', class: 'suggestions-title', text: 'Continuar com este arquivo' }),
    el('ul', { class: 'suggestion-grid', role: 'list' }, items));
}
