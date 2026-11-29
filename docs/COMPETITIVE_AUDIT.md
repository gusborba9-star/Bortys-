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

## 10. Deep dive — Vagaro, Trinks e Mindbody

Esta rodada aprofunda três concorrentes com perfis complementares. A análise usa documentação oficial, páginas de produto e materiais de suporte dos próprios fornecedores. Alegações de volume, desempenho ou resultados comerciais são identificadas como declarações do fornecedor, não como validação independente.

### 10.1 Vagaro — gestão de capacidade, proteção de receita e distribuição

**Padrões observados**
- Lista de espera com quatro modos divulgados: escolha manual, prioridade por maior valor de serviço compatível, ordem de entrada e notificação simultânea com reserva pelo primeiro que confirmar.
- Depósitos fixos ou percentuais para reservas online e registro de no-show com possibilidade de cobrança conforme regras.
- Histórico de no-show no perfil do cliente e possibilidade de exigir aprovação ou depósito em casos configurados.
- Memberships, pacotes, gift certificates, fidelidade, inventário, marketplace e calendário/recursos.
- APIs/webhooks e acesso a Data Lake como recursos pagos; integração com sistemas contábeis.
- Vera Receptionist para responder perguntas e conversas relacionadas à empresa/agendamentos, com escalonamento humano.

**Aprendizados para Bortys**
1. A lista de espera deve ser um motor de alocação de capacidade, com critérios selecionáveis, janela de aceite, reserva temporária, expiração e reoferta.
2. Política de reserva é parte do motor transacional: depósito, cancelamento, no-show, reembolso, aceite e trilha de evidência.
3. Recorrência, pacotes e gift cards precisam compartilhar um motor de direitos de consumo e ledger.
4. API/webhooks, dados analíticos e integrações devem ser produtos comercializáveis e governados, não apenas detalhes técnicos.
5. A IA deve consultar o estado real da agenda e da conta do cliente e encaminhar para humano quando necessário.

**Melhoria proposta**
Criar Booking & Capacity Intelligence sobre agenda, recursos e regras canônicas. A priorização da lista de espera deve admitir ordem de chegada, compatibilidade, preferência, SLA e prioridade comercial configurável; não impor maximização de preço como padrão universal. Qualquer critério deve ser transparente, auditável e compatível com políticas de justiça, contrato e legislação aplicável.

### 10.2 Trinks — profundidade operacional vertical e ciclo de vida comercial

**Padrões observados**
- Gestão vertical para salão, barbearia, clínica de estética, studios e redes/franquias.
- Clube de assinaturas com itens de serviço/produto, quantidades limitadas ou ilimitadas, limites por mês/período, contrato de adesão, venda online, renovação, status de pagamento e consumo.
- Distinção explícita entre pacote (venda única) e assinatura (recorrência).
- Estados de assinatura que cobrem contrato pendente, aguardando pagamento, ativa, atrasada, suspensa, cancelada, cancelada com consumo ativo e encerrada.
- Relatórios de pagamentos confirmados, assinaturas ativas, pagamentos previstos, inadimplência e consumo de benefícios.
- Comissão que considera vendas, serviços, produtos, pacotes, consumo de pacote, descontos, custo operacional e participação de assistente.
- Programa de fidelidade que pode compartilhar pontos entre unidades da mesma rede.
- Área do profissional com transparência de comissão/rateio e histórico.
- Importação de clientes e trilhas de onboarding na central de ajuda.

**Aprendizados para Bortys**
1. Assinatura não é só cobrança recorrente: é contrato versionado, direito de consumo, ciclo de vida, inadimplência, suspensão, renovação e comunicação.
2. Pacote e assinatura devem ser entidades/produtos distintos, mas suportados pelo mesmo motor de saldo e consumo.
3. Comissão precisa de memória de cálculo e regras versionadas. Mudança futura não pode alterar comissões históricas.
4. Benefícios podem ter escopo por unidade, rede ou parceiros, com ledger e liquidação entre entidades quando necessário.
5. Transparência para profissionais reduz disputas e retrabalho administrativo.
6. Onboarding e importação são capacidades de produto e devem ser medidas.

**Melhoria proposta**
Criar Subscription & Entitlement Engine e Commission & Compensation Engine como capacidades compartilhadas. O primeiro controla contratos, cobranças, direitos, saldos e consumo; o segundo calcula remuneração variável com proveniência, versões, ajustes, estornos e demonstrativos. Não confundir comissão com folha legal; integrar sistemas especializados quando necessário.

**Limitação observada que a Bortys pode evitar**
A documentação da Trinks informa que o fluxo de recorrência é integrado principalmente ao Pagar.me e que pagamentos externos podem exigir importação para manter status sincronizados; também descreve ausência de comunicação automática ao cliente em certos fluxos de inadimplência. A Bortys deve priorizar conectores de pagamento desacoplados e jornadas de cobrança/recuperação configuráveis, com notificações consentidas e estados reconciliados.

### 10.3 Mindbody — marketplace, monetização de capacidade e IA executora

**Padrões observados**
- Marketplace/app de consumidores com busca por categoria/palavra-chave, localização, filtros por data/horário/distância, ofertas e reservas.
- Compra de serviços, passes, memberships e gift cards; histórico de agenda e passes no app.
- Dynamic pricing para preencher capacidade ociosa dentro de limites definidos pela empresa.
- AI Concierge para chamadas perdidas, mensagens e webchat, com respostas, agendamentos, follow-ups e lembretes.
- AI Insights para resumir mudanças, sinalizar clientes em risco e oportunidades comerciais.
- Gestão de salas, equipamentos, posições e recursos.
- Marketing automatizado, pipeline de leads, analytics e integrações.
- A oferta comercial separa recursos por planos e add-ons; a página oficial indica preço inicial publicado de US$79/local/mês, sujeito a condições e contato comercial.

**Aprendizados para Bortys**
1. Marketplace deve converter intenção em reserva e compra, e não apenas gerar visualização.
2. Aquisição, agenda, pagamento e histórico precisam compartilhar identidade e contexto.
3. Precificação dinâmica pode melhorar utilização, mas deve começar como recomendação e respeitar limites aprovados pela empresa.
4. IA deve recuperar chamadas perdidas e concluir tarefas reais com confirmação, não apenas responder FAQs.
5. Insights úteis identificam risco/oportunidade e recomendam ação, medindo o resultado.
6. Recursos físicos precisam participar do mesmo mecanismo de disponibilidade que profissionais e equipes.

**Melhoria proposta**
Criar Revenue Optimization Engine em modo recomendação inicialmente: detectar baixa ocupação, estimar demanda, sugerir ofertas/ajustes de preço e medir margem incremental. Autonomia de preço só deve ser considerada depois de pilotos, limites configuráveis, explicabilidade e aprovação explícita do negócio.

### 10.4 Novas capacidades identificadas para a arquitetura Bortys

- **Subscription & Entitlement Engine:** contratos, recorrência, direitos de uso, créditos, saldo, validade, consumo, suspensão, renovação e cancelamento.
- **Commission & Compensation Engine:** regras versionadas, rateios, custo operacional, descontos, assistentes, ajustes, estornos e memória de cálculo.
- **Customer Benefits Network:** pontos, créditos e benefícios compartilháveis entre unidades/grupos/parceiros, com escopo e liquidação.
- **Booking & Capacity Intelligence:** lista de espera, alocação de recursos, depósitos, no-show e otimização de capacidade.
- **Revenue Optimization Engine:** recomendações de preço/oferta e recuperação de capacidade ociosa, inicialmente sem alteração autônoma.
- **AI Recovery & Conversion:** recuperação de chamadas/mensagens perdidas, consulta de contexto e conversão de conversa em operação.
- **Customer Marketplace Distribution:** distribuição controlada do catálogo e disponibilidade por marketplace, site, busca e canais afiliados, com atribuição.
- **Professional Earnings Transparency:** painel de execução, comissões, ajustes, pagamentos e memória de cálculo.

Estas capacidades devem compor os módulos e serviços existentes, não formar silos paralelos.

### 10.5 Fontes primárias consultadas

**Vagaro**
- https://www.vagaro.com/pro/pricing
- https://support.vagaro.com/hc/en-us/articles/22781768988187-Vagaro-Plans-Pricing-and-Premium-Features
- https://support.vagaro.com/hc/en-us/articles/17733255383707-Require-a-Customer-Deposit-for-Online-Booking
- https://support.vagaro.com/hc/en-us/articles/360003362734-Mark-Your-Customer-s-Appointment-as-No-Show-and-Charge-a-Fee
- https://support.vagaro.com/hc/en-us/articles/360010609213-Set-Up-the-Waitlist-Feature
- https://support.vagaro.com/hc/en-us/articles/24205102514971-Book-and-Manage-Customers-on-Your-Waitlist

**Trinks**
- https://negocios.trinks.com/solucoes/
- https://ajuda.trinks.com/clube-de-assinaturass
- https://ajuda.trinks.com/faq-clube-de-assinaturas-central-de-ajuda-do-trinks
- https://ajuda.trinks.com/comissao
- https://ajuda.trinks.com/comissionamento-de-pacotes
- https://ajuda.trinks.com/programa-de-fidelidade-na-rede
- https://ajuda.trinks.com/configuracoes-0

**Mindbody**
- https://www.mindbodyonline.com/business/pricing
- https://www.mindbodyonline.com/business/mindbody-app
- https://www.mindbodyonline.com/business/education/blog/ai-concierge-your-24-7-ai-front-desk-assistant
- https://www.mindbodyonline.com/business/education/blog/meet-the-team-you-didnt-have-to-hire-3-AI-tools
- https://support.mindbodyonline.com/s/article/MINDBODY-consumer-website?language=en_US
- https://support.mindbodyonline.com/s/article/Wait-List-Settings?language=en_US
- https://support.mindbodyonline.com/s/article/203961876-How-can-I-set-up-cancellation-restrictions-for-my-appointments?language=en_US

## 11. Síntese comparativa e decisões

| Capacidade | Vagaro | Trinks | Mindbody | Direção Bortys |
|---|---|---|---|---|
| Lista de espera | Modos de prioridade e oferta | Fluxo de agenda vertical | Waitlist por aulas/appointments | Motor configurável com reserva temporária e reoferta |
| Depósitos/no-show | Depósitos e histórico de ausências | Sinal e regras por serviço | Pré-pagamento e restrições | Policy Engine transacional |
| Assinaturas/pacotes | Memberships e pacotes | Ciclo de vida e consumo detalhados | Memberships e passes | Subscription & Entitlement Engine |
| Comissões | Gestão de equipe/payroll add-on | Regras detalhadas e rateios | Gestão de equipe/planos | Commission Engine auditável |
| Fidelidade | Programa de loyalty | Pontos compartilháveis em rede | Reviews, offers e membership | Customer Benefits Network |
| Marketplace | Marketplace de serviços | Aquisição vertical | Marketplace de descoberta e compra | Consumer Marketplace multissegmento |
| IA executora | Recepção e respostas | Automação/marketing | Atendimento, reserva e recuperação | Bortys Assistant com ferramentas transacionais governadas |
| Analytics | Relatórios e Data Lake | Relatórios operacionais | Analytics, risco e benchmarks | Decision Support conectado ao Context Graph |
| Recursos físicos | Calendário e recursos | Recursos por vertical | Salas/equipamentos/posições | Capacity Engine universal |

### Decisões de produto recomendadas
1. Incorporar os motores de assinatura/direitos de consumo, comissão, benefícios e lista de espera ao desenho da arquitetura.
2. Priorizar no MVP os contratos e estados essenciais, mesmo que a interface avançada venha depois.
3. Fazer IA operar sobre ferramentas canônicas de reserva, cobrança, pacotes e atendimento.
4. Manter precificação dinâmica em modo recomendação até haver evidência de qualidade e margem.
5. Permitir benefícios compartilhados entre unidades com regras de escopo, autorização e reconciliação.
6. Não restringir o marketplace a fitness/beleza; esses concorrentes validam mecanismos, não o limite de mercado da Bortys.


## 12. Deep dive — Zoho One, HubSpot, Bitrix24 e Odoo

**Escopo e método:** análise baseada prioritariamente em páginas oficiais e documentação de produto/suporte disponíveis em 28/11/2026. Recursos, limites e disponibilidade variam por plano, região e edição. A existência de uma funcionalidade no concorrente não prova que seja adequada para todos os clientes Bortys.

### 12.1 Zoho One — suíte integrada, criação de aplicações e automação de processos

**Capacidades observadas**
- Portfólio integrado que cobre vendas, marketing, atendimento, produtividade, finanças, RH, operações e ferramentas para desenvolvedores.
- Zoho Creator para aplicações personalizadas, modelos de dados e interfaces low-code; Zoho Flow para integrações visuais; DataPrep para preparação e qualidade de dados; RPA para tarefas repetitivas.
- Zoho Analytics para análises transversais e painéis; busca unificada e administração centralizada.
- Blueprints para representar estágios e transições de processos, com regras de entrada/saída e aprovações.
- Conectores, chamadas externas, custom functions e limites de execução por plano/licença.
- Onboarding com importação, configuração, gestão de acessos e ecossistema de extensões.

**O que isso prova**
A oportunidade não está em oferecer apenas muitos módulos. O valor está na composição entre aplicativos nativos, construtor de aplicações, automação, integração e administração central. O cliente consegue cobrir processos específicos sem necessariamente esperar uma nova aplicação oficial.

**Oportunidades para Bortys**
1. **Bortys Process Studio:** construtor visual para formular processos de negócio completos sobre entidades e capacidades canônicas, sem criar um aplicativo isolado para cada cliente.
2. **Process Blueprint / State Machine:** estágios, transições, condições, responsáveis, prazos, aprovações, ações de entrada/saída e exceções, com histórico de cada transição.
3. **Bortys App Composer:** formulários, páginas operacionais, listas, painéis e portais configuráveis que reutilizam o modelo de dados, permissões e design system da plataforma.
4. **Bortys Flow:** integrações e automações visuais entre módulos internos e conectores externos, com mapeamento, filtros, ramificações e tratamento de falhas.
5. **Data Quality Workbench:** deduplicação, validação, enriquecimento autorizado, reconciliação e linhagem de dados antes/depois da migração.
6. **Administração central de organização:** usuários, unidades, papéis, dispositivos/sessões, políticas, provisionamento e auditoria.

**O que não copiar**
- Não replicar um catálogo de dezenas de aplicativos independentes como primeira estratégia.
- Não criar um editor de scripts irrestrito para todo usuário. Começar com ações declarativas, expressões limitadas e extensões isoladas.
- Não confundir a presença de muitos conectores com integração confiável: cada conector precisa declarar operações suportadas, direção, limites, latência e política de conflito.

**Fontes primárias**
- https://www.zoho.com/one/
- https://www.zoho.com/one/resources.html
- https://www.zoho.com/one/platform.html
- https://www.zoho.com/one/overview.html
- https://www.zoho.com/one/plan-details.html
- https://www.zoho.com/one/whats-new.html

### 12.2 HubSpot — modelo de dados, jornada do cliente, automação e governança

**Capacidades observadas**
- Smart CRM como base compartilhada para marketing, vendas, atendimento, conteúdo, dados e receita.
- Objetos padrão e objetos customizados com propriedades, associações, pipelines e uso em workflows, relatórios e ferramentas de marketing.
- Data Sync com direção unidirecional ou bidirecional, mapeamento de campos, filtros e resolução de conflitos por sistema prioritário.
- Propriedades sincronizadas entre objetos associados, com origem rastreável; sincronização desse tipo é unidirecional.
- Permissões granulares para visualizar, criar, editar, excluir e comunicar por objeto, equipe, proprietário e ferramenta; controles específicos para importação/exportação e layout.
- Workflows capazes de criar registros e acionar tarefas de negócio; automação programável e webhooks em ofertas/níveis específicos.
- Produtos de dados, qualidade, datasets e conexão com plataformas analíticas; recursos de IA para atendimento e operações.

**O que isso prova**
O CRM ganha valor quando o modelo de dados expressa relações reais e essas relações alimentam processos, automações, relatórios e permissões. Customização sem governança pode, porém, gerar objetos redundantes, associações frágeis e dependência de recursos premium.

**Oportunidades para Bortys**
1. **Canonical Context Graph:** relações tipadas entre pessoa, organização, unidade, profissional, serviço, ativo, contrato, reserva, pedido, atendimento, pagamento e execução. Relações devem ter cardinalidade, papel, validade temporal, origem e autorização.
2. **Schema & Relationship Studio:** permitir campos, tipos, associações e entidades de extensão quando o domínio exigir, mas sugerir reutilização de entidades existentes e bloquear duplicações perigosas.
3. **Property Provenance:** todo dado sincronizado ou derivado deve indicar fonte, data, regra, sistema proprietário e histórico de alteração.
4. **Field-level governance:** permissões de leitura/edição por campo, objeto, relação, finalidade, unidade, equipe e titular; restrições devem valer em API, busca, exportação, automação e IA.
5. **Sync Policy Manager:** direção por entidade/campo, filtros, mapeamento, precedência, resolução de conflito, reconciliação e tratamento de exclusões; não assumir que sincronização bidirecional é segura.
6. **Customer Timeline unificada:** interações, tarefas, propostas, reservas, compras, pagamentos, solicitações e eventos em uma linha do tempo com visibilidade contextual.
7. **Data Model Impact Analyzer:** antes de alterar um objeto/campo, mostrar workflows, relatórios, integrações, formulários e telas que dependem dele.

