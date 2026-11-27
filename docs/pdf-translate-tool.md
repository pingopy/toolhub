# Ferramenta "Traduzir PDF" (#22)

Fluxo: o front envia o PDF para `POST /pdf/translate` com `file`, `source`, `target` e, opcionalmente, `output_name`. A rota valida os idiomas, salva o arquivo e cria um job; o front acompanha em `/api/jobs/<id>` (como nas outras ferramentas) e baixa o resultado.

## Configuração

- `NVIDIA_API_KEY`: chave da API da NVIDIA. Em desenvolvimento, copie `.env.example` para `.env` e preencha; o `app.py` carrega o arquivo com `python-dotenv`. Em produção, defina a variável no ambiente do servidor (o que já estiver no ambiente tem prioridade sobre o `.env`). O `.env` está no `.gitignore`: nunca commite a chave. Sem ela, o job termina com "A tradução não está configurada neste servidor.".
- Limites em `toolhub/config.py`: `MAX_TRANSLATE_PAGES` (50) e `MAX_TRANSLATE_BYTES` (50 MB).

## Comportamento

- Só roda uma tradução por vez no servidor, porque a chave gratuita tem limite de requisições por minuto. As outras ficam em "Aguardando a vez".
- O progresso mostra as etapas: leitura, espera, tradução (páginas com texto) e montagem do PDF.
- PDFs protegidos por senha, sem texto selecionável (digitalizados) ou acima dos limites recebem uma mensagem clara. OCR não é suportado.
- O resultado inclui uma observação: idiomas, aviso de que a tradução é automática e, se for o caso, páginas adicionadas e páginas sem reposicionamento.
- A interface avisa que o texto do PDF é enviado à API gratuita da NVIDIA.

## Fontes por idioma de destino

O motor de layout usa as 14 fontes padrão do PDF, que só têm as letras do Latin-1. Para os outros idiomas, `toolhub/pdf_fonts.py` escolhe a fonte pelo idioma de destino:

- **Latin-1** (inglês, português, espanhol, francês, alemão, italiano, holandês, dinamarquês, norueguês, sueco, finlandês, estoniano, indonésio): fontes padrão, sem mudança.
- **Letras latinas estendidas, cirílico e grego** (tcheco, polonês, húngaro, romeno, turco, lituano, letão, esloveno, croata, eslovaco, vietnamita, russo, ucraniano, búlgaro, grego): fonte TrueType embutida no PDF. O servidor procura nesta ordem a pasta definida em `TOOLHUB_FONT_DIR`, a pasta `fonts/` do projeto e as fontes do sistema (DejaVu Sans, Liberation Sans ou Arial). Só o arquivo normal é obrigatório; negrito e itálico que faltarem usam o mais próximo. No Linux, instale `fonts-dejavu-core`. Sem nenhuma dessas fontes, o job avisa antes de chamar a NVIDIA.
- **Japonês, chinês e coreano**: fontes CID do ReportLab (`HeiseiKakuGo-W5`, `STSong-Light`, `MSung-Light`, `HYGothic-Medium`). Elas não vão embutidas: o leitor de PDF usa uma fonte asiática do aparelho. Chrome, Edge e Adobe Reader mostram normalmente; se aparecerem quadrados, o leitor não tem fonte asiática. Negrito e itálico são perdidos, e o texto quebra por caractere.
- **Árabe, hindi e tailandês**: não suportados como destino (precisam de formas contextuais e, no árabe, escrita da direita para a esquerda). Seguem aceitos como idioma de origem.

## Idiomas

A lista de códigos fica em `toolhub/nvidia_translate.py` (`LANGUAGES`). Os nomes em português estão em `LANGUAGE_NAMES` (`translate_service.py`) e em `static/js/tools.js`. Os três lugares precisam ter os mesmos códigos; um teste confere o do servidor.

## Testes

- `tests/test_translate_service.py`: serviço com tradutor e motor simulados.
- `tests/test_pdf_translate_route.py`: rota e job com Flask, também simulados.
- `tests/test_pdf_fonts.py`: escolha de fonte, quebra de linha asiática e PDFs reais em polonês, russo e japonês.

Nenhum teste chama a NVIDIA de verdade.
