# Ajustes pendentes

- **Data:** 2026-11-30
- **Status:** registro aberto; nada aqui foi corrigido ainda
- **Autoridade superior:** Blueprint, Roadmap, ADRs vigentes e [governança de execução](../EXECUTION_GOVERNANCE.md)
- **Base conferida:** resultado combinado das PRs #1 (`164a976`), #2 (`9f8dc10`) e #4 (`5f2a00d`)
- **Método:** leitura de código e documentos e simulação local do merge; sem rodar testes

Quando um item for resolvido, marcar com o commit e a evidência.

## 1. Corrigir antes do merge

- [ ] **A1 — Bloqueio só da unidade aplicado a unidade já encerrada protege menos que o encerramento forçado.** Visto pela leitura do SQL; ainda não reproduzido em teste. O caminho de unidade encerrada em `platform_close_unit` não cria registro de encerramento forçado nem de bloqueio quando o alcance é `unit`, e duas proteções dependem desse registro:
  - autônomo: `platform_provision_tenant` confere os titulares atuais e os de encerramentos forçados; trocado o proprietário, o antigo pode receber conta nova;
  - mesmo CNPJ: `app.guard_unit_blocks` só alcança um cadastro liberado antes se houver encerramento forçado posterior à liberação, o que contraria o [ADR-0009](adr/ADR-0009-ciclo-de-vida-da-unidade.md).
  - Pronto quando: os dois casos tiverem teste que falhe antes e passe depois, sabotagem na auditoria e CI aprovada.
- [ ] **A2 — Arquivo solto na `main`.** `tools/audit/mutations.py` entrou por commit direto (`83fa64d`) e a reversão (`4dca5bc`) não o removeu. Causa conflito na PR #2. Removê-lo deixa a `main` com o mesmo conteúdo de `3d62bc3`; com isso a simulação de #1, #2 e #4 passou sem conflito.
- [ ] **A3 — Roadmap contraditório.** O topo diz que as três decisões do ADR-0009 foram implementadas; abaixo há um item aberto (“alinhar SQL de referência…”) e três marcados com “implementação SQL/testes pendente”. Ajustar depois de A1.
- [ ] **A4 — ADR-0009 desatualizado.** Ainda registra como “diferença conhecida” que o modelo não permite bloquear unidade já encerrada.
- [ ] **A5 — Instruções de teste incompletas.** `README.md`, `docs/onda-1/README.md` e `10-roteiro-de-revisao.md` mandam instalar três pacotes soltos. Seguindo isso, o teste da data do envelope de evento falha. Usar `pip install -r tools/requirements-test.txt` (arquivo que chega com a PR #2).
- [ ] **A6 — Matriz de execução incorreta.** Afirma que as três branches estão sem conflito; vale entre elas, não contra a `main` enquanto A2 existir.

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
| F3 | Roadmap §16 (setor público) ainda traz entrevistas como primeira tarefa de descoberta. Alinhar à política de evidência (dados públicos primeiro; entrevistas para lacunas), mantendo o que a regulação exigir. | Junto de A3 |
| F4 | Incluir no início de cada fatia a consulta à [inteligência de mercado](../MARKET_INTELLIGENCE.md), ligando as dores encontradas a requisitos e testes. | Abertura da Onda 2 |
| F5 | Valores comerciais antigos seguem na branch `docs/roadmap-em-ondas` e no histórico do Git. Apagar a branch ou reescrever o histórico depende de decisão do responsável. | Decisão do responsável |

Pendências já registradas em outros documentos (validação no Supabase, revisão independente de segurança e adjudicação de CNPJ compartilhado) não são repetidas aqui.
