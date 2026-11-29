# BORTYS — Auditoria Competitiva e Oportunidades de Evolução
**Data:** 2026-11-28  
**Status:** Documento estratégico de inteligência competitiva  
**Escopo:** benchmarking funcional, lacunas do Blueprint e priorização de capacidades  
**Regra:** funcionalidades divulgadas por fornecedores são evidência de oferta, não prova independente de qualidade ou adoção.

## 1. Objetivo e método

Esta auditoria identifica capacidades já validadas comercialmente por plataformas relevantes, confronta-as com o Blueprint atual da Bortys e recomenda o que incorporar, aprofundar, integrar ou deixar fora do escopo.

Não se trata de reproduzir interfaces ou listas de funcionalidades. A Bortys deve absorver padrões de produto comprovados, compreender o problema que resolvem e implementá-los de forma coerente com seu Core universal, seu Context Graph, seu Operations Hub, seu Customer Channel e sua arquitetura de integração.

Classificação usada:
- **Coberto:** já existe no Blueprint com escopo razoavelmente claro.
- **Parcial:** aparece como conceito ou capacidade básica, mas faltam regras operacionais, exceções, métricas ou experiência completa.
- **Lacuna:** não está especificado com profundidade suficiente.
- **Integrar, não reconstruir:** capacidade especializada que deve ser atendida por conector/provedor quando isso for mais eficiente ou regulatoriamente adequado.

## 2. Concorrentes e capacidades observadas

| Concorrente | Capacidades observadas | O que a Bortys deve aprender |
|---|---|---|
| Vagaro | Marketplace, agendamento, calendário e recursos, lista de espera com regras de prioridade, depósitos, gestão de no-show, memberships, pacotes, gift cards, fidelidade, inventário, pagamentos, formulários e marketing | Agenda precisa gerir capacidade e receita, não apenas horários. A recuperação de vagas, a proteção contra faltas e a recorrência têm impacto financeiro direto. |
| Trinks | Agenda, clientes e histórico, fichas/formulários, comissões, caixa, estoque, pacotes, clube de assinatura, campanhas, gestão de profissionais e redes/unidades | Verticalização bem executada revela processos que um Core horizontal precisa suportar por configuração: comissões, pacotes, consumo, caixa, estoque e gestão multiunidade. |
| Mindbody | Booking, pagamentos, marketplace, widgets de reserva, relatórios, gestão de salas/recursos, marketing automatizado, pipeline e recepção com IA para chamadas perdidas | O atendimento perdido é receita perdida. A agenda deve considerar salas e recursos, e a IA deve converter intenção em reserva válida. |
| Zoho One | Ecossistema de apps, automações, customização low-code, analytics, financeiro, RH, suporte, contratos, integrações e busca transversal | Amplitude sem uma base compartilhada pode fragmentar a experiência. A Bortys deve preservar contexto e identidade entre capacidades e permitir extensão sem fork. |
| HubSpot | CRM compartilhado, hubs de marketing/vendas/serviço/comércio, automação, pagamentos, assinaturas, agentes e assistentes de IA | A jornada do cliente precisa ser uma linha contínua, com dados compartilhados, ações rastreáveis e IA ancorada no contexto. |
| Bitrix24 | CRM, contact center, WhatsApp/Instagram, tarefas, projetos, sites, pagamentos, catálogo, estoque, automação, relatórios e IA | A integração entre atendimento, vendas e execução é uma expectativa de mercado. A Bortys precisa evitar que a amplitude vire excesso de telas e complexidade. |

### Evidências consultadas

- Vagaro — planos e capacidades: https://www.vagaro.com/pro/pricing
- Vagaro — evolução de funcionalidades: https://www.vagaro.com/pro/feature-recap
- Vagaro — lista de espera: https://support.vagaro.com/hc/en-us/articles/360010609213-Set-Up-the-Waitlist-Feature
- Vagaro — depósitos: https://support.vagaro.com/hc/en-us/articles/17733255383707-Require-a-Customer-Deposit-for-Online-Booking
- Vagaro — no-show: https://support.vagaro.com/hc/en-us/articles/360003362734-Mark-Your-Customer-s-Appointment-as-No-Show-and-Charge-a-Fee
- Trinks — soluções: https://negocios.trinks.com/solucoes/
- Trinks — central de ajuda: https://ajuda.trinks.com/meu-estabelecimento
- Mindbody — planos: https://www.mindbodyonline.com/business/pricing
- Zoho One — recursos: https://www.zoho.com/one/features/
- Zoho One — catálogo de apps: https://www.zoho.com/one/resources.html
- HubSpot — produtos: https://www.hubspot.com/products
- Bitrix24 — ferramentas: https://www.bitrix24.com.br/tools/

