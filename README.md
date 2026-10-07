# Tool Hub - Prototipo Local

Prototipo web (Flask) para testar as ferramentas antes de migrar para o app desktop em C#/Avalonia.

## Ferramentas incluidas
- Compactar PDF (pikepdf)
- Mesclar PDFs (pypdf)
- Baixar video/audio do YouTube (yt-dlp)
- Converter formato de video (ffmpeg)
- Extrair audio de video em MP3 (ffmpeg)
- Compactar e converter imagens (Pillow)

## Requisitos
- Python 3.10+
- ffmpeg instalado no sistema (`sudo apt install ffmpeg` no Ubuntu/Codespaces)
- Deno instalado (necessario para o yt-dlp resolver o "n challenge" do YouTube e liberar todos os formatos)
- Um arquivo `cookies.txt` na raiz do projeto (veja secao abaixo) - sem ele, o download do YouTube falha com "Sign in to confirm you're not a bot"

## Como rodar (Linux / GitHub Codespaces) - recomendado

```bash
sudo apt update && sudo apt install ffmpeg -y
curl -fsSL https://deno.land/install.sh | sh -s -- -y
source ~/.bashrc

cd toolhub
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
pip install -U "yt-dlp[default]"
python app.py
```

No Codespaces, a porta 5000 e detectada automaticamente e aparece na aba **PORTS** para abrir no navegador. Localmente, acesse: http://localhost:5000

## Como rodar (Windows / PowerShell)

Os comandos de ativacao do venv e instalacao do ffmpeg/deno sao diferentes no Windows. Recomendado usar o GitHub Codespaces para evitar esses problemas, mas se preferir rodar local:

```powershell
python -m venv venv
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
.\venv\Scripts\Activate.ps1
pip install -r requirements.txt
pip install -U "yt-dlp[default]"
python app.py
```

Instale o ffmpeg via `winget install Gyan.FFmpeg` e o Deno via `winget install --id=DenoLand.Deno`, depois abra um novo terminal para o PATH atualizar.

## Cookies do YouTube (obrigatorio para downloads)

O YouTube bloqueia downloads sem cookies de sessao valida ("Sign in to confirm you're not a bot"). Para resolver:

1. Instale a extensao **Get cookies.txt LOCALLY** no Chrome/Edge (ou equivalente no Firefox).
2. Faca login no YouTube normalmente no navegador.
3. Clique na extensao e exporte os cookies como `cookies.txt`.
4. Coloque o arquivo `cookies.txt` na raiz da pasta `toolhub/` (mesmo nivel do `app.py`).

**Importante:** o `cookies.txt` contem dados de sessao da sua conta e nunca deve ser commitado no Git - ele ja esta listado no `.gitignore` do projeto. Se o arquivo expirar ou o YouTube voltar a bloquear, basta repetir os passos acima para gerar um novo.

## Estrutura
```
toolhub/
  app.py                  -> ponto de entrada: so cria o app (create_app) e inicia o servidor
  toolhub/                -> back-end Flask em camadas
    __init__.py           -> create_app(): configuracao e registro dos blueprints
    config.py             -> caminhos, limites, formatos e TTL
    errors.py             -> UserError e mensagens amigaveis (sem Flask)
    responses.py          -> respostas de erro HTTP e tratamento de upload
    storage.py            -> upload, limpeza por TTL e URL de download
    jobs.py               -> criacao, atualizacao, execucao e consulta de jobs
    routes/               -> um Blueprint por area: pages, api, pdf, image, video, youtube
    services/             -> processamento (pdf, image, video, youtube), sem importar Flask
  templates/index.html    -> pagina unica da interface
  static/css/style.css    -> estilos
  static/js/              -> front-end em modulos ES (carregados por main.js)
    main.js               -> inicializacao
    config.js             -> constantes (TTL, limite de upload, chaves do storage)
    tools.js              -> catalogo de categorias e ferramentas
    catalog.js            -> filtros, busca e cards
    dialog.js             -> formulario da ferramenta, upload, execucao e resultado
    api.js                -> chamadas ao servidor (upload, JSON e acompanhamento de jobs)
    errors.js             -> AppError e mensagens amigaveis
    progress.js           -> barra de progresso
    history.js            -> historico de recentes
    theme.js              -> tema claro/escuro
    utils.js              -> helpers de DOM e formatacao
  uploads/                -> arquivos temporarios de upload (limpos automaticamente)
  downloads/              -> arquivos processados prontos para baixar
  cookies.txt             -> cookies do YouTube (NAO versionar, ver secao acima)
  requirements.txt
  .gitignore
  ROADMAP.md              -> historico de decisoes e proximos passos
```

### Camadas
| Camada | Responsabilidade |
|---|---|
| `routes/` | Validar a requisicao, criar o job e devolver `job_id` |
| `services/` | Processar o arquivo, sem importar nada do Flask |
| `jobs.py`, `storage.py`, `errors.py`, `config.py` | Jobs, arquivos, erros e constantes |

O contrato entre front e back nao muda: `POST` da ferramenta devolve `job_id`, e `GET /api/jobs/<id>` devolve `status`, `stage`, `progress`, `detail`, `download_url`, `size_before`, `size_after`, `title` e `filename`.

## Observacoes
- Este e um prototipo de teste, sem autenticacao, pensado para uso local/interno.
- yt-dlp pode falhar se o YouTube mudar a API; mantenha o pacote atualizado (`pip install -U "yt-dlp[default]"`).
- O reloader do Flask fica desativado (`use_reloader=False`) para evitar que o servidor reinicie sozinho durante downloads/conversoes longas.
- Para converter para MP3 no conversor de video, o ffmpeg extrai apenas o audio.
- O front-end usa modulos ES (`<script type="module">`); ao atualizar o JS, force o recarregamento do navegador (`Ctrl+Shift+R`) para evitar cache antigo.
- Os endpoints usados aqui (`/pdf/compress`, `/pdf/merge`, `/youtube/download`, `/video/convert`, `/image/convert`) sao os mesmos que podem ser reaproveitados como chamadas HTTP no futuro app C#/Avalonia (migracao pausada, ver ROADMAP.md).
