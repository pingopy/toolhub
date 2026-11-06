// Categoria organiza o catálogo, mas não restringe compatibilidade.
// A validação definitiva deve ser repetida no servidor.
export function compatibleTools(artifact, tools) {
  const extension = String(artifact?.extension || '').replace(/^\./, '').toLowerCase();
  if (!extension) return [];
  return tools.filter((tool) => tool.input === 'file' &&
    (tool.exts || []).some((value) => value.toLowerCase() === extension));
}
