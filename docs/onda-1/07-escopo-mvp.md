# Fluxo principal e escopo de entrada dos pilotos

Escopo da Onda 3 (decisão D7). Origem: Roadmap Fase 2 e §32.1; Blueprint §12. Fica congelado para o primeiro ciclo: mudança só por ADR. As entrevistas podem ajustar detalhes.

> **Nota de vigência (2026-11-30):** este escopo foi congelado sob a decisão D7 anterior e não deve mais ser interpretado isoladamente como a composição comercial obrigatória. A **ADR-0010** supersede a estratégia de construir todo o escopo antes dos pilotos. A referência ativa para profundidade, prioridades, fluxo comercial e itens adiados é [Matriz de redução de escopo e execução](../../EXECUTION_REDUCTION_MATRIX.md). Este documento permanece como registro da modelagem e dos fluxos de referência da Onda 1; estoque/compras são ativados por segmento e não são pré-requisito universal.

## Fluxo principal (assistência técnica)
| Passo | Registro | Situação no modelo |
|---|---|---|
| 1. Solicitação | `service_requests` | pronto |
| 2. Orçamento | `quotes`, `quote_lines` | pronto |
| 3. Aprovação do cliente por link seguro | `quotes` | estado pronto; link na Onda 3 |
| 4. Agendamento e atribuição | `bookings`, `resources` | agenda pronta; atribuição de pessoa na Onda 3 |
| 5. Execução com evidência | `work_orders` | ordem pronta; fotos e anexos na Onda 3 |
| 6. Conclusão | `work_orders` | pronto |
| 7. Cobrança e situação do pagamento | `ledger_entries`, `payment_references` | registro pronto |
| 8. Pós-venda | `conversations`, `messages` | registro pronto; envio na Onda 3 |

## Cadeia com estoque (pet shop)
Agendamento ou venda → baixa de estoque → recebimento → recomendação de reposição → compra aprovada. Prontos: agenda, saldo e movimentos, lançamentos. Faltam: venda, caixa, fornecedor, compra, lote e validade.

## Incluído
Acesso, empresas legais, unidades e limites contratados; clientes e itens atendidos; catálogo; agenda; solicitações e funil simples; orçamento; ordem de serviço; tarefas e equipe; estoque; venda e compra básicas; financeiro operacional; painel com indicadores essenciais; notificações transacionais; link do cliente e perfil público básico (D3); importação e exportação; histórico e auditoria.

## Fora deste ciclo
Portal e site completos, assistente e agentes, split e provedores de pagamento próprios, assinaturas, comissões, marketplace, integrações sob demanda, emissão fiscal.

## Critérios de aceite
1. Operador e cliente completam o fluxo sem planilha paralela.
2. Nenhuma reserva dupla e nenhuma baixa duplicada sob concorrência ou repetição.
3. Uma empresa não vê nem altera dado de outra; cada papel só faz o que pode.
4. Falha no meio do fluxo é recuperável e fica na auditoria.
5. Medição de partida com a empresa piloto antes de afirmar ganho.
