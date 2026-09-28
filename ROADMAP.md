# Roadmap - Tool Hub

Anotacoes de evolucao do projeto: hub pessoal de ferramentas (PDF, YouTube, video).

## Status atual (Codespaces - 100% funcional)

- [x] Prototipo web em Flask rodando no GitHub Codespaces
- [x] Compactar PDF (pikepdf)
- [x] Mesclar PDFs (pypdf)
- [x] Baixar video/audio do YouTube (yt-dlp + ffmpeg + Deno para n-challenge)
- [x] Converter formatos de video (ffmpeg)
- [x] Cookies do YouTube via cookies.txt (fora do controle de versao)
- [x] Reloader do Flask desativado (use_reloader=False) para nao cortar downloads longos

## Problemas resolvidos (log de troubleshooting)

- Ativacao de venv diferente entre Windows (PowerShell) e Linux (bash/source)
- ExecutionPolicy do PowerShell bloqueando Activate.ps1
- Flask reloader reiniciando o servidor no meio de downloads (ERR_CONNECTION_REFUSED)
- ffmpeg ausente/fora do PATH no Windows
- YouTube bloqueando requisicoes sem cookies ("Sign in to confirm you're not a bot")
- n challenge do YouTube exigindo runtime JS (Deno) para liberar formatos completos
- Netlify e GitHub Pages descartados (sem suporte a processo Python persistente / ffmpeg)
- GitHub Codespaces adotado como ambiente de desenvolvimento/teste (Ubuntu completo na nuvem)

## Proximos passos (curto prazo)

- [ ] Criar `.devcontainer/devcontainer.json` para automatizar setup do Codespaces
      (ffmpeg, Deno, dependencias Python já pre-instaladas ao abrir o Codespace)
- [ ] Adicionar tratamento de erro mais amigavel no front (mensagens traduzidas, sem stacktrace crua)
- [ ] Adicionar barra de progresso real para downloads/conversoes longas (via streaming ou polling)
- [ ] Automatizar atualizacao do yt-dlp (checar versao ao iniciar o app)

## Backlog de novas ferramentas

- [ ] Compactar/converter imagens (JPG, PNG, WEBP)
- [ ] OCR em PDFs/imagens (ex: Tesseract)
- [ ] Extrair audio de video sem precisar converter o video inteiro
- [ ] Editor simples de metadados de PDF/video
- [ ] Download de playlists completas do YouTube (com --download-archive)

## Migracao futura para app desktop (C#/Avalonia)

- [ ] Prototipar telas em Avalonia com FluentAvalonia (tema Fluent moderno)
- [ ] Reaproveitar comandos externos (ffmpeg, yt-dlp) via Process.Start em C#
- [ ] Definir se o app desktop vai chamar os mesmos binarios locais ou reaproveitar
      os endpoints Flask via HTTP (arquitetura hibrida)
- [ ] Empacotar release standalone (sem exigir Python/pip instalado na maquina do usuario)

## Decisoes de arquitetura ja tomadas

- Uso pessoal/interno, sem intencao comercial
- Hospedagem: GitHub Codespaces para desenvolvimento; VPS Ubuntu propria como opcao futura de producao
- Netlify, GitHub Pages e GitHub Actions descartados por nao suportarem processo Python + ffmpeg persistente
- Cookies do YouTube tratados como arquivo sensivel, nunca versionados (.gitignore)
