export class AppError extends Error {}

const HTTP_MESSAGES = {
  400: 'Não foi possível processar o pedido. Confira os dados e tente novamente.',
  404: 'Recurso não encontrado. Recarregue a página e tente de novo.',
  413: 'O arquivo é grande demais. O limite é de 2 GB.',
  429: 'Muitas tentativas seguidas. Aguarde um instante e tente de novo.',
  500: 'O servidor encontrou um problema. Tente novamente em instantes.',
  502: 'O servidor está indisponível no momento. Tente novamente em instantes.',
  503: 'O servidor está indisponível no momento. Tente novamente em instantes.',
};

export const NETWORK_MESSAGE = 'Não conseguimos falar com o servidor. Verifique sua conexão e tente novamente.';
export const GENERIC_MESSAGE = 'Algo deu errado. Tente novamente.';

export function friendly(err) {
  if (err instanceof AppError) return err.message;
  console.error(err);
  return err instanceof TypeError ? NETWORK_MESSAGE : GENERIC_MESSAGE;
}

export function parseJSON(text) {
  try { return JSON.parse(text); } catch { return null; }
}

export function errorFromResponse(status, data) {
  const known = data && typeof data.error === 'string' ? data.error : null;
  return new AppError(known || HTTP_MESSAGES[status] || GENERIC_MESSAGE);
}
