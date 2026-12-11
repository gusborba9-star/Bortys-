# 22 — Auditoria competitiva e matriz de oportunidades (Etapa 3, 2026-12-11)

Consulta em 2026-12-11, por busca na web. **Tipo de evidência:** **F** = documentação ou página oficial do fornecedor; **P** = notícia/avaliação de terceiros; **I** = inferência técnica minha; **H** = hipótese não validada. Nada aqui é opinião de usuário coletada em Reclame Aqui, G2 ou Capterra: essas fontes **não foram analisadas** nesta rodada (apenas a existência de uma reclamação sobre um concorrente vertical foi vista, sem leitura do caso).

> **Atualização 2026-12-11 (tarde):** a pesquisa foi ampliada e cruzada com o código em [23](23-auditoria-competitiva-aplicacoes.md); os dados brutos estão em `docs/pesquisa-competitiva/2026-12-11/`. A cobertura abaixo é a da primeira rodada.

## 1. Cobertura da pesquisa

| Grupo | Consultado nesta rodada | Não consultado (pendente) |
|---|---|---|
| ERP | Omie, Bling, Conta Azul, TOTVS Protheus, Oracle NetSuite, Dynamics 365 Business Central | SAP, Tiny ERP |
| CRM e relacionamento | Salesforce, HubSpot, Pipedrive, RD Station, Zoho One (preço por terceiros) | profundidade de Zoho |
| Complementares | — | Power BI, MuleSoft, Slack, Jira |
| Verticais | Pet/clínica veterinária: Simples Vet, Vetus, BemPrático, VetSoft, Gestor Pet Shop, Pet Shop Control, Doggi Suite (catálogo B2B Stack, só categorias) | clínicas humanas, oficinas, lavanderias, farmácias, supermercados, indústria, logística, construção, educação, alimentação |

A conclusão técnica da Etapa 3 não depende do que falta; a lista pendente entra no Roadmap.

## 2. O que cada plataforma documenta (fatos e leituras)

| Plataforma | Capacidade relevante | Tipo | Fonte |
|---|---|---|---|
| Omie | Lote e validade ativados por produto; lote informado no recebimento; consumo automático conforme método; alerta de vencimento; relatório de rastreabilidade; lote na ordem de produção; API; só para produtos simples; desativar apaga os lotes | F | ajuda.omie.com.br (artigos "Controle de Lote e Validade") |
| Omie | Ficha técnica + ordem de produção com baixa de estoque (indústria leve) | F | omie.com.br/blog (ficha técnica e ordem de produção) |
| Omie | ERP para clínica veterinária unifica estoque de medicamentos, agenda e faturamento | F (marketing) | omie.com.br/blog |
| Bling | Lote em produto simples e variações; lote no XML da nota de saída (função em Beta); módulo de produção desde 2020 | F | ajuda.bling.com.br; blog.bling.com.br |
| Conta Azul | Baixa automática de estoque por venda, reserva até confirmação de pagamento; IA que importa documentos, notifica e repete automações "ensinadas" | F (marketing) | contaazul.com (estoque, Conta Azul IA) |
| TOTVS Protheus | ERP personalizável para todos os segmentos; um varejista (Armazém Paraíba) relatou que a customização travava atualizações; o produto passa a incorporar ao padrão o que o varejo customizava, com 5 mil a 6 mil horas de customização citadas pelo head de produto | F + P (imprensa do evento Universo TOTVS 2026) | totvs.com/blog; centraldovarejo.com.br |
| Oracle NetSuite | Campos, formulários e tipos de registro personalizados por apontar-e-clicar; SuiteFlow automatiza fluxos sobre registros padrão ou personalizados; SuiteScript e SDF para código | F | docs.oracle.com (SuiteCloud) |
| Dynamics 365 Business Central | Extensões por AppSource ou por inquilino; o parceiro responde por manter compatibilidade com as atualizações; atualização é bloqueada se houver incompatibilidade | F | learn.microsoft.com |
| Salesforce | Flow Builder declarativo; limites de execução por transação; orientação de escolher Flow ou Apex pela "densidade de automação" e de não misturar tipos de automação no mesmo objeto | F | architect.salesforce.com; admin.salesforce.com |
| HubSpot | Objetos personalizados só no Enterprise; propriedades personalizadas com limite por assinatura; rótulos de associação em Professional/Enterprise; ações de workflow consomem créditos | F | knowledge.hubspot.com; hubspot.com (catálogo) |
| Pipedrive | Campos personalizados em todos os planos; automações a partir de US$ 24/mês (página comparativa do próprio Pipedrive) | F (comparativo do fornecedor) | pipedrive.com |
| Zoho One | US$ 90 por usuário/mês (flexível) ou US$ 37 por funcionário/mês (todos os funcionários), verificado em ago/2026 por terceiro | P | resources.rework.com |
| Verticais pet | Existem ao menos sete sistemas especializados catalogados como "Gestão de Clínicas Veterinárias e Petshops" | F (catálogo de terceiro) | b2bstack.com.br |

