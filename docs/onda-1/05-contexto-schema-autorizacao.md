# Contexto, registro de esquemas e autorização (Roadmap §24-A)

## Catálogo de entidades e relações
Fonte: [`contracts/schema-registry.json`](../../contracts/schema-registry.json), conferido contra o banco pelos testes (entidades, campos, tipos e chaves estrangeiras).

| Propriedade da relação | Regra |
|---|---|
| Cardinalidade | `many_to_one` ou `one_to_one`, derivada das restrições (hoje todas muitos para um) |
| Papel | nome do campo que liga as entidades |
| Validade | do próprio registro; vínculos com período (`memberships`, direitos) têm início e fim |
| Origem | restrição do banco; vínculo externo informa sistema, direção e fonte de verdade |
| Proveniência | autor e data nas tabelas somente de inclusão; auditoria nas demais |

Relações livres entre quaisquer registros (grafo dinâmico) não existem ainda. Só entram quando um caso real exigir, com a mesma proteção por empresa.

## Versionamento
1. Toda mudança em entidade sobe a versão dela.
2. Incompatível (remover, trocar tipo, tornar obrigatório, rebaixar classificação, trocar dono ou fonte de verdade) exige `migration.up` e `migration.rollback`.
3. `python3 tools/schema_check.py compat antigo.json novo.json` falha sem isso. A automação roda `schema_check.py gate` em todo pull request e na `main` (passo `travas`) e reprova, além disso, remoção de entidade sem plano em `removals`, mudança de relação sem nova versão e plano, plano repetido de uma mudança anterior e versão que volta atrás.

## Campos de extensão
- Primeiro reutilizar: `schema_check.py extension REGISTRO ENTIDADE CAMPO` recusa nome ou sinônimo que repita uma fonte de verdade. A lista de sinônimos é curta e precisa crescer com o uso.
- Extensão não muda segurança, não redefine entidade central e declara tipo e classificação.
- Armazenamento e validação em tempo de execução: Onda 5.

## Impacto de mudanças
`schema_check.py impact REGISTRO entidade.campo` lista relações e automações registradas. Tipos de consumidor aceitos: `screen`, `report`, `workflow`, `integration`, `automation`. Hoje só há automações e uma integração registradas: cada tela, relatório ou fluxo novo precisa se registrar (exigência do CI na Onda 2), senão a análise não o alcança.

## Autorização
| Dimensão | Regra | Aplicada hoje |
|---|---|---|
| Objeto | política por tabela | sim |
| Ação | permissão de leitura, escrita, aprovação, estorno | sim |
| Unidade | atribuição de papel por unidade; o estado da unidade limita a gravação ([ADR-0009](adr/ADR-0009-ciclo-de-vida-da-unidade.md)) | sim |
| Empresa legal | cadastro de cliente visível só à empresa legal dele ([ADR-0008](adr/ADR-0008-hierarquia-e-limites.md)) | sim |
| Campo | campos pessoais e financeiros têm permissão própria; mascarados por padrão no suporte | não (Onda 2) |
| Relação | cliente vê só o que é seu; profissional vê quem atende | não (Onda 5, portal) |
| Finalidade | acesso de suporte com motivo, prazo e aprovação | não (Onda 2) |
| Equipe | atribuição por equipe, subordinada à unidade | não (Onda 5) |

Busca, exportação, automação e IA usam a mesma avaliação, com a identidade de quem pediu.

### Regras para as dimensões ainda não aplicadas
A decisão é a interseção de todas as dimensões: nenhuma amplia o que outra negou.

- **Campo:** cada campo herda a classe do registro. `personal` e `confidential` aceitam permissão própria de leitura e de escrita; sem ela o valor sai mascarado ou ausente, nunca filtrável nem ordenável. A API devolve só campos autorizados.
- **Relação:** acesso derivado de um vínculo registrado (cliente do registro, responsável, participante), com início e fim. Encerrado o vínculo, o acesso cessa. Não é herdado em cadeia sem regra explícita.
- **Finalidade:** cada acesso excepcional declara finalidade de uma lista fechada (atendimento, suporte, auditoria, obrigação legal), com motivo, prazo, aprovação de quem responde pela empresa e registro de cada consulta. Sem consentimento ou base registrada para a finalidade, comunicação de marketing é negada.
- **Equipe:** equipe pertence a uma unidade; a atribuição restringe aos registros da equipe e nunca atravessa a unidade.
