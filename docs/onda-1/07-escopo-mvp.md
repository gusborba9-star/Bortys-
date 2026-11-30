# Fluxos de referência do núcleo operacional e marco de prontidão dos pilotos

Este documento registra os fluxos operacionais usados para modelar e testar o núcleo da Bortys. Não representa uma redução do escopo total nem autoriza iniciar pilotos externos ao fim da Onda 3. A entrada nos pilotos ocorre somente após a conclusão e homologação do escopo completo das Ondas 1, 2, 3, 5 e 6, conforme ADR-0011.

> **Regra vigente:** os fluxos abaixo são referências de implementação do núcleo, não o catálogo completo do produto. As capacidades de estoque, compras, portal, presença digital, Assistant, Connect, analytics, marketplace, Enterprise e demais módulos permanecem no escopo aprovado do Blueprint/Roadmap e devem estar construídas e homologadas antes dos pilotos externos. A ativação por tenant é controlada pelo ciclo de vida do módulo, direitos e painel administrativo.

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

## Capacidades exercitadas neste núcleo
Acesso, empresas legais, unidades e limites contratados; clientes e itens atendidos; catálogo; agenda; solicitações e funil simples; orçamento; ordem de serviço; tarefas e equipe; estoque; venda e compra básicas; financeiro operacional; painel com indicadores essenciais; notificações transacionais; link do cliente e perfil público básico; importação e exportação; histórico e auditoria. As demais capacidades estão detalhadas no Blueprint e nas fases/ondas correspondentes do Roadmap.

## Fora do domínio deste núcleo
Portal e site completos, assistente e agentes, split e provedores de pagamento próprios, assinaturas, comissões, marketplace e integrações avançadas pertencem a outras fases/ondas do escopo completo. Emissão fiscal, escrituração contábil e folha permanecem integrações/especialidades externas conforme limites do Blueprint.

## Critérios de aceite
1. Operador e cliente completam o fluxo sem planilha paralela.
2. Nenhuma reserva dupla e nenhuma baixa duplicada sob concorrência ou repetição.
3. Uma empresa não vê nem altera dado de outra; cada papel só faz o que pode.
4. Falha no meio do fluxo é recuperável e fica na auditoria.
5. Medição de partida antes do piloto externo e comparação de resultados após a implantação.