**Limitação importante observada**
A documentação de sincronização de objetos customizados do HubSpot informa que associações entre registros não são mantidas nesse fluxo específico. A Bortys deve tratar sincronização de relações como requisito explícito, com mapeamento e reconciliação próprios, em vez de presumir que sincronizar registros preserva o grafo de contexto.

**O que não copiar**
- Não transformar cada variação de processo em objeto customizado.
- Não permitir que propriedades duplicadas se tornem fontes de verdade concorrentes.
- Não limitar governança fundamental a planos premium de forma que o cliente perca segurança básica ao mudar de plano.

**Fontes primárias**
- https://www.hubspot.com/products
- https://knowledge.hubspot.com/object-settings/create-custom-objects
- https://knowledge.hubspot.com/integrations/sync-custom-objects-between-hubspot-and-data-sync-apps
- https://knowledge.hubspot.com/properties/create-sync-properties
- https://knowledge.hubspot.com/user-management/hubspot-user-permissions-guide
- https://knowledge.hubspot.com/workflows/create-records-with-workflows
- https://www.hubspot.com/hubfs/Agency/GTM%20-%20Product%20Resources%20%28Justin%29/Operations%20Hub/%5BPartner%5D%20Reference%20Guide_%20Programmable%20Automation.pdf

### 12.3 Bitrix24 — automação operacional, processos inteligentes e colaboração

**Capacidades observadas**
- CRM conectado a canais de entrada, histórico de contato, atividades, documentos, tarefas, faturamento e relatórios.
- Regras e gatilhos que atribuem tarefas, enviam comunicações, geram documentos e movem registros entre estágios.
- Smart Process Automation para modelar processos e entidades além do CRM tradicional.
- Tarefas e projetos com Kanban, Gantt, Scrum, checklists, subtarefas, apontamento de tempo e carga de trabalho.
- Ferramentas de colaboração, calendário, documentos, sites/lojas, inventário, contact center e aplicativo móvel.
- CoPilot para transcrição/resumo de chamadas, preenchimento de campos e geração de tarefas/checklists.
- BI Builder, permissões customizadas e controles administrativos variam por plano.

**O que isso prova**
Processos comerciais e internos não terminam no CRM. Um lead pode gerar tarefa, aprovação, documento, pedido, execução e análise de produtividade. A operação precisa preservar o vínculo entre esses artefatos.

**Oportunidades para Bortys**
1. **Universal Work Item:** entidade operacional transversal para tarefa, solicitação, aprovação, incidente, pendência e atividade, com tipo, estado, responsável, prioridade, prazo, SLA e vínculo a entidades de negócio.
2. **Workload & Dispatch Engine:** distribuição por capacidade, competência, unidade, território, turno e carga de trabalho, com possibilidade de reatribuição e escalonamento.
3. **Process Automation Triggers:** gatilhos por evento de domínio, mudança de estado, prazo, condição, entrada de canal e webhook; ações com idempotência e limites.
4. **Operations Board:** vistas Kanban, lista, calendário e linha do tempo sobre o mesmo processo, não quadros desconectados.
5. **AI-to-Action:** converter chamadas, mensagens e documentos em resumo, tarefas e campos sugeridos; a criação/alteração de registros críticos exige validação e confirmação conforme risco.
6. **Unified Activity Timeline:** associar tarefas, chamadas, reuniões, notas, mensagens e documentos ao cliente e à operação, respeitando escopo de acesso.
7. **Capacity & Team Analytics:** carga, tempo em fila, tarefas vencidas, produtividade e cumprimento de SLA sem incentivar métricas individuais distorcidas.

**O que não copiar**
- Não sobrecarregar a interface com feed, chat interno, documentos e colaboração antes de validar os fluxos operacionais centrais.
- Não medir produtividade por quantidade bruta de tarefas concluídas; medir qualidade, complexidade, SLA e resultado.
- Não deixar automações criarem loops ou duplicarem tarefas quando o mesmo evento é processado novamente.

**Fontes primárias**
- https://helpdesk.bitrix24.com/open/21761828/
- https://helpdesk.bitrix24.com/open/25766191/
- https://www.bitrix24.com/tools/
- https://www.bitrix24.com/solutions/
- https://www.bitrix24.com/prices/

### 12.4 Odoo — modularidade de domínio, Studio, aprovações e multiempresa

**Capacidades observadas**
- Aplicativos integrados para vendas, CRM, contabilidade, estoque, compras, projetos, serviços, RH, e-commerce e operações.
- Odoo Studio permite adicionar/modificar campos, widgets, views, modelos, aplicações, regras de automação, webhooks, relatórios PDF, aprovações e regras de segurança.
- Regras de automação podem ser acionadas por criação, edição, exclusão, mudança de interface, data ou webhook externo, com condições e múltiplas ações.
- Aprovações podem ser adicionadas a ações/botões, com aprovadores individuais ou grupos, ordem, condições e etapas exclusivas.
- Multiempresa com dados compartilhados ou restritos, campos dependentes de empresa, regras de consistência e transações intercompany.
- API e ecossistema de módulos/extensões; alguns recursos de personalização e multiempresa dependem de plano/edição.

**O que isso prova**
A personalização realmente útil ocorre dentro do domínio operacional: adicionar um campo, uma tela, uma regra, uma aprovação ou um relatório no contexto do processo existente. A Bortys deve permitir isso sem perder consistência entre módulos e sem transformar a configuração em código inseguro.

**Oportunidades para Bortys**
1. **In-context Studio:** configurar campos, formulários, views, botões, validações, documentos e painéis diretamente na tela/processo em que serão usados.
2. **Approval Engine:** aprovações condicionais e multinível para descontos, despesas, compras, reembolsos, alterações contratuais, publicação e ações sensíveis.
3. **Business Rules Engine:** condições declarativas e ações pré-definidas, com limites de execução, prevenção de loops, idempotência, simulação e histórico.
4. **Multi-organization governance:** separar tenant, grupo econômico, empresa legal e unidade operacional; compartilhar catálogo/contatos quando autorizado e manter dados financeiros/operacionais segregados quando necessário.
5. **Intercompany workflow:** transferências e operações entre empresas relacionadas com documentos espelhados, contrapartidas, reconciliação e autorização.
6. **Document & Report Composer:** documentos e relatórios gerados a partir de dados autorizados, templates versionados e registro de versão entregue.
7. **Extension lifecycle:** instalação, atualização, dependências, migração, rollback e compatibilidade de extensões.

**Risco/limitação observada**
A documentação do Odoo alerta que webhooks mal configurados podem afetar a base e recomenda testes em banco duplicado. A Bortys deve impor sandbox, validação de payload, assinatura/segredo rotacionável, limites, observabilidade e política de rollback antes de ativar automações externas. Código arbitrário não deve ser executado no processo principal.

**O que não copiar**
- Não reproduzir complexidade de ERP completo antes de validar a necessidade.
- Não assumir que multiempresa equivale a multi-tenant SaaS: os modelos de isolamento e as ameaças são diferentes.
- Não permitir customizações que contornem RLS, RBAC, auditoria ou regras de integridade.

**Fontes primárias**
- https://www.odoo.com/documentation/19.0/applications/studio.html
- https://www.odoo.com/documentation/19.0/applications/studio/automated_actions.html
- https://www.odoo.com/documentation/19.0/applications/studio/approval_rules.html
- https://www.odoo.com/documentation/19.0/applications/general/multi_company.html
- https://www.odoo.com/documentation/19.0/developer/howtos/company.html
- https://www.odoo.com/documentation/19.0/applications/studio/automated_actions/webhooks.html

### 12.5 Síntese comparativa

| Dimensão | Zoho One | HubSpot | Bitrix24 | Odoo | Direção Bortys |
|---|---|---|---|---|---|
| Aplicações personalizadas | Creator | Objetos e extensões | Smart Process Automation | Studio | App Composer sobre Core canônico |
| Modelagem de dados | Aplicativos e Creator | Objetos, propriedades e associações | Entidades/processos CRM | Modelos e módulos | Context Graph + Schema Studio |
| Fluxos e estados | Blueprints | Pipelines/workflows | SPA e automações | Regras e estágios | Process Studio + State Machine |
| Integração | Flow e conectores | Data Sync e APIs | API, webhooks e apps | API/webhooks | Connect + Sync Policy Manager |
| Aprovação | Workflows/approvals | Workflows e permissões | Processos/automação | Approval Rules | Approval Engine transversal |
| Dados/BI | Analytics/DataPrep | Data Hub/datasets | BI Builder | Relatórios e apps | Decision Support + lineage |
| Permissões | Administração central | Granular por objeto/equipe | Papéis/permissões customizadas | Grupos/regras multiempresa | RBAC/ABAC, escopo e campo |
| Operação da equipe | RH/projetos | Tarefas e serviços | Tasks/Flows | Projetos/serviços | Workforce + Universal Work Item |

### 12.6 Capacidades novas a incorporar

**P0 — decisões estruturais e contratos antes de congelar o Core**
1. Context Graph tipado, com relações, cardinalidade, validade temporal, origem e autorização.
2. Schema Registry e extensão controlada de entidades/campos, com verificação de redundância.
3. Workflow/State Machine declarativa, com eventos, transições, condições, responsáveis, prazos, aprovações e exceções.
4. RBAC + ABAC e permissões por objeto, campo, relação, unidade, equipe, finalidade e ação.
5. Sync Policy Manager, com fonte de verdade por entidade/campo, precedência, conflitos, exclusões e reconciliação.
6. Automation Runtime com idempotência, prevenção de loops, limites, retry, dead-letter, auditoria e observabilidade.
7. Versionamento de processos, schemas, regras, formulários e integrações, com migração e rollback.
8. Hierarquia organizacional que distinga tenant, grupo econômico, empresa legal, unidade e equipe.

**P1 — experiência configurável e produtividade**
1. Bortys Process Studio visual.
2. In-context App Composer para formulários, páginas, views, documentos e painéis.
3. Approval Engine multinível e condicional.
4. Universal Work Item e Operations Board.
5. Workload & Dispatch Engine.
6. Data Quality Workbench e Data Model Impact Analyzer.
7. Timeline transversal de relacionamento e operação.
8. Intercompany workflows para grupos empresariais.
9. AI-to-Action com revisão humana e trilha de evidência.

**P2 — ecossistema**
1. SDK e APIs de extensão versionados.
2. Marketplace de extensões/conectores com revisão, sandbox, escopo de permissões e ciclo de vida.
3. Biblioteca de templates de processos por atividade, avaliados por uso e taxa de sucesso.
4. Componentes avançados de BI/datasets e benchmarking com agregação e proteção contra reidentificação.

### 12.7 Decisão estratégica

A Bortys não deve competir com Zoho pela quantidade de aplicativos, com HubSpot pela profundidade de CRM, com Bitrix24 pelo pacote de colaboração ou com Odoo pela amplitude de ERP. Deve aproveitar os padrões comprovados e construir uma experiência unificada em que uma empresa configure sua operação sem fragmentar dados, permissões, processos e relacionamento com o consumidor.

A vantagem potencial está na composição de cinco elementos: **modelo contextual comum + processos configuráveis + execução operacional + conectividade governada + canal do consumidor**. Essa vantagem só estará comprovada quando clientes criarem e alterarem processos sem desenvolvimento sob demanda, com segurança, tempo de implantação menor e resultado operacional mensurável.

**Princípio de incorporação:** nenhuma capacidade será considerada entregue por constar no Blueprint. Cada uma precisa de contrato, implementação, testes de isolamento/concorrência/falha, piloto, adoção e resultado mensurável.


## 13. Deep dive — Salesforce, Microsoft Dynamics 365 / Power Platform e ServiceNow

**Escopo:** padrões de arquitetura empresarial, orquestração de processos, governança de ambientes, integração, gestão de serviços e contexto de ativos. Fontes primárias oficiais consultadas em 28/11/2026. A análise separa capacidades documentadas de recomendações arquiteturais para Bortys; não presume que todos os recursos estejam incluídos em todos os planos.

### 13.1 Salesforce — orquestração de processos longos e integração orientada a eventos

**Capacidades observadas**
- Flow Orchestration organiza processos em stages e steps; etapas podem ser sequenciais, e steps podem operar sequencialmente ou em paralelo.
- Steps interativos geram work items atribuídos a usuários, grupos ou filas; steps em background executam fluxos sem intervenção humana; steps MuleSoft invocam operações de APIs.
- Há condições para iniciar/concluir etapas, decisões, fluxos de avaliação, caminhos de falha e versionamento da orquestração e dos fluxos associados.
- O trabalho pode ser reatribuído; registros de work item mantêm marcos e duração.
- A arquitetura orientada a eventos usa Platform Events e Change Data Capture; a documentação recomenda mecanismos de replay e alerta que a entrega pode ocorrer mais de uma vez, exigindo idempotência no consumidor.
- A orientação de arquitetura da Salesforce diferencia interações síncronas de eventos assíncronos e recomenda eventos para desacoplamento, processamento de volume e resiliência.

**O que isso prova**
Um workflow empresarial não é apenas uma sequência de automações. É uma instância de processo que coordena pessoas, filas, sistemas, prazos e falhas. A execução precisa sobreviver a pausas, reatribuições, indisponibilidade de sistemas e mudanças de versão.

**Oportunidades para Bortys**
1. **Long-running Orchestration Engine:** processos duráveis que podem permanecer abertos por horas, dias ou meses, aguardando aprovação, documento, pagamento, resposta de cliente ou evento externo.
2. **Human Work Items:** tarefas atribuídas a pessoa, equipe ou fila, com aceite, prazo, delegação, reatribuição, evidência, conclusão concorrente e histórico de quem executou.
3. **Parallel & Sequential Steps:** etapas sequenciais, paralelas, condicionais e compensatórias, com política explícita de conclusão (todas, qualquer uma, quorum ou condição de negócio).
4. **Process Fault & Compensation Paths:** caminhos de falha, retomada, compensação e escalonamento. Não presumir rollback automático em sistemas externos; registrar o que foi efetivamente compensado.
5. **Event Fabric:** eventos de domínio versionados, publicação desacoplada, assinatura por consumidores autorizados, replay, dead-letter, retenção e observabilidade.
6. **Event Contract Registry:** catálogo de eventos com schema, produtor, consumidores, finalidade, classificação de dados, compatibilidade e política de retenção.
7. **Process Version Pinning:** instâncias em andamento mantêm a versão de processo e das regras com que começaram, salvo migração explícita e auditada.
8. **Orchestration Work Guide:** área unificada de trabalho para o colaborador visualizar tarefas de vários processos e concluir ações sem navegar por módulos desconectados.

**Limitações e cuidados**
- Eventos podem ser entregues mais de uma vez. Consumidores devem ser idempotentes e armazenar checkpoints/replay cursors.
- Um processo assíncrono não substitui uma transação síncrona quando o usuário precisa de confirmação imediata.
- Processos longos exigem timeouts de negócio, expiração, escalonamento, cancelamento e compensação; não manter transações de banco abertas enquanto se espera por humanos.
- Não permitir que a identidade técnica do orquestrador herde acesso irrestrito do administrador. O contexto de execução e a identidade efetiva devem ser explícitos.

**Fontes primárias**
- https://help.salesforce.com/s/articleView?id=platform.orchestrator_concepts_building_blocks.htm&language=en_US&type=5
- https://help.salesforce.com/s/articleView?id=platform.orchestrator_concepts_steps.htm&language=en_US&type=5
- https://help.salesforce.com/s/articleView?id=platform.orchestrator_concepts_work_items.htm&language=en_US&type=5
- https://help.salesforce.com/s/articleView?id=platform.orchestrator_design.htm&language=en_US&type=5
- https://architect.salesforce.com/docs/architect/decision-guides/guide/event-driven.html
- https://architect.salesforce.com/docs/architect/well-architected/guide/operational-excellence.html
- https://architect.salesforce.com/docs/architect/fundamentals/guide/integration-informatica-mulesoft

### 13.2 Microsoft Dynamics 365 / Power Platform — ambientes, segurança e governança de makers

**Capacidades observadas**
- Power Platform organiza recursos em ambientes, que podem separar desenvolvimento, teste, produção, departamentos, projetos, residência e privacidade.
- A segurança é distribuída em camadas: funções do ambiente, permissões dos recursos (apps, flows, connectors) e papéis de segurança do Dataverse.
- Dataverse aplica permissões por tabela/registro e papéis associados a usuários, equipes e unidades de negócio; há níveis de acesso e privilégios específicos.
- Maker de ambiente pode criar recursos sem necessariamente ter acesso aos dados do Dataverse; personalizador de sistema e administrador têm permissões distintas.
- Políticas de governança e prevenção de perda de dados podem controlar conectores e recursos utilizados em ambientes.
- A documentação alerta que privilégios são cumulativos/aditivos em partes do modelo de segurança: concessões amplas podem impedir restrições posteriores pretendidas.

