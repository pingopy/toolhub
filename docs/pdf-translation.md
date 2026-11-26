# Tradução de PDF (#22)

## Módulos

- `toolhub/pdf_layout.py`: motor principal. Edita a página original, traduz os blocos de texto e faz o reflow: o que está abaixo de um texto que cresce desce junto (X e tamanho preservados), fundos de linha se esticam, o excesso continua em novas páginas, e cabeçalho e rodapé se repetem com a numeração ajustada.
- `toolhub/pdf_overlay.py`: troca o texto no lugar, sem reflow. Fornece as funções de fonte e cor usadas pelo motor.
- `toolhub/pdf_reflow.py`: protótipo antigo, que reconstruía a página do zero e perdia cores e tabelas. Deve ser removido.

Ainda não há rotas, interface ou NVIDIA.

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
- Só fontes padrão do PDF, e cada bloco usa o estilo da primeira letra.
- Sem OCR; sem fontes embutidas e sem substituição por família.

## Testes

`python -m unittest discover -s tests -v`. Os testes passaram no ambiente do assistente; ainda não foram executados na máquina do projeto.

## Licenças

Verificar pdfminer.six, reportlab e pypdf antes da primeira entrega; a decisão sobre PyMuPDF (AGPL) segue em aberto.
