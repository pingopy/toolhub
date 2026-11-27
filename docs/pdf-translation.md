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

- `python-dotenv`: BSD-3-Clause (verificado).
- Ainda a verificar antes da primeira entrega: pdfminer.six, reportlab e pypdf, além das fontes usadas no servidor (DejaVu Sans, Liberation Sans).
- A decisão sobre PyMuPDF (AGPL) segue em aberto.