**O que isso prova**
A capacidade de construir aplicativos e automações precisa ser separada do direito de consultar ou modificar dados de produção. Também é necessário administrar o ciclo de vida dos recursos: desenvolvimento, revisão, teste, publicação e operação.

**Oportunidades para Bortys**
1. **Environment Lifecycle:** ambientes isolados de desenvolvimento, homologação e produção, com dados sintéticos ou mascarados e promoção controlada.
2. **Maker / Operator Separation:** separar quem desenha processos, quem administra políticas, quem aprova publicação e quem executa operações.
3. **Connector Governance & DLP:** classificar conectores por risco, permitir/bloquear combinações, controlar transferência de dados e exigir aprovação para credenciais privilegiadas.
4. **Policy Simulator:** calcular acesso efetivo antes de publicar uma mudança de permissão; mostrar heranças, concessões acumuladas, conflitos e exposição potencial.
5. **Permission Test Suite:** testes positivos e negativos por tenant, unidade, equipe, papel, campo, relação e finalidade, inclusive em busca, IA, exportação e automação.
6. **Deployment Pipeline:** empacotar schemas, processos, formulários, conectores e configurações; validar dependências e promover versões entre ambientes com aprovação e rollback.
7. **Configuration Drift Detection:** comparar configuração aprovada com a configuração ativa e identificar alterações manuais fora do fluxo de publicação.
8. **Tenant Guardrails:** quotas, limites de execução, conectores permitidos, retenção, região, classificação de dados e políticas por plano/contrato.

**Limitações e cuidados**
- Ambiente de desenvolvimento/homologação não deve ser confundido com tenant ou fronteira de isolamento SaaS. O isolamento entre clientes Bortys continua obrigatório em todos os ambientes.
- Papéis e permissões acumulativos podem gerar acesso excessivo. A Bortys precisa de política explícita de deny/allow, precedência e testes; não depender apenas de composição intuitiva de papéis.
- Maker não deve receber acesso automático a segredos, dados reais ou produção apenas por poder construir automações.
- DLP precisa considerar canais, exportações, conectores, IA e cópias locais, não somente uma lista de integrações bloqueadas.

**Fontes primárias**
- https://learn.microsoft.com/en-us/power-platform/admin/database-security
- https://learn.microsoft.com/en-us/power-platform/admin/control-user-access
- https://learn.microsoft.com/en-us/power-platform/admin/governance-considerations
- https://learn.microsoft.com/en-us/power-platform/guidance/adoption/data-protection
- https://learn.microsoft.com/en-us/power-platform/admin/wp-security-cds
- https://learn.microsoft.com/en-us/power-automate/desktop-flows/desktop-flows-security

### 13.3 ServiceNow — gestão de serviços, CMDB, catálogo e dados governados

**Capacidades observadas**
- A CMDB representa ativos, serviços e relações entre componentes, com recursos de saúde, identificação, reconciliação e ciclo de vida dos dados.
- A integração de dados externos à CMDB utiliza mecanismos como IntegrationHub ETL, transform maps e Service Graph Connectors, com gestão e monitoramento do ciclo de vida dos conectores.
- Workflow Data Fabric oferece opções progressivas: gestão central de conexões; catálogo de dados e metadados com linhagem; e produtos de dados governados reutilizáveis em interfaces, workflows, GenAI, agentes e processos.
- Now Assist apresenta workflows agentic por domínio, como triagem de casos, insights Customer 360, criação de work orders e governança de CMDB.
- A plataforma enfatiza serviços e processos operacionais com estados, responsáveis, evidências e integração.

**O que isso prova**
Em operações complexas, saber que um registro existe não basta. É necessário conhecer dependências, impacto, origem, confiabilidade e ciclo de vida. Um catálogo de serviços também reduz ambiguidade: o usuário solicita algo definido, com dados obrigatórios, elegibilidade, aprovação e resultado esperado.

**Oportunidades para Bortys**
1. **Business Service & Asset Graph:** grafo opcional de serviços, recursos, equipamentos, sistemas, instalações, fornecedores e dependências. Não copiar uma CMDB de TI inteira; usar o padrão de relações e impacto no domínio de negócio.
2. **Service Catalog Engine:** catálogo de solicitações internas e externas com formulários, elegibilidade, pré-requisitos, aprovações, SLAs, execução e acompanhamento.
3. **Impact Analysis:** quando um ativo, sistema, profissional, unidade ou fornecedor fica indisponível, identificar processos, reservas, clientes e operações afetados.
4. **Data Product Registry:** conjuntos de dados reutilizáveis com proprietário, finalidade, schema, qualidade, linhagem, classificação, política de acesso e SLA de atualização.
5. **Connector Lifecycle Management:** descoberta, configuração, credenciais, teste, ativação, monitoramento, renovação, suspensão e desativação de conectores.
6. **Reconciliation Workbench:** identificar registros duplicados, divergências de origem, relacionamentos inconsistentes e conflitos; atribuir steward e registrar decisão de reconciliação.
7. **Service Operations Management:** catálogo, casos, filas, prioridade, SLA, escalonamento, base de conhecimento e métricas de resolução.
8. **AI Governance by Workflow:** agentes e assistentes recebem ferramentas limitadas por processo, fonte e finalidade; ações devem produzir evidência e respeitar aprovação e contexto de execução.

**Limitações e cuidados**
- Uma CMDB completa pode ser complexa e cara para clientes que não precisam de gestão de ativos e serviços. A Bortys deve ativar o grafo de ativos/dependências conforme necessidade e oferecer um núcleo leve.
- Catálogo de dados não significa que qualquer dado pode ser exposto. Produtos de dados precisam de classificação, finalidade, autorização e retenção.
- Agentes que triagem casos ou criam work orders devem operar por contratos e ferramentas específicas, não por acesso genérico ao banco.
- Descoberta automática de ativos e dependências precisa indicar confiança e fonte; inferência não deve ser tratada como verdade sem validação.

**Fontes primárias**
- https://www.servicenow.com/docs/r/servicenow-platform/configuration-management-database-cmdb/c_ITILConfigurationManagement.html
- https://www.servicenow.com/docs/r/servicenow-platform/configuration-management-database-cmdb/cmdb-third-party-integrations.html
- https://www.servicenow.com/docs/r/integrate-applications/workflow-data-fabric/configuring-workflow-data-fabric.html
- https://www.servicenow.com/docs/r/pt-BR/intelligent-experiences/sn-aia-use-cases-list.html

### 13.4 Matriz comparativa e direção Bortys

| Dimensão | Salesforce | Microsoft | ServiceNow | Direção Bortys |
|---|---|---|---|---|
| Processos longos | Stages, steps e work items | Power Automate/flows | Workflows e cases | Durable Orchestration Engine |
| Trabalho humano | Filas, atribuição e reatribuição | Teams e papéis | Assignment groups e SLAs | Human Work Items + Work Guide |
| Eventos | Platform Events e CDC | Eventos/conectores Power Platform | Integrações e workflows | Event Fabric + Event Registry |
| Ambientes | Org e versões | Dev/test/prod environments | Instâncias e aplicações | Lifecycle de ambientes com promoção |
| Governança de makers | Permissões e execução de flows | Maker separado de acesso a dados | Papéis e escopos | Maker/Operator separation + Policy Simulator |
| Ativos/dependências | Objetos e relações | Dataverse e dados conectados | CMDB e Service Graph | Business Service & Asset Graph |
| Integração | MuleSoft/API-led e eventos | Connectors, gateways e DLP | IntegrationHub/ETL/connectors | Connect + Connector Lifecycle |
| Dados governados | Data Cloud/ecossistema | Dataverse e políticas | Data Catalog/Data Products | Data Product Registry |
| Atendimento/serviços | Service Cloud | Customer Service/Field Service | CSM/ITSM | Service Catalog + Service Operations |

### 13.5 Capacidades novas a incorporar

**P0 — contratos arquiteturais**
1. Durable Orchestration Engine com persistência de estado e execução longa.
2. Event Fabric com entrega pelo menos uma vez, replay, idempotência, dead-letter e contratos versionados.
3. Human Work Items com fila, atribuição, reatribuição, concorrência e evidência.
4. Separação entre tenant, ambiente, identidade de maker, operador, administrador e executor técnico.
5. Policy Simulator e Permission Test Suite, incluindo negação explícita e avaliação de acesso efetivo.
6. Lifecycle de conectores, credenciais, escopos, quotas e políticas de dados.
7. Versionamento e pinning de processos e contratos em execuções ativas.

**P1 — capacidades operacionais**
1. Work Guide para trabalho humano transversal.
2. Service Catalog Engine e Service Operations Management.
3. Environment Lifecycle e Deployment Pipeline.
4. Connector Governance & DLP.
5. Business Service & Asset Graph com análise de impacto.
6. Data Product Registry e Reconciliation Workbench.
7. Configuration Drift Detection e trilhas de publicação.

**P2 — inteligência e ecossistema**
1. Descoberta assistida de ativos e dependências com confiança/proveniência.
2. Agentes especializados por domínio, com ferramentas e permissões limitadas.
3. Orquestração entre agentes/sistemas por contratos padronizados e identidade propagada.
4. Catálogo de serviços e dados compartilháveis entre unidades ou parceiros sob autorização.

### 13.6 Decisão estratégica

A Bortys deve incorporar o rigor de orquestração da Salesforce, a disciplina de ambientes e segurança da Microsoft e a gestão de serviços, relações e dados governados da ServiceNow, sem reproduzir a complexidade e o custo de uma plataforma enterprise completa para todo cliente.

A composição recomendada passa a ser: **Context Graph + Process Studio + Durable Orchestration + Event Fabric + Governed Connect + Service Operations + Consumer Channel**.

O diferencial potencial é conseguir orquestrar processos que atravessam a própria Bortys e sistemas externos, com uma experiência única para empresa, equipe e consumidor. Para ser defensável, isso exige evidência de processos concluídos, falhas recuperadas, tempo reduzido, integração reconciliada e ausência de vazamento entre tenants.

**Regra de incorporação:** as capacidades são especificações e prioridades, não entregas implementadas. Cada uma requer Definition of Done, testes negativos de autorização, concorrência, replay, falhas externas, observabilidade e validação em operação real.

## 14. Deep dive — AWS, Microsoft Azure e Google Cloud: padrões de SaaS e integração híbrida

**Data da pesquisa:** 28/11/2026.  
**Escopo:** arquitetura SaaS multi-tenant, isolamento, deployment stamps/células, integração híbrida, agentes locais, CDC, mensageria confiável, observabilidade e custo. Foram priorizadas documentações oficiais dos provedores. Os produtos e serviços citados são referências de padrão, não recomendações de adoção literal.

### 14.1 AWS — modelos de isolamento e operação SaaS

**Padrões documentados**
- A AWS descreve os modelos Silo, Bridge e Pool para isolamento de tenants. Silo dedica infraestrutura; Bridge compartilha aplicação e separa schema; Pool compartilha recursos e depende de isolamento lógico, por exemplo RLS.
- A orientação SaaS Lens recomenda combinar os modelos conforme requisitos e operar onboarding, analytics e gestão de tenants de forma unificada.
- A AWS descreve níveis de isolamento por camada e tiering comercial: clientes SMB podem compartilhar recursos, enquanto Enterprise pode receber limites mais fortes.
- Systems Manager oferece registro/gestão de servidores locais, edge e VMs em outros ambientes por agente e processo de ativação híbrida.
- A documentação AWS do Transactional Outbox explica o problema de dual-write, entrega duplicada, idempotência e ordenação.

**Implicações para Bortys**
1. O isolamento deve ser configurável por tenant e componente, sem criar forks.
2. O onboarding e a operação precisam ser unificados independentemente do modelo de infraestrutura.
3. O agente local deve possuir identidade e ciclo de vida próprios, não ser um túnel de administração irrestrito.
4. Eventos de negócio precisam de outbox/inbox, idempotência e replay.

**Fontes primárias**
- https://docs.aws.amazon.com/solutions/multi-tenant-architectures-on-aws/
- https://docs.aws.amazon.com/wellarchitected/latest/saas-lens/silo-pool-and-bridge-models.html
- https://docs.aws.amazon.com/wellarchitected/latest/saas-lens/software-and-architecture-patterns.html
- https://aws.amazon.com/isv/resources/5-multi-tenant-saas-architecture/
- https://docs.aws.amazon.com/systems-manager/latest/userguide/activations.html
- https://docs.aws.amazon.com/prescriptive-guidance/latest/cloud-design-patterns/transactional-outbox.html

### 14.2 Microsoft Azure — deployment stamps, integração e recuperação

**Padrões documentados**
- Azure Architecture Center define Deployment Stamps: cópias independentes de componentes e dados, cada uma atendendo um tenant ou grupo de tenants. Novas stamps ampliam escala e permitem separação de dados, região e atualizações.
- O modelo de tenancy é um espectro: infraestrutura compartilhada, dedicada ou híbrida. A documentação alerta que cada modelo adicional aumenta custos de engenharia, teste, release, suporte e documentação.
- Azure Integration Architecture diferencia APIs síncronas, mensageria e eventos; orienta integração entre cloud, on-premises e edge.
- O padrão Transactional Outbox registra mudança de negócio e evento na mesma transação, publicando posteriormente e exigindo consumidores idempotentes.
- Azure Arc Connected Machine Agent administra máquinas Windows/Linux fora do Azure com identidade e componentes de configuração.

**Implicações para Bortys**
1. Introduzir células apenas quando limites de capacidade, isolamento, residência ou blast radius justificarem.
2. Definir rollout progressivo, canary, rollback e migração de tenants entre células.
3. Tratar APIs, eventos e orquestração como mecanismos distintos.
4. Implementar agentes locais com identidade, telemetria, atualização e revogação.
5. Não introduzir mensageria em fluxos simples que podem permanecer síncronos.

**Fontes primárias**
- https://learn.microsoft.com/azure/architecture/patterns/deployment-stamp
- https://learn.microsoft.com/azure/architecture/guide/multitenant/considerations/tenancy-models
- https://learn.microsoft.com/azure/architecture/guide/integration/integration-start-here
- https://learn.microsoft.com/en-us/azure/architecture/guide/architecture-styles/event-driven
- https://learn.microsoft.com/en-us/azure/architecture/databases/guide/transactional-out-box-cosmos
- https://learn.microsoft.com/en-us/azure/azure-arc/servers/agent-overview

### 14.3 Google Cloud — gestão do ciclo de vida e CDC

**Padrões documentados**
- Google Cloud App Lifecycle Manager (anteriormente SaaS Runtime) automatiza deployments Terraform, provisionamento de tenants, staged rollouts e feature flags.
- A documentação apresenta modelos Pool, Silo e híbrido, com recursos compartilhados e componentes isolados por projeto/tenant.
- Datastream fornece CDC e replicação gerenciada para fontes como PostgreSQL, MySQL, Oracle, SQL Server, MongoDB e outras, com tratamento de mudanças de schema e opções de conectividade privada.
- Pub/Sub separa data plane e control plane e oferece mensageria escalável com assinaturas e confirmação de processamento.
- Google Cloud recomenda isolamento por projeto para workloads que executam código não confiável de clientes; esse padrão é especialmente relevante para plataformas extensíveis que executem código fornecido por terceiros.

**Implicações para Bortys**
1. Automatizar lifecycle de tenants e rollout desde que os contratos estejam estáveis.
2. Usar CDC como mecanismo de captura quando suportado, não como substituto de mapeamento, autorização e reconciliação.
3. Separar extensões/código não confiável da aplicação principal e de seus segredos.
4. Manter eventos com confirmação, deduplicação e consumidores idempotentes.
5. Projetar gestão de custos e quotas junto com o lifecycle, não depois.

**Fontes primárias**
- https://docs.cloud.google.com/app-lifecycle-manager/overview
- https://docs.cloud.google.com/datastream/docs/overview
- https://docs.cloud.google.com/pubsub/architecture
- https://docs.cloud.google.com/run/docs/securing/multi-tenant

### 14.4 Matriz comparativa

| Dimensão | AWS | Azure | Google Cloud | Direção Bortys |
|---|---|---|---|---|
| Isolamento SaaS | Silo/Bridge/Pool | Espectro e deployment stamps | Pool/Silo/híbrido | Tenant Isolation & Placement Engine |
| Escala horizontal | Combinação de modelos | Deployment Stamps | Lifecycle e unidades compartilhadas/isoladas | Células sob demanda |
| Ciclo de vida | Control plane e onboarding SaaS | Stamps, rings e feature flags | App Lifecycle Manager | Tenant Lifecycle unificado |
| Integração híbrida | Systems Manager híbrido | Arc e integração cloud/on-prem | CDC/serviços de dados | Bortys Connect + Local Agent |
| CDC | Conectores/serviços de migração | Serviços de integração e eventos | Datastream | CDC opcional com checkpoint e reconciliação |
| Mensageria | SQS/EventBridge e Outbox | Service Bus/Event Grid e Outbox | Pub/Sub | Event Fabric |
| Recuperação | Retry/idempotência | Outbox, DLQ e sessões | Ack/subscriptions | Outbox/Inbox, replay e idempotência |
| Observabilidade | CloudWatch e centralização | Azure Monitor | Cloud Monitoring | Observability por tenant/célula |
| Extensibilidade não confiável | Isolamento de workloads | Ambientes e governança | Projetos/isolamento de execução | Sandbox e execução segregada |

