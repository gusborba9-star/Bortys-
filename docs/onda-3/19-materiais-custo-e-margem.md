# Materiais da ordem de serviço, custo real e margem (F3-4)

Estado (2026-12-10): **implementado, testado e aplicado ao Supabase hospedado**; **app ainda não implantado nem homologado**. A migration está registrada no servidor como `20261210122536_work_order_materials.sql`; o arquivo da branch foi renomeado para essa versão antes do merge. A aplicação continua sem deploy e sem uso externo.

## 1. O problema

Antes: a ordem de serviço não tinha materiais. O estoque só se movia à mão (tela de estoque) e o custo de uma ordem não existia; sem custo não há margem, e o recebível da ordem ficava sem referência de lucro.

## 2. O fluxo, ponta a ponta

| Passo | Quem/quando | Efeito | Onde fica |
|---|---|---|---|
| Receita do serviço | Quem edita o catálogo (`catalog.write`) | Diz quanto de cada produto uma unidade do serviço consome | `service_recipes`; tela *Catálogo → Receitas de serviço* |
| Orçamento aprovado → ordem | Fluxo já existente | A ordem nasce ligada ao orçamento e congela a receita vigente nesse momento | `work_orders.quote_id` + `work_order_recipe_snapshots` |
| Execução | `in_progress`, `waiting` ou `done` | Só então material pode sair; ordem aberta ou cancelada não aceita | regra do banco |
| Baixa | `stock.write` **e** `workorders.write` | Receita expandida (quantidade da linha × receita) e/ou linhas manuais; uma gravação só; custo = custo médio do estoque **congelado** na linha | `work_order_materials` + `stock_movements` (`consumption`) |
| Devolução | Mesmas permissões, com motivo | Estoque volta; a linha sai do custo; não repete | movimento `return` |
| Custo e margem | `stock.read` vê materiais e quantidades; **`finance.read`** vê custos e indicadores financeiros, mesmo sem `stock.read` | Receita = total do orçamento (ou recebíveis da ordem, sem orçamento); margem parcial = receita − custos conhecidos de materiais. Se houver custo desconhecido, a margem não é calculada. | `work_order_costing` |
| Cobrança e caixa | Fluxo já existente | Recebível, baixa e estorno seguem como antes | `receivables` |

A baixa **não é automática ao concluir a ordem**: quem executou confirma o que saiu. A receita preenche a conta; a decisão é humana (evita baixar o que não foi usado e mantém o motivo de cada diferença).

## 3. Regras e exceções (cada uma tem teste de banco)

- **Repetição:** a chave representa o lote completo e fica vinculada ao payload canônico (itens, quantidades e origem). Mesma chave + mesmo payload = um efeito só, em sequência e simultâneo; payload diferente ou outra ordem é recusado. Uma trava transacional por empresa impede que a mesma chave seja aceita em duas ordens concorrentes.
- **Atomicidade:** se uma linha não tem saldo, **nenhuma** linha do pedido grava e o estoque não muda.
- **Concorrência:** quatro ordens disputando 3 unidades de um item (1,5 cada) → exatamente duas passam; o saldo nunca fica negativo.
- **Receita aplicada duas vezes:** recusada (a segunda baixa seria dupla).
- **Receita sem orçamento, sem receita ou sem estoque na unidade:** recusada com motivo (`semreceita`).
- **Receita congelada:** a ordem guarda snapshot da receita vigente no momento de sua criação; alterações posteriores no catálogo não mudam a expectativa histórica. Ordens anteriores à migration, sem snapshot, usam lançamento manual.
- **Custo congelado:** mudar o custo médio depois não reescreve ordens antigas. Custo zero conhecido permanece válido; ausência de custo é registrada separadamente.
- **Item sem custo médio conhecido:** a linha é identificada sem custo; a margem parcial fica indisponível até que todos os materiais consumidos tenham custo conhecido (`lines_without_cost`). Custo zero conhecido permanece válido.
- **Ordem cancelada:** os materiais ficam até alguém devolver com motivo (o custo não some sem rastro).
- **Unidade encerrando/encerrada e conta bloqueada:** as mesmas travas do resto da operação (gatilho de estado da unidade e do portão da conta) valem para o lançamento.
- **Permissão por etapa:** estoque sozinho não lança; ordem sozinha não lança; `stock.read` acessa materiais/quantidades; `finance.read` acessa totais financeiros mesmo sem `stock.read`; quem não tem nenhuma das duas permissões não lê o painel. Sem `finance.read`, custos e margem não são retornados.
- **Isolamento:** outra unidade e outra empresa não leem nem gravam; as tabelas são fechadas ao cliente (somente funções).
- **Auditoria e eventos:** `work_order.materials_recorded` e `work_order.material_returned` saem pelo outbox na mesma transação; cada lançamento tem linha de auditoria.
- **Cópia da empresa:** as duas tabelas entram na exportação (`app.export_sections`).

## 4. O que é genérico e o que é especializado

Genérico (uma só implementação, quatro segmentos testados com a mesma função: pet shop, oficina, clínica, lavanderia, mais prestação de serviço sem material): receita, baixa, devolução, custo, margem, permissões, estados.

Especializado, **fora do núcleo e ainda não feito**: validade e lote do material (clínica, alimentação), série/placa da peça (oficina), rastreabilidade por peça (lavanderia), prontuário e consumo por paciente (clínica), comissão e custo de mão de obra. Cada um é extensão de domínio (BLUEPRINT §17.4), ligada ao núcleo por contrato, nunca um desvio no núcleo.

## 5. Lacunas conhecidas (classificação A/B/C)

| Lacuna | Classe | Por quê |
|---|---|---|
| Custo de **mão de obra** e despesas na margem | B | A margem é «de materiais»; a tela diz isso. Depende de apontamento de tempo/comissão (Onda 5) |
| Baixa **automática** na conclusão da ordem | B | Escolha de projeto (confirmação humana); pode virar opção por empresa na evolução do núcleo adaptativo |
| Receita para ordem **sem** orçamento | B | Lançamento manual cobre; receita por serviço da ordem exigiria linhas de serviço na ordem |
| Reserva de material ao aprovar o orçamento | C | Concorrentes declaram reserva; depende de F3-5 (demanda prevista) |
| Indicadores/painel de margem por período | B | A margem por ordem existe; agregação por período entra com relatórios gerenciais |


**Expurgo e retenção:** snapshots de receita e lançamentos de materiais são dados dependentes da ordem e usam `ON DELETE CASCADE`. Quando o expurgo autorizado elimina uma ordem, esses registros operacionais derivados são eliminados na mesma transação. O ledger de movimentos de estoque permanece como histórico quantitativo; seus campos de origem não contêm dados pessoais e não são usados como FK para a ordem.
