# Modelo de recebíveis: o que é cada coisa (A1 → A2)

> Estado em 2026-12-08. Marcadores: **implementado** (código no repositório), **testado** (teste automatizado local/CI), **integrado** (ligado a sistema externo), **pendente**. Nada aqui está homologado nem em produção; nenhuma integração externa existe.

O erro mais caro em financeiro é tratar cinco coisas diferentes como se fossem uma. O Bortys as separa desde o A1, para que o A2 (pagamento integrado) **acrescente** camadas sem reconstruir o que já existe.

| Conceito | O que é | Onde vive | Estado |
|---|---|---|---|
| **Recebível** (parcela) | O que a empresa tem a receber de alguém: valor, vencimento, origem (orçamento, ordem ou avulso), tipo (sinal/cobrança), situação | `receivables` (uma linha por parcela; `plan_id`, `installment_no`, `installments`) | implementado, testado |
| **Baixa / estorno** | Recebimento interno aplicado a um recebível (meio, data, valor). Estorno é nova linha, nunca edição | `receivable_payments` (`origin` manual/external, `fee_cents`, `payment_reference_id`) | implementado, testado (origem `manual`); `external` é só estrutura |
| **Lançamento** | Dinheiro que entrou ou saiu, no livro-razão append-only | `ledger_entries` (origens reservadas `receivable_payment`/`receivable_reversal`) | implementado, testado |
| **Tentativa de pagamento / transação externa** | O que o provedor (gateway, Pix, boleto) criou e o que aconteceu com ela. Um recebível pode ter várias tentativas | `payment_attempts` (cobrança pedida) + `payment_events` (caixa de entrada) + `payment_references` (transação confirmada, ligada à baixa) | implementado e testado com simulador (A2); nenhum provedor real |
| **Liquidação (repasse)** | O dinheiro que o provedor repassa à empresa, já líquido de taxa, em lote | `provider_settlements` + `reconciliation_issues` | implementado e testado com simulador (A2) |
| **Documento fiscal** | Nota/recibo emitido sobre a operação | `fiscal_documents` + `fiscal_events` (append-only) | implementado e testado com simulador (A2); emissão real depende de provedor e certificado |
| **Histórico** | Quem fez o quê em cada recebível, em ordem, sem edição | `receivable_events` (aberta, recebimento, estorno, vencimento alterado, cancelada) | implementado, testado |

## Regras que o A1b fixa

- **Parcelas.** Uma operação vira 1 a 60 parcelas, cada uma com o seu vencimento. Sem valores, o total se divide em partes iguais e a sobra do arredondamento vai para a última; com valores, eles precisam somar o total. Tudo ou nada. A soma das parcelas ativas de um orçamento nunca passa do total dele.
- **Dados existentes.** Cada recebível do A1 vira "parcela 1 de 1" do próprio plano; nenhum valor, vencimento, baixa ou lançamento muda.
- **Baixa parcial e total** por parcela, idempotente por chave, com trava da linha: duas baixas simultâneas nunca passam do saldo.
- **Cancelamento** exige motivo. Parcela com baixa não se cancela: estorna-se primeiro. Cancelar o plano é tudo ou nada. O cancelamento do orçamento aprovado cancela as parcelas sem baixa e é **recusado** enquanto houver dinheiro recebido.
- **Reagendamento** só em parcela aberta/parcial, com motivo, registrando vencimento anterior e novo.
- **Estorno interno** espelha o lançamento; uma baixa só se estorna uma vez. Baixa de origem externa **não** se estorna por aqui: o estorno vem do provedor (A2).
- **Conferência.** `receivables_integrity` compara, por parcela, o valor recebido com baixas menos estornos e cada baixa com o seu lançamento (valor, moeda, direção).
- **Relatório.** `receivables_report`: em aberto, em atraso, inadimplência em pontos-base, envelhecimento (a vencer, 1–30, 31–60, 61–90, 90+), recebido líquido por meio e maiores valores em atraso por cliente.

## O que o A2 acrescenta (implementado e testado localmente com simulador; sem trocar nada acima)

1. Adaptadores de provedor atrás de um contrato (criar cobrança, consultar, cancelar, estornar), sem escolher fornecedor antes da decisão comercial.
2. Recebimento de webhooks com assinatura, deduplicação e fila; cada evento vira transação em `payment_references`.
3. Baixa `origin = 'external'` criada só por função interna do A2, com `payment_reference_id` e `fee_cents` (valor líquido = valor − taxa).
4. Conciliação: extrato/repasse do provedor × transações × baixas × ledger; divergência vira pendência, nunca ajuste silencioso.
5. Estorno e chargeback vindos do provedor, espelhados no ledger.
6. Documento fiscal ligado à operação, em módulo próprio.

**Dependências externas (não decididas, não simuladas):** provedor de pagamento e política comercial, provedor fiscal e certificado.

## Regras que o A2 fixa

- **Pagamento confirmado baixa o recebível; só o repasse conciliado o liquida.** Aprovado não é liquidado.
- **Evento é guardado antes de ser aplicado**, com chave (conta, id do evento): repetido é ignorado; fora de ordem nunca volta o estado; o que depende de outro evento espera, com recuo e fila morta.
- **Reembolso** é nova linha de baixa do tipo reembolso, saída no ledger, nunca acima do pago; **chargeback** perdido reembolsa, ganho não move dinheiro.
- **Dinheiro sem par** (valor diferente, recebível já cancelado, repasse com item desconhecido, taxa diferente) vira pendência de conciliação com a causa; nada é ajustado em silêncio.
- **Nota fiscal é outro assunto:** estados e eventos próprios; cancelar cobrança com nota autorizada é recusado; rejeição exige código; substituição liga duas notas.
- **Sem credencial no banco** e sem modo real: a conta guarda só a referência do segredo; `live` é recusado pela estrutura.
