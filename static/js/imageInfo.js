const TIERS = [
  [2160, 'Ultra HD (4K)'],
  [1440, 'Muito alta (2K)'],
  [1080, 'Alta (Full HD)'],
  [720, 'Boa (HD)'],
  [480, 'Média'],
  [360, 'Baixa'],
];

export function readImageSize(file) {
  return new Promise((resolve, reject) => {
    const url = URL.createObjectURL(file);
    const img = new Image();
    img.onload = () => {
      URL.revokeObjectURL(url);
      resolve({ width: img.naturalWidth, height: img.naturalHeight });
    };
    img.onerror = () => {
      URL.revokeObjectURL(url);
      reject(new Error('Não foi possível ler a imagem.'));
    };
    img.src = url;
  });
}

// A resolução é avaliada pelo lado menor, igual ao back-end (vale para retrato também).
export function resolutionOptions({ width, height }) {
  const short = Math.min(width, height);
  return TIERS.filter(([tier]) => tier < short).map(([tier, name]) => {
    const ratio = tier / short;
    return { height: tier, label: `${name} · ${Math.round(width * ratio)}×${Math.round(height * ratio)}` };
  });
}
