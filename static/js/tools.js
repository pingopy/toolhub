export const CATEGORIES = [
  { id: 'all', label: 'Todas', icon: 'layout-grid', note: '' },
  { id: 'pdf', label: 'PDF', icon: 'file-text', note: 'Organize e reduza documentos.' },
  { id: 'video', label: 'Vídeo', icon: 'clapperboard', note: 'Baixe, converta e extraia áudio.' },
  { id: 'image', label: 'Imagem', icon: 'image', note: 'Otimize para web ou troque o formato.' },
];

export const INPUTS = [
  { id: 'any', label: 'Qualquer entrada' },
  { id: 'file', label: 'Arquivo' },
  { id: 'link', label: 'Link' },
];

const VIDEO_EXTS = ['mp4', 'mkv', 'avi', 'mov', 'webm', 'flv', 'wmv', 'm4v', 'mpg', 'mpeg', '3gp'];
const IMAGE_EXTS = ['jpg', 'jpeg', 'png', 'webp'];

// Mesmos códigos de toolhub/nvidia_translate.py (LANGUAGES); nomes em toolhub/services/translate_service.py.
const TRANSLATE_LANGUAGES = [
  ['en', 'Inglês'], ['cs', 'Tcheco'], ['da', 'Dinamarquês'], ['de', 'Alemão'], ['el', 'Grego'],
  ['es-es', 'Espanhol (Espanha)'], ['es-us', 'Espanhol (América Latina)'], ['fi', 'Finlandês'],
  ['fr', 'Francês'], ['hu', 'Húngaro'], ['it', 'Italiano'], ['lt', 'Lituano'], ['lv', 'Letão'],
  ['nl', 'Holandês'], ['no', 'Norueguês'], ['pl', 'Polonês'], ['pt-pt', 'Português (Portugal)'],
  ['pt-br', 'Português (Brasil)'], ['ro', 'Romeno'], ['ru', 'Russo'], ['sk', 'Eslovaco'],
  ['sv', 'Sueco'], ['zh-cn', 'Chinês (simplificado)'], ['zh-tw', 'Chinês (tradicional)'],
  ['ja', 'Japonês'], ['hi', 'Hindi'], ['ko', 'Coreano'], ['et', 'Estoniano'], ['sl', 'Esloveno'],
  ['bg', 'Búlgaro'], ['uk', 'Ucraniano'], ['hr', 'Croata'], ['ar', 'Árabe'], ['vi', 'Vietnamita'],
  ['tr', 'Turco'], ['id', 'Indonésio'], ['th', 'Tailandês'],
].sort((a, b) => a[1].localeCompare(b[1], 'pt-BR'));

// Árabe, hindi e tailandês só servem como idioma do PDF: ainda não dá para escrever neles (UNSUPPORTED_TARGETS em toolhub/pdf_fonts.py).
const UNSUPPORTED_TARGETS = ['ar', 'hi', 'th'];
const TRANSLATE_TARGETS = TRANSLATE_LANGUAGES.filter(([code]) => !UNSUPPORTED_TARGETS.includes(code));

const OUTPUT_NAME_FIELD = {
  name: 'output_name', label: 'Nome do arquivo final', type: 'text', value: '',
  placeholder: 'Opcional — sem isso, usa o nome original', maxlength: 100,
  hint: 'Escreva só o nome, sem a extensão. Ela é definida pelo formato.',
  needsFile: true, followFileName: true,
};

