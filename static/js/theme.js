import { THEME_KEY } from './config.js';
import { $, icon, refreshIcons } from './utils.js';

function syncThemeIcon(themeBtn) {
  const dark = document.documentElement.getAttribute('data-theme') === 'dark';
  themeBtn.replaceChildren(icon(dark ? 'sun' : 'moon'));
  themeBtn.setAttribute('aria-label', dark ? 'Mudar para tema claro' : 'Mudar para tema escuro');
  refreshIcons();
}

export function initTheme() {
  const themeBtn = $('#theme-toggle');
  themeBtn.addEventListener('click', () => {
    const next = document.documentElement.getAttribute('data-theme') === 'dark' ? 'light' : 'dark';
    document.documentElement.setAttribute('data-theme', next);
    try { localStorage.setItem(THEME_KEY, next); } catch { /* ignore */ }
    syncThemeIcon(themeBtn);
  });
  syncThemeIcon(themeBtn);
}
