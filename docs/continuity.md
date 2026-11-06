# Continuidade entre ferramentas — implementação em andamento

## Primeiro lote
- ArtifactStore registra uma cópia independente do resultado concluído e devolve metadados sem caminho interno.
- Referências aleatórias funcionam como credenciais de posse; não implementam propriedade por usuário.
- working_copy valida a extensão e fornece uma cópia descartável. O contexto deve abranger o processamento completo, não apenas o início da thread.
- lease impede a limpeza pela própria store enquanto o arquivo está em uso.
- compatibleTools filtra entradas por extensão sem restringir categoria. Operações com minFiles continuam exigindo arquivos adicionais.

## Integração pendente
Estes módulos ainda não são usados pelas rotas nem pela interface. Não há continuidade funcional neste lote.

Integrar registro apenas após job concluído, resolução de entradas em todas as rotas de arquivo, análise prévia, ordenação de referências e uploads, download validado e tela de resultado comum, incluindo QR Code. Não remover as categorias do catálogo. Não implementar conversões futuras hipotéticas.

A pasta de artefatos deve ser exclusiva e ficar fora de downloads/ e uploads/, pois a limpeza antiga não conhece leases. O prazo começa após a cópia do resultado. A integração deve evitar corrida entre a limpeza antiga e o registro inicial.

O registro deste primeiro módulo é em memória e pressupõe um processo. Persistência, descarte de órfãos após reinício, quotas e integração com o ciclo de limpeza precisam ser resolvidos antes da entrega. Não apresentar este módulo como solução de múltiplos workers. Downloads antigos ainda não estão protegidos por ele.

## Testes
    python -m unittest discover -s tests -p test_artifacts.py -v

Oito testes adicionados, ainda não executados pelo assistente. Validação de formatos reais, integração HTTP, testes de compatibilidade de front e encadeamento por interface ficam para os próximos lotes.
