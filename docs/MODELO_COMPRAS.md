# Modelo de compras e contas a pagar (bloco A5)

Status (2026-12-09): **implementado e testado localmente e na CI; migration aplicada no Supabase hospedado e código em produção desde 2026-12-09 (`89dcb5f`, `dpl_3b7qbx4Ydt4FCz7i4ock2bbt27Yp`); sem homologação e sem uso externo.** Migration `20261209212652_purchasing_payables.sql`. Nível L2 (funcional, ponta a ponta no banco e no navegador com dados sintéticos).

## 1. Ciclo entregue

necessidade de compra → cotação → aprovação → pedido → recebimento → estoque → conta a pagar → fluxo de caixa.

| Etapa | O que o banco decide |
|---|---|
| Necessidade | Consumo dos últimos 60 dias ÷ 60 = média diária; ponto de pedido = maior entre o mínimo e média × prazo (melhor fornecedor ou 7 dias); estado precisa/ok/excesso; quantidade sugerida; melhor fornecedor e custo; valor parado em excesso |
| Cotação | Pedido de cotação com chave idempotente; propostas por fornecedor; comparação por item; adjudicação automática (menor preço) ou escolhida; um pedido por fornecedor |
| Aprovação | Limite por empresa (desligado por padrão, para o dono solo não travar); acima do limite o aprovador deve ser outra pessoa que quem criou; só `finance.reverse` altera o limite |
| Pedido | Estados pendente de aprovação / aprovado / enviado / parcial / recebido / cancelado / encerrado; pedido direto sem cotação |
| Recebimento | Parcial; recusa excesso; idempotente por chave; movimento de estoque (motivo recebimento) e custo médio móvel; variação de custo e diferença de nota gravadas |
| Contas a pagar | Cobrança de recebimento em 1–12 parcelas; conta manual; baixa idempotente; estorno espelhado no ledger; cancelamento só sem baixas; fila «recebido sem conta a pagar» |
| Caixa | `cash_report` passa a trazer pago, estorno do pago, saldo líquido, atrasos a pagar e previsão de saída; CSV ampliado |

Regras de integridade: tabelas de recebimento e baixa são só de inserção; o ledger exige concessão de escrita para as origens `payable_payment`/`payable_reversal`; `payables_integrity` confere a soma das parcelas com a nota; permissões `finance.read/write/reverse` e módulos `inventory` e `finance`; fornecedores por unidade; cópia da empresa inclui as 14 tabelas novas (92 seções).

## 2. Critérios de aceite (todos exercidos)

1. Um usuário autorizado percorre o ciclo inteiro e o saldo de estoque, o custo médio, a conta a pagar e o caixa batem com o banco (`tests/test_purchasing.py`, ciclo completo; e2e `test_zz_purchasing.py`).
2. Recebimento maior que o pedido é recusado; cinco recebimentos simultâneos do mesmo saldo: dois entram, três são recusados.
3. Mesma chave repetida aplica uma vez; mesma chave com outro conteúdo é recusada; pagamentos simultâneos não passam do saldo.
4. Acima do limite, o próprio criador não aprova.
5. Sem permissão ou com módulo desligado: negado; outra empresa não enxerga nem escreve.
6. Origens reservadas do ledger e tabelas só de inserção não aceitam escrita direta.
7. Telas «Compras» e «Contas a pagar» em português e inglês, com avisos de erro e sem texto solto.

## 3. Pesquisa competitiva (fato documentado × inferência)

Fontes consultadas nas rodadas anteriores: páginas de produto/ajuda de Omie, Conta Azul, Bling, Odoo, Zoho Inventory e avaliações em Capterra/G2.

- **Documentado:** os ERPs horizontais têm pedido de compra, entrada por nota e contas a pagar; Odoo e Zoho têm cotações com comparação e regras de reposição; Bling e Omie importam NF-e de entrada.
- **Inferência (não provada):** nos pequenos serviços, o ciclo costuma ficar partido entre planilha, ERP e banco; a necessidade de compra raramente nasce do consumo real do estoque e a conta a pagar raramente nasce do recebimento.
- **Onde o Bortys se propõe diferente (a provar com piloto):** necessidade calculada pelo consumo registrado; recebimento que gera estoque, custo e conta a pagar na mesma operação; fluxo de caixa que já mostra a saída; tudo com a mesma permissão, auditoria e isolamento do restante.
- **Onde ainda perde:** importação de NF-e, envio automático ao fornecedor, conciliação com extrato, lotes/validade (ver §5).

## 4. Os três resultados

1. **O que a empresa faz:** repõe estoque com base no consumo, compara fornecedores, aprova compra com dupla checagem, recebe parcial, paga em parcelas e vê a saída no caixa.
2. **Trabalho eliminado:** redigitação do recebimento no financeiro, cálculo manual de custo médio e de ponto de pedido, conferência manual de duplicidade.
3. **Vantagem sobre a soma de concorrentes:** um fluxo só, com garantias no banco; não está provado contra um fluxo concorrente real, apenas construído e testado aqui.

## 5. Classificação do que ficou de fora

**B (dependência externa):** importação de NF-e (SEFAZ/certificado); envio da cotação/pedido por e-mail ou WhatsApp; conciliação com extrato bancário.

**C (roadmap):** lotes e validade; demanda por reservas/serviços abertos e receitas; portal do fornecedor; fornecedores no nível da empresa; contas recorrentes; tabela de eventos da conta; leitura pelo Assistente; vínculo de consumo por venda/serviço além dos movimentos atuais.

## 6. Evidências locais

DB: `test_purchasing` 11/11; `test_schema_registry`, `test_ci_gates`, `test_isolation`, `test_finance_views`, `test_receivables`, `test_company_export` verdes; `migration_check` 0 problemas; `schema_check gate main` compatível. Web: vitest 521, typecheck e lint limpos; e2e de compras, caixa e estoque×financeiro passam. Banco hospedado: migration aplicada em 2026-12-09 (versão `20261209212652`), conferida só por leitura: 14 tabelas com RLS e sem grant direto, 25 funções, 92 seções de exportação; sem teste mutável no banco hospedado.


## Exceções do ciclo (Etapa 3, 2026-12-10) — o que é garantido e o que falta

Verificado por `tests/test_purchasing_exceptions.py` (banco, local) e pelo e2e `test_zz_purchasing` (navegador):

| Exceção | Comportamento |
|---|---|
| Chegou menos que o pedido | Recebimento parcial; saldo do pedido continua aberto; estoque entra só pelo que chegou |
| Chegou a outro preço | O custo informado no recebimento entra no custo médio e no último custo; o saldo do pedido segue em quantidade |
| Falha numa linha do recebimento | Nada grava (sem recibo, sem estoque, sem quantidade recebida) |
| Mesma chave de recebimento (em sequência ou simultânea) | Um efeito só; a repetição devolve o mesmo recibo |
| Fornecedor substituto | Pedido cancelado não conta como «a caminho»; novo pedido a outro fornecedor conta uma vez; o cancelado não recebe |
| Pagamento parcial, quitação e estorno | Saldo e situação coerentes; acima do saldo recusado; conta quitada não cancela sem estorno; integridade (saldo, razão, estoque) sem divergência |
| Duas pessoas cobrando o mesmo recebimento | Um conjunto de contas só |
| Cancelar contas de um recebimento | Permite cobrar de novo, sem dívida dupla |
| Permissão por etapa | Receber exige estoque; cobrar e pagar exigem financeiro; ninguém faz a etapa do outro |

**Lacuna aberta (B): devolução ao fornecedor** com saída de estoque e abatimento na conta a pagar — F3-14 na matriz.
