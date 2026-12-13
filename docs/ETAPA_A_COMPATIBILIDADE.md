# Etapa A — Compatibilidade entre aplicação, schema e banco hospedado

Data da medição: 2026-12-12. Modo: somente leitura no ambiente hospedado.
Nada foi aplicado, implantado, alterado ou integrado durante esta etapa (sem migrations, sem SQL de escrita, sem deploy ou rollback, sem mudança de variáveis, permissões ou integrações, sem alteração direta da `main`).

## Conclusão

**Compatibilidade validada preliminarmente.** A aplicação em produção (89dcb5f) e a `main` (88eca6df) funcionam contra o schema atual de 71 migrations no ambiente descartável, sem defeito crítico ou alto.

**Não é homologação.** Nenhuma funcionalidade nova está implantada em produção, homologada ou liberada para uso real. Migrations aplicadas no banco e código integrado à `main` não significam funcionalidade pronta. A homologação integrada continua pendente e depende de deploy autorizado e das conferências manuais da Etapa B.

## Referências

| Item | Valor |
|---|---|
| `main` | `88eca6df1dd0567b3e79043d8d69ab8ec02fb4e1` |
| Produção (Vercel), deploy `dpl_3b7qbx4Ydt4FCz7i4ock2bbt27Yp`, de 2026-12-09 23:00 UTC | commit `89dcb5ff827c3fa8032a382f01fc3820492dfa18`, 38 commits atrás da `main`, 0 à frente |
| Banco hospedado (projeto `bortys-teste`) | PostgreSQL 17.12, 71 migrations (última `20261212000000`) |
| Banco descartável dos testes locais | PostgreSQL 16 (ver ressalvas) |
| CI da `main` no SHA acima | 34 de 34 checks verdes |

## Matriz de compatibilidade

| Combinação | Banco do teste | Evidência | Resultado |
|---|---|---|---|
| Aplicação antiga (89dcb5f) × 71 migrations | PG16 descartável, migrations da `main` | e2e de navegador: 256 aprovados, 5 pulados. Testes de banco: 1659 aprovados, 9 falhas esperadas | Compatível, com as ressalvas abaixo |
| Aplicação da `main` × 71 migrations | PG17 na CI | 34 de 34 checks: suíte PG17, ataques no navegador, Supabase descartável real, sabotagens, travas e Gitleaks | Compatível |
| Mesmos 9 arquivos de teste, versão da `main` × schema atual | PG16 descartável | 362 aprovados, 0 falhas | Confirma que as 9 falhas do app antigo são esperadas |
| Banco hospedado × `main` | PG17.12 | 71 de 71 migrations com versão e nome idênticos; 8 de 8 hashes do fingerprint idênticos (funções, colunas, constraints, índices, triggers, policies, RLS, grants) | Alinhado |

### Diferença estrutural entre o schema antigo (62 migrations) e o atual (71)

Só aditiva. Nenhum item removido em nenhuma categoria.
- Adicionados: 195 colunas, 169 constraints, 70 funções, 70 índices, 40 triggers e 17 tabelas com RLS.
- Policies e grants: idênticos.
- Alterados: 1 coluna (`receivable_payments.ledger_entry_id`, agora aceita nulo), 2 constraints (`receivable_payments`, método e origem aceitam `wallet`) e 9 funções com a mesma assinatura, sem `drop function`.

## Incompatibilidades

**Esperadas.** As 9 falhas dos testes de banco da aplicação antiga são inventários exatos do schema anterior: superfície de funções, RPCs classificadas, registro de entidades, campos e relações, inventário de exportação, fila de conta e `down.sql` de reversão (82 tabelas novas). Esses mesmos testes, na versão da `main`, passam. Também é esperada a mudança de código de erro de 23514 para 22023 em `customer_assets.attributes`; a aplicação antiga nunca grava esse campo.

**Reais.** Nenhuma crítica ou alta. Duas baixas, sem efeito hoje:
- **B1.** `receivable_payments` aceita método e origem `wallet` e `ledger_entry_id` nulo. A aplicação antiga não lê `ledger_entry_id` e tem lista fixa de métodos. Não há instrumento de carteira no banco hospedado e a interface de carteira não está em produção.
- **B2.** Nove funções mudaram de corpo mantendo assinatura e retorno (worker de e-mail, caixa, financeiro do cliente, exportação do cliente, agendamento público e cotações). Os arquivos da aplicação que as chamam são idênticos entre 89dcb5f e a `main`; o e2e passou.

Nenhum defeito exigiu correção; nenhuma PR de correção foi aberta.

## Isolamento e segurança (o que foi evidenciado)