### 14.5 Capacidades a incorporar

**P0 — contratos estruturais**
1. Tenant Isolation & Placement Engine, com Pool/Bridge/Silo e política híbrida por componente.
2. Separação lógica de Control Plane e Data/Execution Plane.
3. Contratos de células/deployment stamps, capacidade, blast radius e rollout.
4. Hybrid Agent Runtime com identidade, permissões, checkpoints, buffer, atualização e revogação.
5. Manifesto de capacidades de conectores e políticas de sincronização.
6. Outbox/Inbox, idempotência, replay e dead-letter.
7. Observabilidade com contexto de tenant, conector, célula e custo.

**P1 — automação e operação**
1. Provisionamento automatizado e placement.
2. Células com rollout progressivo, canary e rollback.
3. Painel de saúde do agente e reconciliação de sincronização.
4. FinOps por tenant, módulo e operação.
5. SLOs e error budgets para fluxos críticos.

**P2 — escala e ecossistema**
1. Sandbox para extensões e código de terceiros.
2. Isolamento dedicado automatizado para contratos Enterprise.
3. Otimização assistida de placement por capacidade, custo e risco.
4. Catálogo de adaptadores certificados e telemetria comparativa de qualidade.

### 14.6 Decisões e limites

- **Não adotar multi-cloud ativo por princípio.** Benchmark de AWS/Azure/GCP serve para aprender padrões; operação em múltiplos provedores aumenta custo, latência, segurança, observabilidade e complexidade.
- **Não criar células por cliente antecipadamente.** Começar com pool rigorosamente isolado e preparar contratos para bridge/silo.
- **Não usar CDC universal.** Disponibilidade, permissões, carga, retenção de logs e semântica variam por banco.
- **Não confundir agente local com RMM.** O agente Bortys é um runtime de integração com capacidades limitadas.
- **Não prometer exactly-once end-to-end.** Usar entrega pelo menos uma vez, deduplicação e idempotência.
- **Não adicionar event broker a toda operação.** Fluxos simples e transacionais podem permanecer síncronos; eventos entram quando desacoplamento, volume, múltiplos consumidores ou resiliência justificarem.
- **Não oferecer isolamento dedicado sem automação operacional.** A capacidade só vira oferta comercial após provisionamento, suporte, backup, atualização, recuperação e custo validados.

**Conclusão:** o benchmark reforça que a vantagem da Bortys não virá de possuir mais infraestrutura, mas de operar uma plataforma única capaz de adaptar isolamento, integrar ambientes heterogêneos e recuperar operações com governança. As capacidades propostas devem fortalecer Bortys Connect, Event Fabric, Control Plane e Observability, sem criar produtos ou motores redundantes.

## 15. Deep dive — iPaaS, Unified APIs, CDC e runtimes de integração

**Data da pesquisa:** 28/11/2026.  
**Escopo:** Workato, MuleSoft, Boomi, n8n, Merge, Apideck, Nango, Debezium e Airbyte. Fontes oficiais e documentação de produto foram priorizadas. Números de cobertura e desempenho são declarações dos fornecedores quando não houver validação independente.

### 15.1 iPaaS e automação — Workato, MuleSoft, Boomi e n8n

**Workato**
- Conectores oferecem autenticação, triggers e actions; a documentação lista conectores pré-construídos, universais e comunitários.
- Universal connectors permitem REST, OpenAPI, GraphQL e SOAP.
- A plataforma posiciona governança e visibilidade sobre usuários, integrações e processos como parte da operação.

Fontes:
- https://docs.workato.com/en/connectors
- https://docs.workato.com/en/getting-started/what-is-workato

**MuleSoft Anypoint**
- API Manager administra, protege e monitora APIs e instâncias de runtime.
- API Governance aplica regras e verifica conformidade de APIs, serviços, agentes e gateways.
- A governança pode alcançar gateways de terceiros, com limites de suporte por provedor.

Fontes:
- https://docs.mulesoft.com/api-governance/
- https://docs.mulesoft.com/api-manager/latest/latest-overview-concept
- https://docs.mulesoft.com/agent-fabric/services-govern

**Boomi**
- Integration Runtime pode ser hospedado pelo fornecedor ou executado localmente pelo cliente.
- Conectores possuem SDK para criação de adaptadores próprios, privados ou públicos.

Fontes:
- https://help.boomi.com/docs/Atomsphere/Integration/Getting%20started/int-Atoms_Molecules_and_Atom_Clouds_d8fe8ad8-3ba5-4eb1-967d-cd0fc9ffb062
- https://developer.boomi.com/docs/Connectors/Connectors_overview

**n8n**
- Queue mode separa instância principal, Redis e workers, permitindo escalar execuções.
- Task runners podem ser isolados em processos/containers externos; a documentação alerta contra execução interna em produção para certos cenários de risco.
- Segredos externos podem ser integrados a cofres, conforme plano.
- A licença Sustainable Use restringe usos comerciais em que clientes configuram automações ou o produto é oferecido como serviço; n8n orienta contratar licença comercial para esses cenários.

Fontes:
- https://docs.n8n.io/deploy/host-n8n/configure-n8n/scaling/enable-queue-mode/
- https://docs.n8n.io/deploy/host-n8n/configure-n8n/set-up-task-runners/
- https://docs.n8n.io/administer/manage-credentials/use-external-secret-stores/
- https://support.n8n.io/article/can-i-use-your-license-for-my-use-case
- https://docs.n8n.io/n8n-community-license/

**Síntese:** iPaaS resolve conectividade e execução de fluxos; não deve substituir o modelo de domínio, permissões, Context Graph, Process Studio e transações do Core Bortys. A Bortys pode usar runtimes externos sob abstração, mas não deve depender deles como fonte de verdade.

### 15.2 Unified APIs — Merge, Apideck e Nango

**Merge**
- Modelos comuns por categoria e experiência de integração unificada.
- Merge Link auxilia o usuário final a conectar contas.
- Passthrough oferece acesso autenticado a endpoints específicos não cobertos pelos modelos comuns; o retorno permanece no formato nativo do fornecedor.

Fontes:
- https://docs.merge.dev/merge-unified/overview
- https://help.merge.dev/articles/6520444519-passthrough-and-async-passthrough-guide
- https://www.merge.dev/features/common-models

**Apideck**
- Unified API, Vault e Proxy API separam normalização de dados e autenticação/acesso direto.
- Cobertura possui estados de maturidade como Live, Beta, Auth-only, Early Access e Development.

Fontes:
- https://help.apideck.com/en/articles/7772738
- https://help.apideck.com/en/articles/7773186
- https://www.apideck.com/vault

**Nango**
- Primitivas de autenticação, proxy, syncs, ações e webhooks.
- OAuth, refresh de tokens, execução de funções e sincronização podem ser combinados.
- A licença Elastic License 2.0 restringe oferecer o software como serviço hospedado/gerenciado a terceiros; funcionalidades e direitos comerciais dependem do modelo contratado.

Fontes:
- https://nango.dev/platform/auth
- https://nango.dev/platform/request-proxy
- https://nango.dev/platform/webhooks
- https://github.com/NangoHQ/nango/blob/master/LICENSE

**Síntese:** Unified APIs aceleram cobertura, mas criam risco de perda semântica e dependência. A Bortys precisa manter modelo canônico próprio, extensões nativas, passthrough controlado, matriz de capacidades e estratégia de saída.

### 15.3 CDC e replicação — Debezium e Airbyte

**Debezium**
- Captura mudanças por logs de transação e mantém offsets.
- Alguns conectores também exigem histórico interno de schema.
- Reiniciar sem persistência de offsets pode perder continuidade; armazenamento em memória não é adequado para produção com exigência de retomada.

Fontes:
- https://debezium.io/documentation/reference/development/engine.html
- https://debezium.io/documentation/reference/nightly/configuration/storage.html

**Airbyte**
- Distingue modo de leitura da origem (incremental ou full refresh) e modo de escrita no destino (append, overwrite e deduplicação).
- CDC só existe em fontes compatíveis e usa snapshot inicial, offsets/log position e captura posterior de mudanças.
- Conexões podem definir streams e comportamento diante de schema drift.

Fontes:
- https://docs.airbyte.com/platform/using-airbyte/core-concepts/sync-modes
- https://docs.airbyte.com/platform/understanding-airbyte/cdc
- https://docs.airbyte.com/platform/using-airbyte/getting-started/set-up-a-connection

**Síntese:** CDC é uma estratégia de captura/replicação, não substitui autorização, transformação, propriedade de dados, resolução de conflitos e reconciliação. O suporte depende da origem, permissões, retenção de logs e schema history.

### 15.4 Matriz comparativa

| Capacidade | iPaaS | Unified API | CDC/Replication | Direção Bortys |
|---|---|---|---|---|
| Conectar SaaS | Forte | Forte por categoria | Não é foco principal | Native + Unified API |
| Orquestrar processos | Forte | Limitado | Limitado | Process Studio + Runtime |
| Normalizar entidades | Variável | Forte dentro da categoria | Estrutural/técnico | Canonical Model + Extensions |
| Acessar endpoint exclusivo | Universal/custom | Passthrough quando suportado | Não aplicável | Native Adapter + Controlled Passthrough |
| Capturar alterações de DB | Via conectores | Não é foco | Forte em fontes suportadas | CDC opcional no Connect |
| Executar on-premises | Conforme runtime | Normalmente via API/proxy | Conforme arquitetura | Local Agent |
| Governança de API | Forte em suites enterprise | Variável | Não é foco | Connector Governance |
| Preservar semântica do fornecedor | Depende do conector | Pode exigir passthrough | Preserva mudança estrutural | Extensões e proveniência |
| Fonte de verdade de negócio | Não deve ser | Não deve ser | Não deve ser | Bortys ou sistema designado |

### 15.5 Capacidades a incorporar

**P0 — contratos**
1. Capability Matrix por conector, fornecedor, versão e conta.
2. Modelo canônico com extensões, relações e proveniência.
3. Estados de maturidade e cobertura funcional.
4. Modos de sincronização independentes para origem e destino.
5. Manifesto de capacidades, permissões e operações.
6. Política de credenciais, escopos e revogação.
7. Revisão de licenças e direitos comerciais antes de embutir runtimes.

**P1 — produto**
1. Integration Setup Assistant com descoberta, teste, preview e ativação.
2. Prova de conceito de Unified API com dois fornecedores de uma categoria.
3. Conector nativo para um fluxo crítico.
4. Painel de saúde, atraso, falha e reconciliação.
5. SDK e harness de testes de conectores.
6. Runtime assíncrono com quotas, workers, retry e dead-letter.

**P2 — ecossistema**
1. Marketplace de conectores certificados.
2. Templates de integração e automação por atividade.
3. Descoberta assistida de mapeamentos com revisão humana.
4. Execução isolada de conectores de terceiros e extensões.

### 15.6 Decisão estratégica

A Bortys não deve tentar competir com Workato/MuleSoft em profundidade de iPaaS generalista nem com Merge/Apideck em volume de APIs unificadas desde o início. Deve compor:
- conectores nativos onde profundidade e transações importam;
- Unified APIs onde cobertura acelera o time-to-market;
- passthrough para capacidades específicas;
- CDC/replicação quando a origem justificar;
- agente local para legado e dados internos;
- runtime governado para executar e recuperar integrações.

O diferencial potencial é a experiência unificada: o cliente sabe o que conectar, o que será compartilhado, o que pode ser executado, quem autorizou, quais limitações existem e como recuperar divergências.

**Regra:** ferramenta externa só será incorporada após avaliação de licença, segurança, custo total, suporte, portabilidade, isolamento multi-tenant e capacidade de substituição.

## 16. Auditoria de interoperabilidade governamental — Brasil e caso GERCON de Porto Alegre

**Data da pesquisa:** 28/11/2026.  
**Objetivo:** avaliar oportunidades e restrições para que a Bortys possa integrar sistemas públicos e, futuramente, atender contratos com órgãos governamentais. Fontes oficiais e documentação técnica pública foram priorizadas. Esta auditoria não constitui autorização de acesso, homologação, parecer jurídico ou prova de elegibilidade em licitação.

### 16.1 Porto Alegre — GERCON, Agenda APS e Complexo Regulador

A Secretaria Municipal de Saúde de Porto Alegre informa que, em parceria com a Procempa, desenvolve soluções digitais para organização dos serviços, integração de informações e qualificação do cuidado. O Complexo Regulador reúne:
- **GERCON:** gerenciamento de consultas e exames, solicitações ambulatoriais e regulação;
- **GERINT:** gerenciamento de internações;
- **GERPAC:** procedimentos de alta complexidade, autorização, controle e faturamento.

O FAQ municipal Gercon APS, de julho de 2025, documenta a Agenda APS: cadastro de disponibilidade de profissionais de nível superior das UBS, agendas de Medicina, Enfermagem, Odontologia e Farmácia onde houver profissional, além de marcações de demanda espontânea, programadas e agendadas. Parte das consultas agendadas também pode ser disponibilizada no aplicativo 156+POA. Portanto, GERCON é relevante à rotina de APS em Porto Alegre, embora seu escopo também inclua regulação ambulatorial especializada.

O ecossistema inclui outros sistemas, como DIS e Sentinela. O Prontuário do Cidadão integra dados provenientes de diferentes sistemas municipais e permite acesso profissional por perfis e contexto assistencial; a Prefeitura informa também acesso do cidadão via GOV.BR. Isso altera a oportunidade competitiva: Bortys não deve propor duplicar o prontuário municipal ou substituir o sistema regulador. Deve avaliar integração complementar, autorizada, com foco em fluxos administrativos, acompanhamento operacional e continuidade de serviços que não conflitem com a fonte de verdade pública.

**Arquitetura técnica histórica documentada:** edital/regulamento técnico da Procempa descreveu GERCON em Java, frontend AngularJS, autenticação/autorização via Keycloak, banco Oracle e integrações com GERINT, CADSUS, SIHO, DIS, Sentinela, e-SUS Notifica, 156+POA e sistemas hospitalares. O documento também registrou carga simultânea aproximada de 500 usuários em horários de pico. Esses dados pertencem ao documento publicado e não devem ser tratados como inventário garantido da arquitetura atual; a Procempa iniciou modernização da infraestrutura do Complexo Regulador em fevereiro de 2026.

### 16.2 Viabilidade técnica de integração GERCON

O fórum técnico estadual de integrações GERINT/GERCON publicou:
- fluxo de solicitação de chave indicando sistema e estabelecimento;
- fornecimento de termos para criação de usuários e chave de integração em homologação;
- entrega de manual e dados de teste pela SES/RS;
- necessidade de evidências de homologação para solicitar acesso à produção;
- habilitação por sistema, mesmo quando a chave do estabelecimento é compartilhada entre GERINT e GERCON.

A mesma área técnica publicou referência ao manual **GERCON - Serviços de Integração 6.9**, em dezembro de 2025, informando que a versão mais atual deve ser consultada no menu Ajuda → Documentos e Tutoriais do próprio sistema. Uma versão 6.9 pública não prova que seja a versão vigente em novembro de 2026. A Bortys precisará solicitar a documentação vigente e autorização ao órgão responsável.

**Conclusão:** há evidência de mecanismos formais de integração e homologação, o que é mais promissor do que um sistema sem qualquer trilha pública de interoperabilidade. Contudo, não é API aberta de autoatendimento. O acesso depende de estabelecimento elegível, termos, credenciais, habilitação, testes e aprovação. A Bortys não deve tentar contornar esse processo por acesso direto ao banco, scraping ou automação de interface.

### 16.3 RNDS e interoperabilidade nacional em saúde

O Ministério da Saúde descreve a RNDS como plataforma nacional de interoperabilidade e publica guia de implementação dirigido a estados, municípios, estabelecimentos e desenvolvedores. O guia localizado em novembro de 2026 especifica web services e modelos baseados em HL7 FHIR R4, com fluxo de credenciamento. A documentação do Ministério informa credenciais, certificado digital ICP-Brasil e ambientes de homologação e produção para os serviços aplicáveis.

O Ministério também informa que sistemas de regulação estaduais e municipais devem ser interoperáveis e compartilhar dados de regulação com a RNDS conforme os modelos nacionais aplicáveis. O acesso à API de regulação exige solicitação pelo gestor local e documentação/termo de responsabilidade; não se presume que qualquer fornecedor privado possa consultar dados diretamente.

Sistemas e portfólios a mapear conforme escopo:
- RNDS e guias FHIR;
- e-SUS Regulação e SISREG;
- e-SUS APS e integração PEC/RNDS;
- CNS, CNES, SI-PNI, BNAFAR e demais serviços do DATASUS pertinentes;
- sistemas estaduais/municipais e seus processos formais de integração.

