# Tradução com a NVIDIA (#22)

`toolhub/nvidia_translate.py` chama o modelo `nvidia/riva-translate-4b-instruct-v2` pela API compatível com OpenAI (`https://integrate.api.nvidia.com/v1/chat/completions`). A chave vem da variável de ambiente `NVIDIA_API_KEY` e nunca deve ser commitada.

**Aviso de uso**: o ToolHub usa a API gratuita da NVIDIA. Ela é voltada a testes e prototipagem, tem limite de requisições (cerca de 40 por minuto por chave, valor não publicado pela NVIDIA) e está sujeita aos termos dela, inclusive sobre o tratamento dos textos enviados. Essa informação deve ficar visível para quem usa a ferramenta.

## Como funciona

- Um lote por página: os blocos de uma página vão em uma só chamada, cada um dentro de uma tag numerada, como `<1>texto</1>`. Se a resposta perder alguma tag ou for cortada (`finish_reason = length`), o lote é dividido ao meio até funcionar.
- Páginas em paralelo: `prepare_pages` envia uma chamada por página, com 4 chamadas simultâneas por padrão (`workers`). Um limitador de ritmo compartilhado entre as chamadas respeita o limite por minuto (30 por padrão, em fatias de 2 s). Texto repetido em várias páginas, como cabeçalho e rodapé, é enviado só na primeira. Se uma página falhar, as demais são canceladas e o erro é propagado. `translate_document` aceita `progress(feitas, total)` para a interface.
- Pares sem inglês passam pelo inglês: origem → en → destino. O par vai na mensagem de sistema, por exemplo `pt-br-en`.
- Textos sem letras (números, códigos) não são enviados, e textos repetidos são traduzidos uma vez.
- Repetição com espera para 429 e 5xx, respeitando `Retry-After`.
- Limites: 2.000 caracteres por chamada, 40 blocos por chamada e 150.000 caracteres por documento.
- `max_tokens` limita só a saída (padrão da API: 512; máximo: 4096). O módulo usa até 4096; entrada e saída juntas precisam caber no contexto de 8K tokens.
- Os tokens usados (`usage`) ficam em `prompt_tokens` e `completion_tokens` do tradutor.

## Resultados do teste em tempo real

Formato do lote: com 3 blocos curtos, o modelo devolveu todos os blocos só no formato de tags `<n>`. Com marcadores `[[n]]`, linhas simples e numeração `n.`, devolveu apenas o primeiro bloco.

PDF de 5 páginas (`sample-custom-5p-cubbbix.pdf`, en → pt-br), em sequência: 5 requisições, nenhuma cortada, 933 tokens de entrada e 1.067 de saída, 2.085 caracteres. Tempo total de 74,2 s, dos quais 71,2 s de espera da NVIDIA. Cada chamada levou de 12,9 s a 18,0 s (6 blocos: cerca de 13 s; 23 blocos: 18 s), ou seja, a latência fixa por chamada domina o tempo. Por isso as páginas vão em paralelo.

Ainda não foi testado com páginas reais maiores (dezenas de blocos), textos com `<`, `>` ou `&`, pares sem inglês, e o ganho de tempo do paralelo.

## Teste manual

```powershell
$env:NVIDIA_API_KEY = "sua-chave"
python teste_traducao.py caminho\do\arquivo.pdf saida-pt.pdf en pt-br
```

O script de teste não faz parte do repositório. Ele deve imprimir tempo total, requisições, tokens e ajustes.

## Testes automáticos

`python -m unittest discover -s tests -v`. Usam uma API simulada e não chamam a NVIDIA.
