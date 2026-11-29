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
| Cancelamento de aprovado | Dá para cancelar fora da reabertura, com ordem, ou transformar o cancelado em ordem? | `cancel_approved_quote`, `app.enforce_state`; `test_forced_closure.py` |
| Integridade financeira | Efeito duplicado, valor sem origem, vínculo reescrito? | operações `post_closure_*`; `test_post_closure.py` |
| Reversão e reinstalação | Sobra objeto ou privilégio? A reinstalação difere? | `down.sql`; `test_schema_registry.py` |

## Já conhecido (não precisa reencontrar)
Limitações e decisões em aberto no [ADR-0009](adr/ADR-0009-ciclo-de-vida-da-unidade.md), diferenças da [validação no Supabase](09-validacao-supabase.md) e limites no [README](README.md). O financeiro não está homologado para operações reais.

Registre cada achado com o cenário que o reproduz.