### 16.4 Matriz inicial — oportunidade, acesso e estratégia

| Sistema/ecossistema | Domínio | Evidência de integração | Estratégia Bortys | Prioridade de descoberta |
|---|---|---|---|---|
| GERCON / Agenda APS | Saúde municipal, regulação e agendas APS | Manual de integração referenciado; chaves e homologação formal | Adaptador nativo após autorização; não substituir sistema oficial | Alta — caso real, acesso condicionado |
| GERINT | Internações | Fluxo de integração e credenciais documentados | Adaptador nativo se houver caso de uso e acesso | Média/alta |
| GERPAC | Alta complexidade | Integrado ao Complexo Regulador municipal | Mapear APIs, dados e autorização antes de estimar | Média |
| Prontuário do Cidadão | Visão integrada de dados de saúde | Integração municipal entre sistemas; acesso profissional e cidadão controlado | Evitar duplicação; estudar APIs/serviços oficiais e complementaridade | Alta — estratégico, acesso a validar |
| RNDS | Interoperabilidade nacional em saúde | Guia FHIR R4, web services e credenciamento | Conector nativo por modelo/portfólio, com certificado e homologação | Alta — reutilização potencial nacional |
| e-SUS Regulação | Regulação ambulatorial | APIs e processo de solicitação para gestor local | Adaptador nativo conforme autorização e demanda | Alta |
| SISREG | Regulação ambulatorial/hospitalar | API/documentação e acesso via fluxo oficial; novas adesões não disponíveis conforme Ministério | Integração para instalações existentes, se autorizada | Média |
| e-SUS APS | Atenção Primária | Portfólio de integração RNDS e ecossistema PEC | Mapear versão, modelo, credenciais e papel do município | Alta |
| GOV.BR | Identidade e serviços digitais | Serviços oficiais de identidade/autenticação sujeitos a requisitos próprios | Integrar somente por fluxo oficial e escopo autorizado | Alta |
| SIAFIC / sistemas financeiros públicos | Orçamento, execução e controle | Requisitos legais e ecossistemas variados; APIs dependem do fornecedor/ente | Conector por fornecedor/ente e arquivos/API oficiais | Alta, fora da saúde |
| SEI / sistemas de processo eletrônico | Processos e documentos | Interfaces e condições variam por instalação/órgão | API oficial ou integração autorizada; documentos e protocolo | Média/alta |
| Transferegov.br | Transferências e parcerias da União | Serviços e integrações oficiais a investigar por fluxo | Mapear APIs, autenticação e escopo antes de priorizar | Média |

A tabela é um mapa de descoberta, não declaração de conectores disponíveis ou APIs publicamente abertas.

### 16.5 Implicações para o Bortys Integration Fabric

1. Criar especialização **Government Connector Framework** dentro do Integration Fabric, não um novo motor.
2. Capability Matrix por órgão, sistema, versão, ambiente, credencial e operação.
3. Separar identidade do usuário, identidade do órgão e identidade técnica do conector.
4. Homologação obrigatória quando o fornecedor/órgão exigir; produção só após evidências e autorização.
5. Preservar sistema público como fonte de verdade por domínio quando definido pelo controlador.
6. Registrar finalidade, base legal informada, controlador/operador, escopos, proveniência e retenção.
7. Suportar certificados digitais, autenticação institucional e segregação de ambientes.
8. Preferir APIs e web services; usar arquivos e agente local somente conforme autorização; acesso direto a DB e RPA não são atalhos padrão.
9. Preparar exportação, portabilidade, SLA, continuidade, acessibilidade, suporte e encerramento contratual.
10. Não declarar conformidade ou habilitação para licitação sem evidência específica.

### 16.6 Contratação pública não é apenas integração

A capacidade técnica de integrar não demonstra aptidão para vencer ou executar contrato público. A Bortys deverá mapear requisitos da Lei 14.133/2021, LGPD, LAI, normas setoriais, edital, qualificação técnica, prova de conceito, SLA, acessibilidade, segurança, continuidade, documentação, suporte, critérios de aceite e responsabilidades contratuais. A avaliação jurídica deve ocorrer por oportunidade e ente contratante.

### 16.7 Decisão e próximos passos

- Manter Bortys Business, Public e Enterprise como perfis de implantação sobre o mesmo Core.
- Fazer GERCON/Porto Alegre ser um estudo de caso prioritário de descoberta, não presumir que será o primeiro conector entregue.
- Obter a versão vigente do manual e confirmar com a SES/RS/Procempa/SMS quem autoriza o acesso, quais estabelecimentos podem integrar e quais operações estão disponíveis.
- Comparar GERCON com RNDS, e-SUS Regulação, e-SUS APS, GOV.BR e sistemas financeiros/administrativos públicos antes de selecionar a primeira onda.
- Só desenvolver prova de conceito com autorização e ambiente de homologação.

**Fontes primárias**
- Prefeitura de Porto Alegre — Sistemas e Soluções Digitais: https://prefeitura.poa.br/sms/sistemas-e-solucoes-digitais
- Prefeitura de Porto Alegre — FAQ Gercon APS (jul. 2025): https://prefeitura.poa.br/sites/default/files/usu_doc/hotsites/sms/bvaps-biblioteca-virtual-de-atencao-primaria-saude/FAQ%20Gercon%20APS%20-%20Jul25.pdf
- Prefeitura de Porto Alegre — Prontuário do Cidadão: https://prefeitura.poa.br/sms/prontuario-do-cidadao
- Procempa — Complexo Regulador da Saúde: https://www.prefeitura.poa.br/procempa/projetos/complexo-regulador-da-saude
- Procempa — Regulamento/termos referenciais, descrição técnica GERCON/GERINT: https://prefeitura.poa.br/sites/default/files/usu_doc/sites/procempa/Regulamento%20e%20Termos%20Referenciais_CP%20001-22.pdf
- SES/RS — Fórum Integrações GERINT/GERCON, fluxo de chaves: https://ti.saude.rs.gov.br/forum/viewtopic.php?t=15
- SES/RS — Fórum Integrações GERINT/GERCON, manual 6.9: https://ti.saude.rs.gov.br/forum/viewtopic.php?p=155
- Ministério da Saúde — Sistemas de Informação na Regulação do Acesso: https://www.gov.br/saude/pt-br/composicao/saes/drac/regulacao-do-acesso/sistemas-de-informacao/sistemas-de-informacao/
- Guia de Implementação RNDS / FHIR: https://fhir.saude.gov.br/pt-BR/index.html
- Ministério da Saúde — FAQ RNDS e credenciamento: https://webatendimento.saude.gov.br/faq/rnds
- Ministério da Saúde — Portaria GM/MS nº 7.495/2025: https://bvsms.saude.gov.br/bvs/saudelegis/gm/2025/prt7495_05_08_2025.html
- Prefeitura de Porto Alegre — modernização da infraestrutura do Complexo Regulador (24/02/2026): https://prefeitura.poa.br/procempa/noticias/procempa-inicia-modernizacao-da-infraestrutura-que-hospeda-sistema-do-complexo

## 17. Auditoria transversal de ecossistemas de integração — público e privado

**Data da coleta documental:** 28/11/2026.  
**Escopo:** auditoria inicial de múltiplos ecossistemas, priorizando documentação oficial de fornecedores e governo. Os achados abaixo identificam viabilidade documental, não atestam integração implementada, homologada ou disponível em produção na Bortys.

### 17.1 Matriz multissetorial inicial

| Ecossistema | Alvos avaliados | Evidência/capacidade encontrada | Estratégia inicial | Observação crítica |
|---|---|---|---|---|
| ERP/gestão | Omie | API com catálogo amplo; webhooks; carga inicial + eventos + consulta de detalhe | Nativo candidato | Quotas, pacote de API e operação por aplicativo/empresa |
| ERP/gestão | Bling | REST API v3, OAuth 2.0 e homologação de aplicações | Nativo candidato | Limites e homologação precisam integrar o planejamento |
| ERP/gestão | Conta Azul | REST, OAuth 2.0, escopos por empresa e rate limit documentado | Nativo candidato | Acesso varia por plano; documentação consultada informa ausência de webhooks, exigindo polling eficiente até confirmação |
| Financeiro/pagamentos | Asaas | Cobranças, Pix, boleto, cartão, assinaturas, split, subcontas e webhooks | Nativo candidato | Separar pagamento Bortys próprio de pagamento do cliente; ledger e reconciliação |
| Financeiro/pagamentos | Mercado Pago | OAuth para operar em nome de vendedores e APIs de pagamento | Nativo ou adaptador especializado | Avaliar checkout, marketplace, split, webhooks, KYC e responsabilidades por produto |
| CRM/marketing | RD Station CRM | API REST e webhooks com recursos dependentes de plano | Nativo candidato ou Unified API | Payload fixo e escopos/plano precisam ser mapeados |
| Comunicação | WhatsApp Business Platform | APIs, webhooks, políticas, limites e modelos oficiais | Nativo estratégico | Políticas da Meta, templates, opt-in, custos e qualidade do número |
| Agenda/produtividade | Google Calendar | API e push notifications por canais HTTPS | Nativo candidato | Canais expiram e notificações podem ser perdidas; renovação e sync de recuperação obrigatórios |
| Comércio | WooCommerce | REST API administrativa e Store API pública para recursos de storefront | Nativo candidato | Não confundir Store API pública com acesso a dados privados de loja |
| Logística | Correios | APIs públicas e privadas; privadas exigem contrato/permissão | Nativo/arquivo conforme caso | Disponibilidade varia por produto e contrato |
| Governo — compras | Compras.gov.br | API pública de dados abertos com catálogo de endpoints e manual | Conector de dados | Dados abertos não autorizam ações transacionais em processos de compra |
| Governo — compras | Transferegov.br | Manual de integração de sistemas externos de compras eletrônicas | Adaptador condicionado | Processo formal, escopo e credenciamento precisam ser confirmados |
| Governo — identidade | GOV.BR Identidade Digital | Integração formal para órgãos públicos elegíveis, por solicitação de gestor | Não oferecer como OAuth privado genérico | Setor privado não pode simplesmente conectar qualquer SaaS ao Login Único |
| Governo — fiscal | NFS-e Nacional | Manuais de APIs de contribuintes e municípios, ADN e CNC; documentação atualizada em nov. 2026 | Conector fiscal por papel | Exige mapear papel, credenciamento e regras do município/ambiente |
| Saúde pública | RNDS | Serviços RESTful e HL7 FHIR R4; credenciamento e autenticação | Nativo especializado | Não é API aberta de acesso irrestrito |
| Saúde pública municipal | GERCON/GERINT/GERPAC | Fluxo documentado de chaves, homologação e aprovação de produção | Adaptador sob autorização | Acesso vinculado a estabelecimento e autoridade responsável |
| Identidade/calendário | Microsoft Graph | Ecossistema a aprofundar na etapa de validação | Nativo candidato | Confirmar scopes, change notifications, licenciamento e limites por workload |
| Comércio | Shopify/VTEX/Mercado Livre | Candidatos para próxima rodada de validação documental por API e modelo de app | A decidir | Não marcar como auditados em profundidade nesta rodada |

### 17.2 Descobertas técnicas e comerciais

**Omie**
A documentação oficial apresenta 637 operações em 193 serviços. A jornada recomendada é autenticar, carregar dados existentes uma vez, receber mudanças por webhook e consultar detalhes quando necessário. A documentação alerta para quotas, erros 403/406/425/429/503 e condições de plano. Isso favorece um adaptador com fila, backoff, rate limiter por conexão, cursor/checkpoint e reconciliação, em vez de polling indiscriminado.

**Bling**
A API v3 é REST e usa OAuth 2.0. O fornecedor exige homologação de aplicações parceiras e divulga limites de frequência e volume, além de regras de bloqueio de IP. O roadmap precisa prever homologação e teste de quota antes de prometer sincronização em tempo real.

**Conta Azul**
A documentação atual consultada informa OAuth 2.0, acesso por empresa autorizadora e restrições de disponibilidade por plano. O portal técnico consultado documenta limite de 600 chamadas por minuto e 10 por segundo por conta conectada e informa ausência de webhooks no estado documentado. Isso exige polling com checkpoints, backoff e reconciliação, sem prometer evento instantâneo. Como páginas comerciais e técnicas podem divergir ou evoluir, confirmar escopos e eventos com o fornecedor antes do desenho final.

**Asaas e Mercado Pago**
Asaas oferece recursos financeiros amplos e webhooks, sendo candidato forte para cobrança, assinaturas e recebimentos. Mercado Pago permite OAuth em nome de vendedores. Os dois não devem ser abstraídos como se tivessem o mesmo modelo de marketplace, split, liquidação, estorno, chargeback, KYC ou responsabilidade financeira. O Payment Adapter deve expor um modelo canônico e preservar capacidades específicas do provedor.

**RD Station CRM**
A API v2 é REST e o fornecedor documenta webhooks para entidades como negociações, fontes e campanhas. A disponibilidade de funcionalidades depende do plano e o payload do webhook é definido pelo fornecedor. Bortys deve manter mapeamento de campos customizados e versão do contrato.

**WhatsApp Business Platform**
A plataforma oficial oferece API, webhooks, políticas, códigos de erro e limites. A integração deve contemplar opt-in, templates, janela e categorias de mensagem conforme política vigente, qualidade do número, gestão de modelos, opt-out, custos, auditoria e fallback para outros canais. Não depender de automação não oficial baseada em WhatsApp Web.

**Google Calendar**
A API suporta push notifications via webhook HTTPS. Canais são associados a usuário/recurso e possuem expiração; notificações não são garantia de entrega completa. O conector deve renovar canais, executar sincronização incremental de recuperação e reconciliar alterações ausentes. Agenda não deve ser tratada como transação de reserva exclusiva: Bortys precisa revalidar disponibilidade em seu próprio motor ou no sistema que detém a fonte de verdade.

**WooCommerce**
A REST API permite operações sobre dados administrativos; Store API expõe endpoints públicos de storefront e não dados sensíveis de clientes. A Bortys deve separar credenciais administrativas de experiência pública, aplicar permissões mínimas e não confundir carrinho público com autoridade para alterar pedidos privados.

**Correios**
O próprio fornecedor distingue APIs públicas, acessíveis com login Meu Correios, de APIs privadas condicionadas a contrato ou permissão específica. A matriz deve manter capacidades e custos por serviço logístico, sem assumir acesso universal.

**Compras.gov.br e Transferegov**
Compras.gov.br mantém API pública de dados abertos, manual e documentação interativa de endpoints. Isso pode alimentar pesquisa, inteligência de mercado, análise de compras e oportunidades para clientes; não confere à Bortys autorização para representar órgão ou enviar propostas. Transferegov publica manual de integração de sistemas externos de compras eletrônicas. O fluxo e a elegibilidade precisam ser verificados para cada uso.

**GOV.BR Identidade Digital**
A documentação oficial restringe a integração a órgãos e entidades públicas elegíveis, formalizada por gestor público; para municípios, há requisito de adesão à Rede Nacional de Governo Digital. FAQ oficial declara que o setor privado não pode integrar-se diretamente ao ecossistema de identidade. Portanto, a Bortys pode fornecer software a um órgão e apoiar uma integração contratada e conduzida por esse órgão, mas não anunciar um conector privado genérico de Login Único GOV.BR.

**NFS-e Nacional**
O portal oficial publicou documentação atualizada em 25/11/2026, com manuais de API para contribuintes e municípios, ADN, CNC e esquemas. É oportunidade fiscal transversal, mas exige mapear o papel do integrador (contribuinte, município, sistema emissor ou compartilhador), credenciamento, ambiente e cobertura municipal.

**RNDS**
O guia de implementação ativo a partir de 25/11/2026 descreve web services RESTful e FHIR R4, com credenciamento e autenticação. Guias específicos recentes incluem REDFM e RIRA. O acesso e a operação dependem do processo formal e do modelo de informação, não apenas da compatibilidade FHIR.

### 17.3 O que a Bortys deve evitar

1. Não declarar uma API como aberta quando exige plano, aprovação, contrato ou credencial institucional.
2. Não confundir API de dados abertos com permissão de escrita/transação.
3. Não oferecer GOV.BR Login como integração privada irrestrita.
4. Não fazer polling agressivo quando há webhooks, nem assumir que webhooks são completos.
5. Não abstrair provedores financeiros a ponto de apagar semântica de liquidação, split, estorno, chargeback e KYC.
6. Não prometer sincronização em tempo real onde a fonte só permite polling.
7. Não sincronizar bidirecionalmente sem fonte de verdade e regras de conflito.
8. Não usar RPA, scraping ou acesso direto a bancos como substituto de autorização e APIs.
9. Não incluir conector de terceiro sem análise de licença, SLA, custo, privacidade e saída.
10. Não marcar integração como certificada/homologada sem evidência formal.

### 17.4 Ranking preliminar de descoberta

