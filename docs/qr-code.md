# Gerar QR Code

Relacionado à issue #17.

## Execução
Na branch feature/17-gerar-qr-code, instale as dependências com `python -m pip install -r requirements.txt` e reinicie `python app.py`. Abra Gerar QR Code no catálogo.

A ferramenta aceita texto ou link, gera PNG ou SVG e permite nome opcional. A geração é feita no servidor, sem visitar o link ou consultar um provedor externo. O arquivo segue o TTL dos downloads.

## API
POST /qr/generate com JSON: text, format (png ou svg), output_name (opcional). Retorna job_id; acompanhe em /api/jobs/<id>. O conteúdo é limitado a 2300 bytes UTF-8.

## Teste manual pendente
- Gerar um link em PNG, visualizar, baixar e ler com câmera de celular.
- Repetir em SVG.
- Gerar texto com acentos e conferir o texto lido.
- Verificar histórico, busca e filtros.
- Confirmar erro com texto vazio, formato inválido e mais de 2300 bytes.
- Conferir teclado, fechamento por Escape e uso no celular.
- Confirmar que PDF e demais ferramentas continuam abrindo.

Não foram executados testes de leitura ou de interface pelo assistente. QR Codes dinâmicos, rastreamento e personalização artística não fazem parte desta etapa.
