# Solo: modalidades, medição de uso e análise competitiva

Decisão de 2026-12-15. Hierarquia: **Bortys → Solo → Individual, Essencial, Operacional.** O nome PactFlow deixa de existir como produto: tudo pertence ao Bortys; "Pacto" e "Link de Pacto" também deixaram de ser nomenclatura, e o conceito transversal passa a ser **Fechamento** (link externo: Link de Aceite) (ver `docs/onda-1/adr/ADR-0014-solo-modalidades.md`). Este documento não registra valores em reais, limites numéricos nem tamanhos de franquia: são decisão comercial da proprietária e entram pelas funções de catálogo, com motivo e auditoria.

## 1. O que já existia e foi reaproveitado (nada foi reconstruído)

| Necessidade | Já existia | Situação |
|---|---|---|
| Direito por módulo, com vigência | `tenant_entitlements`, `module_dependencies`, `app.module_effective` | reaproveitado; a modalidade só concede e encerra vigências |
| Ligar/desligar pela empresa | `tenant_modules`, `set_tenant_module` | reaproveitado |
| Limites de unidades, pessoas e empresas | `tenant_limits`, `platform_set_limits`, redução agendada, `limit_changes`, `app.enforce_quota` | reaproveitado; a modalidade chama `platform_set_limits` e herda a recusa de redução acima da ocupação |
| Recursos finos (feature) | `features`, `tenant_features` | não alterado |
| Auditoria, motivo, travas | `app.audit`, `app.require_reason`, `app.lock_tenant`, `app.require_platform` | reaproveitado |

## 2. O que faltava e foi implementado (migration `20261215120000_solo_modalities`)

- **Catálogo**: `modalities`, `modality_modules` (fechado sobre as dependências, verificado por função e por teste), limites opcionais por modalidade (nulo = não mexe).
- **Troca de modalidade** para cima e para baixo (`platform_set_modality`), com prévia sem gravar (`platform_modality_preview`), histórico imutável e relatório do que mudou. Nada é apagado: o direito de um módulo que sai ganha fim de vigência e volta ao reatribuir; direito manual fora da modalidade e complemento vigente são preservados; troca que não cabe na ocupação é recusada inteira.
- **Medição de uso** (Blueprint §29.4): ledger imutável de concessões, ajustes, reservas e devoluções; reserva e liquidação atômicas e idempotentes por chave; ordem de consumo franquia, promoção, pacote, excedente; franquia por ciclo mensal, concedida de forma preguiçosa e idempotente; excedente só com autorização da plataforma por empresa e medidor, com teto (sem cobrança automática); alerta no limiar; saldo nunca negativo, inclusive sob concorrência.
- **Complementos**: de módulo (concede o direito, não derruba na troca de modalidade) e de pacote (crédito), com revogação que só retira o saldo restante.
- **Segurança**: RLS em todas as tabelas, privilégios revogados de todos os papéis, acesso só por funções; catálogo comercial só para a proprietária; consumo só por funções internas (`app.reserve_usage` etc.), nunca por chamada direta.

## 3. Matriz funcional por modalidade

| Capacidade | Individual | Essencial | Operacional | Situação no código |
|---|---|---|---|---|
| Clientes e relacionamento | sim | sim | sim | existe (crm) |
| Proposta/orçamento, aceite | sim | sim | sim | existe (sales); Fechamento e Link de Aceite: trilha 2 |
| Ordem de serviço e execução | sim | sim | sim | existe (service) |
| Financeiro (recebíveis, carteira) | sim | sim | sim | existe (finance) |
| Agenda e reservas | não | sim | sim | existe (scheduling) |
| Estoque e compras | não | sim | sim | existe (inventory) |
| Canal do cliente | não | sim | sim | existe (channel) |
| Conexões externas | não | não | sim | existe (connect) |
| Usuários, unidades, empresas | por modalidade | por modalidade | por modalidade | motor existe; valores a definir pela proprietária |
| Assistente (crédito de atendimento) | franquia | franquia | franquia | medidor existe; consumo real depende do provedor de IA (externo) |
| Limites por volume (ex.: clientes) | pendente | pendente | pendente | adiado: exige gatilho em tabela já validada e decisão comercial |

## 4. Análise competitiva (sem preços)

| Concorrente | Como estrutura planos | O que aprendemos | Onde o Bortys fica melhor |
|---|---|---|---|
| Jobber | degraus com usuários incluídos e complementos (rota, checklists, custos, recepcionista de IA); portal do cliente para aprovar e pagar | complemento vendável por capacidade; portal fecha o ciclo | complemento de módulo e de pacote já nascem no mesmo motor de direitos, com histórico e auditoria; cadeia proposta→OS→cobrança contínua |
| Housecall Pro | degraus por nº de usuários, usuário extra por degrau, complementos (proposta, planos recorrentes) | limite de usuários é o eixo principal do preço | limites já aplicados no banco com recusa de redução que não cabe |
| HoneyBook, Dubsado, Bonsai | ciclo proposta→contrato→fatura→pagamento com CRM leve; arquivo único de proposta+contrato+fatura | a continuidade sem redigitar é o valor percebido | Fechamento e Link de Aceite vão além: ligam execução, evidência, custo e margem, com trilha auditável |
| Conta Azul (BR) | degraus por perfil (MEI a avançado), venda→cobrança→nota→baixa | adequação a MEI e cobrança nacional (Pix, boleto, NFS-e) | mesmo núcleo adaptável do MEI à empresa maior, sem trocar de produto |

Diferenciais a preservar: carteira auditável, canal com Sentinela/SLA, direitos do titular e exportação, isolamento e auditoria no banco, núcleo adaptável único.

## 5. O que ainda depende de decisão ou de terceiros

Valores, limites e franquias por modalidade (proprietária); provedor de IA para consumo real; cobrança de excedente (exige autorização contratual); entrega de alertas (e-mail desligado); Fechamento e Link de Aceite (trilha 2, em seguida).
