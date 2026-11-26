# Tradução de PDF (#22)

`toolhub/pdf_overlay.py` é o motor atual. Ele edita a página original: remove os blocos de texto e escreve a tradução na mesma posição, com a mesma fonte, tamanho e cor. Desenhos, fundos, bordas e imagens permanecem intactos. Ainda não há rotas, interface ou NVIDIA.

`toolhub/pdf_reflow.py` é o protótipo anterior, que reconstruía a página do zero e perdia cores e tabelas. Foi mantido só como referência do algoritmo de reflow e deve ser removido ou reescrito sobre o novo motor.

Limitações conhecidas: sem movimento de blocos e desenhos quando o texto cresce, sem continuação na página seguinte neste modo, sem regra para texto mais largo que a coluna, só fontes padrão do PDF, sem OCR e sem colunas.

Licenças: verificar pdfminer.six, reportlab e pypdf antes da primeira entrega; a escolha em relação ao PyMuPDF (AGPL) segue em aberto.

Testes: `python -m unittest discover -s tests -v`. Os testes passaram no ambiente do assistente; ainda não foram executados na máquina do projeto.
