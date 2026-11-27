# Personalizar QR Code (#24)

O QR Code continua sendo gerado como antes. Depois de pronto, o botão **Deseja personalizar?** abre um popup retangular: as opções ficam à esquerda e a pré-visualização em tempo real, à direita. O botão **Baixar** do popup salva exatamente a imagem mostrada; o QR Code original continua disponível na tela anterior. No celular, a pré-visualização fica fixa no topo e as opções rolam por baixo.

## Opções

| Opção | PNG | SVG |
| --- | --- | --- |
| Formato dos pontos (quadrado, arredondado, círculo, quadrados com espaço, barras verticais e horizontais) | todas | quadrado, círculo e quadrados com espaço |
| Cor do QR Code e do fundo, com combinações prontas | sim | sim |
| Tamanho (pequeno, médio, grande, extra grande) | sim | sim |
| Degradê (horizontal, vertical, radial, quadrado) | sim | não |
| Logo no centro (PNG, JPG ou WEBP, até 500 KB) | sim | não |
| Moldura com texto (até 40 caracteres) | sim | não |

## Regras de leitura

- O QR Code precisa ser mais escuro que o fundo. Cores claras sobre fundo escuro são bloqueadas.
- Contraste abaixo de 3:1 é bloqueado; abaixo de 4,5:1 a tela mostra um aviso.
- Com logo, a correção de erro sobe para o nível H e o limite de texto cai para cerca de 1.270 bytes.
- O servidor valida todas as opções; a tela só repete as regras de cor para dar retorno imediato.
- O texto digitado fica na memória do navegador enquanto o popup está aberto. O logo vai dentro da requisição e não é gravado em disco.

## Pré-visualização em tempo real

A cada mudança, a tela espera 250 ms e chama `POST /qr/preview` com o mesmo corpo de `/qr/generate`. A resposta é a imagem (PNG ou SVG) com `Cache-Control: no-store`: não cria job nem grava arquivo. Pedidos antigos são cancelados quando você muda outra opção, e o botão de baixar fica desativado enquanto a imagem é atualizada. O arquivo baixado pelo popup não entra na lista de recentes, porque não é gravado no servidor.

## API

`POST /qr/generate` (cria o arquivo para download) e `POST /qr/preview` (devolve a imagem na hora) aceitam o campo opcional `style`:

```json
{
  "text": "https://exemplo.com",
  "format": "png",
  "style": {
    "shape": "rounded",
    "fg": "#0b3d91",
    "bg": "#ffffff",
    "size": "large",
    "gradient": "radial",
    "fg2": "#0e7490",
    "logo": "data:image/png;base64,...",
    "frame_text": "Escaneie para abrir"
  }
}
```

Sem `style`, o resultado é idêntico ao QR Code simples de antes. Em `/qr/generate`, avisos de contraste e de logo voltam no campo `note` do job.

## Testes

`tests/test_qr_style.py`, `tests/test_qr_service.py`, `tests/test_qr_route.py` e `tests/test_qr_preview.py`. Eles conferem a posição de cada módulo da imagem contra a matriz do QR Code e que a pré-visualização é idêntica ao arquivo gerado, mas **não substituem a leitura com o celular**: teste cada forma e degradê com a câmera e com um segundo aplicativo antes de publicar.
