"""Erros do domínio e tradução para mensagens amigáveis (sem dependência do Flask)."""


class UserError(Exception):
    """Erro com mensagem segura para exibir ao usuario final."""


def friendly_error(exc):
    if isinstance(exc, UserError):
        return str(exc)

    name = type(exc).__name__
    msg = str(exc).lower()

    if name == "PasswordError" or "password" in msg:
        return "O PDF está protegido por senha. Remova a senha e tente novamente."
    if name in ("PdfError", "PdfReadError", "PdfStreamError") or "pdf" in msg and "invalid" in msg:
        return "O arquivo PDF parece estar corrompido ou não é um PDF válido."
    if name == "UnidentifiedImageError":
        return "Não foi possível ler essa imagem. Verifique se o arquivo não está corrompido."
    if isinstance(exc, FileNotFoundError) and ("ffmpeg" in msg or "ffprobe" in msg):
        return "O ffmpeg não está instalado no servidor."

    if "sign in to confirm" in msg or "not a bot" in msg:
        return "O YouTube pediu verificação. Atualize o cookies.txt e tente novamente."
    if "private video" in msg:
        return "Este vídeo é privado e não pode ser baixado."
    if "video unavailable" in msg or "has been removed" in msg:
        return "Este vídeo não está disponível."
    if "unsupported url" in msg:
        return "Esse link não é suportado."
    if "429" in msg or "too many requests" in msg:
        return "Muitas requisições ao YouTube. Aguarde alguns minutos e tente de novo."
    if "ffmpeg" in msg:
        return "Falha ao processar a mídia. O ffmpeg não está disponível ou o arquivo é incompatível."
    if "timed out" in msg or "network" in msg or "connection" in msg or "unable to download" in msg:
        return "Falha de conexão durante o download. Tente novamente em instantes."

    return "Algo deu errado ao processar o arquivo. Tente novamente."