## 3. Confronto com o Blueprint Bortys

### 3.1 Já contemplado de forma relevante

- Core multiempresa, unidades, usuários, equipe, papéis e permissões.
- CRM, clientes, catálogo, serviços, produtos e histórico de relacionamento.
- Agenda, disponibilidade, reservas e regras transacionais para evitar dupla reserva.
- Leads, propostas, pedidos, ordens de serviço, tarefas e execução.
- Financeiro operacional e estoque básico.
- Presença digital, perfis públicos, marketplace e descoberta.
- Relacionamento bilateral, seguir empresas, portal do cliente e continuidade pós-venda.
- Campanhas, cupons, atribuição, analytics e indicadores.
- Workforce, Operations Hub, Capacity Engine, Sentinela e Program/Journey Engine.
- Connect, APIs, webhooks, agente local, CDC e reconciliação.
- Customer Channel, atendimento humano, assistente com fontes autorizadas e IA operacional.
- Multi-tenancy, RLS, auditoria, privacidade e governança.

### 3.2 Parcial ou insuficientemente especificado

1. **Lista de espera inteligente:** espera por serviço, profissional, unidade, recurso e faixa de horário; prioridade configurável; janela de aceite; oferta sequencial ou simultânea; expiração e reoferta.
2. **Política de reserva e proteção de receita:** sinal/depósito, pré-pagamento, prazo de cancelamento, taxa de ausência, exceções, reembolso e evidência de aceite.
3. **Gestão de no-show e cancelamento:** histórico contextual, regras proporcionais, risco operacional e tratamento não discriminatório; não usar histórico como bloqueio automático sem política explícita.
4. **Recorrência comercial:** memberships, assinaturas, pacotes, créditos por serviço, gift cards, saldo, validade, consumo parcial, renovação, pausa, cancelamento e inadimplência.
5. **Fidelidade e indicação:** pontos, níveis, recompensas, referral links/códigos, regras antifraude, atribuição e custo da recompensa.
6. **Checkout/POS e fechamento operacional:** venda combinada de serviço e produto, múltiplas formas de pagamento, descontos autorizados, gorjeta quando aplicável, caixa, estorno, devolução e conciliação.
7. **Comissões e remuneração variável:** regras versionadas por serviço/produto/profissional, divisão de atendimento, estornos, metas e demonstrativos; folha legal deve ser integrada a especialistas, não improvisada no Core.
8. **Estoque operacional completo:** compras, fornecedores, recebimento, inventário, lotes/validade quando aplicável, consumo em serviço, perdas, transferências e custo médio.
9. **Atendimento estruturado:** tickets, filas, categorias, prioridade, SLA, escalonamento, base de conhecimento, macros, pesquisa de satisfação e reabertura.
10. **Field Service:** despacho, roteirização, território, janelas de chegada, checklists, fotos, assinatura/aceite, materiais, despesas, prova de execução e operação móvel/offline.
11. **Marketing lifecycle:** segmentos dinâmicos, jornadas por evento, recuperação de orçamento abandonado, reativação, aniversário/renovação, frequência máxima, consentimento e supressão.
12. **Analytics de retenção e rentabilidade:** coortes, LTV, margem por serviço, recorrência, ocupação, produtividade, CAC/ROI, no-show, cancelamento, receita recuperada e forecast.
13. **Onboarding e migração assistidos:** importação com mapeamento, deduplicação, validação, pré-visualização, relatório de erros, rollback e acompanhamento de ativação.
14. **Busca global e produtividade:** busca contextual por cliente, serviço, pedido, tarefa, documento, unidade e conversa, com autorização respeitada.
15. **Experiência multiunidade:** políticas centrais e locais, catálogo compartilhado ou específico, transferência de cliente, consolidação financeira e indicadores comparáveis.

### 3.3 Lacunas de produto que merecem decisão explícita