**Onda A — maior potencial transversal**
1. Asaas — cobrança, Pix, boleto, assinatura e webhooks.
2. Omie — ERP, vendas, serviços, estoque e financeiro.
3. WhatsApp Business Platform — canal de relacionamento com ampla aplicabilidade.
4. Bling — ERP/e-commerce e logística para PMEs.
5. Conta Azul — ERP/financeiro para PMEs.
6. Google Calendar — agenda e disponibilidade, com ressalvas de sincronização.
7. Mercado Pago — pagamentos e vendedores/marketplace.
8. RD Station CRM — CRM, leads e automação.

**Onda B — ecossistemas complementares**
9. WooCommerce — comércio digital.
10. Correios — logística e rastreamento.
11. NFS-e Nacional — fiscal e prestação de serviços.
12. Microsoft Graph — produtividade e calendário corporativo.
13. Compras.gov.br — dados públicos e inteligência de compras.
14. Transferegov — integração de compras eletrônicas condicionada.
15. RNDS/GERCON — saúde pública regulada e credenciada.

Este ranking é de prioridade de investigação, não ordem definitiva de desenvolvimento. Deve ser ajustado por entrevistas, base instalada, volume transacional, CAC evitado, horas economizadas, margem de suporte e condições de acesso.

### 17.5 Fontes oficiais consultadas

- Omie API e catálogo: https://api.omie.com.br/docs e https://api.omie.com.br/docs/apis
- Omie Webhooks: https://api.omie.com.br/docs/webhooks
- Bling Developers API: https://developer.bling.com.br/bling-api
- Bling homologação e limites: https://ajuda.bling.com.br/hc/pt-br/articles/360040637674-Como-integrar-via-API-no-Bling
- Conta Azul API: https://developers.contaazul.com/introduction
- Conta Azul OAuth e acesso: https://ajuda.contaazul.com/hc/pt-br/articles/360028922991-Integra%C3%A7%C3%A3o-API-como-come%C3%A7ar-a-desenvolver-uma-integra%C3%A7%C3%A3o
- Asaas API: https://docs.asaas.com/docs/visao-geral
- Mercado Pago OAuth: https://www.mercadopago.com.br/developers/pt/reference/authentication/oauth/overview
- RD Station CRM API: https://developers.rdstation.com/reference/crm-v2-introduction
- RD Station Webhooks: https://developers.rdstation.com/reference/crm-v2-webhooks
- WhatsApp Business Developer Hub: https://whatsappbusiness.com/pt-br/developers/developer-hub/
- Google Calendar Push: https://developers.google.com/workspace/calendar/api/guides/push
- WooCommerce REST API: https://developer.woocommerce.com/docs/apis/rest-api/
- Correios Developers: https://www.correios.com.br/atendimento/developers/
- Compras.gov.br API: https://www.gov.br/compras/pt-br/cidadao/portal-de-dados-abertos/documentacao-interativa-da-api-de-dados-abertos
- Transferegov API: https://www.gov.br/transferegov/pt-br/sobre/apis-integracao/sistemas-de-compras
- GOV.BR Identidade Digital: https://www.gov.br/governodigital/pt-br/identidade/identidade-digital-para-gestores-publicos/duvidas-frequentes-do-ecossistema-da-identidade-digital-gov-br
- NFS-e documentação atual: https://www.gov.br/nfse/pt-br/biblioteca/documentacao-tecnica/documentacao-atual
- RNDS Guia de Implementação: https://fhir.saude.gov.br/pt-BR/index.html
- RNDS Integração: https://fhir.saude.gov.br/pt-BR/integracao.html

**Limite desta rodada:** Shopify, VTEX, Mercado Livre, Microsoft Graph, bancos/Open Finance, SEI, SIAFIC, plataformas de RH/folha, assinatura digital e fornecedores verticais foram identificados como alvos de aprofundamento, mas não foram auditados em nível de endpoint nesta rodada. Permanecem na fila, sem status de integração validada.


## 18. Broad Market Audit — Eight Ecosystems and Adjacent Verticals

### 18.1 Scope and method

This audit broadens the competitive perimeter beyond ERP and CRM. It examines eight connected ecosystems relevant to Bortys: (1) ERP/business suites; (2) CRM, marketing and customer service; (3) vertical service operations and workforce; (4) commerce and marketplaces; (5) payments, finance and settlement; (6) integration/automation; (7) AI agents; (8) public-sector/institutional interoperability. Adjacent verticals include education, construction, real estate, logistics, healthcare, HR and digital signatures.

Evidence priority: official product pages, developer documentation, technical manuals and legislation. Vendor marketing claims are identified as vendor claims and are not treated as independent performance evidence. This is a category-level functional audit, not a full endpoint-by-endpoint certification or customer research study.

### 18.2 ERP and enterprise suites

**Reference vendors:** Zoho One, Odoo, Bitrix24, HubSpot, TOTVS and Senior.

**Observed patterns**
- Broad suites integrate CRM, finance, sales, inventory, HR, collaboration, automation and analytics.
- Odoo emphasizes modular apps and configurable business objects.
- Zoho One emphasizes cross-application suite coverage.
- Bitrix24 combines CRM, tasks, communications, collaboration and automation.
- TOTVS and Senior provide deeper Brazilian ERP, fiscal, HCM, logistics and sector-specific capabilities.
- TOTVS Protheus exposes standard APIs, but official guidance notes that standard APIs may not cover every customer requirement; custom REST/AdvPL work can be necessary.

**Bortys implication**
- Shared core identity, customer, catalog, transaction, finance references and work lifecycle are essential.
- Preserve system-of-record selection per entity/field and connected/hybrid adoption.
- Do not claim to replace accounting, tax, payroll or deep ERP functions before parity and compliance are proven.

Sources:
- https://www.zoho.com/one/
- https://www.odoo.com/
- https://www.bitrix24.com/
- https://www.totvs.com/
- https://www.senior.com.br/produtos-e-segmentos
- https://centraldeatendimento.totvs.com/hc/pt-br/articles/56892113025043-Cross-Segmento-Backoffice-Linha-Protheus-SIGACTB-API-Como-consultar-as-APIs-disponiveis-para-uso

### 18.3 CRM, marketing and customer service

**Reference vendors:** Salesforce, HubSpot, RD Station, Zendesk, Intercom/Fin, Freshworks and Movidesk.

**Observed patterns**
- CRM includes lead scoring, pipeline, tasks, automation, attribution, sales analytics and AI recommendations.
- Service platforms combine omnichannel inbox, tickets, knowledge base, routing, SLAs, workflows, reporting and human handoff.
- Intercom/Fin documents agent training, testing, deployment, performance analysis, multi-channel delivery and escalation.
- RD Station documents AI-supported opportunity prioritization, activity capture, task suggestions, sales performance and API/webhook integration.

**Bortys implication**
- Separate engagement/campaigns, customer service/ticketing and conversion/recovery workflows while sharing customer context.
- Measure resolution, quality, escalation, conversion, retention, response time and cost.
- Ensure channel consent, suppression and communication policies are first-class objects.

Sources:
- https://www.rdstation.com/produtos/crm/
- https://www.intercom.com/help/en/articles/7120684-fin-ai-agent-explained
- https://www.intercom.com/help/en/articles/7836459-workflows-explained
- https://www.intercom.com/help/en/articles/591233-our-products-explained

### 18.4 Vertical service operations and workforce

**Reference vendors:** ServiceTitan, Jobber, Housecall Pro, Trinks, Vagaro, Mindbody and Afya iClinic.

**Observed patterns**
- ServiceTitan combines leads, estimates, proposals, dispatch, crew management, technician apps, equipment history, GPS, inventory, purchasing, timesheets, commissions, customer history, portals and online payments.
- Jobber combines quotes, scheduling, invoicing, payments, client experience and follow-up.
- GetNinjas demonstrates a request-to-quote lead marketplace: customer describes a job, up to four professionals may contact them, and professionals select opportunities to unlock.
- Trinks combines agenda, commissions, cash flow, inventory, packages, subscription clubs, communications, marketing and multi-unit reporting.
- Afya iClinic combines customizable clinical records, prescriptions, agenda, waiting list, teleconsultation, financial management, stock, multi-clinic administration, patient communication and AI-assisted documentation.

**Bortys implication**
- Universal Service Execution Engine must model quote-first, appointment and field/project workflows.
- Include resource capacity, teams, equipment, materials, change orders, work evidence, partial completion, rework, warranty and post-service follow-up.
- Clinical records and clinical decisions remain regulated extensions; only horizontal administrative and relationship patterns transfer to the universal core.

Sources:
- https://www.servicetitan.com/features
- https://www.getjobber.com/features/field-service-management-software/
- https://www.getninjas.com.br/central-de-ajuda/geral/quem-somos/como-funciona-o-getninjas
- https://negocios.trinks.com/solucoes/
- https://www.iclinic.com.br/funcionalidades/

### 18.5 Commerce and marketplace

**Reference vendors:** Shopify, VTEX, WooCommerce, Mercado Livre and GetNinjas.

**Observed patterns**
- VTEX documents catalog, checkout, promotions, pricing, payment hub, OMS, inventory/logistics, subscriptions, ratings, marketplace and multiple channels through APIs and microservices.
- WooCommerce exposes REST API and webhooks for products, orders, coupons and customers; webhook deliveries can be paused or disabled after failures.
- GetNinjas uses lead distribution and quote negotiation rather than direct checkout for many services.
- Mercado Livre exposes event notifications for orders, payments, listings and messages; webhook endpoint security and source validation are necessary.

**Bortys implication**
- Three transaction patterns must coexist: direct checkout, reservation/booking, and quote request/negotiation.
- Product fulfillment and service execution must share customer/transaction context but retain different lifecycle and resource semantics.
- Marketplace needs seller onboarding, trust, dispute handling, cancellation/refund, ranking transparency, sponsored placement and attribution.

Sources:
- https://developers.vtex.com/docs/guides
- https://developers.vtex.com/docs/api-reference
- https://developer.woocommerce.com/docs/apis/rest-api/v3/webhooks/
- https://woocommerce.com/document/woocommerce-rest-api/
- https://developers.mercadolivre.com.br/pt_br/gerenciamento-de-pagamentos/seguranca-de-aplicacoes
- https://www.getninjas.com.br/central-de-ajuda/geral/quem-somos/como-funciona-o-getninjas

### 18.6 Payments, finance and settlement

**Reference providers:** Asaas, Mercado Pago and Stripe Connect (benchmark reference; commercial availability and product conditions require validation).

**Observed patterns**
- Asaas supports charges, receipts and payments across Pix, boleto, cards and TED, plus subscriptions, split, subaccounts, invoices and webhooks.
- Asaas webhook events cover charge creation, authorization, confirmation, receipt, refunds, chargebacks, disputes and split settlement.
- Asaas explicitly uses at-least-once delivery; event ID-based idempotency is required. Split divergence can block amounts pending correction, and split completion is separately reported.
- Mercado Pago supports marketplace split checkout with seller OAuth tokens; provider fees and marketplace commission affect net distribution.

**Bortys implication**
- Distinguish order, charge, authorization, capture, confirmation, receipt, settlement, split, refund, chargeback and reconciliation.
- Build durable event inbox, provider-event idempotency, replay and reconciliation.
- Keep Bortys commercial ledger separate from provider ledger and accounting ledger.
- Marketplace payment flows require legal analysis of Bortys' role, KYC, funds flow, dispute responsibility and partner contracts.

Sources:
- https://docs.asaas.com/docs/visao-geral
- https://docs.asaas.com/docs/payment-events
- https://docs.asaas.com/docs/subscription-events
- https://central.ajuda.asaas.com/hc/pt-br/articles/55727314680091-Como-tratar-diverg%C3%AAncias-e-eventos-de-webhook-no-split-de-pagamento-via-API
- https://central.ajuda.asaas.com/hc/pt-br/articles/55668763565979-O-que-%C3%A9-e-como-funciona-o-Webhook-do-Asaas
- https://www.mercadopago.com.br/developers/pt/docs/split-payments/split-1-1/integration-configuration/integrate-marketplace

### 18.7 Integration and automation platforms

**Reference vendors:** Workato, MuleSoft, Boomi, Make, Zapier, n8n, Merge and Apideck.

**Observed patterns**
- Integration platforms monetize connector coverage, triggers/actions, authentication, reusable recipes, monitoring, governance and enterprise runtimes.
- Unified APIs accelerate integration coverage but common models do not guarantee full feature parity with each source.
- Passthrough is important for provider-specific operations outside common models.
- External runtimes may carry commercial, hosted-service, white-label and redistribution restrictions.

**Bortys implication**
- Continue with native connectors for critical transactions, Unified APIs for breadth, custom API for documented gaps, local agent for legacy, CDC only where source and contract allow, and controlled RPA only as temporary exception.
- Every connector requires capability matrix, maturity status, versioning, credential governance, data lineage, retry/dead-letter strategy, reconciliation and lifecycle/retirement plan.
- License review is a release gate, not a procurement afterthought.

Existing audit section 15 remains the detailed technical baseline; this section records the market-wide product implications.

### 18.8 AI agents and operational intelligence

**Reference platforms:** Salesforce Agentforce, Microsoft Copilot Studio, Google Gemini Enterprise, ServiceNow AI Agents and Intercom Fin.

**Observed patterns**
- Agent lifecycle includes creation, knowledge grounding, testing/evaluation, deployment, actions/tools, observability, usage control and human handoff.
- Intercom documents agents that support service, sales and ecommerce roles, with workflows, quality analysis and escalation.
- Google Gemini Enterprise documents centralized oversight for employee-created, third-party and internal agents.
- Microsoft Copilot Studio documents agent creation, testing and evaluation.

**Bortys implication**
- Bortys Assistant must be a governed operational execution layer, not a chat widget.
- The AI proposes actions; authoritative services validate permission, tenant, identity, policy and live state before committing.
- Maintain versioned prompts/tools, test sets, audit trails, usage limits, fallback, evaluation and escalation.
- Measure task completion, error rate, customer outcome, escalation appropriateness, latency and unit economics.

Sources:
- https://learn.microsoft.com/en-us/microsoft-copilot-studio/
- https://docs.cloud.google.com/gemini/enterprise/docs/agents-overview
- https://www.intercom.com/help/en/articles/7120684-fin-ai-agent-explained
- https://www.intercom.com/help/en/articles/9638929-leveraging-ai-and-automation

### 18.9 Workforce, HR and payroll

**Reference vendors:** Gupy, Factorial, Senior HCM and TOTVS RH.

**Observed patterns**
- Gupy covers recruitment, admission, training, engagement, performance and talent management with AI-assisted journeys.
- Factorial APIs cover employees, organization, time tracking, attendance, absences, payroll variables, recruitment and expenses.
- Factorial's documented payroll integration separates employee lifecycle/absence/variable inputs from external payroll calculation and results.
- Senior and TOTVS combine HCM, payroll, point, benefits, recruitment and ERP integration.

**Bortys implication**
- Workforce should manage skills, availability, assignment, schedules, attendance evidence, absences, task execution and variable compensation.
- Payroll calculations, statutory labor rules and eSocial submissions should be integrated with specialists until a separate compliance and operational case is proven.
- Maintain employee identifiers and legal-entity mapping across connected HR systems.

Sources:
- https://www.gupy.io/
- https://apidoc.factorialhr.com/docs/getting-started
- https://apidoc.factorialhr.com/docs/payroll-integrations
- https://www.senior.com.br/produtos-e-segmentos
- https://centraldeatendimento.totvs.com/hc/pt-br/articles/40637785977111-RH-Linha-Protheus-GPE-Como-consultar-as-APIs-dispon%C3%ADveis-para-uso

### 18.10 Adjacent verticals: education, construction, real estate and logistics

**Education — TOTVS Educacional**
- Enrollment, re-enrollment, curriculum, classes, schedules, assessment, contracts, financial plans, billing, student/guardian communication, retention and public APIs.
- Transferable patterns: lifecycle enrollment, recurring receivables, attendance, stakeholder portals and retention signals.
- Source: https://www.totvs.com/educacional/totvs-educacional/

**Construction — Sienge**
- Procurement, quotations, contracts, measurements, inventory, construction lifecycle and post-sale; partner ecosystem and APIs.
- Transferable patterns: project cost, procurement approval, measurement-based billing, worksite resources and evidence.
- Source: https://store.sienge.com.br/products/sienge-plataforma

**Real estate — Kenlo**
- Lead capture/distribution, property inventory, sales pipeline, portals, broker app, rental ERP and AI-assisted interactions.
- Transferable patterns: asset listing, lead distribution, visit scheduling, proposals and contract lifecycle.
- Sources: https://www.kenlo.com.br/produtos/imob ; https://www.kenlo.com.br/

**Logistics — TOTVS and Senior**
- TMS, WMS, route planning, shipment, fleet, warehouse, freight, tracking and control tower.
- Transferable patterns: dispatch, route, capacity, proof of delivery, inventory movement and cost reconciliation.
- Sources: https://www.totvs.com/logistica/tms/ ; https://www.senior.com.br/produtos-e-segmentos

**Conclusion:** domain presets may accelerate onboarding, but domain-specific state machines and regulatory semantics must remain explicit extensions rather than generic fields.

### 18.11 Public sector and institutional interoperability