- RLS: 0 tabelas sem RLS no banco hospedado; policies e grants idênticos entre o schema antigo e o atual.
- Isolamento entre empresas e unidades: as suítes de isolamento e de escopo passam com a aplicação antiga no schema novo e com a `main`.
- Segredos: `secret_scan` sem achados e Gitleaks verde na CI. A `main` não exige variável de ambiente nova em relação à aplicação antiga.
- Aplicação automática de migrations: o log de borda do Supabase mostra verificações de saúde da API de gestão nos três merges de 2026-12-12 (03:46:20, 19:35:51 e 00:38:14 UTC). Nos dois primeiros houve aplicação de migration; no terceiro, só de docs, não houve. Isso reforça a hipótese da integração Supabase↔GitHub, que é também o mecanismo previsto no [ADR-0012](onda-1/adr/ADR-0012-banco-unico-provisorio-e-migracoes.md). Mesmo assim **o mecanismo efetivamente ativo não está confirmado**: falta o painel de integrações, que as ferramentas desta sessão não leem.
- Variáveis de Preview: existem no alvo `preview` (2 variáveis do Supabase, criadas em 2026-12-01). Os valores não foram lidos e o destino **não está comprovado**. A organização Supabase tem dois projetos (`bortys-teste` e outro, de um produto diferente). O último preview foi em 2026-12-05.

## Ressalvas e limitações

1. **PG16 nos testes locais.** O banco hospedado é PG17.12. A tentativa de obter binários PG17 fora do apt foi bloqueada pelas permissões da sessão e o repositório de pacotes do PGDG não é acessível daqui. A CI roda a `main` em PG17.
2. **Testes de Auth pulados.** 5 testes do e2e exigem o servidor de autenticação de verdade e foram pulados no ambiente local (o e2e local usa um substituto de API).
3. **Aplicação antiga nunca testada contra Supabase real.** O job de Supabase real da CI cobre só a `main`. Faltam Docker e CLI do Supabase nesta sessão. Risco classificado como baixo, porque o schema mudou só de forma aditiva e o e2e e a suíte de banco passaram.
4. **Não verificável pelas ferramentas** (a conferir à mão, ver Etapa B): backups, PITR e plano do projeto; configuração de Auth; Storage (0 buckets e 0 objetos medidos, políticas não lidas); restrições de rede; painel Integrations→GitHub do Supabase; apps, webhooks e secrets do GitHub; valores das variáveis de Preview.
5. A comparação de fingerprint cobre o schema `public`/`app`. Não cobre dados, configuração de Auth nem Storage.

## Riscos residuais

| # | Risco | Classe | Responsável | Tratamento |
|---|---|---|---|---|
| R1 | Merge com migration pode aplicar direto no único banco hospedado | Moderado | Responsável pelo produto | Confirmar e decidir a governança (Etapa B) |
| R2 | Destino do Preview não comprovado | Moderado | Responsável pelo produto | Conferir no painel (Etapa B) |
| R3 | Backups e PITR não verificados | Moderado | Responsável pelo produto | Conferir no painel (Etapa B) |
| R4 | Auth e Storage não verificados | Moderado | Responsável pelo produto | Conferir no painel (Etapa B) |
| R5 | Testes locais em PG16; aplicação antiga não testada em Supabase real | Baixo | Engenharia | Repetir os portões no SHA de deploy; CI cobre PG17 e Supabase real para a `main` |
| R6 | Ruleset da `main` sem aprovação obrigatória; repositório público | Baixo | Responsável pelo produto | Decidir |
| R7 | Proteção contra senha vazada desligada (depende do plano) | Baixo | Responsável pelo produto | Decidir com o plano |
| R8 | 108 branches e PRs antigas abertas | Baixo | Engenharia, após autorização | Limpeza |

## Estado por funcionalidade (não alterado por esta etapa)

| Funcionalidade | Implementada | Testada (descartável) | Na `main` | Migration aplicada no banco | Produção | Homologada | Liberada |
|---|---|---|---|---|---|---|---|
| Carteira do cliente | sim | sim | sim | sim | não | não | não |
| Materiais da ordem de serviço | sim | sim | sim | sim | não | não | não |
| Núcleo adaptativo (campos, presets, automações) | sim | sim | sim | sim | não | não | não |

## Próximos passos

Sequência de nivelamento, nesta ordem, cada passo só com a autorização aplicável:
1. Conferências manuais no painel (Etapa B) e decisão sobre a governança de migrations.
2. Isolar Preview de produção.
3. Confirmar recuperação do banco.
4. Escolher o SHA de produção.
5. Rodar os testes finais obrigatórios nesse SHA.
6. Preparar deploy manual e rollback (alvo: o deploy atual de produção).
7. Smoke tests de leitura e homologação integrada por funcionalidade.

**Critério para iniciar a homologação integrada:** deploy READY no SHA escolhido; ledger hospedado igual ao repositório e fingerprint 8 de 8; CI verde no SHA; conferências manuais concluídas e governança decidida; zero erros de runtime nos 30 minutos seguintes ao deploy; smoke de leitura aprovado.