- Gestão de reputação: avaliações verificadas, resposta empresarial, contestação, moderação e prevenção de avaliações fraudulentas.
- Base de conhecimento pública e privada, vinculada ao Customer Channel e à assistente.
- Portal de autoatendimento para remarcação, cancelamento, aprovação de orçamento, pagamento, documentos e acompanhamento.
- Orçamentos com versões, validade, aprovação parcial, assinatura/aceite e conversão em pedido.
- Contratos, termos e aceite eletrônico com trilha de evidência.
- Compras e relacionamento com fornecedores, sem pretender substituir um ERP de suprimentos complexo no MVP.
- Gestão de metas e capacidade da equipe, com previsões e alertas acionáveis.
- Marketplace de integrações e extensões com permissões, versões, avaliações, segurança e cobrança.
- Construtor low-code controlado para formulários, regras, layouts e automações; sem execução de código arbitrário pelo tenant.
- Programa de parceiros/implantadores para migração, configuração e suporte em clientes maiores.

## 4. O que o mercado está pedindo

Fontes brasileiras consultadas apontam dores convergentes:
- Pesquisa Sebrae/FGV/Google divulgada em 2026: aumento de faturamento é o resultado mais esperado de ferramentas digitais integradas por 57% dos MEIs e 50% das MPEs.
- Estudo Sebrae de adoção digital: WhatsApp Business 57%, software de gestão 47% e CRM 32%; o estudo também identifica baixa automação e dependência de processos manuais.
- Sebrae RS: desafios relatados incluem aumento de vendas (59%), equilíbrio financeiro (36%), planejamento (29%) e mão de obra qualificada (29%).
- Pesquisa nacional divulgada pelo Ministério do Empreendedorismo: gestão financeira e capital foram a maior dificuldade gerencial para 38% dos entrevistados.

Fontes:
- https://agenciasebrae.com.br/dados/pequenos-negocios-focam-em-vendas-com-ferramentas-digitais-e-contrastam-com-medias-e-grandes-empresas/
- https://ia.sebrae.com.br/Estudo-de-Visao-de-Futuro/Estudos/2025/Sebrae_Inteligencia-Artificial_Estudo-de-Visao-de-Futuro_2025.pdf
- https://rs.agenciasebrae.com.br/cultura-empreendedora/perspectiva-do-empreendedor-para-2025-envolve-combinacao-de-otimismo-e-preocupacao/
- https://www.gov.br/memp/pt-br/assuntos/noticias/resultados-de-pesquisa-nacional-sobre-pequenos-negocios-sao-apresentados-ao-ministerio-do-empreendedorismo

Implicação: priorizar aquisição e conversão, receita recorrente, controle financeiro, redução de trabalho manual, produtividade da equipe e retenção. Não priorizar recursos apenas por parecerem sofisticados.

## 5. Capacidades recomendadas para a Bortys

### A. Revenue & Retention Engine
Camada que conecta:
- orçamento, proposta, pedido e checkout;
- depósitos, pagamentos, cobrança e recorrência;
- pacotes, créditos, memberships, gift cards e fidelidade;
- indicação e recuperação de clientes;
- campanhas e jornadas;
- atribuição e análise de receita incremental.

Não é um novo CRM. É a composição comercial do Core, Customer Relationships, Billing/Payments e Growth.

### B. Booking & Capacity Intelligence
Evoluir a agenda para:
- recursos físicos e humanos;
- buffers, preparação, deslocamento e restrições;
- lista de espera inteligente;
- preenchimento de lacunas;
- sinal, pré-pagamento e políticas de ausência;
- previsão de capacidade e sugestão de horários;
- otimização sem violar preferências e regras.

### C. Service Delivery & Field Operations
Para empresas que executam serviços fora de uma unidade:
- despacho e atribuição;
- rota e janela de chegada;
- checklist e evidências;
- materiais e despesas;
- aceite do cliente;
- sincronização offline e reprocessamento seguro.

### D. Customer Service Management
Atendimento estruturado além de chat:
- tickets e filas;
- SLA, prioridade e escalonamento;
- contexto completo do cliente;
- base de conhecimento;
- autosserviço;
- transferência humano/IA;
- análise de resolução e satisfação.

### E. Financial Operations & Reconciliation
Fortalecer o financeiro operacional:
- contas a receber/pagar e fluxo de caixa;
- conciliação de pagamentos e recebíveis;
- taxas, estornos, inadimplência e cobrança;
- visão de margem por serviço, produto, equipe e unidade;
- integração com bancos, PSPs, contabilidade e fiscal;
- separação explícita entre controle gerencial e escrituração/obrigações legais.

### F. Business Intelligence & Decision Support
Evoluir de dashboards descritivos para:
- coortes e retenção;
- margem e rentabilidade;
- funil e atribuição;
- ocupação e capacidade;
- previsão de caixa e demanda;
- alertas com explicação, impacto estimado e próxima ação;
- benchmarks anonimizados somente com base legal, agregação e proteção contra reidentificação.

