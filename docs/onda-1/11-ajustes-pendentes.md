# Ajustes pendentes

- **Data:** 2026-11-30
- **Status:** itens de antes do merge e do merge concluídos em 2026-11-30; seguem os itens com etapa de destino
- **Autoridade superior:** Blueprint, Roadmap, ADRs vigentes e [governança de execução](../EXECUTION_GOVERNANCE.md)
- **Base conferida:** resultado combinado das PRs #1 (`164a976`), #2 (`9f8dc10`) e #4 (`5f2a00d`)
- **Método:** leitura de código e documentos e simulação local do merge; sem rodar testes

Quando um item for resolvido, marcar com o commit e a evidência.

## 1. Corrigir antes do merge

- [x] **A1 — Bloqueio sobre unidade já encerrada protegia menos que o encerramento forçado.** Reproduzido por sete casos de teste (um deles do registro novo), que falhavam antes; um terceiro efeito apareceu na reprodução: proprietários de um ciclo já terminado voltavam a ser bloqueados. Corrigido em `0e8bdd9` com o registro `closed_unit_blocks`; dez sabotagens novas; CI [46539547793](https://github.com/gusborba9-star/Bortys-/actions/runs/46539547793). Corridas contra esse bloqueio acrescentadas em `adbed03`; CI [46541133521](https://github.com/gusborba9-star/Bortys-/actions/runs/46541133521).
- [x] **A2 — Arquivo solto na `main`.** Removido pela própria PR #1 (`0cfedc3`), sem commit direto na `main`.
- [x] **A3 — Roadmap contraditório.** Itens do ADR-0009 alinhados.
- [x] **A4 — ADR-0009 desatualizado.** Estado e regra do bloqueio em unidade encerrada atualizados.
- [x] **A5 — Instruções de teste incompletas.** Passam a usar `tools/requirements-test.txt` (arquivo que chega com a PR #2).
- [x] **A6 — Matriz de execução.** Texto sobre conflitos corrigido.

## 2. Cuidados durante o merge

- [x] **M1** — Ordem #1 → #2 → #4 com *merge commit*.
- [x] **M2** — CI disparada novamente após redirecionar cada PR.
- [x] **M3** — Textos de status atualizados.
- **M4** — Regra permanente: nenhum commit direto na `main`; toda mudança passa por PR com CI.

## 3. Com etapa de destino

| Item | Ajuste | Destino |
|---|---|---|
| F6 | Varredura de dependências na automação (exigida pelo ADR-0002; a de segredos já existe). | Onda 2 |
| F2 | `messages` não distingue resposta da Assistant de resposta humana e não registra fonte nem modelo. Afeta créditos e auditoria. | Onda 5, antes da Assistant |
| F5 | Valores comerciais antigos: decidido em 2026-11-30 não reescrever o histórico; apagar a branch `docs/roadmap-em-ondas` depois do merge; tratar os valores como já expostos; antes de tornar o repositório público ou dar acesso a terceiros, migrar para um repositório sem o histórico antigo. | Depois do merge |

F1 foi concluído no primeiro bloco da Onda 2: a consulta de módulos, a escrita e a mudança de estado sem identidade só são aceitas da administração do banco (`app.is_db_admin()`, lista de permitidos). Antes, um papel criado depois, ou uma conexão sem `set role`, era dispensado. Testes em `tests/test_isolation.py`, com sabotagens próprias.

F3 (descoberta do setor público no Roadmap §16) e F4 (inteligência de mercado no início de cada fatia) foram concluídos em 2026-11-30.

Pendências já registradas em outros documentos (validação no Supabase, revisão independente de segurança e adjudicação de CNPJ compartilhado) não são repetidas aqui.
