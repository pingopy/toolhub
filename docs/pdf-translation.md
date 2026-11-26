# Tradução de PDF (#22) — protótipo de reflow

`toolhub/pdf_reflow.py` é um **protótipo** do algoritmo, ainda sem rotas, interface ou NVIDIA.

Regras implementadas: o texto traduzido começa na posição original; imagens mantêm tamanho e X e só descem em Y; espaçamentos originais são preservados; cabeçalho e rodapé ficam fixos; o excesso vai para a página seguinte a partir do topo do corpo.

Limitações conhecidas: colunas, tabelas e gráficos vetoriais não são movidos; só fontes padrão do PDF; falta regra de linhas órfãs/viúvas; fonte parcial embutida cai em Helvetica (a substituição por família com negrito/itálico ainda não existe).

Licenças: a escolha entre bibliotecas permissivas e PyMuPDF (AGPL) segue em aberto. Verificar a licença de pdfminer.six e reportlab antes da primeira entrega.

Testes: `python -m unittest discover -s tests -p test_pdf_reflow.py -v`. Os 4 testes passaram no ambiente de desenvolvimento do assistente; ainda não foram executados na máquina do projeto.
