# Contratos de plataforma (Roadmap §32.2)

## Contratos mínimos congelados (v1)
| Contrato | Tabelas |
|---|---|
| Identidade e vínculos | `tenants`, `legal_entities`, `units`, `memberships`, `roles` |
| Contratado e uso | `tenant_limits`, `quota_events` |
| Cliente | `customers`, `customer_assets`, `consent_records` |
| Catálogo | `catalog_items` |
| Solicitação e orçamento | `service_requests`, `quotes`, `quote_lines` |
| Agenda e capacidade | `resources`, `bookings` |
| Trabalho | `work_orders` |
| Estoque | `stock_items`, `stock_movements` |
| Pagamento | `ledger_entries`, `payment_references` |
| Conversa/chamado | `conversations`, `messages` |
| Sistema externo | `external_links` |

“Congelado” significa que mudar segue o [versionamento](05-contexto-schema-autorizacao.md). Detalhes de cada nicho entram por adição.

## Configuração versionada de processos e políticas (especificado)
- Cada item: chave, escopo (plataforma, plano, empresa, unidade), versão, dono, aprovação, vigência e motivo.
- Precedência: do mais específico ao mais geral, **mas nenhum nível inferior enfraquece** segurança, isolamento, integridade, lei ou regra financeira.
- A resposta informa o valor efetivo e de onde veio. Instâncias em andamento guardam a versão usada.
- Configuração é dado validado; nunca código executável.

## Avaliação de permissão
`permitido = autenticado ∧ vínculo ativo ∧ conta ativa ∧ permissão (conta, empresa legal ou unidade) ∧ [para escrita] módulo habilitado ∧ unidade ou empresa legal ativa`. Na dúvida, nega.

Criar unidade, acesso ou empresa legal exige ainda vaga contratada ([ADR-0008](adr/ADR-0008-hierarquia-e-limites.md)).

## Eventos
Envelope v1 e regras do [ADR-0004](adr/ADR-0004-eventos-e-idempotencia.md). Hoje emitidos: `<entidade>.status_changed`, sem dado pessoal. Novos tipos declaram versão, produtor, consumidores e esquema do conteúdo.

## Registro de fonte de verdade
Por entidade no registro de esquemas (`bortys` por padrão) e por vínculo em `external_links`. Sincronização nos dois sentidos só com regra de conflito escrita, por campo.

## Auditoria e observabilidade
| Campo | Interface | API | Automação | IA |
|---|---|---|---|---|
| `correlation_id`, `request_id` | gera | propaga | herda | herda |
| empresa e unidade | ✔ | ✔ | ✔ | ✔ |
| ator humano e identidade técnica | ✔ | ✔ | ✔ | ✔ + quem pediu |
| ação, entidade, motivo, resultado | ✔ | ✔ | ✔ + versão da regra | ✔ + modelo, versão, ferramenta, custo |
| origem | `web` | `api` | `automation` | `assistant` |

Logs não recebem segredo, corpo de mensagem nem dado pessoal. A auditoria do banco já grava ator, ação, entidade, colunas alteradas e correlação. `source` distinto por canal, identidade técnica, versão de regra e campos de IA ainda precisam ser gravados (Ondas 2 e 5).

## Ainda não implementado
- Runtime de integração (cofre, saúde do conector, recebimento de webhook, checkpoint, reconciliação): **Onda 2**.
- Canal do cliente no navegador com links seguros: **Onda 3**.
