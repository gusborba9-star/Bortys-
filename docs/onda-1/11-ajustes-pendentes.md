# Ajustes pendentes

- **Data:** 2026-11-30
- **Status:** itens de antes do merge corrigidos em 2026-11-30; seguem os cuidados do merge e os itens com etapa de destino
- **Autoridade superior:** Blueprint, Roadmap, ADRs vigentes e [governança de execução](../EXECUTION_GOVERNANCE.md)
- **Base conferida:** resultado combinado das PRs #1 (`164a976`), #2 (`9f8dc10`) e #4 (`5f2a00d`)
- **Método:** leitura de código e documentos e simulação local do merge; sem rodar testes

Quando um item for resolvido, marcar com o commit e a evidência.

## 1. Corrigir antes do merge

- [x] **A1 — Bloqueio sobre unidade já encerrada protegia menos que o encerramento forçado.** Reproduzido por sete casos de teste (um deles do registro novo), que falhavam antes; um terceiro efeito apareceu na reprodução: proprietários de um ciclo já terminado voltavam a ser bloqueados. Corrigido em `0e8bdd9` com o registro `closed_unit_blocks`; dez sabotagens novas; CI [46539547793](https://github.com/gusborba9-star/Bortys-/actions/runs/46539547793).
- [x] **A2 — Arquivo solto na `main`.** Removido pela própria PR #1 (`0cfedc3`), sem commit direto na `main`.
- [x] **A3 — Roadmap contraditório.** Itens do ADR-0009 alinhados.
- [x] **A4 — ADR-0009 desatualizado.** Estado e regra do bloqueio em unidade encerrada atualizados.
- [x] **A5 — Instruções de teste incompletas.** Passam a usar `tools/requirements-test.txt` (arquivo que chega com a PR #2).
- [x] **A6 — Matriz de execução.** Texto sobre conflitos corrigido.

## 2. Cuidados durante o merge

- [ ] **M1** — Ordem #1 → #2 → #4, com *merge commit* (sem *squash* ou *rebase*). Não apagar a branch da #1 antes de redirecionar as outras duas.
- [ ] **M2** — Mudar o destino de uma PR não dispara a CI. Reabrir a PR ou aplicar o rótulo `auditoria-completa`.
- [ ] **M3** — Depois do merge, atualizar os textos que ainda dizem que as PRs estão abertas (Plano de Ondas, matriz e índice da Onda 1) e confirmar a CI da `main`.
- [ ] **M4** — Nenhum commit direto na `main`; toda mudança passa por PR com CI.

## 3. Com etapa de destino

| Item | Ajuste | Destino |
|---|---|---|
| F1 | A consulta de módulos libera quem não é `authenticated` nem `anon`. Trocar a lista de bloqueados por uma lista explícita de permitidos. | Onda 2, antes de expor a API |
| F2 | `messages` não distingue resposta da Assistant de resposta humana e não registra fonte nem modelo. Afeta créditos e auditoria. | Onda 5, antes da Assistant |
| F5 | Valores comerciais antigos: decidido em 2026-11-30 não reescrever o histórico; apagar a branch `docs/roadmap-em-ondas` depois do merge; tratar os valores como já expostos; antes de tornar o repositório público ou dar acesso a terceiros, migrar para um repositório sem o histórico antigo. | Depois do merge |

F3 (descoberta do setor público no Roadmap §16) e F4 (inteligência de mercado no início de cada fatia) foram concluídos em 2026-11-30.

Pendências já registradas em outros documentos (validação no Supabase, revisão independente de segurança e adjudicação de CNPJ compartilhado) não são repetidas aqui.
