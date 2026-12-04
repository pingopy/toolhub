# ToolHub

Aplicação web local desenvolvida em **Python (Flask)** que centraliza utilitários de produtividade para manipulação de PDFs, download de mídia e conversão de vídeos em uma interface simples e direta.

> **Status:** Protótipo funcional pensado para uso local, servindo também como base de endpoints HTTP para uma futura versão desktop em C#/Avalonia.

## Funcionalidades

- **Compactar PDF** (`pikepdf`): reduz o tamanho de arquivos PDF localmente.
- **Mesclar PDFs** (`pypdf`): une múltiplos arquivos PDF em um único documento.
- **Download do YouTube** (`yt-dlp`): baixa vídeo ou áudio diretamente pelo navegador.
- **Conversor de vídeo** (`ffmpeg`): converte formatos de vídeo ou extrai apenas o áudio em MP3.

## Stack e dependências

- **Backend:** Python 3.10+, Flask
- **Processamento:** `pikepdf`, `pypdf`, `yt-dlp`, `ffmpeg`
- **Runtime auxiliar:** Deno (necessário para o `yt-dlp` resolver o *n challenge* do YouTube e liberar todos os formatos)
- **Frontend:** HTML, CSS e JavaScript (`templates/` e `static/`)

## Como rodar localmente

### Linux / GitHub Codespaces (recomendado)

```bash
sudo apt update && sudo apt install ffmpeg -y
curl -fsSL https://deno.land/install.sh | sh -s -- -y
source ~/.bashrc

git clone https://github.com/pingopy/toolhub.git
cd toolhub
python3 -m venv venv
source venv/bin/activate
pip install -r requirements.txt
pip install -U "yt-dlp[default]"
python app.py
```

Acesse `http://localhost:5000` (no GitHub Codespaces, a porta `5000` é detectada automaticamente na aba **PORTS**).

### Windows (PowerShell)

Instale o FFmpeg e o Deno primeiro e reabra o terminal para atualizar o `PATH`:

```powershell
winget install Gyan.FFmpeg
winget install --id=DenoLand.Deno
```

Em seguida, configure o ambiente virtual e execute a aplicação:

```powershell
git clone https://github.com/pingopy/toolhub.git
cd toolhub
python -m venv venv
Set-ExecutionPolicy -Scope Process -ExecutionPolicy Bypass
.\venv\Scripts\Activate.ps1
pip install -r requirements.txt
pip install -U "yt-dlp[default]"
python app.py
```

## Configuração de cookies do YouTube

O YouTube pode bloquear downloads sem uma sessão autenticada (`Sign in to confirm you're not a bot`). Para habilitar os downloads:

1. Instale a extensão **Get cookies.txt LOCALLY** no navegador.
2. Faça login normalmente no YouTube.
3. Exporte os cookies como `cookies.txt`.
4. Salve o arquivo `cookies.txt` na raiz do projeto (ao lado de `app.py`).

**Segurança:** o arquivo `cookies.txt` contém dados da sua sessão e nunca deve ser versionado — ele já está ignorado no `.gitignore`. Caso expire, basta exportar um novo arquivo.

## Estrutura do projeto

```text
toolhub/
├── app.py               # Backend Flask e rotas da aplicação
├── templates/           # Interface web (HTML)
├── static/              # Estilos e scripts do frontend
├── requirements.txt     # Dependências Python
├── .gitignore           # Ignora venv, cookies.txt e arquivos temporários
└── README.md
```

## Endpoints principais

- `POST /pdf/compress` — compactação de arquivos PDF
- `POST /pdf/merge` — junção de múltiplos PDFs
- `POST /youtube/download` — download de vídeo/áudio via `yt-dlp`
- `POST /video/convert` — conversão de vídeo/áudio via `ffmpeg`

## Notas técnicas

- Pensado para execução local/interna, sem camada de autenticação.
- O reloader do Flask é mantido desativado (`use_reloader=False`) para evitar reinicializações durante downloads ou conversões longas.
- Caso o download do YouTube falhe por mudanças na plataforma, atualize o pacote com `pip install -U "yt-dlp[default]"`.
