# Capacidades compartilháveis (Roadmap §18-A)

Inventário a partir dos Blueprints dos dois produtos (Bortys §26; Tysvora §7, §9, §11, §14, §32). Classes: **CU** Core Universal, **SC** Shared Capability, **BC** composição Bortys, **DE** extensão de domínio. Reuso em todos os casos: especificação ([ADR-0006](adr/ADR-0006-reuso-tysvora.md)).

| Capacidade | Bortys | Tysvora | Classe | Dono na Bortys | Contrato, eventos e permissões |
|---|---|---|---|---|---|
| Identidade e acesso | Identity & Access | Identity & Access Engine | CU | plataforma | `memberships`, `roles`; `access.manage` |
| Organização e vínculos | Organization & Relationship | Organization & Relationship Engine | CU | plataforma | `tenants`, `units` |
| Fluxo e tarefas | Workflow & Task | Workflow & Task Engine | SC | plataforma (Onda 3) | máquinas de estado v1 |
| Eventos e notificações | Events & Notifications | Notification Engine | SC | plataforma | envelope v1; `*.status_changed` |
| Comunicação | Communication | Patient Engagement & Communication | SC | `crm` | `conversations`, `messages` |
| Integração | Bortys Connect | Universal Integration & Data Adaptation | SC | `connect` | `external_links` |
| Contexto e qualidade de dados | Data Context & Quality | Grafo de Contexto | SC | plataforma | registro de esquemas v1 |
| Auditoria e governança | Audit & Governance | AuditEntry | CU | plataforma | `audit_events`; `audit.read` |
| Equipe e capacidade | Workforce & Capacity | Workforce / Capacity | SC | `scheduling` (Onda 5 para escala) | `resources`, `bookings` |
| Jornadas e programas | Program & Journey | Program Engine | SC | Onda 5 | a definir |
| Sinais operacionais | Sentinela | Sentinela & Intelligence | SC | Onda 5 | a definir |
| IA assistiva | AI Gateway / Copilot | AI Gateway | SC | Onda 5 | a definir |
| Documentos | Document Infrastructure | Clinical Document Engine | SC (a parte clínica é DE) | Onda 2/3 | a definir |
| Indicadores e capacidade | painéis e métricas (§26.3) | Analytics & Capacity Optimization Engine | SC | Onda 3 (essenciais) | derivados dos eventos; a definir |
| Operação de campo | §26.3 | Field Operations Engine | SC | `service` (Onda 5 para campo avançado) | `work_orders` |
| Entrada e triagem | solicitação | Care Intake & Triage | o mecanismo é SC; critérios clínicos são DE | `sales` | `service_requests` |
| Acompanhamento posterior | pós-venda | Follow-up Engine | SC | Onda 5 | a definir |
| Planos e direitos | Commerce & Entitlements | Modular Commerce | BC | plataforma | `modules`, `tenant_entitlements`; `modules.manage` |
| Orçamento, agenda comercial, estoque, financeiro | Bortys | — | BC | módulos | ver registro |
| Cuidado, protocolos, prescrição, prontuário | — | motores clínicos | DE (Tysvora) | **não importar** | — |

## Duplicidades a evitar
Um só mecanismo para cada tema: identidade, vínculos, fluxo, tarefas, comunicação, integração, auditoria, documentos e indicadores. Nenhum módulo cria o seu próprio.

## Versionamento
Contratos têm versão inteira. Mudança incompatível exige nova versão, migração e reversão (verificado por `tools/schema_check.py`).

## Testes
- Compatibilidade: o envelope de evento contém todos os campos de `DomainEvent` do Tysvora (`tests/test_events_audit.py`). A lista é copiada no teste; não há verificação automática contra o repositório dele.
- Isolamento: `tests/test_isolation.py`. Não existe acesso entre os produtos.