**Conecta gov.br**
- Intermediates APIs of public administration intended for use by other public bodies; not a universal private-sector API gateway.
- Technical requirements include REST/HTTPS, homologation and production environments, health check, OpenAPI documentation, test data and data dictionary.
- Sources: https://www.gov.br/governodigital/pt-br/infraestrutura-nacional-de-dados/interoperabilidade/conecta-gov.br ; https://www.gov.br/governodigital/pt-br/infraestrutura-nacional-de-dados/interoperabilidade

**Transferegov**
- Publishes formal manuals and requirements for integration of external electronic procurement systems; integrations are institutional and subject to the program's process.
- Source: https://www.gov.br/transferegov/pt-br/sobre/apis-integracao/sistemas-de-compras

**SEI / Barramento**
- The National Electronic Process initiative publishes technical material for the SEI integration module and API for systems that exchange administrative documents/processes through the Barramento.
- This is not a generic open API; agency configuration, protocol managers and document species matter.
- Source: https://antigo.processoeletronico.gov.br/index.php/assuntos/produtos/barramento/material-de-apio-barramento

**SIAFIC**
- Decree 10.540/2020 defines minimum quality standards for the integrated budget execution, financial administration and control system, including segregation of duties, individually identified users, access controls and operation logs.
- Bortys should integrate with SIAFIC rather than claim to replace it without compliance and procurement validation.
- Source: https://www.planalto.gov.br/ccivil_03/_ato2019-2022/2020/decreto/d10540.htm

**NFS-e Nacional**
- Current documentation includes APIs for taxpayers, municipalities, ADN, CNC, municipal parameters and public issuers, with separate restricted test and production environments and versioned XSD/layouts.
- The documentation was updated on 25 November 2026; schema and environment versions must be tracked.
- Sources: https://www.gov.br/nfse/pt-br/biblioteca/documentacao-tecnica/documentacao-atual ; https://www.gov.br/nfse/pt-br/biblioteca/documentacao-tecnica/apis-prod-restrita-e-producao

**GOV.BR identity and advanced signature**
- Signature API credentials are requested by an eligible public-sector manager; the application must already be integrated with Login Único and the user must explicitly authorize signature.
- This is not a generic private SaaS signature API.
- Sources: https://manual-integracao-assinatura-eletronica.servicos.gov.br/pt-br/latest/index.html ; https://www.gov.br/iti/pt-br/assuntos/assinatura-eletronica-avancada/assinatura-eletronica-avancada

**Open Finance**
- Participation is restricted to authorized financial institutions and regulated participants meeting the ecosystem's conditions. Consent creation, consultation, renewal and revocation are governed flows.
- Bortys should consume through authorized participants/providers and never assume direct participation rights.
- Sources: https://www.bcb.gov.br/meubc/faqs/s/open-finance ; https://openfinancebrasil.atlassian.net/wiki/spaces/OF/pages/1223819281/Informa%2Bes%2BGerais%2B-%2BDC%2BConsentimento%2B-%2Bv3.3.0

**Public-sector conclusion**
- Distinguish public-data ingestion, private supplier integration, public-body system integration and citizen identity/signature services.
- Each has separate authority, purpose, credential, consent, retention, environment, procurement and homologation requirements.
- Publicly accessible data does not authorize transactional actions or access to restricted records.

### 18.12 Cross-market gaps and Bortys decisions

The audit identifies ten capabilities to deepen or validate against existing Blueprint components:

1. Universal Service Execution Engine — request-to-completion lifecycle across appointment, field and project work.
2. Payment & Settlement Orchestration — provider-neutral financial state and recipient-level settlement.
3. Subscription & Entitlement Engine — contracts, packages, credits, vouchers and consumption rights.
4. Commission & Compensation Engine — versioned formulas and transparent calculation memory.
5. Customer Recovery & Conversion — recover missed calls, unapproved quotes, canceled bookings, failed renewals and inactive customers.
6. Customer Benefits & Loyalty — shared benefit and redemption ledger.
7. Revenue & Capacity Optimization — capacity utilization, idle slots, pricing boundaries and profitability.
8. Supplier & Procurement Management — quotes, approvals, purchase orders, receipt and cost allocation.
9. Reputation & Trust Management — verified reviews, response, dispute and moderation.
10. Institutional Interoperability — formal authorization, segregation, homologation and audit evidence.

These should first be mapped to existing Context Graph, Process Studio, Work Items, Event Fabric, Integration Fabric, Customer Channel and financial ledgers. Create a new engine only when existing contracts cannot represent the required semantics safely.

### 18.13 Prioritization and audit limitations

Priority should be scored using customer pain/willingness to pay (20%), reuse across segments (20%), measurable revenue or operating impact (15%), strategic fit/transaction criticality (15%), implementation and maintenance feasibility (10%), API maturity/access/vendor stability (10%) and compliance/security risk (inverse score, 10%). Critical legal, authorization, security or unit-economics failure overrides any aggregate score.

**Audit status:** broad market/category audit completed using official product, developer and government evidence. Not yet completed: structured customer interviews, current price benchmarking for every vendor, full endpoint matrix for every candidate, commercial/legal contract review, connector certification and production testing. These remain explicit Roadmap gates.


## 19. Functional Deep Dive — Comparative Workflows and Bortys Gaps

### 19.1 Method

This section compares documented workflows, not vendor feature-count claims. For each workflow, it records what a market reference documents, the transferable design pattern, the Bortys implication and what remains unproven. A product page is not treated as proof of implementation quality, customer satisfaction or market share.

### 19.2 Service execution: Jobber vs ServiceTitan vs Bortys target

**Jobber documented workflow**
- A Request captures work details and can collect custom fields, photos and measurements.
- A Request may lead to follow-up, assessment, quote or conversion to a Job.
- A Quote is integrated into the workflow and can convert to a Job when approved.
- A Job can contain multiple Visits; visits may be scheduled, date-only/anytime or unscheduled.
- Recurring Jobs support repeating visits or scheduled invoicing.
- Completing a Visit can offer a follow-up Visit.
- Client Hub lets customers approve quotes, see appointment details, pay invoices, print receipts and request more work, accessed through secure links without requiring a conventional password.

Sources:
- https://help.getjobber.com/en/articles/request-basics/
- https://help.getjobber.com/en/articles/quote-basics/
- https://help.getjobber.com/en/articles/visits/
- https://help.getjobber.com/en/articles/create-a-recurring-job/
- https://help.getjobber.com/en/articles/what-do-your-clients-see-in-client-hub/

**ServiceTitan documented depth**
- Front office: leads, estimates, proposals, dispatch, scheduling, service agreements, financing and progress billing.
- Field operations: crew management, technician app, GPS, equipment/customer history, inventory, purchasing, truck replenishment, timesheets and automated commissions.
- Customer experience: online booking, customer portal, technician tracking, alerts, two-way SMS and online estimates/proposals.
- Management: job costing, dashboards, WIP reporting, APIs and partner integrations.

Source: https://www.servicetitan.com/features

**Comparative conclusion**
- Jobber establishes a strong baseline for request → quote → job → visit → customer self-service.
- ServiceTitan demonstrates deeper trade/field-service operations, including procurement, equipment, truck inventory, job costing, payroll and crew workflows.
- Bortys Blueprint already specifies work items, process orchestration, customer channel, Integration Fabric and service operations concepts, but the existence of these sections does not prove equivalent depth.
- Bortys gap to validate: one Job with multiple visits; unscheduled/date-only work; change orders; field evidence; equipment history; truck replenishment; job costing; customer-visible progress; offline/poor-connectivity field operations; return visits; and resource/crew dispatch.
- Recommended Bortys target: surpass by connecting request, quote, work, payment, warranty, customer relationship and external systems in one governed lifecycle—not by claiming every ServiceTitan trade-specific feature at launch.

### 19.3 Subscription and commissions: Trinks vs Bortys target

**Trinks documented workflow**
- Subscription club is recurring; a package is a one-time sale and requires a new sale for renewal.
- Subscription items can be services or products, with limited/unlimited consumption and monthly or fixed-date periods.
- Commission can be calculated per service/professional or through a shared pool funded by a configured percentage of subscription revenue.
- Pool distribution uses points assigned to services and professionals, with period close and professional-level reporting.
- Subscription states distinguish active, overdue, canceled with consumption still active, ended and canceled.
- Agenda/checkout can expose benefits and consumed balances without leaving the operating screen.

Sources:
- https://ajuda.trinks.com/clube-de-assinaturass
- https://ajuda.trinks.com/faq-clube-de-assinaturas-central-de-ajuda-do-trinks
- https://ajuda.trinks.com/comissao-por-pote-no-clube-de-assinaturas
- https://ajuda.trinks.com/venda-online-de-clube-de-assinaturas

**Comparative conclusion**
- A recurring payment record alone is not a subscription/entitlement system.
- Bortys needs contract lifecycle, rights ledger, atomic consumption, delinquency policy, cancellation with remaining entitlement, versioned commission formula, period-close snapshot and transparent adjustments.
- Gap to validate: pooled commission with weights, multiple simultaneous entitlements, cross-unit redemption, failed/returned service consumption and retroactive correction.

### 19.4 Payment and split: Asaas vs Bortys target

**Asaas documented workflow**
- Payment webhooks distinguish authorization, confirmation, receipt/available balance, overdue, refund, partial refund, chargeback, dispute and split events.
- Webhooks are at-least-once; event ID is required for idempotency.
- Split divergence may block a charge; an adjustment deadline applies, and a separate event confirms completed split settlement.
- Subscription lifecycle events and payment lifecycle events are separate.

Sources:
- https://docs.asaas.com/docs/webhook-para-cobrancas
- https://docs.asaas.com/docs/payment-events
- https://docs.asaas.com/docs/subscription-events
- https://docs.asaas.com/docs/eventos-de-webhooks
- https://central.ajuda.asaas.com/hc/pt-br/articles/55727314680091-Como-tratar-diverg%C3%AAncias-e-eventos-de-webhook-no-split-de-pagamento-via-API

**Comparative conclusion**
- Bortys must not collapse charge, receipt, settlement and recipient split into a single paid/unpaid state.
- Required design: durable inbox, provider event idempotency, replay, reconciliation, recipient-level settlement and compensating financial entries.
- Gap to validate: partial refund across split recipients, chargeback after payout, negative balance recovery, provider outage, webhook backlog and settlement mismatch.
- Legal/business role of Bortys in marketplace funds flow requires separate validation; technical API support does not settle regulatory responsibilities.

### 19.5 Customer support and AI: Intercom vs Microsoft Copilot Studio vs Bortys target

**Intercom documented workflow**
- Fin AI Agent can be trained, tested, deployed and analyzed in one workspace.
- Human support includes omnichannel inbox, tickets, workflows, Copilot, help center, knowledge hub, outbound and reporting.
- Fin supports workflows, triage and human handoff; reports include resolution, deflection and customer experience measures.

Sources:
- https://www.intercom.com/help/en/articles/591233-our-products-explained
- https://www.intercom.com/help/en/articles/7120684-fin-ai-agent-explained
- https://www.intercom.com/help/en/articles/7837533-fin-ai-agent-reporting

**Microsoft Copilot Studio documented workflow**
- Agents and workflows can be built in one low-code studio, connected to organizational data/systems and published to channels.
- Product documentation describes test sets, evaluation, analytics, role-based access, data policies, environment separation, gated release, ALM and consumption governance.

Sources:
- https://learn.microsoft.com/en-us/microsoft-copilot-studio/overview
- https://learn.microsoft.com/en-us/microsoft-copilot-studio/guidance/sec-gov-intro
- https://learn.microsoft.com/en-us/microsoft-copilot-studio/analytics-agent-evaluation-intro
- https://learn.microsoft.com/en-us/microsoft-copilot-studio/analytics-overview

**Comparative conclusion**
- A chat interface and prompt editor are insufficient for enterprise agent operations.
- Bortys needs lifecycle state, agent inventory, owner, approved audience, tool permission, model/prompt/knowledge version, evaluation suite, rollout, telemetry, budget and rollback.
- Gap to validate: repeatable evaluation sets, transactional permission tests, action-level audit, cost per resolved task, agent regression detection and controlled release between environments.

### 19.6 Workforce and payroll: Factorial vs Bortys target

**Factorial documented workflow**
- API covers employees/organization, attendance/time tracking, leave/absence, payroll variables, recruitment and finance.
- Payroll integration separates HR source data (hires, terminations, contracts, absences and variable pay) from external payroll calculation and payslip results.

Sources:
- https://apidoc.factorialhr.com/docs/getting-started
- https://apidoc.factorialhr.com/docs/payroll-integrations

**Comparative conclusion**
- Bortys Workforce should own operational assignment, skills, availability, work evidence and time references.
- A specialist payroll engine should remain authoritative for statutory calculation until legal, accounting and compliance scope is proven.
- Gap to validate: mapping legal entities, employee IDs, approved absence, variable-pay exports, reconciliation of returned payroll results and access deprovisioning.

### 19.7 ERP integration: TOTVS Protheus vs Bortys Integration Fabric

**TOTVS documented boundary**
- Standard APIs are available through the TOTVS API catalog.
- TOTVS states standard APIs may not fully meet customer-specific requirements; custom REST development in Protheus may be necessary and requires AdvPL knowledge.

Source: https://centraldeatendimento.totvs.com/hc/pt-br/articles/56892113025043-Cross-Segmento-Backoffice-Linha-Protheus-SIGACTB-API-Como-consultar-as-APIs-disponiveis-para-uso

**Comparative conclusion**
- Bortys must not classify a system as “integrated” merely because one API exists.
- Capability must be operation-level: read/write, object coverage, company/branch, custom fields, pagination, bulk, event availability, rate limits, permissions, version and customer-specific extensions.
- Integration Setup Assistant must expose gaps and request custom mapping or agent/local connector when required.

### 19.8 Marketplace event integrity: VTEX and Mercado Livre

**VTEX**
- OMS documentation distinguishes order flow types and describes integration with ERP/back-office systems for order processing and changes.
- Source: https://developers.vtex.com/docs/guides/orders-overview

**Mercado Livre**
- Notifications provide feeds of resource changes, including listings, questions, orders and payments.
- Webhook endpoints must use HTTPS and validate notification origin to prevent forged events and denial-of-service attacks.
- Sources: https://developers.mercadolivre.com.br/pt_br/descricao-de-produtos/produto-receba-notificacoes ; https://developers.mercadolivre.com.br/pt_br/gerenciamento-de-pagamentos/seguranca-de-aplicacoes

**Comparative conclusion**
- Bortys connector contracts must define event authentication, source verification, idempotency, ordering assumptions, retry, replay and reconciliation.
- Gap to validate: order lifecycle mapping, partial fulfillment, cancellation/refund synchronization, listing changes and marketplace-specific seller permissions.

### 19.9 Public-sector process interoperability: SEI / Tramita.GOV.BR

**Documented workflow**
- Tramita.GOV.BR/PEN supports exchange of administrative processes and standalone documents between electronic process systems.
- Official manuals include API usage, installation of SEI integration module, protocol-manager configuration and document species.
- The integration requires institutional setup and document/protocol semantics; it is not a generic open endpoint.

Sources:
- https://wiki.processoeletronico.gov.br/pt-br/latest/Tramita_GOV_BR/Documentacao_de_Apoio.html
- https://manuais.processoeletronico.gov.br/pt-br/latest/Manual-de-Integracao-ao-Tramita-GOV.BR/USAGE.html
- https://antigo.processoeletronico.gov.br/index.php/assuntos/produtos/barramento/material-de-apio-barramento

**Comparative conclusion**
- Bortys public-sector integration requires institution-controlled configuration, protocol identity, allowed document species, integrity validation, receipt/status handling and full audit.
- Gap to validate: formal onboarding, test/production credentials, attachment size/format, process/document lifecycle, rejection handling and institutional authorization.

### 19.10 Comparative scorecard — specification-level status

| Capability | Market reference depth | Bortys current specification | Remaining proof |
|---|---|---|---|
| Request-to-job-to-visit | Strong in Jobber/ServiceTitan | Core and service operations specified | Multi-visit, field edge cases, customer portal tests |
| Field dispatch and job costing | Strong in ServiceTitan | Operations/orchestration concepts specified | Crew/resource dispatch, equipment, truck stock, costing |
| Subscription and entitlement | Strong in Trinks | Entitlement engine specified | Atomic consumption, lifecycle and cross-unit tests |
| Commission pool | Documented in Trinks | Commission engine specified | Versioned formula, pool close and audit |
| Payment and split settlement | Detailed in Asaas | Financial/event architecture specified | Provider-specific adapter, reconciliation and dispute tests |
| Omnichannel support and AI | Strong in Intercom | Customer Channel and Assistant specified | Ticket/SLA, evaluation and quality metrics |
| Agent governance | Strong in Microsoft | AI Gateway and governance specified | Agent inventory, ALM, regression and rollback tests |
| HR/payroll integration | Strong in Factorial | Workforce and Integration Fabric specified | Legal entity mapping and payroll reconciliation |
| Marketplace order events | Strong in VTEX/Mercado Livre | Marketplace and Integration Fabric specified | Event verification and lifecycle mapping |
| Public process exchange | Formal in Tramita/PEN | Government interoperability specified | Institutional authorization and homologation |

