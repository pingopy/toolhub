# Tool Hub - Prototipo Local

Prototipo web (Flask) para testar as ferramentas antes de migrar para o app desktop em C#/Avalonia.

## Ferramentas incluidas
- Compactar PDF (pikepdf)
- Mesclar PDFs (pypdf)
- Baixar video/audio do YouTube (yt-dlp)
- Converter formato de video (ffmpeg)

## Requisitos
- Python 3.10+
- ffmpeg instalado no sistema (`sudo apt install ffmpeg` no Ubuntu)

## Como rodar

```bash
cd toolhub
python -m venv venv
source venv/bin/activate  # Linux/Mac
pip install -r requirements.txt
python app.py
```

Acesse: http://localhost:5000

## Estrutura
```
toolhub/
  app.py              -> backend Flask com todas as rotas
  templates/index.html -> interface web (front-end unico)
  uploads/            -> arquivos temporarios de upload (limpos automaticamente)
  downloads/          -> arquivos processados prontos para baixar
  requirements.txt
```

## Observacoes
- Este e um prototipo de teste, sem autenticacao, pensado para uso local/interno.
- yt-dlp pode falhar se o YouTube mudar a API; mantenha o pacote atualizado (`pip install -U yt-dlp`).
- Para converter para MP3 no conversor de video, o ffmpeg extrai apenas o audio.
- Os endpoints usados aqui (`/pdf/compress`, `/pdf/merge`, `/youtube/download`, `/video/convert`) sao os mesmos que podem ser reaproveitados como chamadas HTTP no futuro app C#/Avalonia.
