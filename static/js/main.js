import { initCatalog } from './catalog.js';
import { initDialog } from './dialog.js';
import { renderRecents, saveHistory } from './history.js';
import { initTheme } from './theme.js';
import { initQr } from './qr.js';
import { $, refreshIcons } from './utils.js';

$('#clear-history').addEventListener('click', () => { saveHistory([]); renderRecents(); });
initTheme();
initDialog();
initQr();
initCatalog();
renderRecents();
window.addEventListener('load', refreshIcons);