This scorecard is intentionally not a numeric vendor ranking. “Specified” means documented in Bortys Blueprint, not implemented or proven.

### 19.11 Priority decisions

**P0**
1. Request-to-cash/service execution lifecycle.
2. Resource-aware booking and waitlist correctness.
3. Payment/split/settlement state machine.
4. Customer support and recovery lifecycle.
5. Tenant/action authorization and audit for all transactional tools.

**P1**
6. Subscription/entitlement and commission calculation.
7. Workforce operational integration and profitability.
8. Marketplace transaction patterns and seller governance.
9. AI agent evaluation and release lifecycle.

**P2**
10. Deep trade-specific features (truck replenishment, equipment service history, advanced routing), vertical domain presets and public-sector protocol adapters, activated only when a validated customer or contract requires them.

**Status:** comparative functional audit completed for the documented workflows above. No claim is made that Bortys currently matches or exceeds these products in production. Next evidence required is executable scenario testing, customer/operator usability studies, connector sandboxes and measured unit economics.


## 20. Strategic Relevance Filter — What Bortys Should Build, Integrate or Defer

### 20.1 Core conclusion

The competitive audit spans markets that Bortys cannot and should not reproduce in full. The relevant competitive opening is the gap between customer-facing discovery/relationship, internal business execution and external systems. Bortys should own the connective lifecycle and integrate mature specialist capabilities where replacement would add cost, regulatory exposure or inferior depth.

### 20.2 Build in shared core

| Capability | Why it matters to Bortys | Required proof |
|---|---|---|
| Customer/commercial lifecycle | Connects discovery, request, quote, commitment and status | End-to-end conversion without duplicate entry |
| Service/operations execution | Turns a sale into assigned, evidenced and completed work | Resource conflicts, multi-visit, costs and exceptions handled |
| Customer channel and retention | Makes the business accessible before, during and after service | Self-service completion, consent and recovery metrics |
| Integration/orchestration | Allows primary, connected and hybrid adoption | Reliable sync, authority mapping and replay/reconciliation |
| Financial/entitlement integrity | Prevents false payment, balance, commission and benefit states | Ledger and provider reconciliation tests |
| Governed intelligence | Reduces operator work without unsafe autonomous authority | Evaluated agent actions, permission tests and rollback |

### 20.3 Integrate or partner instead of rebuilding

- Accounting, tax and statutory fiscal issuance: integrate established providers and official services; Bortys may orchestrate documents and status but must not imply broad fiscal compliance without certification and coverage.
- Payroll, eSocial and statutory HR: integrate specialist systems; Bortys owns operational workforce context and validated input/output reconciliation.
- Payment processing, acquiring, banking and regulated financial rails: use licensed providers and validate Bortys' legal role in each funds flow, especially marketplace split/escrow-like patterns.
- Government identity, signature, protocol and records: institution-led integration with authorization and homologation.
- Clinical records and clinical decisions: preserve specialized clinical systems and professional authority; Bortys can coordinate administrative and customer continuity within lawful scope.
- Mature vertical ERP, WMS, MES, PMS, LMS/SIS and recruiting: connector or vertical extension only when a validated customer case justifies deeper ownership.

### 20.4 Defer until a paying use case proves value

Full general-ledger accounting; statutory payroll engine; universal tax engine; full warehouse/manufacturing execution; advanced fleet optimization; broad ad-tech/marketing automation; full education information system; full clinical record; generic public-sector process replacement; and a universal marketplace launched without local supply/demand density.

These are not declared unimportant. They are excluded from the initial shared-core scope because they require deep domain rules, regulatory obligations, network effects or sustained specialist support.

### 20.5 Decision framework

Evaluate every candidate on cross-segment reuse, frequency/severity of customer pain, revenue/retention impact, defensibility, implementation/support cost and compliance/operational risk. Security, legal authority, source-of-truth clarity and recoverability are mandatory gates, not tradeable score components.

### 20.6 Competitive implication

Bortys should not claim to be a better ERP than an ERP specialist, a better payroll engine than a payroll specialist or a better clinical system than a clinical vendor. Its defensible target is to make those systems work together around a coherent business/customer lifecycle, while providing a capable operational core where customers lack one.

**Conclusion:** the most relevant market opportunities are those that strengthen lifecycle continuity, execution, integration reliability, financial truth and governed automation. Feature breadth without operational depth is not a competitive advantage.
## 21. Modular Business Platforms, Adaptive Onboarding & Multi-Agent Operations

### 21.1 Market interpretation

The opportunity is not simply to offer a large number of add-on screens. Mature business suites already bundle CRM, finance, inventory, HR, commerce, analytics, automation and integrations. The relevant Bortys question is how to make capabilities installable and useful across heterogeneous businesses while preserving operational truth and allowing existing systems to remain authoritative.

Bortys should compete on the combination of:
- reusable modules with explicit domain contracts;
- adaptive ingestion of customer data and existing system connections;
- cross-module event coordination;
- durable orchestration and governed agents;
- native, connected and hybrid adoption;
- measurable time-to-value and operational outcomes.

Module count alone is not differentiation. A catalog with shallow CRUD screens, inconsistent data and unreliable synchronization would increase support cost without creating durable advantage.

### 21.2 Universal modules versus vertical depth

Finance, people/HR, inventory, sales, procurement, assets, teams, materials, contracts, analytics and performance are broadly reusable business capabilities. Their data structures and lifecycle primitives can be shared, but business rules vary by segment, jurisdiction, size and operating model.

Decision:
- Build universal primitives and configurable workflows.
- Use segment presets to accelerate onboarding.
- Add domain extensions when units, lifecycle, regulation or invariants materially differ.
- Integrate specialist statutory accounting, tax, payroll, banking and vertical ERP systems unless a validated case justifies deeper ownership.
- Make source-of-truth authority explicit per entity, field and operation.

This avoids both extremes: one rigid generic model that cannot represent real business operations, and separate vertical products that fragment engineering and customer data.

### 21.3 Adaptive onboarding as a product capability

A file upload or API connection is not, by itself, data onboarding. The valuable workflow includes schema profiling, entity classification, mapping proposals, quality checks, provenance, source authority, human approval, reconciliation and first actionable insight.

Bortys opportunity:
- Reduce manual setup and repetitive data re-entry.
- Identify anomalies and operational gaps immediately after validated ingestion.
- Support progressive adoption without forcing ERP replacement.
- Turn connector setup and mapping into a repeatable product experience.

Risks:
- Incorrect inference of field meaning or units.
- Duplicate identities and records.
- Missing opening balances or historical movements.
- Conflicting source-of-truth systems.
- Sensitive data exposure to AI models.
- Mistaking a successful import for an operationally reconciled migration.

Competitive advantage must be measured by mapping accuracy, time-to-first-insight, manual review effort, reconciliation error and ongoing freshness—not by a marketing claim that every business can be fully understood in a few minutes.

### 21.4 Multi-agent coordination: useful pattern and common failure

The proposed Sales → Inventory → Finance → Analytics → Procurement flow is a strong demonstration of cross-module leverage. It should not be implemented as free-form agents chatting or directly editing each other's data.

Recommended separation:
- Domain modules own authoritative state and deterministic business rules.
- Event Fabric distributes committed facts.
- Durable workflows coordinate multi-step operations and human approvals.
- Agents interpret context, identify anomalies and propose typed actions.
- Permission and policy services authorize each action.
- Reconciliation detects divergence with external systems.

This design makes agent providers replaceable and prevents model latency or outages from blocking deterministic transactions.

### 21.5 Reliability evidence and architecture references

Relevant technical patterns are documented by:
- CloudEvents: standardized event context attributes, including source, type, subject and schema reference; schema evolution must be managed explicitly. https://github.com/cloudevents/spec/blob/main/cloudevents/spec.md
- Amazon EventBridge: event routing, retry policies and dead-letter handling; exhausted retries without a configured failure destination can result in dropped events. https://docs.aws.amazon.com/eventbridge/latest/userguide/eb-event-logs-execution-steps.html ; https://docs.aws.amazon.com/us_en/eventbridge/latest/userguide/eb-custom-bus-retry.html
- Temporal: durable execution preserves workflow progress across worker failures, while activities need retry policies and idempotent effects; design patterns include parallel work, human approval, signals, and Saga compensation. https://docs.temporal.io/durable-execution ; https://docs.temporal.io/design-patterns ; https://docs.temporal.io/best-practices/error-handling

These references validate architectural patterns, not a requirement to adopt those specific vendors or products. Bortys should implement or select components based on license, hosting model, operational burden, cost, portability and fit with its existing runtime.

### 21.6 Pharmacy scenario: cross-module correctness test

A sale of one box of a medicine is a useful test because it crosses inventory, sales, finance and procurement. The correct workflow is more nuanced than decrementing a number:

1. Validate product, price, location, lot/expiry policy and available quantity.
2. Reserve stock atomically where the sales policy requires availability control.
3. Confirm the order and publish committed events.
4. Post exactly one stock movement, preserving lot, expiry and location.
5. Record financial obligations and payment state separately from receipt and settlement.
6. Update analytics from committed, deduplicated events.
7. Evaluate replenishment using reorder threshold, demand, lead time, supplier and budget.
8. Prepare a purchase request; require the configured approval before a binding purchase order.
9. Handle cancellation, return, refund, damaged goods and stock correction as explicit compensating transactions.

If the ERP is authoritative for inventory, Bortys must use a supported reservation/confirmation operation or label its view as pending/stale. A local cached count must never be presented as guaranteed live availability.

### 21.7 Performance model: three execution classes

A single latency target is unsuitable for all capabilities.

- **Critical synchronous:** authorization, price/availability validation, stock reservation, payment authorization and transaction commit.
- **Near-real-time event propagation:** inventory, finance, order status, notifications and operational screens after commit.
- **Asynchronous intelligence:** analytics aggregation, forecasts, anomaly detection, agent recommendations and bulk data profiling.

The AI layer must not sit on the critical path for ordinary transactions. Performance qualification should measure p50/p95/p99 command latency, event lag, import throughput, queue backlog, replay duration, reconciliation error, AI cost per outcome and tenant-level resource use.

Targets should be derived from pilot baselines and workload profiles, not selected as arbitrary marketing numbers.

### 21.8 Failure modes that must be tested

- Duplicate and out-of-order events.
- Worker crash after side effect but before acknowledgment.
- Partial failure across sales, stock and finance.
- External ERP/API outage and stale inventory.
- Concurrent purchase/sale against the final unit.
- Incorrect mapping of units, currencies, dates or product identifiers.
- Bulk import with duplicates and missing opening balances.
- Agent hallucination or unauthorized action proposal.
- AI provider outage while core modules remain operational.
- Module suspension during an in-flight workflow.
- Schema migration while old and new module versions coexist.
- Replay after a correction without duplicating ledger entries.
- Tenant burst load and noisy-neighbor behavior.

### 21.9 Commercial implications and packaging

The modular model can expand account value over time: a customer starts with one capability and adds adjacent modules as operational value becomes visible. However, pricing must avoid charging twice for shared infrastructure already included in the platform plan.

Packaging should distinguish:
- platform subscription and shared Core rights;
- module-specific capabilities and limits;
- premium integrations and synchronization volume;
- Assistant/agent usage and optional AI services;
- users, locations, storage, records and support/SLA;
- enterprise governance and deployment requirements.

A low entry price such as a hypothetical R$99/month for a basic inventory module must be validated against onboarding, connector, support, storage, event volume and gross-margin costs. Price cannot be determined by feature count alone.

### 21.10 Competitive and strategic conclusion

Bortys' strongest potential advantage is not to become a universal replacement for every ERP, HR, finance or vertical system. It is to make modular capabilities, external systems and governed agents operate as one coherent business lifecycle.

The defensible proof points are:
1. A module can be installed and configured without creating a separate product fork.
2. Customer data can be mapped and validated with clear provenance and authority.
3. One committed event can safely update multiple domains.
4. Failures, retries, duplicate events and external outages do not corrupt business state.
5. Agents improve decisions and prepare work without bypassing deterministic controls.
6. Customers can adopt Bortys natively, connected or hybrid.
7. Time-to-value, operating cost, retention and customer outcomes improve measurably.

**Audit decision:** prioritize the shared module contract, adaptive onboarding and Event Fabric, then prove Sales + Inventory + Finance + Procurement as one complete workflow. Expand the catalog only after this architecture is tested under real data, concurrency, failures and customer operations.

**Status:** strategic and technical assessment completed at specification level. This is not evidence that the modules, agent network or performance claims are implemented or production-proven.

## 22. Independent Business Infrastructure & Marketplace Network Effects

### 22.1 Strategic distinction

Bortys should not be designed as a Marketplace that happens to provide business tools. It should provide valuable business-owned commercial infrastructure independently, with Marketplace distribution as an optional network advantage.

This produces two complementary value propositions:

1. **Business-owned infrastructure:** a company uses Bortys Modules, its own branded presence, pages/storefront, domain options, customer channel, customer relationships, campaigns, links/QR codes and operational workflows to serve customers it acquires through any source.
2. **Network distribution:** the company optionally publishes selected business information, offers and availability to Bortys Marketplace to reach consumers searching across participating businesses.

This distinction expands the addressable customer base beyond companies interested in joining a marketplace. It also avoids making the SaaS value proposition dependent on Marketplace scale.

### 22.2 Competitive implications

- Business-management and vertical SaaS products commonly provide websites, booking pages, customer portals, campaigns or direct communication; these capabilities alone are not a defensible differentiator.
- Consumer marketplaces provide discovery and lead/transaction distribution, but may not own or deeply connect the seller's operational lifecycle.
- Bortys' opportunity is to connect business-owned channels and shared Marketplace distribution to the same governed operational foundation: identity, catalog, price policy, availability, customer relationship, quote, booking/order, execution and outcome.
- The advantage is a hypothesis until direct-channel adoption, Marketplace incrementality, retention and unit economics are demonstrated.

### 22.3 Required product capabilities

| Capability | Strategic purpose | Validation evidence |
|---|---|---|
| Business-owned storefront/pages | Let a company acquire and serve customers independently | Direct visitor-to-contact/transaction conversion |
| Customer Channel and relationships | Preserve continuity across acquisition and service | Resolution, repeat use, consent and retention |
| Shareable links and QR codes | Make every business and offer distributable outside Marketplace | Attributed visits and completed journeys |
| Channel-aware catalog and availability | Reuse operational truth across direct and Marketplace channels | Freshness, correctness and source reconciliation |
| Campaign and attribution controls | Distinguish direct, referral, external and Marketplace demand | Incremental conversions and CAC by source |
| Optional Marketplace publication | Add network discovery without forced exclusivity | Incremental qualified demand and seller retention |
| Data portability and permissions | Preserve business/customer control and trust | Export, revocation, access and privacy tests |

### 22.4 Network effects: measure liquidity, not registrations

The relevant unit is not total businesses or accounts. It is useful supply and fulfilled demand for a particular geography, category, service and time window.

Measure:
- supply coverage and genuinely available offers;
- search success and no-result rate;
- search-to-contact and search-to-transaction conversion;
- business response time and fulfillment quality;
- cancellation, no-show, dispute and refund rates;
- repeat use and consumer/business cohort retention;
- incremental customers and revenue attributable to Marketplace;
- acquisition cost, support burden and contribution margin.

Marketplace expansion should follow local/category liquidity. Initial seeding can come from businesses adopting Bortys SaaS, their existing customer bases, direct channels, QR codes and shareable links. The platform must not count a business's pre-existing direct customers as Marketplace-acquired demand.

### 22.5 Channel independence, data ownership and monetization

- Marketplace participation is optional; disabling or withdrawing a listing must not disable a business's own pages, links, customer channel or subscribed modules.
- Businesses control their content, publication, authorized customer communications and export of their business data and relationships, subject to applicable law and customer rights.
- Marketplace receives only the public/authorized data required for discovery and transactions.
- Channel attribution must preserve source distinctions and applicable consent/purpose limitations.
- Plans/modules monetize operational capabilities; optional storefront, domain, campaign, analytics and Marketplace distribution may be packaged separately.
- Lead or transaction fees require demonstrable incremental value and explicit legal, payment and dispute responsibilities.
- Sponsored placement must be labeled and separated from organic relevance; basic discoverability should not become pay-to-win.

### 22.6 Strategic decision

Bortys should operate as **business-owned commercial infrastructure plus an optional shared distribution network**. The same company can use its own site, customer channel, links, campaigns and modules without joining Marketplace, then activate Marketplace distribution when it offers incremental reach. Conversely, Marketplace participation must not require surrendering existing channels, customer relationships or data control.

This is a coherent extension of Business Web Engine, Customer Channel, Customer Relationships, Growth, Booking & Commerce and Consumer Marketplace—not a new standalone CRM, storefront or customer database.

**Status:** competitive and strategic rationale documented. No claim of competitive superiority, network effects or commercial traction is valid until measured in real deployments.