## 3. Matriz por capacidade (Bortys avaliado pelo código desta branch)

"Entregue" exige regra, dado, permissão, histórico e teste de ponta a ponta. Tela ou cadastro isolado não conta.

| Capacidade | Concorrente de referência | Bortys | Evidência no Bortys | Classe | Ação |
|---|---|---|---|---|---|
| Campos configuráveis versionados por entidade | NetSuite, HubSpot, Pipedrive | **Entregue** para item de cliente, ordem e item de catálogo; extensível por registro | `test_custom_fields`, `test_extensible_entities`, e2e catálogo | B | Estender a fornecedor/contrato por especialização |
| Entidades personalizadas (objetos com relações) | NetSuite custom records, HubSpot custom objects (Enterprise) | **Parcial**: registro declarativo para atributos; sem criar tabelas relacionais pelo cliente, por decisão | `test_universality` (lote e BOM como especializações ligadas por chave composta) | C | Manter: tabelas com integridade continuam especializadas |
| Automação por evento sem código | Salesforce Flow, NetSuite SuiteFlow, HubSpot workflows | **Parcial**: regras versionadas, condições simples, ações só de tarefa e aviso interno, limites por empresa | `test_automations` | B | Ampliar ações aprovadas por etapa, sem código livre |
| Lote e validade | Omie, Bling | **Ausente** | `test_universality` | C | Especialização farmácia/alimentos |
| Ficha técnica e ordem de produção | Omie, Bling | **Parcial**: receita de 1 nível para consumo por ordem; sem BOM multinível nem OP | `test_work_order_materials` | C | Especialização indústria |
| Baixa automática de estoque pela venda/serviço | Conta Azul | **Entregue** na ordem (materiais, custo congelado, margem); **ausente** reserva até pagamento | `test_work_order_materials` | A | Reserva por orçamento (B) |
| Unidade de medida e item pesável | ERPs de varejo | **Entregue por campo configurável** no item (não há conversão automática de unidade) | `test_universality` | B | Conversão de unidade se um segmento exigir |
| Operação de caixa (PDV) | Omie PDV | **Ausente** | `test_universality` | C / D | Integrar PDV existente ou especializar |
| Compras, fornecedores, contas a pagar | Omie, Bling, Conta Azul | **Entregue** (ciclo de compra até caixa) | `test_purchasing`, e2e | A | Devolução ao fornecedor (lacuna B) |
| Multiunidade e multiempresa com isolamento | NetSuite, BC, TOTVS | **Entregue** (RLS, unidades, empresas legais) | suíte de isolamento | A | — |
| Extensões de terceiros/marketplace | AppSource, SuiteApp | **Ausente** (por decisão; não impedido) | `docs/onda-3/21` | E | Só após contrato de extensão estável |
| IA conectada aos processos | Conta Azul IA (vendor) | **Ausente** | — | B | Etapa futura, sobre dados e permissões existentes |
| BI e integração corporativa (Power BI, MuleSoft) | — | **Não avaliado** | — | D | Pesquisa pendente |

## 4. Perguntas obrigatórias