export const TOOLS = [
  {
    id: 'pdf-compress', category: 'pdf', input: 'file', icon: 'file-down', probe: 'pdf',
    title: 'Compactar PDF', desc: 'Reduz o peso das imagens e mantém o texto nítido.',
    tags: ['reduzir', 'comprimir', 'tamanho', 'leve'],
    endpoint: '/pdf/compress', fieldName: 'file', exts: ['pdf'], multiple: false,
    dropLabel: 'Arraste um PDF aqui', submit: 'Compactar PDF',
    fields: [
      { name: 'target_ratio', label: 'Tamanho desejado', type: 'pdf-size', value: '40', needsFile: true },
    ],
  },
  {
    id: 'pdf-merge', category: 'pdf', input: 'file', icon: 'files',
    title: 'Mesclar PDFs', desc: 'Junta vários PDFs em um só, na ordem que você escolher.',
    tags: ['unir', 'juntar', 'combinar', 'merge'],
    endpoint: '/pdf/merge', fieldName: 'files', exts: ['pdf'], multiple: true, minFiles: 2,
    dropLabel: 'Arraste 2 ou mais PDFs aqui', fields: [], submit: 'Mesclar PDFs',
  },
  {
    id: 'pdf-translate', category: 'pdf', input: 'file', icon: 'languages', beta: true,
    title: 'Traduzir PDF', desc: 'Traduz o texto do PDF mantendo cores, tabelas e a posição dos elementos.',
    tags: ['traduzir', 'tradução', 'idioma', 'inglês', 'português', 'língua'],
    endpoint: '/pdf/translate', fieldName: 'file', exts: ['pdf'], multiple: false,
    maxBytes: 50 * 1024 * 1024, limitLabel: '50 MB',
    dropLabel: 'Arraste um PDF aqui', submit: 'Traduzir PDF',
    notice: {
      title: 'Antes de começar',
      items: [
        'Funciona com PDFs de texto selecionável. PDFs digitalizados (só imagem) não são aceitos.',
        'Limites: até 50 páginas, 50 MB e cerca de 150 mil caracteres de texto.',
        'Documentos longos podem levar alguns minutos. Só uma tradução roda por vez, então pode haver fila.',
        'O texto do PDF é enviado à API gratuita da NVIDIA, que tem limite de uso. Evite documentos confidenciais.',
        'Árabe, hindi e tailandês ainda não estão disponíveis como idioma de destino.',
        'Ferramenta em teste (BETA): revise o resultado antes de usar.',
      ],
    },
    fields: [
      { name: 'source', label: 'Idioma do PDF', type: 'select', value: 'en', options: TRANSLATE_LANGUAGES },
      { name: 'target', label: 'Traduzir para', type: 'select', value: 'pt-br', options: TRANSLATE_TARGETS },
      { name: 'output_name', label: 'Nome do arquivo final', type: 'text', value: '',
        placeholder: 'Opcional — sem isso, usa o nome original e o idioma', maxlength: 100,
        hint: 'Escreva só o nome, sem a extensão.', needsFile: true },
    ],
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
    id: 'image-compress', category: 'image', input: 'file', icon: 'image-down', probe: 'image',
    title: 'Compactar imagem', desc: 'Diminui o peso da imagem por qualidade ou reduzindo a resolução.',
    tags: ['reduzir', 'comprimir', 'jpg', 'png', 'webp', 'otimizar', 'resolução', '720p', 'hd'],
    endpoint: '/image/convert', fieldName: 'file', exts: IMAGE_EXTS, multiple: false,
    dropLabel: 'Arraste uma imagem aqui', submit: 'Compactar imagem',
    fields: [
      { name: 'format', type: 'hidden', value: 'original' },
      { name: 'mode', label: 'Como reduzir', type: 'select', value: 'quality',
        options: [['quality', 'Por qualidade (%)'], ['resolution', 'Por resolução']] },
      { name: 'quality', label: 'Qualidade', type: 'range', min: 30, max: 100, value: 75, suffix: '%',
        hint: 'Menor qualidade gera arquivos menores. PNG ignora este ajuste.',
        showWhen: { name: 'mode', value: 'quality' } },
      { name: 'target_height', label: 'Resolução', type: 'resolution', value: '',
        showWhen: { name: 'mode', value: 'resolution' } },
      OUTPUT_NAME_FIELD,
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
      OUTPUT_NAME_FIELD,
    ],
  },
];

export const TOOL_BY_ID = Object.fromEntries(TOOLS.map((t) => [t.id, t]));
