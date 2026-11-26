# Tradução com a NVIDIA (#22)

`toolhub/nvidia_translate.py` chama o modelo `nvidia/riva-translate-4b-instruct-v2` pela API compatível com OpenAI (`https://integrate.api.nvidia.com/v1/chat/completions`). A chave vem da variável de ambiente `NVIDIA_API_KEY` e nunca deve ser commitada.

**Aviso de uso**: o ToolHub usa a API gratuita da NVIDIA. Ela é voltada a testes e prototipagem, tem limite de requisições (cerca de 40 por minuto por chave, valor não publicado pela NVIDIA) e está sujeita aos termos dela, inclusive sobre o tratamento dos textos enviados. Essa informação deve ficar visível para quem usa a ferramenta.

## Como funciona

- Um lote por página: os blocos de texto de uma página vão numerados como `[[1]] texto` em uma só chamada. Se a resposta perder algum marcador ou for cortada (`finish_reason = length`), o lote é dividido ao meio até funcionar.
- Pares sem inglês passam pelo inglês: origem → en → destino. O par vai na mensagem de sistema, por exemplo `pt-br-en`.
- Textos sem letras (números, códigos) não são enviados, e textos repetidos são traduzidos uma vez.
- Repetição com espera para 429 e 5xx, respeitando `Retry-After`; chamadas espaçadas (30 por minuto por padrão).
- Limites: 2.000 caracteres por chamada, 40 blocos por chamada e 150.000 caracteres por documento.
- `max_tokens` limita só a saída (padrão da API: 512; máximo: 4096). O módulo usa até 4096; entrada e saída juntas precisam caber no contexto de 8K tokens.
- Os tokens usados (`usage`) ficam em `prompt_tokens` e `completion_tokens` do tradutor.

## Teste em tempo real

```powershell
$env:NVIDIA_API_KEY = "sua-chave"
python -c "from toolhub.nvidia_translate import NvidiaTranslator as T; t=T('en','pt-br'); t.prepare(['Hello world','Second block','Third block']); print([t(x) for x in ['Hello world','Second block','Third block']], t.requests, t.truncated, t.prompt_tokens, t.completion_tokens)"
```

Com o formato em lote funcionando, `requests` deve ser 1 e as três traduções devem estar corretas. Se `requests` for maior, o modelo não preservou os marcadores `[[n]]` e o formato precisa de ajuste.

## Testes automáticos

`python -m unittest discover -s tests -v`. Usam uma API simulada e não chamam a NVIDIA.
