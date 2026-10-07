import { el } from './utils.js';

export function progressUI(box) {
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
