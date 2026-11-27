# Tradução de PDF (#22)

## Módulos

- `toolhub/pdf_layout.py`: motor principal. Edita a página original, traduz os blocos de texto e faz o reflow: o que está abaixo de um texto que cresce desce junto (X e tamanho preservados), fundos de linha se esticam, o excesso continua em novas páginas, e cabeçalho e rodapé se repetem com a numeração ajustada.
- `toolhub/pdf_overlay.py`: troca o texto no lugar, sem reflow. Fornece as funções de fonte e cor usadas pelo motor.
- `toolhub/pdf_fonts.py`: escolhe a fonte pelo idioma de destino e quebra linhas de texto asiático.

O cliente da NVIDIA está em `docs/nvidia-translation.md`. A rota, o serviço, a interface e as fontes por idioma estão em `docs/pdf-translate-tool.md`.

## Regras implementadas

- Cabeçalho e rodapé são detectados por faixa de posição (6% no topo e 7% embaixo) e fundos do tamanho da página ficam fixos.
- Texto mais largo que a coluna primeiro reduz a fonte (até 80%) e depois quebra em mais linhas, respeitando vizinhos da mesma linha e o cartão que contém o texto.
- Colunas (dois parágrafos lado a lado) deslocam-se de forma independente.
- Números de página no formato "n de N" ou isolados são renumerados.
- Páginas com operadores não suportados (por exemplo transparência) usam o modo "no lugar", sem reflow.

## Limitações conhecidas

- Recursos de imagens que mudam de página ainda não são copiados entre páginas; imagens foram tratadas só no formato simples `q cm Do Q`.
- Linhas esticadas usam escala vertical, então a espessura da borda varia um pouco.
- Formas que cruzam o limite da página não são partidas.
- Cada bloco usa o estilo da primeira letra (negrito, itálico) e a fonte original só é mantida nos idiomas do Latin-1; os outros usam a fonte escolhida em `pdf_fonts.py`.
- Sem OCR: PDFs digitalizados são recusados com uma mensagem clara.

## Testes

`python -m unittest discover -s tests -v`. Os testes passam na máquina do projeto.

## Licenças

Verificadas em 27/11/2026 nas páginas dos pacotes (PyPI) e dos projetos. Isto é um levantamento técnico, não um parecer jurídico.

| Componente | Licença | Observação |
| --- | --- | --- |
| python-dotenv | BSD-3-Clause | Uso livre, inclusive em projeto público. |
| pdfminer.six | MIT | Uso livre; manter o aviso de copyright ao redistribuir o código. |
| reportlab | BSD | Versão de código aberto; a versão comercial (ReportLab Plus) não é usada. |
| pypdf | BSD-3-Clause | Uso livre. |
| pikepdf | MPL-2.0 | Já estava nas dependências. Permite uso em projeto aberto ou fechado; só exige publicar modificações feitas no próprio pikepdf. |
| DejaVu Sans | Licença Bitstream Vera (estilo MIT) | Permite usar, copiar e distribuir. Ao distribuir os arquivos de fonte, mantenha o aviso de copyright; a fonte não pode ser vendida isolada. É a fonte recomendada no servidor (`fonts-dejavu-core` no Linux). |
| Arial (Windows) | Proprietária (Microsoft/Monotype) | O projeto não distribui o arquivo. Só é usada se estiver instalada na máquina e, nesse caso, um subconjunto vai embutido nos PDFs gerados, conforme a permissão de incorporação da própria fonte. Em servidor público, prefira a DejaVu. |
| Liberation Sans | Não verificada | Está na lista de busca, mas a licença ainda não foi conferida. |
| Fontes CID asiáticas (ReportLab) | Sem arquivo distribuído | Japonês, chinês e coreano não embutem fonte; o leitor de PDF usa a dele. |

O PyMuPDF (AGPL) não está nas dependências e o código não o usa. A decisão só volta a ser necessária se ele for adotado no futuro.
