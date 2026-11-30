# Roteiro para a revisão independente do PR #1

Para quem não escreveu o código. O objetivo é tentar quebrar o modelo, não confirmar que os testes passam.

## Escopo
`db/reference` (instalação e reversão), `contracts/` e `tests/`. Não há aplicação. Ameaça considerada: alguém com sessão válida no papel `authenticated` e claims próprias; ninguém de fora recebe SQL direto nem `service_role`.

## Rodar
```
pip install pytest "psycopg[binary]" jsonschema
tools/test_db.sh -c tests/pytest.ini
```

## Pontos a atacar
| Área | Perguntas | Onde começar |
|---|---|---|
| Isolamento entre contas e empresas legais | Alguma leitura, escrita, erro ou tempo de resposta revela dado alheio? | políticas RLS; `test_isolation.py` |
| Elevação de acesso e funções privilegiadas | Alguma função `security definer` age antes de autorizar? Um gestor alcança poder maior que o seu? | `0001_foundation.sql`; `test_authorization.py` |
| Limites e concorrência | Dá para passar do contratado com chamadas simultâneas ou outro nível de isolamento? | gatilhos de vaga; `test_organization_limits.py`, `test_limit_reductions.py` |
| Encerramento e reabertura | Unidade encerrada ou reaberta aceita algo novo? Rodízio de lojas? | `closing_allows`; `test_unit_lifecycle.py`, [ADR-0009](adr/ADR-0009-ciclo-de-vida-da-unidade.md) |
| Encerramento forçado | Algum caminho devolve a operação ou um prazo sem a liberação? Outra unidade, mudança de tipo ou corrida entre liberar, revogar e reativar? | `app.unit_lifecycle`, `app.set_operation_release`; `test_forced_closure.py` |
| Alcance do bloqueio | Outra conta, empresa legal, unidade, CNPJ, proprietário ou correção cadastral serve de atalho? Alguma gravação nova passa sob bloqueio de conta? Conta legítima fica presa? | `app.covering_blocks`, `app.enforce_blocks`, `app.guard_unit_state`; `test_block_scopes.py` |
| Fila por conta e impasses | Gravação em lote ou em várias unidades empata com uma decisão? Alguém de fora segura ou enfileira a trava de outra empresa? A espera por uma conta para os cadastros das outras? | `app.lock_account_writes`, `app.gate_account_writes`; `test_block_scopes.py` |
| Cancelamento de aprovado | Dá para cancelar dentro do prazo ou em unidade ativa, com ordem, ou transformar o cancelado em ordem? | `cancel_approved_quote`, `app.guard_work_order`; `test_forced_closure.py`, `test_block_scopes.py` |
| Integridade financeira | Efeito duplicado, valor sem origem, vínculo reescrito? | operações `post_closure_*`; `test_post_closure.py` |
| Reversão e reinstalação | Sobra objeto ou privilégio? A reinstalação difere? | `down.sql`; `test_schema_registry.py` |

## Já conhecido (não precisa reencontrar)
Limitações conhecidas no [ADR-0009](adr/ADR-0009-ciclo-de-vida-da-unidade.md), diferenças da [validação no Supabase](09-validacao-supabase.md) e limites no [README](README.md). O financeiro não está homologado para operações reais.

Registre cada achado com o cenário que o reproduz.



---

## Resultado parcial da revisão técnica independente — 2026-11-30

**Escopo efetivamente revisado nesta passagem:** políticas RLS e grants da fundação, funções `SECURITY DEFINER` e seus `search_path`, visibilidade de tenants/memberships, habilitação de módulos, testes de isolamento/autorização, harness da CI e catálogo de sabotagens. Também foram feitos exames direcionados de contratos e operações críticas; isto não equivale a uma revisão linha a linha de todos os fluxos.

### Achados corrigidos

1. **Metadados do tenant visíveis após expiração/suspensão:** a policy `tenants_read` chamava `app.belongs`, que verificava apenas `status='active'` na membership. Corrigido para delegar a `app.member_active`, que verifica validade temporal e estado do tenant. Regressão adicionada a `test_suspended_member_expired_member_and_suspended_company_lose_access`; sabotagem correspondente: `membership expiry ignored in tenant list`.
2. **Consulta de entitlements sem identidade:** `app.module_enabled` permitia que uma sessão no papel `authenticated`, mas sem identidade JWT, consultasse a habilitação de módulos de qualquer tenant. Corrigido para permitir somente vínculo ativo, equipe de plataforma ou contexto interno fora dos papéis `authenticated/anon`. Regressão adicionada a `test_request_without_identity_sees_nothing_and_writes_nothing`; sabotagem correspondente: `módulo revela direito sem identidade`.
3. **Teste de integridade por FK:** o cenário que desliga triggers para isolar a validação das chaves estrangeiras agora usa `DISABLE TRIGGER USER`, garantindo que todos os triggers definidos pelo usuário sejam desativados nesse teste específico.

### Evidência

- Workflow `auditoria`, execução **46492489201**, commit `041c0234b0c136d929126bb01e385f6c70f96e23`.
- PostgreSQL 17: **578/578 testes aprovados** (2 shards de 289).
- Auditoria adversarial: **277/277 sabotagens detectadas** (4 shards: 70 + 69 + 69 + 69).
- Etapa agregadora concluída com sucesso.

### Limites e itens ainda pendentes no roteiro integral

- A revisão integral dos fluxos de ciclo de vida, encerramento forçado, limites, operações financeiras e integrações ainda precisa ser concluída; os testes existentes são evidência, não substituto de análise dos contratos e invariantes.
- O modelo de referência não é uma aplicação executável nem prova integração com Supabase Auth, API, frontend ou Control Center.
- A versão atual não foi reaplicada ao projeto Supabase conectado; a validação remota anterior de 404 testes pertence a uma versão anterior.
- O financeiro operacional não está homologado para operações reais nem substitui integração de pagamentos/contabilidade.
- Permanecem três decisões de borda explicitamente abertas em ADR-0009 e Roadmap §14: (a) se o bloqueio de unidade deve alcançar o mesmo CNPJ já cadastrado em outra conta sem perguntar; (b) se o cadastro feito por terceiro durante uma liberação conta como uso dela; (c) se a Bortys pode aplicar ou ampliar bloqueio sobre unidade já encerrada. Até decisão formal, vale o comportamento atual descrito na ADR. O orçamento aprovado sem ordem após o prazo vencido já tem caminho definido: cancelamento auditado por `cancel_approved_quote`; não exige prorrogação ou encerramento forçado.

**Conclusão:** a passagem direcionada de segurança/autorização foi concluída; os dois achados foram corrigidos e cobertos por regressões e sabotagens, com CI PostgreSQL 17 aprovada. **A revisão integral do roteiro continua pendente.** Isto não é autorização de produção nem substitui homologação de aplicação e integrações na Onda 2 em diante.
