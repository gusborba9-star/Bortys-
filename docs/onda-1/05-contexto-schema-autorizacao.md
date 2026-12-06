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

`schema_check.py impact REGISTRO entidade.campo` lista os consumidores e relações **que já estão registrados**. O registro vigente contém 74 entidades e 54 consumidores: 41 telas (`screen`), 11 automações (`automation`) e 2 integrações (`integration`). Ainda não há consumidores dos tipos `report` ou `workflow`.

O teste `test_classifications_and_consumers_are_valid` confere se os consumidores declarados usam tipos válidos e campos existentes. **Ele não descobre automaticamente todas as telas, relatórios, fluxos ou integrações existentes nem prova que o inventário está completo.** Portanto, a análise de impacto pode deixar de apontar um consumidor que não tenha sido registrado. Essa limitação deve permanecer explícita até existir uma verificação de completude automatizada.

A evolução prioritária é manter o registro como inventário vivo e, em etapa própria, comparar rotas/ações, relatórios, workflows e integrações reais com os consumidores declarados. Não afirmar cobertura completa apenas porque o comando de impacto executou sem erro.

## Autorização

O modelo combina permissões por papel com restrições de contexto e relações específicas. A implementação atual é **composicional**, não um motor universal ABAC/ReBAC que governa todos os objetos, campos e finalidades.

| Dimensão | Regra | Estado em 2026-12-06 |
|---|---|---|
| Objeto | política por tabela e acesso no servidor/banco | implementada |
| Ação | permissões separadas para leitura, escrita, aprovação, estorno e administração | implementada |
| Unidade | atribuição de papel por unidade; estado da unidade restringe gravações | implementada |
| Empresa legal | clientes e transações respeitam a empresa legal proprietária | implementada |
| Campo | classificação e escopo existem; não há autorização universal por campo aplicada de ponta a ponta em todas as telas, RPCs, exportações e automações | parcial |
| Relação | carteira, responsáveis por cliente, visibilidade por profissional e compartilhamento pontual com prazo existem; não são um motor genérico para todas as entidades | parcial |
| Finalidade | consentimento por finalidade/canal, base legal e retenção têm estruturas e fluxos; finalidade ainda não é condição universal de autorização para toda leitura/uso | parcial |
| Equipe | carteira por profissional e supervisão dentro da unidade existem; não há política universal de equipe aplicada a todos os módulos | parcial |

O acesso de suporte com consentimento e escopo foi implementado posteriormente, mas não substitui autorização universal por campo. Da mesma forma, a carteira de clientes fornece controle relacional concreto, mas não significa que qualquer entidade possa receber regras relacionais arbitrárias.

### Regras para as dimensões ainda não aplicadas
A decisão é a interseção de todas as dimensões: nenhuma amplia o que outra negou.

- **Campo:** cada campo herda a classe do registro. `personal` e `confidential` aceitam permissão própria de leitura e de escrita; sem ela o valor sai mascarado ou ausente, nunca filtrável nem ordenável. A API devolve só campos autorizados.
- **Relação:** acesso derivado de um vínculo registrado (cliente do registro, responsável, participante), com início e fim. Encerrado o vínculo, o acesso cessa. Não é herdado em cadeia sem regra explícita.
- **Finalidade:** cada acesso excepcional declara finalidade de uma lista fechada (atendimento, suporte, auditoria, obrigação legal), com motivo, prazo, aprovação de quem responde pela empresa e registro de cada consulta. Sem consentimento ou base registrada para a finalidade, comunicação de marketing é negada.
- **Equipe:** equipe pertence a uma unidade; a atribuição restringe aos registros da equipe e nunca atravessa a unidade.
### Regras para as dimensões ainda não generalizadas

A decisão-alvo continua sendo a interseção de todas as dimensões: nenhuma amplia o que outra negou. Os itens abaixo são critérios de evolução, não afirmações de que o motor completo já existe.

- **Campo:** cada campo herda a classe do registro. Campos pessoais e confidenciais exigem permissão própria de leitura/escrita; sem ela o valor sai mascarado ou ausente e nunca pode ser filtrado/ordenado pelo usuário.
- **Relação:** acesso derivado de vínculo registrado, com início/fim e revogação; não é herdado em cadeia sem regra explícita.
- **Finalidade:** acesso excepcional declara finalidade de lista fechada, motivo, prazo, aprovação e auditoria de cada consulta; consentimento e base legal não devem ser confundidos.
- **Equipe:** equipe pertence a uma unidade; a atribuição restringe registros sem atravessar a unidade.
