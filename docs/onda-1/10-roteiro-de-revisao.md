# Roteiro para a revisão independente do PR #1

> **Vigência:** este roteiro registra a revisão do modelo de referência realizada em 2026-11-30. As frases "não há aplicação" e "migrations ainda precisam ser implantadas" descrevem aquele snapshot histórico, não o estado do repositório em 2026-12-06. A aplicação, o banco e os fluxos posteriores devem ser avaliados pelos documentos das respectivas ondas.

Para quem não escreveu o código. O objetivo é tentar quebrar o modelo, não confirmar que os testes passam.

## Escopo
`supabase/migrations` e `db/down.sql` (instalação e reversão), `contracts/` e `tests/`. Não há aplicação. Ameaça considerada: alguém com sessão válida no papel `authenticated` e claims próprias; ninguém de fora recebe SQL direto nem `service_role`.

## Rodar
```
pip install -r tools/requirements-test.txt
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

## Resultado da revisão integral dos fluxos de referência — 2026-11-30

**Escopo revisado:** contratos de estado e eventos, ADR-0008/0009, regras operacionais, funções SQL de ciclo de vida, encerramento normal/forçado, bloqueios, ocupação e limites, operações financeiras permitidas após encerramento, idempotência, outbox/inbox e fronteiras de integração. A revisão cruzou especificação, implementação SQL, testes existentes e evidências de CI.

**Método:** revisão de fluxo e invariantes, sem repetir a suíte completa nem a bateria de mutações durante a revisão de leitura. Após as correções finais do ADR-0009, a validação automatizada foi repetida no workflow `auditoria`, run [46541133521](https://github.com/gusborba9-star/Bortys-/actions/runs/46541133521), com PostgreSQL 17: **596/596 testes aprovados** e **290/290 sabotagens detectadas**.

### Resultado por área

1. **Ciclo de vida e encerramento — coerente no modelo de referência.** As transições ativa → em encerramento → encerrada, reabertura operacional, reabertura somente para pendências, prorrogação administrativa, encerramento forçado e liberação separada estão alinhadas entre ADR-0009, state machine e SQL. O prazo de retenção começa no encerramento efetivo; cada novo encerramento cria ciclo próprio; a reabertura para pendências não reinicia o prazo nem autoriza novas vendas/ordens. As exceções pós-encerramento são nomeadas, vinculadas a registros existentes e idempotentes. Não foi identificada falha adicional no fluxo examinado.

2. **Limites, ocupação e concorrência — coerente no modelo de referência.** Unidades ativas e em encerramento ocupam vaga; unidades encerradas retêm a vaga pelo período definido. A redução imediata considera ocupação, não apaga registros, e a vaga retida continua impedindo substituição/reabertura que ultrapasse o contratado. Acessos não revogados — inclusive convites pendentes, suspensos e vencidos — continuam ocupando. A serialização por conta/quota e os testes de concorrência cobrem disputa pela última vaga e redução concorrente. Reduções agendadas não são automáticas: dependem de chamada explícita da plataforma.

3. **Operações financeiras — integridade de referência coerente; prontidão operacional não aprovada.** O ledger é append-only e correções ocorrem por lançamentos compensatórios. As operações pós-encerramento exigem autorização específica, motivo, chave idempotente e vínculo com registros preexistentes. O recebimento tardio de ordem concluída usa o valor aprovado; a referência de pagamento preserva provedor e identidade. Permanecem bloqueadores explícitos antes de qualquer operação financeira real: alocação formal entre recebimentos e obrigações, reembolsos parciais, reconciliação/provider lifecycle e validação em sandbox de provedores. Não inferir quitação, saldo ou repasse apenas por igualdade de valores ou sucesso de requisição.

4. **Eventos e idempotência — contrato de referência consistente.** A outbox é gravada na mesma transação da mudança; entrega é pelo menos uma vez; consumidores usam inbox transacional; leases impedem worker expirado de concluir; ordem é preservada por agregado; após oito tentativas o evento fica morto e bloqueia os seguintes do agregado até reprocessamento autorizado e auditado. A chave idempotente é escopada por tenant e conteúdo; reutilização com payload diferente é recusada. Permanecem para a Onda 2 worker de aplicação, retenção/limpeza, alertas e integração das operações da aplicação com o mecanismo.

5. **Integrações e contratos — fronteira corretamente definida, runtime ainda não implementado.** A Onda 1 fixa envelope de eventos, registro/versionamento de esquemas e fonte de verdade por entidade/vínculo. Cofre de credenciais, OAuth, webhooks recebidos/assinados, checkpoints, reconciliação, conectores e agente local pertencem às ondas de implementação posteriores. Não há evidência de integração operacional com sistemas externos nesta etapa; isso não é defeito do modelo de referência, mas trabalho explicitamente pendente.

### Achados e correções

- **Falhas de segurança/autorização já corrigidas antes desta revisão:** validade temporal da membership na visibilidade do tenant; consulta de entitlements sem identidade autenticada; e isolamento correto de triggers no teste de FK. Estão descritas acima no histórico de commits e cobertas pela CI citada.
- **Falha nova no código SQL:** nenhuma identificada na revisão de fluxo das cinco áreas acima. Não foi necessário alterar o modelo SQL de referência nesta passagem.
- **Inconsistências documentais encontradas e corrigidas na branch de consolidação:** a governança dizia que a monetização oficial estava integralmente no Blueprint, contradizendo a regra de manter valores e condições comerciais na fonte privada; a matriz também exibia contagens antigas de testes e dizia que a revisão integral continuava pendente. A governança e a matriz foram atualizadas para refletir a separação correta e as evidências atuais.

### Estado das decisões e pendências — 2026-11-30

**Decisões ADR-0009: concluídas e implementadas no modelo de referência.**
1. CNPJ compartilhado: alcance explicitamente decidido; contas existentes só são poupadas automaticamente quando ambas têm titulares ativos conhecidos e conjuntos disjuntos. Casos ambíguos exigem adjudicação administrativa. A interface de adjudicação pertence à Onda 2.
2. Consumo da liberação: limitado à conta bloqueada e aos titulares congelados no bloqueio; cadastro por terceiro não consome nem impede revogação.
3. Unidade encerrada: bloqueio administrativo permitido sem reabertura, sem novo ciclo, sem alteração de retenção, ocupação ou pendências.

**Evidência final da referência:** CI `auditoria`, run [46541133521](https://github.com/gusborba9-star/Bortys-/actions/runs/46541133521): 596/596 testes PostgreSQL 17 e 290/290 sabotagens detectadas.

**Pendências comerciais e jurídicas — não bloqueiam a Onda 2:**
- ICP, comprador e segmentos de entrada: definir antes da seleção/onboarding dos pilotos, usando inteligência de mercado, evidência de uso, custo de servir e critérios objetivos.
- Preço e empacotamento: consolidar durante as Ondas 3 e 5; testar disposição a pagar antes/durante os pilotos.
- Jornadas e exceções: validar por testes representativos, telemetria, homologação e observação assistida. Entrevistas são complementares, não obrigatórias; usar somente para lacunas que os dados não resolvam.
- Revisão jurídica/operacional LGPD: concluir antes de usar dados pessoais reais e antes dos pilotos. A implementação da fundação pode usar dados sintéticos.

**Dependências de ondas seguintes:**
- Transformar o modelo de referência em migrations versionadas e reproduzíveis; implementar aplicação, autenticação real, API e Control Center; homologar no Supabase atual.
- Implementar runtime de eventos e integrações, com credenciais e autorizações externas reais.
- Completar o ciclo financeiro do Roadmap §30.3 antes de habilitar operações reais.
- Implementar alertas de prazo e retenção; hoje não há avisos automáticos.
- A aplicação deve impor transações curtas e isolamento `read committed` nos fluxos de encerramento/cancelamento que o exigem.

**Conclusão:** a revisão integral dos fluxos do modelo de referência da Onda 1 está concluída. Os fluxos examinados são coerentes entre regras, ADRs, contratos, SQL e testes existentes; nenhuma falha nova de código foi encontrada nesta passagem. As três decisões de borda do ADR-0009 foram implementadas e validadas no modelo de referência. As pendências comerciais/jurídicas estão atribuídas aos gates pré-piloto e pré-uso de dados reais. Isso não significa que exista aplicação executável, integração homologada, financeiro pronto para operações reais ou autorização para produção. A evidência de CI não substitui a homologação da aplicação nas ondas seguintes.
