# Correção do timeout de vídeo — issue #2

O timeout deixa de depender de novas linhas do ffmpeg. Um watchdog independente encerra o subprocesso ao atingir CONVERT_TIMEOUT_SECONDS, inclusive quando stdout fica silencioso ou fecha antes do processo terminar. O processo é aguardado e stdout é fechado antes do retorno.

A mensagem permanece: A conversão demorou demais e foi cancelada.

O timeout remove entrada e saída parcial. A limpeza de saídas para todas as demais falhas de vídeo e YouTube será tratada na issue #4.

## Testes
Com as dependências instaladas e na raiz do repositório:

    python -m unittest discover -s tests -p test_video_timeout.py -v

Os testes usam o próprio Python como subprocesso, sem depender de ffmpeg ou de sleep do sistema operacional. Cobrem processo silencioso, stdout fechado, progresso normal, saída com erro e limpeza no timeout.

Validar também uma conversão real para MP4 e extração para MP3, conferindo progresso e download. O teste de limpeza usa simulação do timeout; os testes de watchdog usam subprocessos reais.

Os testes foram adicionados para execução no ambiente do projeto; ainda não foram executados pelo assistente.
