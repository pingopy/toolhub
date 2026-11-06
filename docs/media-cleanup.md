# Limpeza de arquivos parciais — issue #4

A conversão remove a saída em qualquer exceção, antes de propagar o erro para o gerenciador de jobs. A entrada continua sendo removida no finally. O encerramento do ffmpeg mantém a correção da issue #2.

O YouTube usa um prefixo yt_<uuid completo>_ exclusivo por processamento. Em falhas de download, pós-processamento, fechamento do downloader ou montagem do resultado, remove os arquivos desse prefixo em downloads/. Arquivos de outros jobs não são selecionados. Resultados bem-sucedidos continuam disponíveis até a limpeza por TTL.

A remoção reutiliza remove_quietly e não substitui a exceção original. Assim como a limpeza existente, a remoção é best effort: arquivos bloqueados ou sem permissão podem não ser apagados. Não há garantia de limpeza imediata em encerramento abrupto do servidor.

## Testes automatizados
Na raiz do projeto, com o ambiente virtual ativo:

    python -m unittest discover -s tests -p test_media_cleanup.py -v
    python -m unittest discover -s tests -p test_video_timeout.py -v

O primeiro arquivo contém quatro métodos de teste com subcenários de falha e sucesso. Não usa rede nem ffmpeg. Cobre limpeza de parciais e isolamento entre jobs, falhas de extração, fechamento e metadados, além de preservação de resultados MP4 e MP3. O segundo verifica regressão do timeout. Ainda não executados pelo assistente.

## Validação manual
1. Anote os arquivos existentes em downloads/ e uploads/. Não apague arquivos de outros jobs.
2. Crie um arquivo chamado video-corrompido.mp4 contendo texto e tente convertê-lo pela interface. Confira o erro e a ausência de entrada e saída daquele job. Dependendo do ffmpeg, uma entrada inválida pode falhar antes de criar saída; os testes automatizados simulam uma saída parcial para cobrir esse caso.
3. Converta um vídeo válido e extraia MP3. Confira download e reprodução dos resultados.
4. Baixe conteúdo do YouTube para o qual tenha autorização, em MP4 e MP3, conferindo download.
5. Opcionalmente interrompa a rede após um download do YouTube começar a gravar arquivos; aguarde a falha e confira que não restam arquivos do prefixo daquele processamento. yt-dlp pode tentar novamente antes de falhar.

Não inclui fila, rate limit, alteração de TTL, proteção de downloads ou continuidade entre ferramentas.
