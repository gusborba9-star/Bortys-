# Contexto, registro de esquemas e autorização (Roadmap §24-A)

## Catálogo de entidades e relações
Fonte: [`contracts/schema-registry.json`](../../contracts/schema-registry.json), versão global 2, conferido contra o banco pelos testes (entidades, campos, tipos e chaves estrangeiras).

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
2. Toda mudança no registro incrementa `registryVersion`, inclusive inclusão, remoção ou alteração de consumidores.
3. Inclusão de consumidor é compatível; remoção ou alteração de campos/funções usados é breaking para análise de impacto.
4. Mudança incompatível em entidade (remover, trocar tipo, tornar obrigatório, rebaixar classificação, trocar dono ou fonte de verdade) exige `migration.up` e `migration.rollback`.
5. `python3 tools/schema_check.py compat antigo.json novo.json` valida a compatibilidade e a versão global do registro. A automação roda `schema_check.py gate` em todo pull request e na `main` (passo `travas`) e reprova, além disso, remoção de entidade sem plano em `removals`, mudança de relação sem nova versão e plano, plano repetido de uma mudança anterior e versões que voltam atrás.

## Campos de extensão
- Primeiro reutilizar: `schema_check.py extension REGISTRO ENTIDADE CAMPO` recusa nome ou sinônimo que repita uma fonte de verdade. A lista de sinônimos é curta e precisa crescer com o uso.
- Extensão não muda segurança, não redefine entidade central e declara tipo e classificação.
- Armazenamento e validação em tempo de execução: Onda 5.

## Impacto de mudanças

`schema_check.py impact REGISTRO entidade.campo` lista os consumidores e relações **que já estão registrados**. O registro vigente contém 74 entidades e 56 consumidores: 41 telas (`screen`), 11 automações (`automation`), 3 integrações (`integration`) e 1 workflow (`workflow`). Os dois handlers HTTP do App Router também estão registrados: o worker de e-mail e a exportação de dados do titular.

Os testes `test_classifications_and_consumers_are_valid`, `test_every_next_route_page_and_handler_is_registered`, `test_every_literal_web_rpc_is_registered_as_a_consumer` e `test_consumer_identity_is_unique` conferem tipos/campos, cobertura exata de páginas e handlers, cobertura de chamadas RPC literais no código e identidade única. `test_registered_rpc_functions_exist_and_have_safe_execution_boundary` verifica que todas as funções RPC declaradas existem, não são executáveis por `anon`, são executáveis por `authenticated` e, quando `SECURITY DEFINER`, têm `search_path` explicitamente vazio. `test_all_public_security_definer_functions_are_non_anonymous_and_pin_search_path` estende a verificação a todas as funções `SECURITY DEFINER` do schema `public`, inclusive as que ainda não têm consumidor registrado. `test_authenticated_public_rpc_surface_is_fully_classified` exige que toda função pública executável por `authenticated` esteja no Schema Registry ou na allowlist temporária, sem sobreposição ou entrada obsoleta. **Ele não descobre por si só todos os consumidores.** A suíte agora compara o inventário com o sistema de arquivos e exige cobertura exata de todos os `page.tsx` (`screen`) e `route.ts` (`integration`/`workflow`) do Next.js. Isso fecha a lacuna de rotas e páginas omitidas. Ainda não prova a completude de relatórios, funções exportadas de server actions, jobs internos ou consumidores externos não representados por uma rota. A varredura estática de `web/src` cobre chamadas `.rpc()` com nome literal; chamadas dinâmicas precisam ser declaradas explicitamente. A inspeção do banco em 2026-12-06 também encontrou 55 funções públicas fora do inventário: 49 executáveis por `authenticated` e 6 funções internas de worker sem execução por `anon` ou `authenticated`. As 55 são `SECURITY DEFINER`, têm `search_path` vazio e não são executáveis por `anon`; as 49 autenticadas apresentam chamadas a guardas/delegações `app.*` e foram classificadas temporariamente em `contracts/rpc-exposure-allowlist.json` por categoria, justificativa e revisão obrigatória antes de usuários externos. A allowlist não as transforma em funcionalidades liberadas: cada uma deve ganhar consumidor legítimo ou perder `EXECUTE` antes da abertura externa. No banco conectado em 2026-12-06, as 157 funções únicas referenciadas pelos consumidores existiam; nenhuma era executável por `anon`, todas eram executáveis por `authenticated`, e 150 eram `SECURITY DEFINER` com `search_path` vazio.

A evolução restante é mapear automaticamente as funções exportadas pelos módulos de server actions e os jobs/consumidores internos, vinculando-os às telas e contratos correspondentes. Não afirmar cobertura completa de todos os consumidores apenas porque o comando de impacto executou sem erro.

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

### Regras para as dimensões ainda não generalizadas

A decisão-alvo é a interseção de todas as dimensões: nenhuma amplia o que outra negou. Os itens abaixo são critérios de evolução, não afirmações de que o motor completo já existe.

- **Campo:** cada campo herda a classificação do registro. Campos pessoais e confidenciais exigem permissão própria de leitura e escrita; sem ela o valor deve ser mascarado ou omitido, nunca filtrável ou ordenável pelo usuário. A API só devolve campos autorizados.
- **Relação:** acesso deriva de vínculo registrado (cliente do registro, responsável, participante), com início, fim e revogação. Encerrado o vínculo, o acesso cessa. Não há herança em cadeia sem regra explícita.
- **Finalidade:** cada acesso excepcional declara finalidade de lista fechada (atendimento, suporte, auditoria ou obrigação legal), motivo, prazo, aprovação e auditoria de cada consulta. Consentimento e base legal são conceitos distintos; marketing exige finalidade e base legal válidas, não se presume autorização pelo simples cadastro.
- **Equipe:** equipe pertence a uma unidade; atribuição restringe os registros da equipe e nunca atravessa a unidade.