1. **O que cada concorrente faz?** Ver §2. Cobertura parcial, conforme §1.
2. **O que é universal?** Cadastro, estoque, compras, financeiro, ordens, agenda, permissões, auditoria, campos e automações.
3. **Específico de segmento?** Lote/validade (farmácia, alimentos), BOM e produção (indústria), PDV (varejo), prontuário (clínicas).
4. **Depende de integração?** Provedor de pagamento, emissor fiscal, banco, PDV/balança, canais de mensagem.
5. **Bortys entrega hoje?** Linhas "Entregue" da §3.
6. **Parcialmente?** Automação, receita de consumo, entidades personalizadas.
7. **Não entrega?** Lote/validade, BOM/OP, caixa, reserva de estoque, IA, extensões de terceiros.
8. **Exige especialização?** Lote/validade, BOM/OP, caixa (testado como ligação ao núcleo em `test_universality`).
9. **Integrar em vez de construir?** PDV e balança, BI corporativo, emissão fiscal, provedor de pagamento (H: a validar por segmento).
10. **Onde substituir vários sistemas?** Pet shop, oficina, clínica e lavanderia: agenda + ordem + estoque + financeiro + relacionamento em um só modelo, com a ordem alimentando estoque, custo e margem (entregue). H: a vantagem depende de o dono operar tudo no Bortys; não foi validada com usuário.

## 5. Oportunidades de diferenciação (priorizadas por impacto na arquitetura)

| # | Problema do cliente | O que concorrentes fazem (fonte) | Limitação observada | Oportunidade Bortys | Capacidade arquitetural | Etapa | Critério de aceite |
|---|---|---|---|---|---|---|---|
| 1 | Customização que trava atualizações | TOTVS (relato do varejista, P); BC exige que extensões acompanhem cada versão (F) | Custo e risco de manter customização própria | Extensão **declarativa** versionada, que o núcleo valida e preserva entre versões | Registro de entidades extensíveis (entregue), versão de definição preservada | 3 (entregue) / 4 (UI de gestão de versões) | Nova versão de campo sem perder histórico (testado) |
| 2 | Vários sistemas sem integridade entre si | Conta Azul integra estoque e venda (F) | Integração entre sistemas diferentes é frágil (I) | Uma venda/ordem baixa estoque, custa e fecha margem na mesma transação | Ordem → materiais → custo (entregue) | 3 | Teste de consistência movimentos↔linhas↔custo (existe) |
| 3 | Automação que exige consultor | Salesforce Flow tem limites e orientação por densidade (F); HubSpot cobra por ação (F) | Complexidade e custo por uso | Regras simples, auditadas, com limites previsíveis | I-3 (entregue) | 3 / 4 (novas ações) | Idempotência e limite testados (existem) |
| 4 | Entrada de dados existentes | Conta Azul IA importa documentos (F) | Dependência de IA proprietária | Importação com prévia e reversão | Importação de clientes existe; `.xlsx` é lacuna F3-1 | 4 | Leitura segura de `.xlsx` |
| 5 | Segmento regulado (farmácia, alimentos) | Omie e Bling têm lote/validade (F) | — | Especialização de lote ligada ao estoque, com os mesmos controles | Registro + tabela especializada com chave composta (provado no teste) | Especialização pós-Etapa 3 | Lote com validade, rastreio e evento |
| 6 | Assistente de IA no processo | Conta Azul IA (vendor) | Escopo e permissão da IA não documentados | IA que só age dentro de permissões e ações auditadas | Allowlist de ações de I-3 | Etapa futura | Ação de IA passa pelo mesmo contrato e auditoria |
| 7 | Multiunidade com regras diferentes | NetSuite/BC (F) | Custo de implantação (I) | Unidades com configuração própria sobre núcleo comum | Já existe por unidade; campos por entidade são da empresa | 4 | Configuração por unidade testada |

Não implementar agora: itens 4 (parcial), 5, 6, 7.

## 6. Limitações desta auditoria

Sem avaliações de usuários, sem custos verificáveis além dos citados, sem os concorrentes listados em §1 como não consultados, e sem teste de uso real dos concorrentes (somente documentação e páginas). Conclusões de §4 item 10 são hipótese.