### G. Onboarding & Adoption Engine
Adoção precisa ser produto:
- assistente de configuração;
- presets por atividade;
- importação guiada;
- validação e deduplicação;
- migração assistida;
- checklist de ativação;
- treinamento contextual;
- métricas de time-to-value e ativação.

### H. Extensibility & Ecosystem
- marketplace de conectores e extensões;
- catálogo de capacidades e compatibilidade;
- SDK/API versionados;
- sandbox e testes;
- aprovação e revisão de segurança;
- parceiros de implantação;
- low-code com limites e auditoria.

## 6. Priorização recomendada

| Prioridade | Capacidades | Justificativa |
|---|---|---|
| P0 — especificar antes de fechar o Core operacional | políticas de agenda, lista de espera, no-show/cancelamento, checkout básico, ledger financeiro, importação/migração, busca global, formulários/aceites | Evitam retrabalho estrutural e melhoram confiabilidade de fluxos essenciais. |
| P1 — vantagem comercial e retenção | memberships, pacotes/créditos, gift cards, fidelidade/indicação, campanhas lifecycle, conciliação, comissões, atendimento com tickets/SLA, analytics de coorte/margem, onboarding assistido | Ligam uso recorrente a receita, retenção e produtividade. |
| P1 por segmento | Field Service, compras/fornecedores, estoque avançado, roteirização, gestão de recursos especializados | Alto valor para verticais específicas; ativar por preset/módulo, não impor a todos. |
| P2 — escala e ecossistema | marketplace de extensões, low-code avançado, benchmarking, previsão/dynamic optimization, rede de parceiros | Exigem maturidade, volume de dados, governança e demanda comprovada. |

P0 significa especificar contratos e decisões antes de congelar a fundação; não significa implementar tudo antes do MVP. A execução deve ser fatiada por fluxo e validada em pilotos.

## 7. Princípios para superar, não copiar

1. Reproduzir o problema resolvido, não a interface do concorrente.
2. Não adicionar capacidade sem definir usuário, jornada, regra, exceção, permissão, métrica e custo operacional.
3. Tornar os módulos compostos: uma reserva pode consumir pacote, aplicar benefício, reservar recurso, gerar pagamento e atualizar o relacionamento.
4. Não duplicar dados ou criar cadastros paralelos; usar entidades e eventos canônicos.
5. Não prometer integração universal: declarar capacidades, limitações e fonte de verdade por domínio.
6. Usar componentes open-source maduros quando fizer sentido, preservando contratos, segurança e experiência Bortys.
7. Construir para diferentes segmentos por configuração e extensões, não por forks.
8. IA deve operar com ferramentas autorizadas, confirmação, limites, evidência e fallback humano.
9. Medir impacto líquido: receita incremental, retenção, tempo economizado, margem, erros e custo de servir.
10. Distinguir especificado, implementado, testado, homologado e disponível comercialmente.

## 8. Métricas de validação

- Receita recuperada por lista de espera, redução de no-show e recuperação de orçamentos.
- Conversão por origem, campanha, unidade, serviço e canal.
- Recompra, frequência, churn, LTV e adesão a memberships/pacotes.
- Ocupação por profissional/recurso e receita por hora disponível.
- Margem por serviço, produto, profissional e unidade.
- Tempo para ativar uma empresa e importar seus dados.
- Percentual de processos concluídos sem retrabalho.
- Tempo de primeira resposta, resolução no primeiro contato, SLA e satisfação.
- Conciliação automática, divergências e tempo para resolver exceções.
- Uso real e resultado das recomendações/alertas, não volume de alertas.

## 9. Decisões que permanecem abertas

- Provedor de pagamentos e modelo de split/liquidação.
- Escopo de checkout e POS no MVP.
- Regras de assinatura, créditos, expiração, reembolso e inadimplência.
- Política de reputação, avaliações e moderação.
- Profundidade do módulo financeiro versus integrações contábeis/fiscais.
- Escopo inicial de Field Service e offline.
- Limites do low-code e governança do marketplace de extensões.
- Segmentos-piloto para validar diferentes presets.

**Conclusão:** a Bortys já tem uma arquitetura com potencial para integrar boa parte dessas capacidades. A oportunidade agora é transformar conceitos genéricos em processos completos e interligados, priorizados por impacto econômico e comprovados em empresas reais.