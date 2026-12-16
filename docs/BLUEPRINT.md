# BORTYS — Blueprint Mestre do Produto
**Versão:** 1.3  
**Data:** 2026-12-11  
**Status:** Documento mestre vigente — direção estratégica e funcional  

> **Dono do status (2026-12-10):** o andamento real (estado, evidências, pendências) vive no [PAINEL_DE_PROGRESSO](PAINEL_DE_PROGRESSO.md) e na [MATRIZ_FECHAMENTO](MATRIZ_FECHAMENTO.md). Os banners de «Progresso» abaixo são **históricos** e não refletem o estado atual.

**Repositório:** `gusborba9-star/Bortys-`

> Este documento define o que a Bortys pretende ser, para quem existe, como deve ser estruturada e quais princípios não podem ser violados durante sua evolução. É uma especificação de direção, não uma afirmação de que funcionalidades já estejam implementadas.
>
> **Diretriz vigente (ADR-0011):** construir e homologar todo o escopo aprovado neste Blueprint e no Roadmap antes dos pilotos externos. A implementação segue dependências e ondas; a ativação por tenant é progressiva e governada pelo Control Center. MVP é marco técnico de integração, não redução do escopo total.
>
> **Diretriz permanente de superioridade funcional (2026-12-16):** cada capacidade é comparada com as melhores soluções maduras do mercado nos oito critérios de [SUPERIORIDADE_FUNCIONAL](SUPERIORIDADE_FUNCIONAL.md) e só é dada como pronta quando o fluxo é funcional, integrado, testado e resolve o problema real; o núcleo segue horizontal e adaptativo, e a profundidade por atividade vem de configuração e regras, sem fragmentar em produtos.

## 1. Definição do produto

A **Bortys** será um ecossistema SaaS modular e multiempresa para operação, gestão, presença digital, relacionamento e crescimento de negócios.

A proposta central é oferecer uma infraestrutura comum que possa ser configurada para diferentes segmentos sem transformar cada segmento em um produto isolado. Cada empresa deverá perceber e operar uma experiência própria, com identidade, módulos, permissões, dados e processos adequados à sua realidade, enquanto a plataforma mantém um núcleo tecnológico compartilhado.

A Bortys não deve ser apenas:
- um ERP genérico;
- um CRM isolado;
- um construtor de sites;
- um marketplace;
- uma rede social empresarial.

Ela conecta essas capacidades por meio de um núcleo operacional e de dados comum.

### Proposta de valor

**Um sistema operacional de negócios configurável que conecta a gestão interna da empresa à experiência de seus clientes e aos seus canais de crescimento.**

## 2. Problema que resolve

Pequenas e médias empresas frequentemente operam com ferramentas fragmentadas: agenda em um sistema, clientes em planilhas, financeiro em outro, presença digital desconectada, atendimento em mensageiros e divulgação sem atribuição confiável.

Essa fragmentação provoca:
- duplicação e inconsistência de dados;
- perda de histórico entre atendimento, venda e execução;
- retrabalho operacional;
- baixa visibilidade de desempenho;
- dependência de múltiplos fornecedores;
- dificuldade para acompanhar clientes após a primeira transação;
- custos e complexidade de integração.

A Bortys deverá reduzir essa fragmentação sem impor a todas as empresas o mesmo fluxo operacional.

## 3. Público e estratégia de mercado

### Segmentos potenciais

- Clínicas e serviços profissionais;
- pet shops e serviços veterinários;
- lavanderias;
- prestadores de serviços e manutenção;
- limpeza, jardinagem e dedetização;
- oficinas e serviços automotivos;
- empresas locais de atendimento, comércio e serviços.

A plataforma será horizontal e deverá atender diferentes atividades e portes. A entrada comercial será gradual, priorizando pequenas e médias empresas e validando o produto com operações diversas. Os pilotos não limitam a arquitetura nem obrigam a escolher segmentos com processos semelhantes.

### Estratégia de construção e entrada recomendada

1. Construir o escopo completo aprovado no Blueprint e no Roadmap, respeitando dependências e critérios de qualidade.
2. Homologar internamente módulos e jornadas à medida que forem concluídos; testes internos não são os pilotos externos.
3. Concluir integração, segurança, observabilidade, recuperação e onboarding do conjunto de capacidades previsto.
4. Iniciar os pilotos externos com 1 a 2 empresas de dois nichos distintos, inicialmente pet shop e assistência técnica/manutenção, conforme ADR-0001.
5. Usar os pilotos para validar usabilidade, confiabilidade, implantação, suporte, uso recorrente, disposição a pagar e correções finais — não para decidir se capacidades já aprovadas serão construídas.
6. Liberar módulos e capacidades comercialmente de forma progressiva, conforme ciclo de vida, direitos, dependências, contratos e evidências.

## 4. Princípios de produto inegociáveis

1. **Configuração antes de customização:** preferir presets, regras, campos configuráveis e módulos a forks por cliente.
2. **Core compartilhado, domínios explícitos:** não transformar todos os processos em tabelas genéricas sem semântica.
3. **Multi-tenancy desde o início:** todo dado empresarial deve ter contexto de tenant e autorização verificável no servidor.
4. **Uma fonte de verdade:** cadastros e transações centrais devem alimentar painel, portal, site e marketplace por projeções controladas.
5. **Privacidade por padrão:** dado privado não pode se tornar público por acidente.
6. **Módulos desacoplados:** ativação, desativação e cobrança não podem exigir duplicar o produto.
7. **Mobile-first operacional:** fluxos de campo e atendimento precisam funcionar em telas pequenas.
8. **Observabilidade e auditoria:** ações críticas devem ser rastreáveis.
9. **Automação com governança:** automações não podem executar ações críticas sem autorização, limites e histórico.
10. **Evolução mensurável:** roadmap guiado por uso, retenção, custo de servir e resultado do cliente.

**Princípios de execução e diferenciação (2026-12-09, sem alterar decisões arquiteturais):** (a) cada capacidade é entregue completa e integrada (Definition of Done em [EXECUTION_GOVERNANCE.md §8](EXECUTION_GOVERNANCE.md)); (b) paridade é o piso e a vantagem operacional mensurável é o objetivo, com evidência ([PARIDADE_COMPETITIVA.md §1A](PARIDADE_COMPETITIVA.md)); (c) uma operação deve alimentar as demais nativamente (venda, serviço, financeiro, estoque, agenda, histórico), sem redigitação; (d) simulação nunca é apresentada como integração real.

### 4.1 Diretriz estratégica permanente (2026-12-11)

> **Princípio central do Bortys:** «O Bortys deve entregar a amplitude de uma plataforma empresarial, a profundidade de soluções especializadas e a inteligência de um ecossistema operacional integrado.»

Esta diretriz orienta **todas as etapas ainda não concluídas** e a evolução futura. O objetivo não é somar módulos nem copiar funcionalidades de concorrentes, e sim entregar:

1. **Paridade competitiva:** as capacidades essenciais das melhores soluções horizontais e verticais.
2. **Profundidade operacional:** funcionalidades completas, que executam o processo real de cada segmento, e não só cadastros e telas.
3. **Integração transversal:** módulos que compartilham dados e executam processos conectados, sem duplicidade nem trabalho manual.
4. **Inteligência operacional:** agentes especializados, automações e sentinelas que identificam eventos, entendem consequências e executam ações autorizadas, pedindo aprovação humana quando necessário (sempre dentro do princípio 9 e do §5.2.1, item 6).
5. **Diferenciação baseada em problemas reais:** recurso próprio quando houver dor operacional mal resolvida pelas soluções atuais, com evidência.
6. **Experiência superior:** menos complexidade de implantação e de uso, sem perder profundidade.

A superioridade não depende de inventar todas as funcionalidades: depende de entregar capacidades competitivas com mais conexão, consistência, profundidade e eficiência.

**Efeito em cada etapa funcional (quando aplicável)** — a etapa só se fecha se contemplar: (i) as funcionalidades completas do domínio; (ii) profundidade comparável às melhores soluções especializadas; (iii) integração com os demais módulos e com o núcleo adaptativo (§17); (iv) automações, agentes e sentinelas que agreguem valor operacional; (v) diferenciais ligados a problemas concretos do mercado; (vi) segurança, isolamento entre organizações, permissões, integridade dos dados e validação dos fluxos reais.

**Exemplo de nível de integração esperado:** numa oficina, o processo não termina no cadastro da ordem de serviço. Conecta agendamento, entrada do veículo, checklist, orçamento, aprovação, ordem, reserva de peças, execução, consumo real, financeiro, comunicação com o cliente, histórico e próxima revisão.

**Regras de aplicação:** (a) cada domínio recebe essas melhorias **na sua própria etapa**; não se acumulam para o final; (b) etapas concluídas **não são reabertas** sem lacuna crítica (defeito reproduzível, risco de segurança/integridade ou requisito fundamental não atendido); (c) a diretriz não amplia, por si, o escopo de nenhuma etapa em curso: o que entra vem de instrução de desenvolvimento explícita; (d) a pesquisa competitiva que alimenta as decisões é conduzida **fora do desenvolvimento** (ChatGPT) e chega como instruções objetivas por domínio e etapa; o material já reunido (`docs/COMPETITIVE_AUDIT.md`, `docs/PARIDADE_COMPETITIVA.md`, `docs/pesquisa-competitiva/`, `docs/onda-3/22` e `23`) permanece como insumo e não é refeito; (e) decisões arquiteturais aprovadas (I-1, I-2, I-3, ADRs) ficam preservadas.

## 5. Os seis pilares do ecossistema

### 5.1 Universal Business Core
Núcleo de gestão e operação:
- empresas, unidades e equipes;
- CRM e cadastro de pessoas/organizações;
- serviços, produtos e catálogo;
- agenda, disponibilidade e reservas;
- propostas, pedidos e ordens de serviço;
- tarefas, etapas e atividades;
- financeiro operacional: contas a receber/pagar, lançamentos e conciliação futura;
- estoque básico e movimentações;
- documentos e anexos;
- relatórios operacionais;
- notificações e automações.

O core não pretende substituir, no início, contabilidade fiscal, folha de pagamento, sistemas bancários ou ERP industrial especializado.

### 5.2 Business Identity Engine
Camada de identidade e configuração por empresa:
- marca, logotipo, cores e tipografia;
- nome público e dados de contato;
- menus e navegação;
- módulos habilitados;
- papéis, permissões e escopos;
- campos e formulários configuráveis;
- dashboards e preferências;
- templates por segmento;
- domínios e subdomínios.

A personalização não pode permitir que um tenant altere a estrutura de segurança ou execute código arbitrário.

### 5.2.1 Baseline de paridade funcional da plataforma

A Bortys não precisa reproduzir a arquitetura, o código ou todos os produtos de Salesforce, Odoo ou Zoho One. **Precisa, porém, entregar capacidade funcional equivalente nas necessidades que se propõe a atender.** Uma interface unificada não compensa uma capacidade operacional ausente.

Antes de declarar a plataforma apta a substituir uma suíte horizontal, o Core deverá oferecer:

1. **Organização e identidade:** tenants, empresas legais, unidades, equipes, usuários, convites, vínculos, papéis, ciclo de vida e desativação segura de acessos.
2. **Administração central:** painel de plataforma, gestão de usuários e permissões, direitos contratados, módulos, dependências, rollout, suspensão, suporte controlado e trilha de auditoria.
3. **Autorização granular:** RBAC combinado com contexto e relações de registro; classificação e proteção de campos; menor privilégio; negação por padrão; autorização aplicada no banco e no servidor, inclusive em APIs, exportações e automações.
4. **Governança e auditoria:** registro rastreável de ações críticas, acesso excepcional, histórico de alterações, retenção, portabilidade, direitos dos titulares e controles de privacidade.
5. **Integração e interoperabilidade:** contratos versionados, APIs autenticadas, OAuth quando aplicável, webhooks, gestão de segredos, limites por tenant, idempotência, retentativas, monitoramento, importação/exportação e conectores.
6. **Automação governada:** eventos, estados, regras, condições, ações, aprovações humanas quando necessárias, execução idempotente, retentativas e histórico auditável.
7. **Configuração e extensibilidade segura:** presets, módulos, campos/formulários configuráveis e extensões tipadas/versionadas, sem permitir código arbitrário nem bypass do isolamento.

**Capacidades enterprise:** SSO/federação de identidade e provisionamento/desprovisionamento automatizado via padrões como SCIM devem ser suportados antes de vender planos que prometam integração corporativa de identidade. Não são bloqueadores para o primeiro produto SMB, mas não podem ser anunciados como disponíveis antes de implementação e homologação.

**Regra de substituição:** quando a Bortys se posicionar como substituta de um concorrente ou sistema de uma categoria, deverá cobrir os fluxos críticos, exceções, controles, relatórios, integrações e requisitos legais relevantes daquela categoria. Lacunas conhecidas devem ser explicitadas; não se declara paridade por possuir um módulo com nome semelhante.

A paridade é avaliada por jornada e resultado verificável, não pela quantidade de menus, tabelas ou funcionalidades listadas. Cada capacidade deve ter critérios de aceite, testes de autorização e integridade, evidência de operação e limites declarados.

### 5.3 Business Web Engine
Presença digital integrada:
- homepage e páginas públicas;
- perfil da empresa;
- catálogo de produtos e serviços;
- formulários de contato e orçamento;
- agendamento ou pedido quando suportado;
- páginas de localização e unidades;
- SEO técnico, metadados e sitemap;
- domínio próprio como recurso de plano superior;
- publicação e despublicação controladas.

Requisito técnico: páginas públicas devem ser indexáveis, com SSR, geração estática ou revalidação. Não depender exclusivamente de renderização client-side para conteúdo essencial.

### 5.4 Consumer Marketplace
Camada de descoberta e contratação:
- busca por serviço, empresa, categoria e localização;
- filtros e ordenação;
- perfis públicos;
- comparação de ofertas;
- solicitação de orçamento;
- reserva, pedido ou contratação;
- acompanhamento de solicitações;
- avaliações verificadas após experiência elegível;
- destaque patrocinado claramente identificado.

O marketplace só deverá ser lançado quando houver densidade de oferta e demanda em áreas/categorias específicas. Não presumir efeito de rede automático.

### 5.5 Growth & Intelligence Engine
Ferramentas de crescimento e inteligência:
- campanhas e cupons;
- origem e atribuição de leads;
- funil comercial;
- conversão e recorrência;
- indicadores operacionais;
- segmentação de clientes;
- relatórios por unidade, equipe e serviço;
- alertas de anomalias operacionais;
- recomendações assistivas com explicabilidade e aprovação humana.

IA não deve tomar decisões clínicas, financeiras ou outras decisões de alto impacto de forma autônoma.

### 5.6 Customer Engagement Engine
Relacionamento contínuo entre empresa e consumidor:
- consumidor segue empresas;
- empresa publica atualizações e comunicados;
- área do consumidor com empresas acompanhadas;
- histórico de interações e solicitações;
- campanhas segmentadas com consentimento apropriado;
- preferências de notificação;
- lembretes operacionais;
- status de relacionamento comercial.

**Seguir uma empresa não significa ser cliente. Ser cliente não significa aceitar marketing.** São relações e permissões distintas.

Não construir inicialmente uma rede social genérica: feed cronológico, publicações institucionais e interações transacionais são suficientes para validar o módulo.

## 6. Modelo de usuários, organizações e relações

Entidades conceituais principais:
- Account/User: identidade de autenticação;
- Tenant/Organization: empresa cliente da Bortys;
- Location/Unit: unidade operacional;
- Membership: vínculo de usuário com tenant;
- Role/Permission: autorização;
- Customer/Contact: pessoa ou organização atendida;
- CustomerRelationship: estado comercial e histórico;
- Follow: relação voluntária de acompanhamento público;
- Consent: finalidade, escopo, versão, data e revogação;
- Staff/Professional: colaborador e perfil operacional;
- CatalogItem: serviço ou produto;
- Availability/Appointment: disponibilidade e agendamento;
- Lead/Quote/Order/WorkOrder: ciclo comercial e execução;
- Payment/FinancialEntry: registro financeiro operacional;
- InventoryItem/Movement: estoque;
- Publication/Campaign: conteúdo e comunicação;
- Notification/Delivery: notificações;
- Subscription/Entitlement/Usage: planos, direitos e consumo;
- AuditEvent: trilha de auditoria;
- Integration/Connector/SyncRun: integrações e sincronizações.

Estados comerciais recomendados: ativo, em acompanhamento, inativo e encerrado. Estados de follow, consentimento e notificações devem ser independentes.

## 7. Arquitetura de informação e multi-tenancy

### 7.1 Modelo inicial recomendado

Começar com aplicação modular e banco relacional compartilhado, com isolamento por tenant rigoroso. Não iniciar com microserviços distribuídos sem necessidade comprovada.

Requisitos:
- `tenant_id` obrigatório em toda entidade pertencente a uma empresa;
- chaves estrangeiras e constraints que impeçam relações entre tenants;
- políticas de Row Level Security (RLS) como defesa em profundidade;
- autorização no servidor para cada operação;
- testes automatizados negativos de isolamento;
- contexto de tenant derivado de sessão/membership validada, nunca confiado apenas em parâmetro do cliente;
- trilha de auditoria para operações sensíveis;
- segregação de arquivos por tenant e políticas de acesso;
- rate limits e quotas por tenant;
- backups e testes de restauração.

Banco dedicado, chaves dedicadas ou infraestrutura isolada podem ser opções Enterprise no futuro.

### 7.2 Modularidade

Separar o domínio em módulos lógicos com contratos claros. A modularidade inicial pode existir dentro de um monólito modular. Cada módulo deve declarar:
- entidades e migrações próprias;
- permissões;
- eventos emitidos/consumidos;
- dependências;
- limites de plano;
- configurações;
- métricas;
- comportamento ao desativar.

### 7.3 Eventos e consistência

Usar eventos de domínio para desacoplar processos, com transactional outbox quando eventos precisarem ser publicados de forma confiável. Operações assíncronas devem ser idempotentes, retentáveis e observáveis.

## 8. Integração e conectividade

Planejar uma camada de integração versionada:
- API Connector: API, OAuth, webhooks;
- Database Connector: leitura autorizada e limitada;
- File Connector: CSV, XLSX, XML, JSON e documentos;
- Unified API Layer: contratos internos padronizados para integrar categorias de SaaS, preservando diferenças e limitações de cada fornecedor;
- Native Connector Registry: catálogo, versões, capacidades, compatibilidade e ciclo de vida dos conectores;
- Local Connector Agent: agente instalável para sistemas e bancos locais;
- Connector Registry;
- autenticação e gestão de segredos;
- descoberta de capacidades;
- ingestão, mapeamento e validação;
- qualidade, proveniência e linhagem;
- orquestração e sincronização;
- logs, métricas, alertas e rollback.

**A Bortys poderá ser o sistema principal da empresa ou coexistir com sistemas externos.** No modo principal, seus módulos nativos mantêm os cadastros, processos e transações centrais; integrações são opcionais e adicionadas conforme a necessidade. No modo conectado, a Bortys integra sistemas já existentes, definindo explicitamente qual sistema é fonte de verdade para cada entidade e fluxo. Também será possível operar em modelo híbrido, no qual alguns domínios são nativos e outros permanecem em sistemas externos.

A arquitetura híbrida de conectividade terá dois caminhos complementares:

1. **SaaS/cloud:** APIs nativas, APIs unificadas quando fizerem sentido, OAuth, webhooks e adaptadores individuais.
2. **Sistemas locais/legados:** Local Connector Agent, CDC quando suportado pelo banco, além de polling incremental, arquivos ou adaptadores especializados quando CDC não for viável.

Todos os caminhos convergem para uma camada de ingestão, mapeamento, validação, normalização, eventos, sincronização e governança. A normalização não deve apagar campos, semântica ou capacidades específicas do fornecedor.

### 8.1 Bortys como sistema principal, conectado ou híbrido

- **Modo principal:** a empresa adota a Bortys para gerir seus processos e dados operacionais; não precisa possuir outro ERP/CRM para começar.
- **Modo conectado:** a empresa mantém seu sistema atual e conecta os domínios necessários à Bortys.
- **Modo híbrido:** a Bortys é fonte de verdade para alguns domínios e consome ou sincroniza outros de sistemas externos.

A fonte de verdade deve ser definida por entidade e, quando necessário, por campo ou operação. Evitar sincronização bidirecional indiscriminada. Toda integração precisa definir direção, propriedade dos dados, resolução de conflitos, frequência, política de exclusão, idempotência e tratamento de falhas.

**A Bortys também poderá funcionar como camada complementar de operação e orquestração sobre ERPs, CRMs e sistemas verticais já adotados.** Nesse modo, não será apenas um espelho de dados ou painel agregado. Poderá acrescentar capacidades que atravessam sistemas, desde que autorizadas:

- monitorar eventos e divergências entre sistemas;
- reconciliar cadastros, pedidos, estoque, agenda, financeiro e estados de atendimento;
- coordenar fluxos que cruzam mais de um fornecedor;
- criar filas de exceção, tarefas, aprovações, alertas, prazos e responsáveis;
- oferecer visão operacional consolidada e histórico de ponta a ponta;
- manter evidência de origem, linhagem, estado de sincronização e resultado de cada operação.

A camada complementar não presume permissão de escrita. Cada conector declara capacidades reais: leitura, criação, atualização, cancelamento, webhook, consulta incremental e limites. Quando o fornecedor só permite leitura, a Bortys não simula uma alteração externa; registra a necessidade de ação, mantém o estado como pendente e orienta o operador pelo fluxo autorizado. Escritas externas exigem autorização, idempotência, auditoria, tratamento de conflito e confirmação do resultado.

A Bortys não deve criar uma segunda fonte de verdade silenciosa. Pode manter projeções, referências e estado de orquestração próprios, mas precisa identificar claramente qual sistema governa cada dado e qual ação foi efetivamente confirmada nele.

### 8.2 APIs unificadas e conectores

APIs unificadas podem abstrair fornecedores de uma mesma categoria, como CRM, comércio eletrônico ou pagamentos, mas não garantem cobertura funcional idêntica. O Bortys Connect deverá expor capacidades suportadas, limitações e diferenças do fornecedor. Adaptadores específicos continuam necessários quando houver recursos exclusivos ou cobertura insuficiente.

### 8.3 Agente local e CDC

O agente local deverá operar com comunicação outbound, conexão criptografada, autenticação forte do dispositivo, credenciais protegidas, escopo mínimo de leitura/escrita, buffer local, checkpoints, reprocessamento, idempotência, atualização assinada, revogação remota e telemetria. CDC será utilizado somente quando o banco e sua configuração oferecerem suporte seguro e confiável. A primeira implementação deve priorizar leitura; escrita em legado exige adaptadores, validação, autorização e proteção contra loops e corrupção.

Quando CDC não estiver disponível, usar alternativas ordenadas por confiabilidade: API, webhook, polling incremental, exportação de arquivos ou adaptador local específico. RPA deve ser último recurso, não fundamento da arquitetura.

### 8.4 Open-source e propriedade arquitetural

A Bortys deverá avaliar e incorporar componentes open-source maduros quando reduzirem custo, risco e tempo de desenvolvimento. A interface, experiência de configuração, modelo de permissões, governança multi-tenant, registry, contratos internos e experiência do Bortys Connect permanecem sob controle da Bortys. Cada dependência exige avaliação de licença, segurança, manutenção, custo de operação, dependência de serviços proprietários e possibilidade de substituição. Evitar acoplamento irreversível a um único motor externo.

### 8.5 Bortys Connect como produto modular

O Connect será uma capacidade nativa da plataforma e poderá, futuramente, ser comercializado como módulo independente. Essa possibilidade não deve desviar a prioridade inicial de entregar a plataforma Bortys como sistema principal para PMEs.

## 9. Segurança, privacidade e conformidade

A Bortys deverá ser concebida considerando LGPD, minimização de dados e privacidade por padrão.

Controles mínimos:
- inventário e classificação de dados;
- base legal e finalidade documentadas;
- consentimento quando aplicável, com histórico e revogação;
- retenção e descarte;
- exportação e atendimento a direitos do titular;
- criptografia em trânsito e em repouso conforme infraestrutura;
- gestão de segredos fora do repositório;
- MFA para perfis privilegiados;
- RBAC com escopo por unidade e recurso;
- auditoria de acesso e alteração;
- prevenção de exposição entre tenants;
- política de incidentes e resposta;
- revisão de dependências e vulnerabilidades.

Dados de saúde são sensíveis e exigem controles adicionais. O primeiro produto não deve assumir que está apto a tratar prontuários ou tomar decisões clínicas. Qualquer vertical regulada exige análise específica antes da implementação.

## 10. Experiência e interfaces

Superfícies principais:
1. **Bortys Control Center:** administração da plataforma, tenants, planos, direitos, suporte, integridade e auditoria.
2. **Painel da empresa:** gestão diária, indicadores, equipe e configurações.
3. **Área do colaborador:** agenda, tarefas, atendimentos e execução.
4. **Portal do cliente:** solicitações, reservas, pedidos, documentos e relacionamento.
5. **Site público da empresa:** descoberta, catálogo e conversão.
6. **Marketplace Bortys:** descoberta e contratação entre consumidores e empresas.

Princípios UX:
- onboarding progressivo;
- dashboards por função, não uma tela universal congestionada;
- ações frequentes acessíveis em poucos passos;
- estados vazios com próxima ação clara;
- acessibilidade e responsividade;
- linguagem consistente;
- busca global contextual;
- histórico e rastreabilidade.

## 11. Planos, direitos e monetização

Modelo comercial a validar:
- assinatura base por empresa;
- limites por usuários, unidades e volume;
- módulos premium;
- add-ons de integração, analytics, comunicação e automação;
- consumo variável para IA, mensagens, armazenamento e serviços externos;
- domínio próprio e presença digital avançada;
- marketplace: destaques e, quando houver intermediação real, comissão transparente;
- Enterprise com SLA, governança e isolamento opcional.

Princípios:
- não cobrar extra por funcionalidades básicas esperadas;
- plano deve refletir valor e custo de servir;
- direitos são aplicados no backend, não apenas ocultando botões;
- excedentes devem ser transparentes;
- não cobrar comissão sobre transações que a Bortys não intermediou/processou.

Os mecanismos de monetização, planos, direitos, módulos, add-ons, créditos e billing são especificados nas seções 11, 25, 29 e 44. Os valores comerciais, preços e franquias concretos são mantidos no documento privado `bortys-valores-comerciais-privado.md`, fora do GitHub por decisão do responsável. Não copiar esses valores para este repositório. Qualquer hipótese técnica no Blueprint não substitui a tabela comercial privada nem autoriza cobrança sem homologação.

## 12. Escopo completo e marco técnico do MVP

O escopo de produto a construir é o conjunto aprovado neste Blueprint e detalhado no Roadmap, incluindo os seis pilares, motores compartilhados, experiências Solo/Business, módulos operacionais, presença digital, relacionamento, Assistant, Connect, analytics, marketplace, Enterprise e capacidades de ecossistema previstas.

**Todo o escopo aprovado deve estar implementado, integrado, testado, revisado em segurança e homologado antes dos pilotos externos.** A decisão de construir integralmente não significa ativar tudo para todos: cada módulo segue o ciclo de vida da seção 44.4 e só é habilitado por tenant quando estiver liberado, contratado, autorizado e compatível com suas dependências.

### MVP como marco técnico

O fluxo operacional de ponta a ponta — captação → cliente/solicitação → orçamento → aceite → agenda/ordem → execução → recebimento/custos → visão de resultado e pós-serviço — é um marco de integração e qualidade dentro da construção. Ele comprova que os motores centrais trabalham juntos, mas não substitui o restante do escopo aprovado nem autoriza iniciar os pilotos externos.

### Fora do escopo de produto da Bortys

Continuam fora apenas domínios que o Blueprint define como especialidades externas ou que não devem ser construídos como capacidades próprias, como escrituração contábil/fiscal, folha de pagamento e processamento/adquirência financeira especializada quando for superior integrar fornecedor. Essa fronteira não elimina a integração governada com tais serviços.

### Regra de entrega

Prioridades P0/P1/P2 e ondas definem dependências e sequência de construção, não exclusão ou adiamento de capacidades aprovadas para depois dos pilotos. Capacidades de terceiros dependem de credenciais, contratos, certificação e autorização; seu status deve ser explícito e nunca simulado como homologado.

## 13. Métricas de sucesso

### Ativação
- tempo até completar onboarding;
- tempo até cadastrar primeiro cliente e serviço;
- tempo até concluir primeiro fluxo real;
- percentual de tenants que alcançam o primeiro valor.

### Uso e retenção
- empresas ativas semanais/mensais;
- usuários ativos por empresa;
- fluxos concluídos por tenant;
- retenção de tenants em 30/90 dias;
- uso de módulos;
- churn de empresas e receita.

### Resultado para o cliente
- redução de tempo administrativo;
- leads respondidos dentro do SLA;
- taxa de conversão de orçamento;
- comparecimento e conclusão de serviços;
- recompra/recorrência;
- redução de faltas e retrabalho.

### Economia da plataforma
- MRR/ARR;
- CAC e payback;
- margem bruta;
- custo de infraestrutura por tenant ativo;
- custo de mensagens e IA por cliente;
- suporte por tenant;
- expansão de receita por módulos.

## 14. Decisões em aberto

As seguintes decisões exigem evidência antes de serem congeladas:
- identificação e adesão das 1–2 empresas-piloto nos dois nichos definidos;
- hipótese final de preços, franquias e empacotamento;
- escolha de fornecedores de pagamentos, comunicação e integrações conforme requisitos e contratos;
- necessidade de app nativo versus PWA, quando a experiência responsiva não atender requisito comprovado;
- política de retenção e níveis de suporte;
- requisitos específicos para segmentos regulados;
- termos, credenciais, certificações e autorizações de terceiros.

## 15. Critério de qualidade e Definition of Done

Uma funcionalidade só será considerada concluída quando:
- requisitos e regras de negócio estiverem documentados;
- autorização e isolamento multi-tenant estiverem testados;
- fluxos principais e erros estiverem cobertos;
- validação de dados e idempotência forem adequadas;
- logs e métricas essenciais existirem;
- acessibilidade e responsividade forem verificadas;
- documentação estiver atualizada;
- migrações e rollback estiverem considerados;
- testes automatizados passarem;
- não houver segredos no código ou histórico;
- (quando aplicável, §4.1) profundidade operacional do domínio, integração com os demais módulos e o núcleo adaptativo, e automações/sentinelas que agreguem valor, com validação do fluxo real de ponta a ponta.

## 16. Governança deste blueprint

Este é o documento mestre de direção. Alterações estruturais devem ser registradas em decisões arquiteturais (ADRs), com contexto, opções, decisão, consequências e data.

A diretriz estratégica do §4.1 é permanente; só muda por decisão registrada. O roadmap detalha sequência e critérios de passagem. Nenhuma fase deve ser considerada concluída apenas por telas ou código produzido: exige integração funcional, testes e validação com usuários reais.

---
**Próxima revisão:** após consolidação da implementação do escopo completo e antes dos pilotos externos.


## 17. Princípio estrutural: plataforma horizontal e adaptativa

Esta seção complementa e prevalece sobre qualquer interpretação de que a Bortys deva ser arquitetada para apenas um conjunto pequeno de segmentos.

### 17.1 Ambição arquitetural

A Bortys será concebida como uma plataforma horizontal, multiatividade e adaptativa. Seu core não será verticalizado para um grupo fixo de nichos. A arquitetura deverá permitir que empresas de diferentes portes, segmentos e modelos operacionais configurem a plataforma para sua realidade.

A ambição é suportar, entre outros:
- comércio e varejo;
- clínicas e serviços profissionais;
- pet shops e serviços veterinários;
- lavanderias;
- alimentação e delivery;
- manutenção, assistência técnica e oficinas;
- limpeza, jardinagem, dedetização e serviços de campo;
- consultores, profissionais independentes e autônomos.

Essa lista é ilustrativa, não uma lista fechada de segmentos suportados.

### 17.2 Core universal, não modelo de negócio universal

Universalidade não significa presumir que todos os negócios funcionam da mesma maneira. Significa oferecer primitivas e capacidades comuns que possam ser compostas em diferentes operações.

O core deve fornecer capacidades como:
- pessoas, organizações e relacionamentos;
- catálogo de produtos e serviços;
- recursos, equipes e permissões;
- agenda, disponibilidade e reservas;
- solicitações, oportunidades, propostas e vendas;
- pedidos, tarefas, processos e ordens de serviço;
- pagamentos e registros financeiros operacionais;
- estoque, ativos e movimentações;
- documentos, formulários e anexos;
- comunicação, notificações e automações;
- relatórios, indicadores e auditoria.

Nem toda empresa usará todas as capacidades. A composição deve ser configurável e orientada por módulos.

### 17.3 Adaptabilidade em camadas

A adaptação deve ocorrer por camadas, evitando tanto a rigidez vertical quanto um sistema genérico sem semântica:

1. **Core compartilhado:** identidade, tenants, usuários, permissões, clientes, catálogo, atividades, arquivos, notificações, auditoria e direitos de uso.
2. **Capacidades de negócio:** agenda, vendas, pedidos, execução, estoque, financeiro, equipe, documentos, comunicação e analytics.
3. **Modelos de processo configuráveis:** estados, etapas, formulários, campos, regras, automações, responsáveis e SLAs.
4. **Presets por atividade:** configurações iniciais para pet shop, clínica, lavanderia, varejo, autônomo e outros; presets aceleram o onboarding, mas não criam produtos separados.
5. **Extensões de domínio:** estruturas específicas quando a semântica, rastreabilidade ou regulação exigir dados e regras próprios.
6. **Experiência e identidade:** interface, navegação, nomenclatura, dashboards, módulos e identidade visual por empresa.

### 17.4 Limites necessários

A Bortys deve buscar amplitude sem prometer que qualquer operação especializada será atendida apenas com configuração.

Quando um domínio exigir invariantes próprios — por exemplo, rastreabilidade de peças em lavanderias, controle clínico e proteção de dados sensíveis, cadeia de custódia, fiscalidade ou logística complexa — deverá existir uma extensão de domínio bem delimitada, integrada ao core por contratos estáveis.

A extensão não deve contaminar o núcleo comum nem criar um fork do produto por cliente.

### 17.5 Princípio de produto

**Projetar para amplitude desde o início; validar a profundidade por etapas.**

A seleção de empresas-piloto é um mecanismo de teste da adaptabilidade do core, não uma restrição de mercado ou arquitetura. Os pilotos devem ser escolhidos para desafiar o modelo com operações diferentes e revelar lacunas estruturais.

### 17.6 Teste de universalidade

Antes de considerar o core suficientemente adaptativo, demonstrar que diferentes tipos de empresa conseguem configurar e operar seus fluxos sem:
- criar uma versão separada da aplicação;
- duplicar entidades centrais;
- introduzir exceções específicas no core para cada cliente;
- depender de alterações manuais no código para operações comuns;
- comprometer isolamento, segurança ou consistência de dados.

A validação deve medir o que é resolvido por configuração, o que exige extensão e o custo de manutenção de cada extensão.


## 18. Modelo de adoção: sistema principal, conectado ou híbrido

A Bortys não é apenas uma camada de integração sobre softwares de terceiros. Ela própria deve oferecer os módulos necessários para uma empresa operar sua gestão e seus processos, podendo ser adotada como sistema principal. A conectividade amplia a adoção, mas não é pré-requisito para o funcionamento do core.

Os três modelos de adoção são:
- **Bortys como sistema principal:** a empresa utiliza os módulos nativos para gerir clientes, catálogo, agenda, vendas, pedidos, execução, equipe, estoque e demais capacidades contratadas.
- **Bortys conectada:** a empresa mantém sistemas externos como sistemas principais e integra à Bortys os dados e processos necessários.
- **Bortys híbrida:** a empresa utiliza a Bortys como fonte de verdade para alguns domínios e mantém sistemas externos para outros.

A arquitetura deve permitir transição gradual entre esses modelos sem exigir migração total no primeiro dia.

### Regras de integridade para coexistência
- Definir fonte de verdade por entidade/domínio e direção de sincronização.
- Evitar escrita bidirecional por padrão.
- Definir resolução de conflitos, idempotência, ordenação e tratamento de exclusões.
- Preservar dados originais, identificadores externos e proveniência.
- Manter histórico de sincronização, erros e reprocessamentos.
- Permitir desligar/revogar uma integração sem corromper os dados nativos.
- Não tornar o funcionamento do core dependente da disponibilidade de sistemas externos.

## 19. Interface universal e personalização white label

A Bortys terá uma interface proprietária e universal. Estrutura de navegação, módulos, ferramentas, componentes, telas e subtelas serão comuns à plataforma. A personalização por empresa altera a identidade e a configuração da experiência, não cria uma aplicação independente.

A empresa poderá personalizar, conforme plano e permissões:
- nome público, logotipo, cores, tipografia e elementos visuais;
- textos, descrições, imagens e nomenclaturas exibidas;
- páginas de divulgação e presença institucional;
- páginas de produtos e serviços;
- landing pages e formulários de captação;
- chamadas para ação, destinos dos leads e automações posteriores;
- portal do cliente, domínio e elementos de marca.

A interface administrativa mantém padrões de usabilidade e componentes compartilhados. A configuração operacional adapta campos, rótulos, processos, regras, indicadores e presets ao contexto da atividade. Módulos podem ser habilitados por plano, função e necessidade; não é necessário exibir todas as ferramentas simultaneamente a todos os usuários.

O editor white label deverá ser visual e controlado por componentes, responsividade, acessibilidade e regras de publicação. Não deve permitir código arbitrário nem alterações que comprometam segurança, desempenho ou integridade.

## 20. Estratégia de mercado e porte

A prioridade de validação e entrada comercial é atender pequenas e médias empresas, com onboarding simples, implantação de baixo atrito, preço acessível e valor operacional claro. Isso não limita a arquitetura.

A fundação deverá preservar evolução para organizações maiores, mas recursos Enterprise complexos — como SSO avançado, segregação dedicada, governança multinível, SLA customizado e recuperação de desastre ampliada — serão implementados conforme demanda e viabilidade comercial. Não antecipar complexidade corporativa sem evidência.

**Princípio:** produto e arquitetura preparados para crescer; implantação e estratégia comercial compatíveis com o estágio atual.


## 21. Bortys Workforce — estrutura organizacional e acessos profissionais

A Bortys deverá suportar organizações que contratam a plataforma e distribuem acessos individuais a profissionais, colaboradores e equipes. Essa capacidade é transversal e não exclusiva da saúde.

### Modelo organizacional
- **Organization/Tenant:** conta institucional contratante e responsável pela configuração da organização na plataforma.
- **OrganizationUnit:** unidade, filial, departamento ou equipe.
- **ProfessionalAccount:** identidade individual e perfil profissional/operacional.
- **Membership:** vínculo entre uma identidade e uma organização, com função, escopo, estado e período de validade.
- **Role/Permission/AccessPolicy:** permissões por módulo, recurso, ação, unidade e contexto.
- **CustomerRelationship:** vínculo entre cliente e organização e, quando aplicável, entre cliente e profissional.
- **Entitlement/Seat/Usage:** direitos contratados, franquias, acessos adicionais e consumo.

### Administração institucional
A conta principal poderá:
- convidar, ativar, suspender e desligar usuários;
- atribuir profissionais a unidades, departamentos e equipes;
- configurar funções, módulos, limites e permissões;
- estabelecer franquias de acessos e adquirir acessos adicionais;
- acompanhar indicadores administrativos e operacionais compatíveis com sua função;
- administrar convites e relacionamentos institucionais.

A contratação institucional não concede, por si só, acesso irrestrito a todo conteúdo privado ou sensível dos profissionais e clientes. A visibilidade administrativa deve ser definida por finalidade, função, base legal e política de acesso.

### Ambientes profissionais
Cada profissional terá uma experiência de trabalho individual, dentro da identidade e estrutura da organização, com acesso aos clientes, agenda, tarefas, atendimentos, documentos, interações e ferramentas autorizadas. A interface será a mesma plataforma Bortys, adaptada por função e permissões, e não uma aplicação independente por profissional.

Uma identidade profissional poderá manter vínculos com mais de uma organização. Cada vínculo terá contexto, permissões e dados segregados. A identidade única não concede compartilhamento automático de dados entre organizações.

### Regras de ciclo de vida
Convites, ativação, suspensão, revogação, substituição e desligamento devem preservar trilhas de auditoria, integridade dos registros e continuidade operacional. A saída de um profissional não pode apagar registros institucionais legítimos nem transferir automaticamente dados privados sem regra e autorização aplicáveis.

## 22. Bortys Relationships — rede bilateral de relacionamento

A Bortys deverá permitir que organizações e profissionais convidem seus clientes, pacientes, tutores ou consumidores para uma conta pessoal gratuita, criando vínculos digitais explícitos e contextualizados.

### Jornada de vínculo
1. O profissional ou organização seleciona um cliente já cadastrado ou inicia um convite.
2. A Bortys gera link ou QR Code individual, com token seguro, validade configurável, uso controlado e possibilidade de revogação.
3. A pessoa abre o convite, autentica-se ou cria uma conta pessoal e confirma o vínculo.
4. O sistema estabelece a relação com a organização e, quando aplicável, com o profissional específico.
5. A pessoa passa a acessar uma área pessoal com informações, documentos, solicitações, comunicações e funcionalidades disponibilizadas.
6. Mensagens e solicitações ficam vinculadas ao relacionamento e ao contexto correspondente.
7. O profissional recebe uma notificação contextual e, após autorização, pode abrir diretamente o cliente, atendimento ou solicitação relacionada.

### Conta pessoal e relacionamentos múltiplos
- Uma pessoa deve poder utilizar uma única identidade Bortys para se relacionar com diferentes profissionais e organizações.
- Cada relacionamento mantém contexto, histórico, permissões e finalidade próprios.
- Um cliente pode estar vinculado a vários profissionais da mesma organização ou de organizações distintas.
- O vínculo com um profissional não concede acesso aos dados de outros profissionais.
- Dados e mensagens de uma organização não são compartilhados automaticamente com outra.
- Seguir uma empresa, ser cliente, aceitar acompanhamento e aceitar marketing são estados e permissões distintos.

### Área do cliente
Conforme os recursos habilitados, a pessoa poderá:
- visualizar profissionais e organizações com os quais possui vínculo;
- consultar orientações, documentos, pedidos, serviços e informações disponibilizadas;
- enviar mensagens e solicitações contextualizadas;
- informar dificuldades, ocorrências, dúvidas ou necessidade de contato;
- acompanhar status, retornos, tarefas e agendamentos;
- controlar preferências de comunicação e encerrar vínculos conforme regras aplicáveis.

### Área profissional
O profissional poderá:
- visualizar sua carteira de clientes vinculados;
- consultar histórico e contexto autorizado;
- receber solicitações e alertas;
- registrar atendimentos, orientações e ações;
- organizar retornos e acompanhamentos;
- criar tarefas e planos de acompanhamento;
- acompanhar pendências e indicadores compatíveis com sua função.

### Privacidade e governança
- O convite não substitui autenticação, verificação de identidade ou autorização quando necessárias.
- O vínculo não equivale a consentimento universal nem concede acesso irrestrito a todos os dados.
- Registrar finalidade, escopo, base legal, versão de termos/consentimentos quando aplicável, data, origem e revogação.
- Implementar autorização server-side, isolamento multi-tenant, auditoria de leitura e alteração e controles por relacionamento.
- Dados sensíveis exigem classificação e políticas adicionais.
- A conta institucional somente poderá visualizar conteúdo individual quando houver finalidade, atribuição, base legal e permissão adequadas.
- O cliente deve conseguir entender com quem está vinculado e quais informações são compartilhadas.
- Mensagens e interações devem ter política de retenção, exportação e encerramento de vínculo.

### Aquisição orgânica e distribuição
Convites enviados por profissionais e organizações podem funcionar como canal de aquisição orgânica de contas pessoais. A conta pessoal básica e o recebimento de convites devem ser gratuitos para reduzir barreiras. A aquisição não autoriza marketing indiscriminado, compartilhamento comercial de dados ou contato sem base legal e preferência adequada. Medir convites enviados, aceitação, ativação e uso recorrente, sem tratar cadastros convidados como clientes pagantes.

## 23. Continuidade de acompanhamento e coordenação de jornadas

A Bortys deverá suportar jornadas que continuam após uma venda, atendimento, consulta, serviço ou participação em programa. O objetivo é organizar comunicação, pendências, retornos e ações de acompanhamento, não substituir a decisão profissional.

Capacidades:
- planos e ciclos de acompanhamento configuráveis;
- tarefas, lembretes e retornos;
- check-ins e formulários de acompanhamento;
- comunicação contextual entre cliente e profissional;
- alertas operacionais por ausência, atraso, solicitação ou evento;
- filas de trabalho para profissionais e equipes;
- registro de intervenções e desfechos;
- indicadores de adesão, continuidade, resposta e abandono, com definições transparentes.

Alertas devem indicar fatos operacionais observáveis e não inferir diagnóstico ou risco clínico sem validação apropriada. Em áreas reguladas, decisões e recomendações clínicas permanecem sob responsabilidade dos profissionais habilitados.

## 24. Possibilidade futura de atuação no setor público

A arquitetura horizontal da Bortys poderá, futuramente, atender órgãos e serviços públicos, inclusive unidades de saúde e programas de acompanhamento, sem criar um fork do produto. Essa possibilidade é uma direção estratégica futura, não uma afirmação de prontidão regulatória, clínica, contratual ou de interoperabilidade.

### Caso de uso ilustrativo: continuidade de programas de saúde
Uma UBS ou instituição pública poderá organizar participantes vinculados a programas como cessação do tabagismo, diabetes, hipertensão, saúde mental, nutrição e acompanhamento de grupos. Após o atendimento inicial, a pessoa poderá ser convidada a utilizar sua conta pessoal Bortys para receber informações, registrar solicitações e manter contato com a equipe autorizada.

A equipe poderá visualizar pendências operacionais, ausências, pedidos de contato e necessidade de retorno, avaliar o contexto e decidir a intervenção adequada. A Bortys não substitui prontuário oficial, protocolos do SUS, sistemas nacionais, regulação, decisão clínica ou responsabilidade profissional.

**Trilha futura — módulo clínico (decisão do produto, 2026-12-03):** em clínicas, quando o paciente relata algo no acompanhamento, o profissional abre o prontuário do paciente pela Bortys e ele mesmo registra a conduta e prescreve. A IA nunca prescreve nem classifica clinicamente. Só começa depois de parecer jurídico e regulatório (CFM, SBIS-CFM, assinatura ICP-Brasil, Lei 13.787/2018, LGPD), com permissão própria, acesso ao prontuário registrado em auditoria e guarda definida. A base operacional (tarefa, desfecho, plano de acompanhamento) já existe na fatia 12.

### Requisitos adicionais antes de qualquer implantação pública ou de saúde
- análise jurídica, regulatória, de contratação pública e de proteção de dados;
- definição formal de controlador, operador, suboperadores e responsabilidades;
- avaliação de impacto à proteção de dados quando aplicável;
- controles reforçados de identidade, acesso, auditoria, retenção e resposta a incidentes;
- acessibilidade, inclusão digital e alternativas para cidadãos sem smartphone ou conectividade;
- interoperabilidade com padrões e sistemas oficiais aplicáveis, mediante autorização e contratos;
- exportação, portabilidade, continuidade de serviço e plano de saída do fornecedor;
- disponibilidade, recuperação, suporte, SLA e evidências de segurança;
- governança clínica e validação por profissionais e gestores públicos;
- separação entre comunicação operacional, informação clínica e mensagens de saúde pública.

Não presumir que um órgão público possa contratar a Bortys diretamente ou que uma integração seja permitida apenas por existir API. Cada implantação depende de requisitos legais, técnicos, administrativos e de contratação específicos.

## 25. Princípios de monetização de acessos e relacionamentos

- A organização contrata uma franquia de acessos profissionais por plano.
- Acessos profissionais adicionais podem ser cobrados individualmente ou por faixas.
- Planos superiores podem incluir maior franquia, hierarquia, unidades, governança e analytics.
- Perfis de acesso limitado podem ter uma categoria de preço própria, desde que seus limites sejam claros.
- Contas pessoais de clientes/pacientes/tutores devem ser gratuitas para aceitar convites e utilizar funcionalidades básicas de relacionamento.
- Recursos premium de acompanhamento, automação, comunicação e analytics podem ser contratados pela organização.
- Profissionais independentes poderão contratar um plano próprio, sem exigir vínculo institucional.
- Direitos, limites e consumo devem ser aplicados no backend e apresentados com transparência.

A política comercial não pode incentivar coleta excessiva de dados ou dificultar o acesso do titular às próprias informações.


## 26. Shared Platform Capabilities — evolução transversal inspirada na arquitetura Tysvora

**Status:** direção arquitetural planejada; não representa implementação concluída.

A Bortys deverá incorporar capacidades transversais já amadurecidas conceitualmente no Blueprint Tysvora, sem importar semântica clínica para o domínio empresarial e sem criar subsistemas paralelos. O objetivo é elevar a capacidade do Core existente, não multiplicar funcionalidades ou serviços sem necessidade.

### 26.1 Fundação compartilhável

As seguintes capacidades devem ser tratadas como infraestrutura reutilizável entre módulos:

- **Identity & Access:** identidade, memberships, papéis, permissões, escopo, finalidade e contexto.
- **Organization & Relationship:** organizações, unidades, equipes, pessoas, vínculos e ciclo de vida dos relacionamentos.
- **Workflow & Task Engine:** estados, transições, filas, tarefas, atribuição, prazos, escalonamentos e histórico.
- **Events & Notifications:** eventos de domínio, outbox transacional, notificações contextualizadas, preferências e entrega observável.
- **Communication Infrastructure:** canais e conversas associados a uma organização, relacionamento, solicitação, pedido, agendamento ou execução.
- **Integration Platform / Bortys Connect:** registry, contratos, adaptadores, APIs, webhooks, arquivos, agente local, sincronização, checkpoints, idempotência, proveniência e reconciliação.
- **Data Context & Quality:** contexto navegável, qualidade, deduplicação governada, linhagem, origem, temporalidade e autoridade dos dados.
- **Audit & Governance:** trilha de acesso e alteração, políticas, retenção, consentimentos e controles de finalidade.
- **Workforce & Capacity:** pessoas, vínculos profissionais, competências, disponibilidade, escalas, alocação e capacidade operacional.
- **Program / Journey Engine:** templates e playbooks versionados, configuráveis e reutilizáveis para jornadas comerciais e operacionais.
- **Sentinela Infrastructure:** detecção e gestão explicável de sinais operacionais, com priorização, responsável e desfecho.
- **AI Gateway / Operational Copilot:** acesso governado a modelos, ferramentas, contexto autorizado, limites de custo, avaliação e rastreabilidade.
- **Document Infrastructure:** arquivos e documentos classificados, versionados, íntegros, com políticas de acesso, retenção e auditoria.
- **Commerce & Entitlements:** planos, direitos, limites, franquias, medição de uso e cobrança de capacidades.

Essas fronteiras representam responsabilidades lógicas. Não obrigam a adoção de microserviços. A implementação inicial deve permanecer modular e coesa, extraindo serviços separados apenas quando escala, isolamento, disponibilidade ou ownership justificarem.

### 26.2 Context Graph, reconciliação e autoridade dos dados

A Bortys deverá manter uma camada lógica de contexto capaz de relacionar, conforme permissões:

- pessoa/cliente, organização, unidade e profissional;
- relacionamento, consentimento e canal de comunicação;
- lead, conversa, solicitação, orçamento e proposta;
- catálogo, disponibilidade, agendamento e reserva;
- pedido, pagamento, execução, entrega e pós-venda;
- tarefa, programa, jornada, alerta, documento e desfecho;
- registros nativos e referências a sistemas externos.

O grafo é uma estrutura de navegação e contexto, não uma autorização de acesso. Toda leitura continua sujeita a políticas server-side e isolamento por tenant, unidade, relacionamento, finalidade e papel.

A reconciliação deve preservar:
- valor original e valor normalizado;
- sistema de origem, identificador externo e proveniência;
- autoria e instante de criação/atualização;
- qualidade e confiança da informação;
- autoridade definida por entidade, atributo ou operação;
- conflitos, decisões, correções e histórico não destrutivo.

Não executar sincronização bidirecional indiscriminada nem escolher silenciosamente um valor concorrente.

### 26.3 Operations Hub e Capacity Engine

O **Operations Hub** será a superfície unificada de trabalho: o que precisa ser feito, por quem, em qual contexto, até quando e com qual resultado.

Deverá consolidar solicitações, conversas que exigem ação, reservas, tarefas, atrasos, ordens de serviço, visitas, documentos pendentes, falhas de integração e sinais da Sentinela. Cada item deve ter origem, prioridade e justificativa, responsável/fila, SLA quando aplicável, estado, próxima ação e histórico.

O **Capacity Engine** avaliará se existem recursos para atender a demanda, considerando:
- horários e disponibilidade;
- competências, serviços habilitados e restrições;
- unidade, território e deslocamento quando houver atendimento externo;
- duração estimada, buffers e capacidade simultânea;
- jornada, escalas, ausências, carga e recursos necessários;
- regras específicas da atividade e preferências configuradas.

O motor poderá sugerir horários, alocação ou redistribuição. Não deve confirmar compromissos que violem regras, nem sobrepor reservas concorrentes. Restrições legais, de segurança e de adequação do serviço prevalecem sobre otimização de ocupação.

### 26.4 Sentinela — inteligência de sinais operacionais

A Bortys deverá reutilizar a infraestrutura de detecção e gestão de sinais, adaptada ao domínio empresarial. Exemplos:

- cliente aguardando resposta além do SLA;
- proposta sem evolução;
- agendamento sem confirmação;
- serviço atrasado ou sem responsável;
- recorrência esperada interrompida;
- unidade ou equipe com sobrecarga;
- queda anormal de conversão ou aumento de cancelamentos;
- sincronização ou conector interrompido.

Cada sinal deverá informar fato observado, origem, regra/modelo e versão, dados considerados, atualização, justificativa, prioridade, destinatário, ação esperada e desfecho. Deve haver supressão de duplicatas, limites de frequência, contestação e medição de falsos positivos/negativos. A Sentinela não deve transformar correlações em afirmações causais nem disparar ações de alto impacto sem autorização.

### 26.5 Program & Journey Engine

Um runtime comum deverá executar modelos versionados de jornadas e playbooks. Cada modelo pode definir etapas, estados, formulários, tarefas, responsáveis, prazos, mensagens, critérios, indicadores e regras de transição.

Exemplos empresariais: pós-venda, retorno de manutenção, revisão periódica, recorrência de serviços, recuperação de orçamento, onboarding de cliente e acompanhamento de satisfação.

Templates são configurações governadas, não código arbitrário. Alterações devem ser versionadas; jornadas em andamento precisam ter política explícita de migração ou permanência na versão original.

### 26.6 Workforce e documentos

O modelo de equipe deverá distinguir identidade, perfil profissional, colaborador, vínculo institucional, função, credencial, competência, unidade, escala, ausência, apontamento e alocação. Nem todo profissional é empregado e nem todo colaborador é profissional habilitado. A Bortys não se torna automaticamente um sistema de folha, contabilidade ou RH jurídico.

A infraestrutura documental será compartilhada, mas classificação, finalidade, retenção e autorização variam por domínio. Documentos comerciais, operacionais, contratuais e eventualmente sensíveis não devem ser tratados como anexos indiferenciados.

### 26.7 Operational Copilot e AI Gateway

O Copiloto deverá operar sobre contexto autorizado da organização e executar tarefas assistivas, tais como:
- resumir histórico de relacionamento, conversa, solicitação ou serviço;
- localizar clientes que precisam de retorno;
- identificar propostas paradas, atrasos e gargalos;
- extrair dados de documentos e mensagens;
- preparar respostas, propostas, relatórios e tarefas;
- consultar disponibilidade e catálogo;
- orientar o atendente durante um fluxo.

Toda resposta factual deve priorizar dados atuais da fonte autorizada e indicar quando não há informação suficiente. O modelo não pode inventar preço, política, estoque, horário, disponibilidade ou condição comercial.

Ações que criem compromissos, alterem registros, enviem comunicações em massa, concedam descontos, movimentem valores ou modifiquem dados sensíveis exigem permissão específica e, conforme regra da empresa, confirmação humana. Aplicar proteção contra prompt injection, segregação de contexto entre tenants, minimização de dados, logs, limites de custo, avaliação, fallback e substituição de provedores.

### 26.8 Regra de reutilização entre Tysvora e Bortys

Compartilhar especificações, contratos, bibliotecas ou infraestrutura somente quando houver compatibilidade semântica, operacional, de segurança e de ciclo de vida. Manter composições de produto e extensões de domínio separadas.

A Bortys reutiliza mecanismos transversais — integração, contexto, workflow, workforce, capacidade, alertas, IA e documentos — mas não importa entidades, protocolos, regras ou decisões clínicas do Tysvora. Dados, bancos, tenants e deploys não devem ser compartilhados automaticamente. Toda reutilização precisa de ownership, versionamento, testes de compatibilidade, isolamento e plano de evolução independente.

## 27. Bortys Customer Channel — canal permanente de atendimento, contratação e relacionamento

**Status:** capacidade estratégica planejada; implementação sujeita aos gates do roadmap.

O relacionamento digital não deve terminar no convite, no pós-venda ou no acompanhamento. A conta pessoal Bortys deverá oferecer um canal permanente para que o cliente retorne à empresa e inicie novas interações: agendar serviços, consultas, visitas, coletas, compras, orçamentos, retornos e solicitações.

O Customer Channel será uma experiência unificada, integrada ao portal do cliente e às ferramentas operacionais da empresa. Não será apenas um chat nem um aplicativo de mensagens genérico.

### 27.1 Experiência do cliente

A partir de um vínculo confirmado, link público, QR Code, site ou outro canal autorizado, a pessoa poderá:
- iniciar ou retomar uma conversa com a empresa;
- consultar informações públicas e informações privadas às quais tenha direito;
- descobrir serviços e produtos disponíveis;
- consultar horários e opções de atendimento;
- solicitar orçamento, visita, coleta, retorno ou novo serviço;
- reservar, confirmar, remarcar ou cancelar conforme políticas;
- iniciar ou acompanhar pedidos e ordens de serviço;
- enviar documentos, fotos e informações pertinentes;
- consultar status, orientações operacionais, histórico e próximos passos;
- receber lembretes transacionais e atualizações;
- solicitar atendimento humano ou escalonamento.

O usuário deverá reconhecer claramente qual empresa, unidade ou profissional está atendendo. Conversas e dados de empresas diferentes permanecem segregados, mesmo quando a pessoa utiliza uma única conta Bortys.

### 27.2 Assistente de atendimento com dados reais da empresa

A assistente deverá responder com base em fontes autorizadas e atualizadas da própria organização:
- perfil institucional, unidades, contatos e políticas;
- catálogo de serviços, produtos, descrições e preços vigentes;
- horários de funcionamento e regras de atendimento;
- agenda, capacidade e disponibilidade em tempo real ou com atualização explicitamente informada;
- áreas atendidas, condições, prazos e requisitos;
- status de pedidos, solicitações e serviços do próprio cliente;
- perguntas frequentes e conteúdo aprovado pela empresa.

A assistente deve consultar ferramentas e serviços internos com autorização, em vez de depender apenas de texto estático ou conhecimento genérico do modelo. Toda resposta sobre preço, estoque, agenda, prazo ou política deve estar ancorada em dado vigente. Se não houver fonte confiável, deve declarar a limitação e oferecer encaminhamento humano.

A empresa poderá configurar identidade, tom, idioma, escopo, horário de atendimento, regras, perguntas frequentes, limites e critérios de transferência para humano. A assistente não poderá criar políticas ou promessas por conta própria.

### 27.3 Agenda global configurável e disponibilidade

A agenda será uma capacidade transversal, não uma agenda isolada por segmento. Deve combinar:
- horários de funcionamento por unidade e exceções;
- serviços, duração, buffers e requisitos;
- profissionais, recursos, salas, equipamentos ou veículos necessários;
- horários individuais, escalas, ausências e bloqueios;
- capacidade simultânea e limites por faixa;
- território e deslocamento para visitas/coletas;
- antecedência mínima, janela máxima e regras de cancelamento;
- reservas temporárias, confirmação, expiração e lista de espera;
- sincronização externa quando houver integração habilitada.

A disponibilidade apresentada ao cliente deve ser calculada a partir das regras e recursos aplicáveis, com prevenção de dupla reserva e revalidação transacional no momento da confirmação. A assistente não deve afirmar que um horário está reservado antes de a transação ser confirmada.

A mesma infraestrutura atende consulta clínica, banho e tosa, lavanderia, revisão automotiva, visita técnica, instalação ou qualquer serviço configurado. Regras especializadas permanecem em extensões de domínio quando necessário.

### 27.4 Catálogo, pedidos e contratação

O canal deverá conectar catálogo e operação. Conforme a configuração da empresa, poderá permitir:
- seleção de produto ou serviço;
- composição de carrinho ou solicitação;
- orçamento e aprovação;
- escolha de unidade, horário, endereço ou modalidade;
- aplicação de regras comerciais autorizadas;
- confirmação de pedido, reserva ou ordem de serviço;
- pagamento por provedor integrado, quando habilitado;
- acompanhamento de execução, entrega ou conclusão.

Nem todo negócio precisa de checkout. A jornada deve suportar contratação imediata, solicitação de orçamento, agendamento sujeito à aprovação e atendimento humano. O fluxo correto é determinado pelo tipo de item, política comercial, capacidade e configuração da organização.

### 27.5 Canal próprio e substituição gradual de canais externos

A Bortys poderá se tornar o canal digital próprio de relacionamento da empresa, reduzindo a dependência de mensageiros externos e centralizando histórico, solicitações e execução. Isso não significa eliminar imediatamente telefone, e-mail ou mensageiros populares.

A estratégia recomendada é coexistência e migração gradual:
1. unificar as interações recebidas nos canais habilitados;
2. oferecer portal/canal Bortys com link, QR Code, site e notificações;
3. permitir continuidade da conversa e do serviço dentro da conta pessoal;
4. incentivar retorno direto ao canal próprio por conveniência, histórico e autoatendimento;
5. manter conectores externos quando agregarem aquisição ou conveniência.

A Bortys deve distinguir canal de aquisição, canal de atendimento e canal de continuidade. Integrações com plataformas externas dependem de APIs, permissões e políticas dos respectivos fornecedores. Não prometer substituição universal nem acesso a conversas externas sem suporte oficial.

### 27.6 Atendimento humano e operação omnicanal

O canal precisa oferecer fila de atendimento, atribuição por equipe/profissional, horário de cobertura, prioridade, SLA, transferência entre assistente e humano, histórico contextual e encerramento com desfecho. O atendente deve receber o resumo e os dados já coletados, evitando que o cliente repita tudo.

Mensagens não substituem registros transacionais. Uma conversa que gera agendamento, orçamento, pedido ou tarefa deve criar/atualizar a entidade operacional correspondente e manter vínculo rastreável entre conversa e operação.

### 27.7 Segurança, privacidade e limites

- autenticar o cliente antes de expor dados privados ou permitir operações em seu nome;
- separar informações públicas, dados do relacionamento e dados internos;
- validar autorização por organização, unidade, profissional, cliente e finalidade;
- aplicar consentimentos e preferências por finalidade, sem confundir atendimento solicitado com marketing;
- permitir opt-out de comunicações não essenciais e respeitar retenção;
- proteger anexos, dados pessoais e dados sensíveis;
- registrar origem, conteúdo relevante, ações executadas e identidade do agente;
- limitar taxa, abuso, spam, fraude e tentativas de enumeração;
- manter transferência humana e canal alternativo para casos não suportados.

Em saúde e outros domínios regulados, a assistente deve limitar-se ao escopo autorizado. Não diagnostica, prescreve ou decide conduta; questões clínicas são encaminhadas ao profissional responsável.

### 27.8 Monetização e métricas

Possíveis componentes comerciais, sujeitos a validação:
- Customer Channel por organização/unidade;
- assistente de atendimento com franquia de interações ou consumo de IA;
- automações e jornadas avançadas;
- agenda, reservas e recursos avançados conforme plano;
- comunicação multicanal e conectores externos;
- pagamentos/transações quando efetivamente intermediados.

Medir: conversas iniciadas, resolução sem humano, taxa de transferência, tempo de primeira resposta, conversão em agendamento/pedido, comparecimento, cancelamento, abandono, recompra, recorrência, custo por atendimento, custo de IA e satisfação. Não otimizar apenas a taxa de automação: resolução correta e experiência do cliente são métricas centrais.

## 28. Princípios de maturidade e evidência

Todas as capacidades descritas neste Blueprint são planejadas até que exista evidência de implementação, testes, segurança e operação. Para cada capacidade, manter estado explícito: proposta, especificada, em desenvolvimento, implementada, testada, homologada e disponível comercialmente.

Não vender como disponível uma assistente conectada a dados reais, agenda global, integração, Sentinela, Copiloto ou automação que ainda não tenha passado pelos respectivos gates. A documentação arquitetural não equivale a software entregue.


## 29. Bortys Assistant — produto comercial, franquias e consumo de IA

**Definição:** Bortys Assistant é a capacidade conversacional e operacional da plataforma. Não é apenas um chatbot: atua como interface para descoberta, atendimento, consulta de informações autorizadas e execução de jornadas por meio dos módulos nativos e integrações habilitadas.

A assistente deve operar sobre o Customer Channel, Discovery, Booking & Commerce, catálogo, agenda, relacionamentos, pedidos, Operations Hub e AI Gateway. Sua capacidade depende dos módulos, permissões, fontes de dados e regras configuradas para cada organização.

### 29.1 Formas de contratação

A oferta comercial terá três modalidades complementares:

1. **Incluída nos planos Bortys:** cada plano poderá conceder uma franquia mensal de créditos de atendimento da assistente.
2. **Bortys Assistant independente:** contratação do módulo por empresas que desejem usar a assistente sem adotar toda a plataforma como sistema principal. A disponibilidade de recursos dependerá das integrações e permissões concedidas.
3. **Enterprise:** franquias personalizadas, múltiplas unidades, políticas centralizadas, governança, integrações, relatórios e condições comerciais próprias.

A contratação independente não deve criar um produto técnico separado: utiliza o mesmo AI Gateway, modelo de identidade, isolamento, billing, permissões, observabilidade e contratos da Bortys.

### 29.2 Franquias e packs — hipótese comercial inicial

Franquias mensais de referência para planos ou níveis do módulo:

| Nível | Franquia mensal de referência |
|---|---:|
| Essential | 1.000 créditos |
| Plus | 2.000 créditos |
| Pro | 3.000 créditos |
| Business | 4.000 créditos |
| Enterprise | Personalizada |

Packs adicionais propostos: 200, 400 e 800 créditos.

Preços não são registrados neste repositório. Franquias e tamanhos de pack registram a proposta comercial inicial, não uma oferta definitivamente validada. A assinatura dos planos Bortys e o preço-base do módulo independente permanecem sujeitos a pesquisa de mercado, custo total de servir e testes de disposição a pagar.

A franquia incluída renova conforme o ciclo contratual. Packs são saldo adicional separado. Validade, rollover, reembolso, chargeback e ordem de consumo dos saldos devem ser definidos na política comercial antes do lançamento. O sistema deve exibir saldo, origem, expiração quando aplicável e histórico de consumo.

### 29.3 Unidade de consumo e cobrança justa

A interface comercial poderá chamar a unidade de "mensagem", mas o sistema deve manter um conceito interno de **crédito de atendimento**.

Regra inicial recomendada:
- uma resposta da assistente efetivamente entregue ao usuário consome um crédito;
- mensagens internas entre modelo e ferramentas, chamadas auxiliares, retries técnicos e etapas de orquestração da mesma resposta não geram cobranças separadas;
- mensagens do usuário sem resposta entregue não consomem crédito;
- falhas técnicas que impeçam a entrega não devem debitar o cliente;
- tarefas especiais que tenham custo materialmente diferente só poderão usar multiplicadores ou créditos adicionais após definição explícita, comunicação prévia e aprovação do cliente.

A definição de crédito não pode ser confundida com token, chamada de API ou número de chamadas de ferramentas. O consumo comercial deve ser previsível e independente do fornecedor de IA.

### 29.4 Usage & AI Metering Engine

Implementar um motor central de medição e direitos, integrado a Commerce & Entitlements e ao AI Gateway, com:
- franquias por tenant, unidade, módulo e ciclo de cobrança;
- ledger imutável de concessões, reservas, débitos, estornos e ajustes;
- contabilização idempotente por interação e identificador de execução;
- reserva e liquidação atômica de crédito para evitar consumo duplicado em concorrência;
- separação entre franquia incluída, packs comprados e créditos promocionais;
- limites, alertas configuráveis e painel de consumo;
- trilha de auditoria com tenant, usuário, canal, tarefa, modelo, versão, tokens, custo estimado/real e resultado;
- reconciliação entre consumo comercial e custo efetivo dos provedores;
- proteção contra abuso, loops, automações descontroladas e estouro de orçamento.

Ordem de consumo recomendada: franquia mensal incluída primeiro, depois packs válidos. Ao esgotar o saldo, não gerar cobrança excedente automática sem autorização contratual explícita. Informar o usuário, permitir aquisição de pack ou upgrade e oferecer transferência para atendimento humano ou fluxo alternativo quando possível.

### 29.5 AI Gateway, roteamento e independência de fornecedor

O AI Gateway deverá permitir múltiplos provedores e modelos intercambiáveis, selecionados por tarefa, qualidade, latência, custo, disponibilidade, privacidade e requisitos de dados.

A estratégia inicial poderá avaliar Claude Haiku e modelos GPT disponíveis e contratualmente acessíveis no momento da implementação. Os nomes comerciais mencionados durante o planejamento — incluindo nomes comerciais citados em discussões preliminares — são referências a validar: não devem ser tratados como IDs de API, disponibilidade ou preço confirmados sem verificação na documentação oficial e na conta do fornecedor.

Requisitos:
- roteamento por classe de tarefa e política de tenant;
- fallback controlado e circuit breaker;
- limites de tokens, contexto, tempo e orçamento;
- versionamento de prompts, ferramentas e configurações;
- avaliação comparativa contínua com conjuntos de testes representativos;
- telemetria de latência, qualidade, custo e taxa de resolução;
- política de dados e retenção compatível com cada fornecedor;
- capacidade de substituir modelos sem alterar a experiência, os contratos de crédito ou os módulos consumidores.

Modelos de menor custo podem atender tarefas rotineiras; tarefas complexas podem usar modelos alternativos quando a melhoria de qualidade justificar o custo. A seleção não será fixa por marca: deverá ser orientada por avaliação e evidência.

### 29.6 Governança, segurança e qualidade

- A assistente só consulta dados acessíveis ao usuário, organização, unidade e finalidade da interação.
- Ferramentas transacionais revalidam autorização e estado no servidor.
- Agendamentos, pedidos, pagamentos, alterações cadastrais e outras ações relevantes exigem confirmação adequada e persistência válida.
- A assistente não inventa preços, estoque, horários, políticas, disponibilidade ou compromissos.
- Quando faltar fonte confiável, permissão ou confiança suficiente, informa a limitação e encaminha para humano.
- Conversas, fontes consultadas, ações, versões de modelo e resultados são auditáveis conforme política de retenção.
- Dados sensíveis e domínios regulados exigem controles adicionais; a assistente não substitui profissionais habilitados nem toma decisões clínicas ou de alto impacto autonomamente.

### 29.7 Métricas e economia unitária

Acompanhar por tenant, plano, canal, tarefa e modelo:
- créditos concedidos, consumidos, expirados e comprados;
- custo real e estimado por resposta entregue e por resolução;
- margem bruta da assistente e margem por pack;
- tokens de entrada/saída, chamadas auxiliares e custo de ferramentas;
- latência, disponibilidade e taxa de fallback;
- resolução correta, transferência humana, abandono e satisfação;
- conversão de conversa em solicitação, reserva, pedido e conclusão;
- consumo anômalo, abuso e tentativas de esgotamento de franquia.

**Princípio comercial:** vender capacidade de atendimento e execução operacional, não tokens ou chamadas de API. O preço deve cobrir o custo total de servir, manter margem e ser previsível para o cliente.


## 30. Inteligência competitiva e capacidades de excelência de mercado

**Objetivo:** incorporar padrões de produto já validados no mercado e aprofundá-los de forma integrada à arquitetura horizontal da Bortys, sem copiar interfaces, criar módulos redundantes ou ampliar o escopo sem retorno demonstrável.

A análise estrutural está em `docs/COMPETITIVE_AUDIT.md`; a coleta contínua de relatos operacionais, avaliações, vagas e exceções está em `docs/MARKET_INTELLIGENCE.md`. A classificação deve permanecer explícita: coberto, parcial, lacuna ou integrar por fornecedor. Evidência pública gera hipóteses priorizadas; não aprova escopo automaticamente.

### 30.1 Revenue & Retention Engine
Compor Core, Customer Relationships, Growth, Billing/Payments e Customer Channel para suportar:
- orçamento, proposta, pedido, checkout e pagamento;
- depósitos, pré-pagamento, cobranças, recorrência e conciliação;
- memberships, assinaturas, pacotes, créditos, gift cards e consumo parcial;
- fidelidade, indicação, reativação e campanhas lifecycle;
- atribuição de origem e medição de receita incremental.

Regras de validade, saldo, consumo, estorno, reembolso, inadimplência e expiração devem ser transacionais, auditáveis e versionadas. Não criar um segundo CRM ou ledger paralelo.

### 30.2 Booking & Capacity Intelligence
Evoluir a agenda para contemplar:
- profissionais, salas, equipamentos, equipes e demais recursos;
- buffers, preparação, deslocamento, competências e restrições;
- lista de espera com prioridades configuráveis, janelas de aceite e reoferta;
- depósitos, pré-pagamento e políticas de cancelamento/no-show;
- otimização de lacunas e capacidade, sempre subordinada às regras e preferências;
- histórico de cancelamento/no-show com políticas transparentes e proporcionais.

### 30.3 Service Delivery & Field Operations
Capacidade modular para serviços externos:
- despacho, atribuição, território, rota e janela de chegada;
- checklist, fotos, documentos, materiais e despesas;
- aceite/prova de execução pelo cliente;
- aplicativo operacional mobile-first e modo offline com sincronização idempotente;
- SLA, exceções, reatribuição e rastreabilidade.

### 30.4 Customer Service Management
Evoluir atendimento conversacional para gestão de serviço:
- tickets, filas, categorias, prioridade, SLA e escalonamento;
- contexto do cliente, histórico e próxima ação;
- base de conhecimento pública/privada;
- autosserviço para acompanhar, alterar ou cancelar solicitações;
- transferência humano/IA e análise de resolução, reabertura e satisfação.

### 30.5 Financial Operations & Reconciliation
Aprofundar o financeiro operacional com:
- contas a receber/pagar, fluxo de caixa e cobrança;
- conciliação de PSPs, Pix, taxas, estornos e recebíveis;
- fechamento de caixa e visão de margem por serviço, produto, equipe e unidade;
- integração com sistemas bancários, contábeis e fiscais;
- separação clara entre controle gerencial e escrituração/obrigações legais.

**Estado (2026-12-08).** O núcleo interno de contas a receber (parcelas com vencimentos próprios, baixa parcial/total, estorno espelhado no ledger, histórico, cancelamento com motivo, relatório de envelhecimento/inadimplência e conferência) está implementado e testado; recebível, baixa, tentativa de pagamento, transação, liquidação e documento fiscal são conceitos separados — ver [MODELO_RECEBIVEIS.md](MODELO_RECEBIVEIS.md). Em 2026-12-09 o A2 acrescentou, **sem provedor real**, a camada de adaptadores, a caixa de eventos com deduplicação e ordem, a baixa por pagamento confirmado, reembolso/chargeback, liquidação com conciliação e o ciclo fiscal (implementado e testado localmente; ver [A2_PARIDADE.md](A2_PARIDADE.md)). Seguem **pendentes**: provedor de pagamento e fiscal, credenciais, certificado e homologação.

### 30.6 Business Intelligence & Decision Support
Evoluir analytics para coortes, retenção, LTV, margem, CAC/ROI, ocupação, produtividade, previsão de caixa/demanda e alertas acionáveis com explicação, impacto estimado e próxima ação. Benchmarks só poderão usar dados agregados e protegidos contra reidentificação, com base legal e governança adequadas.

### 30.7 Onboarding & Adoption Engine
Tratar implantação como capacidade de produto:
- configuração guiada e presets por atividade;
- importação com mapeamento, prévia, deduplicação, validação e relatório de erros;
- migração assistida e rollback;
- checklist de ativação, treinamento contextual e health score;
- métricas de time-to-value, ativação e adoção por capacidade.

### 30.8 Extensibility & Ecosystem
Evoluir Connect e extensibilidade com catálogo de conectores/extensões, contratos e SDKs versionados, compatibilidade declarada, sandbox, revisão de segurança, permissões, auditoria, parceiros de implantação e low-code controlado. Não permitir código arbitrário ou bypass de isolamento pelo tenant.

### 30.9 Prioridade e regra de escopo
- P0: especificar contratos de agenda avançada, lista de espera, no-show/cancelamento, checkout básico, ledger financeiro, migração/importação, busca global e aceites antes de congelar o Core operacional.
- P1: memberships, pacotes, créditos, gift cards, fidelidade/indicação, lifecycle marketing, conciliação, comissões, tickets/SLA, analytics de coorte/margem e onboarding assistido.
- P1 por segmento: Field Service, estoque avançado, compras/fornecedores e roteirização, ativados por módulos/presets.
- P2: marketplace de extensões, low-code avançado, benchmarking e otimização preditiva.

P0/P1/P2 organizam prioridade e dependências de implementação; não excluem capacidades aprovadas nem as postergam para depois dos pilotos. Todas as capacidades previstas no Blueprint/Roadmap devem ser construídas e homologadas antes dos pilotos externos. Cada entrega exige jornada, regras, exceções, permissões, métrica, custo de servir e gate de qualidade.

### 30.10 Métricas de excelência
Receita recuperada; conversão e recompra; churn e LTV; ocupação e receita por hora disponível; margem por serviço/equipe/unidade; redução de no-show; tempo de ativação e migração; resolução no primeiro contato; cumprimento de SLA; conciliação automática; retrabalho e erros; adoção e resultado de recomendações.

**Princípio:** incorporar o que o mercado já provou que precisa, executar com profundidade e integração superiores e validar o ganho em operações reais. Não confundir amplitude de catálogo com excelência de produto.


### 30.11 Evidências aprofundadas — Vagaro, Trinks e Mindbody

A primeira rodada de deep dive identificou capacidades de alto valor documentadas por concorrentes e detalhadas em `docs/COMPETITIVE_AUDIT.md`, seções 10 e 11.

Incorporar à arquitetura, como capacidades compostas e compartilhadas:
- Subscription & Entitlement Engine: contratos, cobrança recorrente, direitos de uso, créditos, saldo, validade, consumo, suspensão, renovação e cancelamento.
- Commission & Compensation Engine: regras versionadas, rateios, custos, descontos, assistentes, ajustes, estornos e memória de cálculo.
- Customer Benefits Network: benefícios e pontos com escopo por unidade, rede ou parceiro, ledger e reconciliação.
- Booking & Capacity Intelligence: lista de espera com regras, janela de aceite, reserva temporária, expiração, reoferta, depósitos e recursos físicos.
- Revenue Optimization Engine: recomendações de ocupação, preço e oferta, inicialmente sem alteração autônoma.
- AI Recovery & Conversion: recuperação de chamadas/mensagens perdidas e conversão autorizada em reservas, compras ou solicitações.
- Customer Marketplace Distribution: distribuição de catálogo/disponibilidade em canais e atribuição de origem.
- Professional Earnings Transparency: painel de comissões, ajustes, pagamentos e memória de cálculo.

Não criar silos: reutilizar Core, ledger, Context Graph, Customer Channel, Booking, Billing/Payments, Growth, Workforce e Connect. Regras de preço, cobrança, cancelamento e remuneração devem ser versionadas e auditáveis. Recursos de alto impacto financeiro exigem confirmação, idempotência e reconciliação.

A precificação dinâmica deve começar como recomendação controlada pela empresa. Prioridade em lista de espera deve ser configurável e transparente, sem presumir que maior valor sempre deve prevalecer. A IA não pode efetuar cobranças ou alterar reservas sem autorização e confirmação adequadas.


## 31. Process Studio, Context Graph e configuração operacional avançada

**Origem:** auditoria competitiva de Zoho One, HubSpot, Bitrix24 e Odoo, registrada em `docs/COMPETITIVE_AUDIT.md`, seção 12.

**Objetivo:** permitir que uma empresa adapte processos, telas, dados e regras à sua operação sem depender de desenvolvimento sob demanda para cada alteração, preservando o Core universal, a segurança multi-tenant e a consistência entre módulos.

### 31.1 Context Graph e Schema Registry

O Context Graph será a representação tipada das entidades e relações de negócio que conectam a operação e o relacionamento com o consumidor.

Deve suportar:
- entidades canônicas: pessoa, organização, tenant, grupo econômico, empresa legal, unidade, equipe, profissional, serviço, produto, ativo, contrato, assinatura, reserva, pedido, atendimento, pagamento, tarefa e execução;
- relações tipadas com cardinalidade, papel, validade temporal, origem e estado;
- entidades e campos de extensão quando o domínio realmente exigir;
- associação de registros sem duplicar a mesma informação em objetos paralelos;
- proveniência de dados: sistema de origem, autor, regra de transformação, data de sincronização e histórico;
- autorização contextual em leitura, escrita, busca, exportação, automação e uso pela IA.

O Schema Registry mantém versões, compatibilidade, migrações e dependências. Antes de criar um objeto ou campo, o sistema deve recomendar reutilização de estrutura existente e identificar risco de redundância. Extensões não podem alterar a segurança nem redefinir entidades centrais sem governança.

### 31.2 Bortys Process Studio

Construtor visual de processos sobre entidades e capacidades nativas, não um construtor de aplicações isoladas sem integração.

Elementos configuráveis:
- gatilhos por evento, estado, prazo, condição, entrada de canal e webhook;
- estados, transições, pré-condições e pós-condições;
- responsáveis, grupos, filas, prioridade, SLA e escalonamento;
- formulários, campos obrigatórios, validações e documentos;
- ações nativas: criar tarefa, solicitar aprovação, notificar, atribuir, gerar documento, atualizar estado, iniciar cobrança autorizada ou acionar conector;
- ramificações, condições, temporizadores, espera, retry e tratamento de exceções;
- histórico de execução, versão da regra, dados de entrada e resultado.

Processos devem ser versionados. Uma alteração publicada não modifica silenciosamente execuções históricas nem contratos já iniciados. Deve existir política de migração para instâncias em andamento.

### 31.3 App Composer e In-context Studio

Permitir personalizar no contexto da operação:
- formulários e páginas de registro;
- listas, filtros, views e quadros;
- dashboards por papel;
- páginas de portal e áreas do cliente;
- botões e ações disponíveis;
- modelos de documentos e relatórios;
- nomenclaturas, campos, seções e instruções.

As configurações reutilizam componentes, design system, entidades, permissões e APIs Bortys. Não permitir HTML/JavaScript arbitrário nem acesso direto ao banco por usuários finais. Extensões de código, quando justificadas, devem usar SDK/API versionados, sandbox e revisão.

### 31.4 Approval Engine

Aprovações devem ser uma capacidade transversal, acionável por valor, risco, tipo de operação, unidade, centro de custo, papel ou regra.

Requisitos:
- aprovadores individuais ou grupos;
- etapas sequenciais ou paralelas;
- substituição/delegação com período e trilha;
- segregação de funções e prevenção de autoaprovação quando exigido;
- prazo, lembrete, escalonamento, rejeição e solicitação de correção;
- evidência da versão dos dados e política aprovada;
- confirmação final antes de ações financeiras ou irreversíveis.

Aplicações: descontos acima de limite, compras, despesas, reembolsos, alteração de contrato, publicação, concessão de crédito, ajuste de comissão e operações intercompany.

### 31.5 Automation Runtime e governança de execução

Toda automação deve ser executada por runtime controlado, com:
- idempotência e chave de execução;
- prevenção de loops e limite de encadeamento;
- limites por tenant, processo e janela de tempo;
- retry com backoff e dead-letter;
- transactional outbox para eventos que acompanham transações;
- sandbox de teste e simulação com dados mascarados;
- versionamento, publicação, pausa, rollback e histórico;
- trilha de auditoria e observabilidade por execução;
- segregação entre ações de leitura e escrita;
- confirmação humana para ações sensíveis;
- política de timeout, orçamento e circuit breaker para conectores e IA.

Nenhum processo configurável pode contornar RLS, RBAC/ABAC, entitlements, limites de plano ou validação no servidor.

### 31.6 Sync Policy Manager e proveniência

Cada integração define fonte de verdade por entidade, campo ou operação, direção, frequência, mapeamento, filtros, precedência, resolução de conflito, política de exclusão, retenção e reconciliação.

A sincronização de registros não implica sincronização automática de relações. Associações, dependências e integridade referencial devem ter mapeamento próprio e testes. O sistema deve exibir proveniência e divergências, sem sobrescrever silenciosamente dados de maior autoridade.

### 31.7 Universal Work Item e Operations Board

Tarefas, solicitações, aprovações, incidentes, pendências e atividades compartilham um contrato operacional comum, preservando tipos e regras específicos.

Campos essenciais: tipo, origem, entidade relacionada, estado, responsável, equipe/fila, prioridade, prazo, SLA, evidências, dependências e histórico. As mesmas instâncias devem poder ser vistas em lista, Kanban, calendário e linha do tempo, sem duplicação de registros.

Distribuição deve considerar competência, disponibilidade, unidade, território, turno, carga de trabalho e regras de negócio. Métricas de equipe precisam considerar qualidade e complexidade, não apenas volume bruto.

### 31.8 Hierarquia organizacional e operações intercompany

Distinguir explicitamente:
- tenant Bortys (fronteira de isolamento e cobrança);
- grupo econômico (relação empresarial autorizada);
- empresa legal (identidade jurídica e contexto fiscal);
- unidade operacional;
- equipe e centro de responsabilidade.

Compartilhamento de catálogo, contatos, profissionais e benefícios deve ser explícito e granular. Financeiro, contratos, dados pessoais e documentos permanecem segregados por padrão. Operações intercompany exigem contrapartidas, autorização, reconciliação e trilha de auditoria. Acesso multiempresa não equivale a isolamento multi-tenant.

### 31.9 Data Quality Workbench e impacto de mudanças

Ferramentas de migração e manutenção devem oferecer:
- prévia de importação e mapeamento;
- validação, normalização e deduplicação;
- detecção de registros sem correspondência;
- relatório de conflitos e relações não resolvidas;
- reconciliação antes/depois;
- histórico e rollback quando tecnicamente possível;
- análise de impacto de alterações de schema, campos, processos e permissões sobre telas, relatórios, automações e integrações.

### 31.10 SDK e ecossistema de extensões

A evolução do ecossistema deve incluir APIs e eventos versionados, documentação, sandbox, credenciais por escopo, quotas, testes de compatibilidade, revisão de segurança, assinatura de artefatos, ciclo de vida, desinstalação e rollback. Componentes open-source podem ser incorporados após avaliação de licença, manutenção e segurança, mantendo a experiência, os contratos e a governança sob controle da Bortys.

### 31.11 Priorização

- **P0 estrutural:** Context Graph, Schema Registry, versionamento de processos, autorização contextual, Automation Runtime, Sync Policy Manager e hierarquia organizacional.
- **P1 de produto:** Process Studio visual, App Composer, Approval Engine, Universal Work Item, Operations Board, Data Quality Workbench e análise de impacto.
- **P2 de ecossistema:** SDK avançado, marketplace de extensões, biblioteca de processos e BI/datasets avançados.

P0/P1/P2 definem ordem e dependências. A capacidade completa prevista nesta seção deve estar implementada e homologada antes dos pilotos externos; homologações internas podem ocorrer por módulo ao longo da construção.

**Critério de superioridade:** um administrador de negócio deve conseguir configurar e publicar um fluxo real com validação, permissões, simulação e rastreabilidade sem código; um desenvolvedor deve conseguir estendê-lo sem quebrar isolamento, contratos ou upgrade; e a empresa deve demonstrar redução do tempo de implantação e do retrabalho.


## 32. Enterprise Orchestration, Event Fabric e Governed Operations

**Origem:** auditoria competitiva de Salesforce, Microsoft Dynamics 365 / Power Platform e ServiceNow, registrada em `docs/COMPETITIVE_AUDIT.md`, seção 13.

**Objetivo:** permitir que a Bortys coordene processos duráveis que atravessam pessoas, equipes, unidades, empresas e sistemas externos, com estado persistente, evidência, segurança e recuperação de falhas.

### 32.1 Durable Orchestration Engine

O motor de orquestração executa processos longos sem manter transações de banco abertas enquanto aguarda pessoas, pagamentos ou sistemas externos.

Contratos:
- instância durável de processo, com ID, tenant, versão, estado, contexto e histórico;
- etapas sequenciais, paralelas, condicionais, temporizadas e compensatórias;
- steps humanos, automáticos, integração externa e decisão/aprovação;
- condições de entrada/saída, timeout, expiração, cancelamento e retomada;
- checkpoints persistidos e retomada após indisponibilidade;
- política de conclusão configurável: todas, qualquer uma, quorum ou condição;
- caminhos de erro, retry, escalonamento e compensação;
- versão do processo e das regras fixada para cada instância;
- migração explícita de instâncias ativas, com validação e trilha;
- separação entre identidade do solicitante, identidade de execução e identidade técnica.

Uma compensação não será apresentada como rollback se o sistema externo já concluiu uma ação irreversível. O estado deve registrar sucesso, falha, compensação solicitada, compensação concluída ou intervenção manual.

### 32.2 Human Work Items e Work Guide

Toda etapa humana gera um item de trabalho associado à instância e à entidade de negócio.

Requisitos:
- atribuição a usuário, equipe, grupo ou fila;
- aceite, recusa, delegação e reatribuição;
- prazo, SLA, prioridade e escalonamento;
- bloqueio de conclusão duplicada por concorrência;
- formulário/tela contextual com dados mínimos autorizados;
- evidências, anexos e comentários com controle de acesso;
- histórico de atribuição, início, conclusão, duração e autor;
- filas pessoais e coletivas;
- Work Guide transversal para executar tarefas de vários módulos sem perder contexto.

A execução em grupo precisa de claim/lease ou controle equivalente; a primeira conclusão válida vence e as demais recebem estado atualizado, sem efeitos duplicados.

### 32.3 Event Fabric e Event Contract Registry

A plataforma publica eventos de domínio para desacoplar módulos e permitir integrações confiáveis.

Requisitos:
- envelope padronizado com event_id, tenant_id, tipo, versão, aggregate_id, occurred_at, correlation_id, causation_id e classificação;
- schemas versionados e compatibilidade;
- transactional outbox na publicação vinculada a transação;
- entrega pelo menos uma vez, com deduplicação idempotente no consumidor;
- checkpoint/replay por consumidor;
- retry com backoff, dead-letter e reprocessamento controlado;
- retenção por classe de evento e política de dados;
- assinatura autorizada por tenant, finalidade e escopo;
- observabilidade de atraso, falhas, duplicidade e consumidores atrasados;
- proteção para que eventos não exponham payload sensível a assinantes não autorizados.

Eventos assíncronos não substituem APIs síncronas para operações que exigem confirmação imediata. Eventos não devem ser usados como atalho para ignorar autorização ou integridade transacional.

### 32.4 Environment Lifecycle e Deployment Pipeline

Ambientes de desenvolvimento, homologação e produção são espaços de ciclo de vida de configuração, não fronteiras alternativas ao isolamento multi-tenant.

Requisitos:
- dados sintéticos ou mascarados em desenvolvimento/homologação;
- separação de credenciais e conexões;
- pacote versionado de schemas, processos, formulários, automações, conectores e políticas;
- validação de dependências, compatibilidade e permissões antes da promoção;
- aprovação e registro de quem publicou;
- promoção controlada entre ambientes;
- rollback de configuração e estratégia de migração de dados;
- detecção de drift entre configuração aprovada e ativa;
- auditoria de mudanças manuais;
- limites e políticas de conectores por ambiente.

Nenhum ambiente de teste poderá consultar dados de produção sem autorização explícita, minimização, mascaramento e trilha.

### 32.5 Maker, Operator e Security Governance

Separar funções de construção, operação e administração:
- Maker: configura formulários, processos e automações dentro de permissões delegadas;
- Operator: executa tarefas e ações operacionais;
- Process Owner: aprova regras e versões do processo;
- Security Administrator: define políticas e acessos;
- Platform Administrator: governa infraestrutura e tenants;
- Service Identity: executa integrações com escopo e finalidade delimitados.

RBAC e ABAC devem avaliar tenant, unidade, equipe, papel, registro, campo, relação, finalidade, canal e ação. O motor deve calcular acesso efetivo, apresentar heranças/conflitos e testar cenários permitidos e negados. Concessões amplas não podem ser silenciosamente compensadas por regras frágeis em outra camada.

### 32.6 Policy Simulator, DLP e Connector Governance

Antes da publicação de uma configuração, permitir simular:
- quem passa a visualizar, editar, excluir, exportar ou compartilhar;
- quais automações e assistentes ganham acesso;
- quais conectores podem receber dados;
- quais campos e classificações atravessam fronteiras;
- quais políticas de retenção e região se aplicam;
- quais recursos/quotas são consumidos.

Conectores devem declarar operações, direção, escopos, dados tratados, localização, frequência, limites, permissões e política de falha. DLP deve considerar exportação, canais, arquivos, integrações, agentes e ambientes. Segredos são armazenados em cofre, rotacionáveis e nunca expostos em logs ou interfaces.

### 32.7 Service Catalog e Service Operations

Catálogo de serviços para solicitações internas e externas:
- itens de catálogo com descrição, elegibilidade, formulário e dados obrigatórios;
- pré-requisitos, documentos, aprovações e política de preço quando aplicável;
- criação de caso, solicitação ou ordem de serviço;
- filas, categorias, prioridade, SLA, escalonamento e base de conhecimento;
- acompanhamento por solicitante e equipe;
- transferência entre IA e humano com contexto;
- evidências, resolução, reabertura e satisfação.

O catálogo deve reutilizar Customer Channel, Process Engine, Booking, Billing e Workforce. Não criar um portal de tickets isolado.

### 32.8 Business Service & Asset Graph

Grafo opcional para representar serviços e dependências de negócio: equipamentos, instalações, sistemas, integrações, fornecedores, profissionais, unidades, recursos e serviços prestados.

Requisitos:
- relações tipadas, validade temporal, proprietário e origem;
- identificação e reconciliação de registros;
- confiança e proveniência para relações descobertas;
- estado operacional, criticidade, ciclo de vida e manutenção;
- análise de impacto sobre processos, reservas, clientes e SLAs;
- atualização manual, importada ou via conector;
- escopo modular: ativar apenas quando a operação precisar.

Não replicar integralmente uma CMDB de TI para todo cliente. O modelo deve ser leve e extensível, com classes e relações relevantes para cada domínio.

### 32.9 Data Product Registry e Reconciliation Workbench

Conjuntos de dados reutilizáveis devem ter proprietário, finalidade, schema, classificação, qualidade, linhagem, política de acesso, SLA de atualização e consumidores conhecidos.

Workbench deve permitir identificar divergências, duplicidades, relações ausentes, origem conflitante e registros sem proprietário. Cada decisão de reconciliação tem autor, motivo, evidência e resultado. Inferência automática deve ser marcada como hipótese com nível de confiança, não como dado confirmado.

### 32.10 Agentes e orquestração entre sistemas

Assistentes e agentes especializados podem cooperar somente por contratos de ferramenta e identidade explícitos.

Requisitos:
- catálogo de agentes/capacidades e ferramentas disponíveis;
- autenticação e propagação de identidade/tenant/finalidade;
- delegação de escopo mínimo e curta duração;
- limites de execução, orçamento, dados e ferramentas;
- confirmação humana para operações sensíveis;
- trilha de plano, chamadas, resultados e decisões;
- tratamento de agente externo como sistema não confiável;
- validação de saída e autorização no serviço de domínio, nunca apenas no prompt.

Protocolos A2A ou equivalentes poderão ser avaliados para interoperabilidade; não constituem dependência arquitetural nem substituem API contracts e autorização.

### 32.11 Priorização

- **P0 estrutural:** Durable Orchestration, Event Fabric, Human Work Items, identidade de execução, ambientes, política de acesso efetivo e lifecycle de conectores.
- **P1 operacional:** Work Guide, Service Catalog, Service Operations, Deployment Pipeline, DLP, Policy Simulator e Business Service & Asset Graph.
- **P2 avançado:** Data Product Registry completo, descoberta assistida de dependências e interoperabilidade agent-to-agent.

P0/P1/P2 definem a ordem de construção e as dependências. As capacidades aprovadas nesta seção devem estar implementadas, testadas e homologadas antes dos pilotos externos; a validação externa não substitui a implementação.

**Critério de superioridade:** processos longos devem retomar após falha, tarefas humanas devem ser concluídas uma única vez, eventos devem ser reprocessáveis sem duplicar efeitos, configurações devem ser promovidas entre ambientes com segurança e integrações devem ter proveniência e reconciliação. A Bortys só poderá declarar essa capacidade entregue após testes e operação comprovada.

## 33. Arquitetura SaaS escalável, isolamento adaptável e integração híbrida confiável

**Escopo:** padrões arquiteturais observados em AWS, Microsoft Azure e Google Cloud. A análise extrai princípios aplicáveis à Bortys; não determina adoção de um provedor específico nem implica implementação concluída.

### 33.1 Princípio: uma plataforma, múltiplas células operacionais

A Bortys manterá um produto, um modelo de governança, um ciclo de vida de tenant e uma base de código. A infraestrutura poderá ser organizada em células ou *deployment stamps* independentes, cada uma atendendo um conjunto de tenants ou um tenant Enterprise.

Cada célula deverá ter limites explícitos de capacidade, região, versão, dependências, política de atualização e recuperação. A camada de controle mantém o registro de tenants, planos, direitos, localização lógica, célula atribuída, configuração e estado operacional. A camada de execução atende requisições e processos dentro dos limites autorizados.

A arquitetura não deve começar com muitas células nem com microserviços distribuídos por antecipação. Primeiro devem existir contratos, métricas e critérios de extração. A criação de novas células será motivada por limites mensuráveis de capacidade, isolamento, residência de dados, ruído entre tenants, recuperação ou requisitos contratuais.

### 33.2 Tenant Isolation & Placement Engine

O isolamento é um espectro aplicável por camada, e não uma escolha binária para toda a plataforma.

Modelos suportados conceitualmente:
- **Pool:** aplicação e dados compartilhados com isolamento lógico rigoroso.
- **Bridge:** aplicação compartilhada com separação adicional por schema, banco, namespace ou componente.
- **Silo:** recursos dedicados a um tenant, grupo econômico ou carga específica.
- **Híbrido por componente:** combinações diferentes para dados, processamento, arquivos, chaves, conectores e serviços.

O Tenant Isolation & Placement Engine deverá manter:
- política de isolamento por tenant, módulo e classe de dado;
- mapeamento tenant → célula/região/recursos;
- critérios de elegibilidade e migração entre modelos;
- limites de capacidade e proteção contra noisy neighbor;
- quotas, rate limits e budgets por tenant;
- criptografia e gestão de chaves conforme plano/contrato;
- provisionamento e desprovisionamento automatizados;
- verificação de isolamento antes e depois de migrações;
- trilha auditável de mudanças de placement.

**Regra:** o cliente pode receber isolamento mais forte sem receber um fork do produto. A mesma experiência de onboarding, administração, suporte, observabilidade e atualização deve cobrir os modelos de implantação.

A opção de infraestrutura dedicada não será oferecida como promessa comercial até existir automação, monitoramento, recuperação, atualização e suporte para operá-la com segurança.

### 33.3 Control Plane e Data/Execution Plane

Separar responsabilidades:

**Control Plane**
- cadastro e ciclo de vida de tenants;
- planos, direitos, políticas e quotas;
- provisionamento e placement;
- catálogo de células, regiões e capacidades;
- gestão de versões e rollout;
- políticas de segurança e conectores;
- inventário de dependências e estado de saúde;
- medição de consumo e custo por tenant.

**Data/Execution Plane**
- APIs e interfaces;
- dados operacionais e transacionais;
- workflows e automações;
- eventos e filas;
- execução de conectores;
- sincronização e processamento;
- arquivos e dados do cliente.

A falha do Control Plane não deve interromper desnecessariamente operações já autorizadas no Data Plane. O desenho precisa definir quais políticas podem operar com cache seguro, por quanto tempo e sob quais limites, sem permitir expansão de privilégios durante indisponibilidade.

### 33.4 Deployment Stamps, células e rollout progressivo

Uma célula é um conjunto operacional independente, com capacidade delimitada e telemetria própria. Pode atender vários tenants ou um tenant dedicado. O sistema deverá permitir:
- implantação e atualização independentes;
- distribuição gradual por anéis de rollout;
- feature flags por tenant/célula;
- canary e validação automatizada;
- rollback de aplicação e configuração;
- migração planejada de tenants entre células;
- limites de blast radius;
- testes de recuperação e failover;
- compatibilidade de versões de schemas, eventos e conectores.

Não criar uma célula por cliente por padrão. O custo operacional de cada modelo deve ser medido e refletido no plano comercial.

### 33.5 Bortys Connect — Hybrid Agent Runtime

O Local Connector Agent evolui para um runtime controlado de integração, não para um agente de acesso remoto irrestrito.

Requisitos:
1. Identidade criptográfica própria por instalação, registro, rotação e revogação.
2. Comunicação outbound criptografada; nenhuma porta de entrada pública deve ser requisito padrão.
3. Pareamento explícito com tenant, unidade, ambiente e conector.
4. Manifesto declarativo de capacidades, permissões, dependências e versões.
5. Adaptadores executados em sandbox ou processo isolado, conforme risco.
6. Separação entre operações de leitura, escrita e execução administrativa.
7. Cofre/armazenamento protegido de credenciais, sem exposição em logs ou interface.
8. Buffer local limitado, criptografado e com política de expiração.
9. Checkpoints, cursor de CDC, retomada, deduplicação e reprocessamento.
10. Atualizações assinadas, compatibilidade de versão, rollback e política de suporte.
11. Telemetria de saúde, atraso de sincronização, falhas, consumo e versão.
12. Controle de recursos, concorrência, backpressure e circuit breaker.
13. Revogação remota e desligamento seguro.
14. Auditoria de comandos, consultas, registros lidos/alterados e identidade solicitante.
15. Modo degradado explícito: informar quais operações continuam, ficam enfileiradas ou são bloqueadas durante desconexão.

O agente não poderá executar shell arbitrário por padrão. Operações administrativas exigem capacidade separada, escopo específico, aprovação e evidência.

### 33.6 Conectividade por capacidade e não por marca

O Registry de conectores deverá descrever capacidades reais do sistema externo, não apenas seu nome comercial.

Cada conector declara:
- entidades e operações suportadas;
- leitura, escrita, streaming e CDC disponíveis;
- autenticação e escopos;
- limites, paginação e rate limits;
- semântica de exclusão e atualização;
- ordenação e garantias de entrega;
- campos obrigatórios e opcionais;
- limites conhecidos e incompatibilidades;
- versões testadas;
- origem e proveniência;
- estratégia de reconciliação;
- nível de confiança e status de certificação.

A Unified API Layer não pode fingir equivalência funcional entre fornecedores. Capacidades ausentes ou parciais devem permanecer explícitas.

### 33.7 Data Synchronization & Reconciliation

Toda sincronização precisa definir fonte de verdade por entidade e, quando necessário, por campo ou operação.

Contratos mínimos:
- direção: inbound, outbound ou bidirecional com regras explícitas;
- frequência e latência esperada;
- cursor/checkpoint;
- idempotency key;
- versão de schema;
- ordenação por agregado quando necessária;
- resolução de conflito;
- tombstones e exclusão;
- retenção e replay;
- dead-letter e política de retry;
- reconciliação periódica;
- métricas de atraso, divergência e completude.

CDC é mecanismo de captura de alterações, não uma política de sincronização completa. A Bortys precisa mapear, validar, autorizar, deduplicar e reconciliar o que recebe. Quando CDC não estiver disponível, priorizar API/webhook, polling incremental e arquivos; RPA permanece último recurso.

### 33.8 Reliable Event Delivery — Outbox, Inbox e idempotência

Toda operação que grava estado de negócio e precisa publicar evento deve usar Transactional Outbox ou mecanismo equivalente que preserve atomicidade entre a alteração e o registro do evento.

O padrão transversal inclui:
- outbox gravada na mesma transação do estado de negócio;
- relay assíncrono com retry e backoff;
- identificador estável do evento;
- consumidores idempotentes com Inbox/deduplicação;
- sequência por agregado quando a ordem for requisito;
- dead-letter com motivo e contexto;
- replay controlado e auditável;
- retenção e política de limpeza;
- observabilidade de idade da fila, tentativas e eventos bloqueados;
- reconciliação entre estado de negócio e eventos pendentes.

Não prometer exactly-once end-to-end. O contrato padrão será entrega pelo menos uma vez, deduplicação e efeitos idempotentes. Operações síncronas críticas continuam exigindo confirmação transacional no serviço responsável; eventos não substituem essa confirmação.

### 33.9 Observability, SLO e FinOps por tenant

A observabilidade precisa permitir responder: qual cliente foi afetado, qual operação falhou, qual sistema externo está atrasado, quanto custa servir esse tenant e qual ação recupera o fluxo.

Dimensões mínimas:
- tenant, unidade, célula, módulo e ambiente;
- request/trace/correlation ID;
- usuário e identidade técnica efetiva;
- conector, fornecedor e versão;
- workflow, evento e execução;
- latência, erro, retry, fila e atraso;
- custo de infraestrutura, armazenamento, IA e integrações;
- consumo de quotas e créditos;
- origem e classificação de dados.

Criar SLOs por capacidade crítica: disponibilidade de API, sucesso de reserva, atraso de sincronização, entrega de notificações, conclusão de workflows e tempo de recuperação. Definir error budgets e alertas operacionais.

FinOps deve apurar custo unitário por tenant, módulo, célula e operação, incluindo custo compartilhado alocado por critério documentado. Usar esses dados para detectar tenants com consumo anômalo, proteger margem e fundamentar planos Enterprise. Não expor custo interno sensível a outros tenants.

### 33.10 Segurança e governança operacional

- Identidade de workload separada da identidade humana solicitante.
- Privilégio mínimo e credenciais de curta duração quando suportadas.
- Segredos fora de código, logs, manifests públicos e arquivos exportados.
- Segregação de ambientes e dados reais em desenvolvimento.
- Políticas de região, residência e retenção.
- Criptografia em trânsito e repouso; chaves dedicadas quando justificadas.
- DLP e classificação de dados entre conectores, arquivos, IA e canais.
- Inventário de dependências, SBOM e verificação de assinatura de artefatos.
- Testes de isolamento e acesso negativo automatizados.
- Plano de resposta a incidentes e revogação de agente/conector.
- Backup, restauração e disaster recovery testados por célula.

### 33.11 Decisões arquiteturais resultantes

1. Manter aplicação modular e banco compartilhado como ponto de partida; não adotar microserviços ou células prematuramente.
2. Projetar contratos de tenant placement e isolamento desde a fundação para permitir evolução Pool → Bridge → Silo.
3. Separar Control Plane e Data/Execution Plane logicamente, mesmo que inicialmente compartilhem parte da infraestrutura.
4. Tratar o agente local como runtime de conectores com identidade, capacidades, sandbox, checkpoints e revogação.
5. Padronizar Outbox/Inbox, idempotência, replay e reconciliação para eventos e sincronizações.
6. Medir custo e qualidade por tenant e capacidade antes de alterar planos ou infraestrutura.
7. Preservar um único produto, base de código e governança entre modelos de hospedagem.
8. Adotar serviços cloud gerenciados quando reduzirem custo e risco, sem tornar contratos internos dependentes de APIs proprietárias irreversíveis.

**Status:** especificação arquitetural proposta. Não representa implementação, certificação de segurança, capacidade de operar células dedicadas ou suporte comercial já disponível.

## 34. Bortys Integration Fabric — iPaaS, Unified APIs, CDC e conectividade governada

**Escopo:** padrões observados em Workato, MuleSoft, Boomi, n8n, Merge, Apideck, Nango, Debezium e Airbyte. A proposta é fortalecer o Bortys Connect e os motores existentes, não criar uma coleção de produtos de integração desconectados. Todas as ferramentas externas exigem avaliação de licença, segurança, custo e adequação antes de adoção.

### 34.1 Objetivo e princípio arquitetural

O Bortys Integration Fabric é a camada coordenadora de conectividade entre o Core Bortys e sistemas externos. Deve oferecer uma experiência consistente para descobrir, autorizar, configurar, testar, executar, monitorar, reconciliar e desativar integrações.

O Fabric não será:
- um segundo ERP ou banco de dados;
- uma API unificada que apaga diferenças dos fornecedores;
- um iPaaS genérico que substitui o Process Studio;
- um CDC obrigatório para qualquer origem;
- um executor irrestrito de scripts ou RPA.

Ele integra os componentes já previstos: Connector Registry, Native Connector Layer, Unified API Layer, Local Connector Agent, Sync Policy Manager, Event Fabric, Automation Runtime, Credential Governance e Observability.

### 34.2 Camadas de conectividade

**Camada 1 — Native Connectors**
- adaptadores mantidos e testados pela Bortys para integrações prioritárias;
- operações específicas e profundas do fornecedor;
- controle de versão, compatibilidade, limites, autenticação e testes;
- suporte a leitura, escrita, eventos, anexos e operações especiais conforme capacidade real.

**Camada 2 — Unified API Providers**
- integração com provedores de APIs unificadas para acelerar cobertura de categorias;
- mapeamento para modelos canônicos Bortys;
- preservação de extensões, campos e relações específicos;
- passthrough controlado para endpoints que não estejam cobertos;
- identificação explícita de cobertura Live, Beta, Auth-only ou equivalente.

**Camada 3 — Universal API / Custom Connector**
- REST, GraphQL, SOAP, OpenAPI, OAuth, API keys e webhooks;
- configuração assistida com validação de schema;
- operações e campos definidos por contrato;
- teste de conectividade e escopo antes de ativação;
- adaptadores customizados versionados e aprovados.

**Camada 4 — Local Connector Agent**
- bancos locais, sistemas legados, arquivos e recursos internos;
- CDC quando suportado e seguro;
- polling incremental, exportação e adaptadores especializados como alternativas;
- execução limitada por manifesto de capacidades e permissões.

**Camada 5 — Managed Integration Runtime**
- execução de sincronizações, transformações e ações assíncronas;
- filas, workers, retry, rate limits, checkpoints e observabilidade;
- runtime externo ou open-source somente atrás de contratos Bortys e após auditoria de licença;
- nenhuma dependência de runtime externo como fonte de verdade do negócio.

### 34.3 Unified API sem perda semântica

A normalização deve reduzir complexidade sem apagar diferenças relevantes.

O modelo canônico Bortys define conceitos compartilhados, como pessoa, empresa, contato, produto, serviço, pedido, fatura, funcionário e evento. Cada adaptador mantém:
- identificador e versão do modelo canônico;
- identificador nativo do registro;
- fornecedor, conta e conexão de origem;
- mapeamento de campos e tipos;
- campos não mapeados e extensões específicas;
- relações e cardinalidade;
- semântica de status e transições;
- operações realmente suportadas;
- proveniência e timestamp de origem;
- política de atualização e conflito.

A Bortys não deve converter status diferentes em um único status genérico se isso alterar o significado operacional. Transformações precisam ser explícitas, reversíveis quando possível e auditáveis.

### 34.4 Capability Matrix e Integration Readiness

Cada integração deverá possuir uma matriz de capacidades verificável por fornecedor, versão, conta e configuração.

Dimensões:
- autenticação e escopos;
- leitura, criação, atualização e exclusão;
- operações em lote;
- paginação e limites de API;
- webhooks e verificação de assinatura;
- polling e sincronização incremental;
- CDC e tipos de operação capturados;
- anexos e arquivos;
- campos personalizados;
- relações entre entidades;
- operações transacionais;
- idempotência suportada;
- rate limits e quotas;
- latência e frequência esperadas;
- limitações conhecidas e requisitos de plano do fornecedor.

Estados de maturidade sugeridos:
- **Available:** capacidade implementada e testada.
- **Limited:** capacidade parcial com limitações declaradas.
- **Beta:** disponível sob restrições e monitoramento reforçado.
- **Auth-only:** autenticação disponível, mas sem mapeamento/ação de domínio.
- **Unavailable:** não suportada.
- **Degraded:** temporariamente indisponível ou com qualidade abaixo do esperado.

A interface de conexão deve mostrar o que será sincronizado, em qual direção, com qual frequência, quais permissões são solicitadas e quais recursos ficarão indisponíveis.

### 34.5 Integration Setup Assistant

A configuração deverá ser progressiva:
1. Usuário seleciona fornecedor ou tipo de sistema.
2. Bortys identifica método de conexão e requisitos.
3. Usuário autoriza a conexão ou configura credenciais.
4. Bortys testa autenticação, escopos, limites e conectividade.
5. Bortys descobre entidades e capacidades disponíveis.
6. Usuário confirma direção, fonte de verdade e escopo.
7. Bortys propõe mapeamento e regras de sincronização.
8. Simulação/preview apresenta amostra, conflitos e impacto.
9. Ativação cria conexão versionada e monitorada.
10. Painel acompanha saúde, atraso, falhas, consumo e reconciliação.

A automação pode sugerir mapeamentos, mas não deve ativar escrita, exclusão ou sincronização bidirecional sem confirmação explícita e validação de autorização.

### 34.6 Sync & Replication Modes

O sistema deve suportar, conforme a origem:
- full refresh;
- incremental por cursor/timestamp;
- CDC baseado em log;
- webhook/event-driven;
- polling agendado;
- importação/exportação de arquivos;
- sincronização sob demanda.

Cada stream define modo de leitura e modo de escrita separadamente. Exemplo: incremental append, incremental com deduplicação, full refresh append ou full refresh overwrite. O modo de destino não deve ser inferido automaticamente do modo de origem.

Contratos:
- snapshot inicial e janela de consistência;
- cursor e checkpoint persistentes;
- histórico de schema;
- tratamento de INSERT, UPDATE e DELETE;
- tombstones;
- deduplicação por chave estável;
- backfill e reprocessamento;
- schema drift e compatibilidade;
- política de retenção de logs/offsets;
- limites de carga e backpressure;
- reconciliação por contagem, chave e hash quando aplicável.

CDC exige suporte e configuração apropriados na origem, permissões, retenção de logs e capacidade de manter offsets/schema history. Se a origem não atender esses requisitos, a conexão deve usar alternativa documentada, sem simular CDC.

### 34.7 Integration Workflow Runtime

O runtime de integração executa processos de conectividade sob políticas:
- filas e workers escaláveis;
- concorrência limitada por tenant, fornecedor e conexão;
- rate limit e retry com backoff;
- circuit breaker e timeout;
- checkpoint e retomada;
- idempotência e deduplicação;
- dead-letter e replay autorizado;
- isolamento de execução e limites de recursos;
- tracing e correlação ponta a ponta;
- versões fixadas de adaptadores e mapeamentos.

O Process Studio continua sendo a experiência Bortys para processos de negócio. O Integration Runtime executa tarefas técnicas de integração. Não duplicar o motor de processos de negócio dentro da camada de conectividade.

### 34.8 Credential & Connection Governance

- credenciais criptografadas e fora de logs;
- OAuth com escopos mínimos e refresh controlado;
- rotação, expiração, revogação e reconexão;
- separação por tenant, unidade, ambiente e conexão;
- identidade do usuário que autorizou e identidade técnica de execução;
- auditoria de acesso e operações;
- aprovação adicional para permissões de escrita ou administrativas;
- políticas de residência, retenção e sub-processadores;
- desconexão que revoga tokens e trata dados sincronizados segundo política contratual.

Credenciais de um cliente nunca podem ser reutilizadas em outro tenant ou ambiente.

### 34.9 Connector SDK, Certification & Marketplace

O SDK deverá permitir adaptadores próprios com:
- manifesto declarativo;
- schemas e contratos versionados;
- autenticação e escopos;
- operações, triggers e eventos;
- testes de contrato e fixtures;
- testes de isolamento, concorrência, falha e rate limit;
- telemetria e logs estruturados;
- SBOM, licença e dependências;
- assinatura, publicação, revisão e rollback.

Conectores de terceiros devem operar em sandbox ou processo isolado, com permissões explícitas. O marketplace de conectores só será habilitado após existir revisão de segurança, compatibilidade, suporte, política de atualização e responsabilidade por dados.

### 34.10 Política de adoção de ferramentas externas

A Bortys poderá usar componentes externos como motores de execução, autenticação ou sincronização, desde que:
1. os contratos e a experiência de usuário permaneçam sob controle Bortys;
2. seja possível substituir o fornecedor sem reescrever o domínio;
3. licença permita o uso pretendido, inclusive distribuição, hospedagem, white-label e configuração por clientes;
4. custos por conexão, execução, volume e suporte sejam conhecidos;
5. dados e credenciais permaneçam sob política de segurança Bortys;
6. exista estratégia de migração e saída;
7. o componente não se torne fonte de verdade de entidades e transações de negócio.

**Atenção a licenças:** software source-available ou fair-code não equivale automaticamente a open-source OSI nem autoriza incorporação comercial/white-label. A licença e os termos vigentes devem ser revisados antes de qualquer decisão de produto.

### 34.11 Decisões estratégicas

1. Bortys Connect será o produto e a experiência de conectividade; motores externos serão implementações substituíveis.
2. Priorizar conectores nativos para os sistemas de maior relevância comercial e profundidade operacional.
3. Usar Unified APIs para acelerar cobertura, preservando passthrough e extensões nativas.
4. Usar iPaaS externo para automações complexas ou integrações de cauda longa quando custo/licença forem favoráveis; não como núcleo obrigatório do Core.
5. Usar Debezium/Airbyte ou alternativas como referências e componentes possíveis para captura/replicação, não como política universal de sincronização.
6. Não embutir n8n, Nango ou qualquer runtime sem análise jurídica, técnica, de segurança e custo.
7. Não prometer “conecte qualquer sistema em um clique”. A experiência deve diagnosticar capacidades, pré-requisitos e limitações com transparência.

**Status:** arquitetura proposta. Não significa que conectores, SDK, marketplace, runtimes ou assistente de configuração estejam implementados ou homologados.

## 35. Public Sector Interoperability & Government Deployment

**Objetivo:** permitir que a Bortys seja contratada por empresas privadas e, futuramente, por órgãos e entidades públicas, sem criar uma plataforma paralela. Esta seção especifica preparação arquitetural e requisitos de produto; não declara habilitação para contratação pública, integração homologada ou conformidade certificada.

### 35.1 Princípio: um Core, perfis de implantação e governança

A Bortys manterá um único Core, com perfis de implantação configuráveis:
- **Business:** empresas privadas e prestadores.
- **Public:** órgãos, secretarias, autarquias, fundações e entidades públicas.
- **Enterprise:** grandes organizações, grupos e redes complexas.

Os perfis não são forks nem produtos independentes. Podem ativar políticas específicas de identidade, segregação, auditoria, retenção, residência, disponibilidade, suporte, integração, acessibilidade e gestão contratual. A ativação de um perfil não substitui análise jurídica, edital, contrato, habilitação técnica ou requisitos particulares do órgão.

### 35.2 Government Integration Framework

O Bortys Integration Fabric deverá suportar integração governamental por capacidades verificadas, não por promessa genérica de compatibilidade.

Caminhos de integração, em ordem preferencial:
1. API/web service oficial, com credencial, escopo e autorização institucional.
2. Webhooks/eventos oficiais quando disponíveis.
3. Exportação/importação estruturada e agendada, com validação, proveniência e reconciliação.
4. Agente local para sistemas legados, somente com autorização formal, manifesto restrito e trilha de auditoria.
5. Acesso direto a banco de dados apenas quando expressamente autorizado pelo controlador/operador e tecnicamente aprovado; nunca presumir acesso por ser sistema público.
6. RPA apenas como exceção temporária, com análise de risco e sem contornar controles de acesso.

Cada conector governamental terá Capability Matrix por órgão, sistema, versão, ambiente e credencial, cobrindo autenticação, autorização, leitura/escrita, operações, eventos, limites, dados, homologação, suporte, dependências contratuais e restrições de uso.

### 35.3 Government Identity, Security & Data Governance

Requisitos adicionais:
- identidade institucional e identidade técnica de integração separadas da identidade do usuário humano;
- autenticação forte, certificados digitais e federação de identidade quando exigidos pelo sistema;
- segregação por órgão, secretaria, unidade, contrato, ambiente e finalidade;
- privilégio mínimo e escopos aprovados pelo órgão controlador;
- registro de quem autorizou, quem executou, em nome de qual órgão, com qual finalidade e quais dados/ações foram envolvidos;
- criptografia, rotação e revogação de credenciais;
- homologação separada de produção e promoção controlada;
- trilha de auditoria protegida contra alteração;
- retenção, descarte, exportação e resposta a incidentes conforme lei, política pública e contrato;
- classificação de dados e controles reforçados para dados pessoais sensíveis;
- acessibilidade, disponibilidade, continuidade, backup, recuperação e suporte conforme edital/contrato.

A Bortys não presume que consentimento seja a base legal adequada para todo tratamento público. Finalidade, competência, atribuição de controlador/operador e base legal devem ser estabelecidas pelo órgão e avaliadas juridicamente, observando LGPD e legislação aplicável.

### 35.4 Public Sector Data & Process Interoperability

O modelo de integração deverá preservar identificadores, códigos, classificações e semântica do sistema de origem. Para cada fluxo, documentar:
- sistema de origem e sistema de destino;
- controlador, operador e responsável técnico;
- finalidade e base legal informadas pelo órgão;
- entidades, campos, classificações e identificadores;
- fonte de verdade por domínio;
- direção e frequência de sincronização;
- regras de conflito, correção, exclusão e reconciliação;
- trilha de auditoria e retenção;
- contrato de API/schema e versão;
- ambiente e evidências de homologação.

Padrões e formatos governamentais serão incorporados conforme o domínio e a especificação oficial aplicável, sem assumir que um único padrão resolva todos os setores. Em saúde, avaliar RNDS, HL7 FHIR, modelos nacionais de informação, CNES, CNS e sistemas de regulação. Em outros domínios, avaliar padrões e serviços oficiais de identidade, documentos, processos, finanças, compras, transferências e dados abertos.

### 35.5 Caso de referência: Porto Alegre / RS — GERCON e ecossistema municipal de saúde

A pesquisa pública identificou um caso concreto de integração que deverá orientar a avaliação de conectores públicos:

- A Prefeitura de Porto Alegre informa que o Complexo Regulador da Saúde é desenvolvido pela Secretaria Municipal de Saúde em parceria com a Procempa e reúne GERCON, GERINT e GERPAC.
- GERCON gerencia solicitações, filas, consultas e exames ambulatoriais. O FAQ municipal Gercon APS (julho de 2025) descreve a Agenda APS para disponibilidades de profissionais de Medicina, Enfermagem, Odontologia e, em unidades que dispõem do profissional, Farmácia, incluindo consultas de demanda espontânea, programadas e agendadas.
- O ecossistema municipal também inclui DIS e Sentinela. O Prontuário do Cidadão reúne dados de diferentes sistemas e controla o acesso profissional por perfil e contexto assistencial; o acesso do cidadão utiliza autenticação GOV.BR.
- A Procempa publicou características técnicas históricas do GERCON, incluindo Java, AngularJS, Keycloak e Oracle, além de integrações com sistemas municipais/estaduais. Esses dados são referências documentais datadas, não garantia da arquitetura atual.
- O fórum técnico estadual de integrações GERINT/GERCON documenta fluxo de solicitação de chaves, termos, acesso à homologação, testes com dados inseridos no ambiente e posterior solicitação de produção mediante evidências. A página disponibilizou referência a um manual GERCON - Serviços de Integração versão 6.9 em dezembro de 2025. A existência de manual e fluxo de chaves não significa API pública aberta ou acesso automático; credenciais e habilitação dependem do estabelecimento e da autoridade responsável.

**Implicação de produto:** a Bortys não deve substituir GERCON, Agenda APS ou Prontuário do Cidadão. A oportunidade está em integrar fluxos administrativos e de continuidade autorizados, reduzir retrabalho e oferecer acompanhamento operacional complementar, respeitando o sistema oficial como fonte de verdade nos domínios que lhe pertencem. Qualquer dado clínico ou ação assistencial requer autorização, finalidade, escopo e governança específicos. A Bortys não toma decisões clínicas nem altera filas, prioridades ou agendamentos regulados sem autorização e contrato explícitos.

### 35.6 Saúde pública: padrões e limites

Para integrações com saúde pública:
- avaliar RNDS e os guias oficiais de implementação, que descrevem credenciamento e serviços web e especificações baseadas em HL7 FHIR R4;
- avaliar e-SUS Regulação, SISREG e os modelos de informação de regulação aplicáveis;
- não presumir que o sistema municipal utilize e-SUS APS como sistema primário apenas porque integra com a RNDS;
- não acessar diretamente bancos de sistemas governamentais sem autorização expressa;
- separar dado administrativo, operacional e clínico;
- exigir finalidade, minimização, controle contextual, auditoria e retenção;
- não usar a IA para diagnóstico, prescrição, classificação clínica autônoma ou alteração de prioridade regulatória.

### 35.7 Public Sector Deployment & Contract Readiness

A preparação para contratação pública é uma frente distinta da conectividade técnica. O produto deverá poder demonstrar, conforme o objeto e o edital:
- arquitetura, escopo e limites do serviço;
- matriz de requisitos e evidências;
- segurança, privacidade, continuidade e recuperação;
- acessibilidade e interoperabilidade;
- níveis de serviço, suporte, incidentes e manutenção;
- portabilidade, exportação e encerramento contratual;
- subcontratados, dependências, licenças e localização do tratamento;
- documentação, treinamento, implantação e critérios de aceite;
- métricas de desempenho e relatórios auditáveis.

Não declarar conformidade, certificação, habilitação ou atendimento a edital sem evidência verificável. A estratégia comercial deverá mapear requisitos da Lei 14.133/2021, LGPD, LAI, normas setoriais e regras específicas do ente contratante com assessoria jurídica especializada.

### 35.8 Decisões arquiteturais

1. Um único Core Bortys com perfis Business, Public e Enterprise.
2. Government Connector Framework como especialização do Integration Fabric, sem novo motor de integração.
3. API oficial e homologação como caminho preferencial; agente local apenas quando autorizado e necessário.
4. Capacidade e limitações de cada integração publicadas na Capability Matrix.
5. Segregação por órgão, unidade, contrato, ambiente e finalidade.
6. Auditoria de identidade humana, identidade técnica, autorização, dados e ação.
7. Preservar sistemas públicos como fontes de verdade quando designados pelo órgão.
8. Não confundir interoperabilidade com permissão de acesso, nem integração técnica com habilitação para contratação.
9. Não prometer conectores governamentais antes de autorização, documentação, testes e homologação.
10. Priorizar conectores reutilizáveis entre órgãos e municípios, sem ignorar variações locais.

**Status:** especificação proposta com estudo de caso documental GERCON/Porto Alegre. Não há integração Bortys–GERCON implementada, autorizada ou homologada.

## 36. Cross-Ecosystem Integration Strategy — Public & Private

**Objetivo:** transformar o Bortys Integration Fabric em uma camada de interoperabilidade multissetorial, conectando ecossistemas públicos e privados sem acoplar o Core a um fornecedor ou vertical. Esta seção consolida descoberta documental inicial; não declara conectores implementados, homologados ou comercialmente disponíveis.

### 36.1 Domínios cobertos

A matriz de integração deve contemplar continuamente:
1. ERP, gestão empresarial e contabilidade.
2. Financeiro, bancos, pagamentos, cobrança, split e conciliação.
3. Fiscal, NF-e, NFS-e, CT-e e obrigações/documentos correlatos.
4. CRM, marketing, vendas, atendimento e automação.
5. Comunicação: WhatsApp Business Platform, e-mail, SMS, voz e notificações.
6. Agenda, produtividade, identidade corporativa e colaboração.
7. E-commerce, marketplaces, catálogo, pedidos e assinaturas.
8. Logística, frete, rastreamento, estoque e fulfillment.
9. Saúde privada e pública, clínicas, laboratórios, regulação e interoperabilidade nacional.
10. Governo: identidade, compras, contratos, transferências, processos, finanças, serviços e dados abertos.
11. RH, folha, ponto, benefícios e gestão de equipes.
12. Documentos, assinatura eletrônica/digital, armazenamento e gestão documental.
13. Educação, associações, franquias, facilities, construção, indústria, agronegócio e outros sistemas verticais.
14. Bancos de dados, data warehouses, BI, plataformas analíticas e sistemas legados.

### 36.2 Estratégias de conectividade

A escolha não será uniforme:
- **Native Connector:** para fluxos de alto valor, transações críticas, domínio recorrente e controle profundo.
- **Unified API:** para acelerar cobertura de uma categoria quando modelos comuns forem suficientes; preservar gaps, maturidade e dependência do agregador.
- **Custom API Connector:** OpenAPI/REST, GraphQL, SOAP ou protocolo documentado do fornecedor.
- **Webhook/Event Connector:** ingestão autenticada, validação de assinatura, deduplicação, ordenação parcial e reconciliação.
- **File/Data Connector:** CSV, XLSX, XML, JSON, OFX, CNAB e layouts setoriais versionados, com validação, quarentena e relatório de rejeições.
- **Local Connector Agent:** para sistemas locais/legados, com autorização, identidade própria, escopo mínimo, atualização segura, telemetria e revogação.
- **CDC/Replication:** somente quando a fonte e o contrato permitirem captura consistente; checkpoints, schema history, retenção e reconciliação são obrigatórios.
- **RPA:** exceção controlada e temporária, não substituto preferencial de API ou interface contratada.

### 36.3 Cross-Ecosystem Capability Matrix

Cada integração deve registrar:
- fornecedor, produto, segmento, país, versão e modalidade de implantação;
- dono da relação/credencial e processo de autorização;
- documentação oficial, SDK, OpenAPI, ambiente de teste e suporte;
- autenticação, OAuth scopes, certificados, MFA e rotação;
- entidades e operações cobertas, leitura/escrita, bulk, busca e paginação;
- webhooks, polling, CDC, exportação/importação e latência;
- limites, quotas, rate limits, custos, planos e restrições comerciais;
- semântica, IDs externos, campos customizados e extensões;
- idempotência, retries, ordenação, exclusões e tratamento de conflitos;
- cobertura por versão e testes de contrato;
- SLA, status page, política de breaking changes e ciclo de vida;
- requisitos legais, privacidade, localização, retenção e sensibilidade;
- esforço inicial, custo recorrente, manutenção e potencial de reutilização;
- estado de maturidade: Discovered, Documented, Designed, Implemented, Tested, Certified/Homologated, Production, Deprecated.

### 36.4 Regras para integração e fonte de verdade

1. Definir fonte de verdade por entidade/campo, não apenas por sistema inteiro.
2. Proibir sincronização bidirecional implícita; cada direção e campo exige regra explícita.
3. Mapear IDs externos e internos com identidade estável e tenant-scoped.
4. Preservar valores, moedas, timezone, unidades, status, códigos e semântica de origem.
5. Usar inbox/outbox, idempotency keys, deduplicação e reconciliação periódica.
6. Webhooks sinalizam mudanças; não presumir entrega única, ordenada ou completa.
7. Polling deve usar cursores/checkpoints e backoff, respeitando quotas.
8. Operações financeiras e de reserva exigem confirmação transacional e reconciliação.
9. Nunca armazenar credenciais em configurações abertas, logs ou prompts.
10. Desconexão/revogação deve interromper tarefas e preservar histórico auditável.

### 36.5 Aprendizados concretos da auditoria inicial

- **Omie:** API com catálogo amplo de serviços/operações; recomenda carga inicial por listagem, mudanças via webhook e consulta de detalhes. Possui limites e condições de plano. Bom candidato a conector ERP nativo.
- **Bling:** API REST v3 com OAuth 2.0; processo de homologação para aplicações; limites divulgados pelo fornecedor e regras de bloqueio. Bom candidato para e-commerce/ERP, com homologação como gate.
- **Conta Azul:** API REST com OAuth 2.0, escopos por empresa e limites por conta conectada. A documentação consultada indica restrições por plano e, no material técnico consultado, ausência de webhooks; projetar polling eficiente até confirmar o estado atual com o fornecedor.
- **Asaas:** APIs para cobranças, Pix, boleto, cartão, assinaturas, split, subcontas e webhooks; candidato prioritário para cobrança e recebimento.
- **Mercado Pago:** OAuth permite que a aplicação obtenha/renove tokens para operar em nome de vendedores; avaliar checkout, pagamentos, webhooks, marketplace/split e requisitos de cada produto antes de consolidar o adaptador.
- **RD Station CRM:** API REST e webhooks; acesso e recursos variam por plano, e payloads de webhook possuem estrutura definida pelo fornecedor.
- **WhatsApp Business Platform:** integração oficial com APIs, webhooks, políticas, limites e modelos de mensagem. Deve ser canal governado e não um bypass das políticas da Meta.
- **Google Calendar:** push notifications por webhook HTTPS; canais expiram e notificações podem ser perdidas, portanto exige renovação de canais e sincronização de recuperação.
- **WooCommerce:** REST API para dados de loja e Store API pública para recursos de carrinho/checkout sem expor dados sensíveis; credenciais e permissões dependem do usuário configurador.
- **Correios:** catálogo combina APIs públicas acessíveis com login e APIs privadas que dependem de contrato/permissão.
- **Compras.gov.br:** API pública de dados abertos com catálogo de módulos/endpoints e manual; útil para transparência, análise e inteligência de oportunidades, não equivale a autorização para operar processos de compra.
- **Transferegov.br:** manual específico para integração de sistemas externos de compras eletrônicas; processo formal e condições próprias.
- **NFS-e Nacional:** manuais atuais de APIs para contribuintes e municípios, compartilhamento e cadastro; oportunidade transversal, mas cada operação depende do papel, credenciamento e regra aplicável.
- **RNDS:** REST/FHIR R4, credenciamento e autenticação; guias específicos por modelo. Não é uma API genérica aberta a qualquer consumidor.
- **GOV.BR Identidade Digital:** integração é restrita a órgãos e entidades públicas elegíveis, solicitada por gestor público; não tratar Login Único como serviço OAuth aberto para qualquer SaaS privado.

### 36.6 Priorização de portfólio

A primeira onda deve equilibrar reutilização e capacidade de provar valor:
- ERP/gestão: Omie, Bling, Conta Azul.
- Cobrança/pagamentos: Asaas e Mercado Pago.
- Comunicação: WhatsApp Business Platform e e-mail transacional.
- Agenda/produtividade: Google Calendar e Microsoft Graph.
- CRM/marketing: RD Station CRM.
- Comércio: WooCommerce; avaliar Shopify, VTEX e Mercado Livre em onda posterior.
- Logística: Correios e agregadores de frete após validar demanda.
- Governo: Compras.gov.br dados abertos, Transferegov e NFS-e Nacional; GOV.BR apenas em parceria/contrato com órgão elegível.
- Saúde: RNDS e sistemas municipais/estaduais, incluindo GERCON, sob credenciamento e autorização.

A ordem final depende da auditoria de mercado e da base instalada dos sistemas, demanda observada, telemetria da Bortys, viabilidade de credenciais, custo de suporte e economia unitária. Conversas com clientes são complementares e só devem ser usadas para resolver lacunas específicas que não possam ser respondidas por essas evidências. O número de APIs ou endpoints, isoladamente, não determina prioridade.

### 36.7 Política de produto

- Catálogo de integrações com capacidades, pré-requisitos, planos, limitações e status de homologação.
- Setup Assistant com OAuth seguro, validação de permissões, teste de conexão e diagnóstico.
- Sandbox e dados sintéticos quando o fornecedor oferecer; quando não oferecer, ambiente de demonstração isolado e testes sem escrita destrutiva.
- Versionamento de adaptadores e contratos, testes de regressão e rollout gradual.
- Integração certificada/homologada somente quando houver aprovação formal do fornecedor/órgão.
- Integrações comunitárias ou de terceiros identificadas como tal, sem prometer SLA que não controlamos.
- Cada conector deve ser sustentável, observável, reversível e desconectável sem aprisionar dados do cliente.

**Status:** auditoria documental inicial de múltiplos ecossistemas. Próxima evolução é validar cobertura por endpoint/operação, termos, custos, limites, requisitos de produção e demanda real; nenhuma integração deste inventário deve ser marcada como implementada por constar no Blueprint.


## 37. Market Capability Architecture — Cross-Ecosystem Audit

### 37.1 Purpose and scope

This section translates the broad market audit into reusable Bortys product capabilities. The audit covers eight connected ecosystems: (1) enterprise ERP and business management; (2) CRM, marketing and customer service; (3) vertical service operations and workforce; (4) commerce, marketplaces and distribution; (5) payments, finance and settlement; (6) integration and automation platforms; (7) AI agents and operational intelligence; (8) public-sector and institutional interoperability. Adjacent domains audited include education, construction, real estate, logistics, HR, healthcare, documents and digital signatures.

The objective is not to replicate every competitor or become the deepest specialist in every vertical. Bortys must provide a universal operational and relationship core, specialized domain extensions where semantics require them, and governed connectivity to specialist systems.

### 37.2 Cross-market findings and product implications

**A. ERP and business suites**
- Zoho One, Odoo, Bitrix24, HubSpot, TOTVS and Senior demonstrate that customers value integrated workflows across sales, finance, people, inventory, service and analytics.
- Product implication: preserve shared identity, relationship, transaction, financial reference, work-item and event contracts. Do not duplicate customer, product, order or employee records across modules.
- Bortys should support primary-system, connected-system and hybrid adoption; source of truth must be defined per entity/field and tenant.

**B. CRM, marketing and customer service**
- HubSpot, RD Station, Salesforce, Zendesk and Intercom show that CRM is no longer only contact storage: lead prioritization, pipeline, omnichannel inbox, ticketing, SLAs, knowledge, workflows, AI assistance, quality measurement and human handoff are commercially established capabilities.
- Product implication: separate Customer Engagement, Customer Service and Customer Recovery & Conversion as coordinated capabilities with distinct permissions, lifecycle states and metrics.
- AI must be evaluated through resolution, quality, escalation, conversion, customer experience and cost—not message volume alone.

**C. Vertical service operations and workforce**
- ServiceTitan and Jobber demonstrate end-to-end field-service operations: leads, estimates, quotes, scheduling, dispatch, technician/crew management, equipment history, inventory, purchasing, time, commissions, client portal, payments and job history.
- Trinks, Vagaro and Mindbody demonstrate appointment capacity, waitlists, subscriptions, packages, commissions, loyalty, resource scheduling and multi-location operations.
- iClinic demonstrates specialist workflows that combine agenda, patient communication, financial management, inventory, multi-clinic administration and clinical records. Clinical records, diagnosis and treatment decisions remain a regulated domain extension and must not be generalized into the horizontal core.
- Product implication: Universal Service Execution Engine with request, quote, approval, booking, work order, assignment, resources, materials, expenses, evidence, completion, invoice/payment, warranty and follow-up. Support both appointment-based and project/field-based work.
- Workforce capabilities should cover availability, skills, assignment, attendance references, absence, work evidence, commissions and variable compensation. Payroll calculation and statutory HR obligations should normally remain with specialist providers.

**D. Commerce and marketplace**
- Shopify, VTEX and WooCommerce demonstrate the need for catalog, variants/SKUs, pricing, promotions, cart/checkout, orders, inventory, fulfillment, subscriptions, reviews, seller operations, APIs and webhooks.
- GetNinjas demonstrates a lead-distribution/quote-request marketplace rather than immediate checkout.
- Product implication: a universal transaction and contracting engine must support (1) direct purchase, (2) reservation/booking and (3) request-for-quote/negotiation. Do not force service procurement into a product-cart model.
- Marketplace ranking, sponsored placement, seller onboarding, dispute handling, cancellation, refunds and attribution require explicit policies.

**E. Payments, finance and settlement**
- Asaas and Mercado Pago document charges, Pix, boleto, cards, subscriptions, split, subaccounts, refunds, chargebacks, disputes and webhooks.
- Product implication: distinguish order, charge, authorization, capture, confirmation, receipt, settlement, split transfer, refund, chargeback and reconciliation. A successful API response is not proof of settlement.
- Webhook ingestion must be authenticated, idempotent, replayable and reconciled. Preserve provider event IDs and raw evidence; do not promise exactly-once delivery.
- Bortys must not assume it is a payment institution or take on regulated custody/settlement responsibilities without a separately validated legal and partner model.

**F. Integration and automation**
- Workato, MuleSoft, Boomi, Make, Zapier, n8n, Merge and Apideck demonstrate connector catalogs, API abstraction, authentication, triggers/actions, workflow execution, monitoring and governance.
- Product implication: retain the Integration Fabric architecture and add connector capability/maturity metadata, lifecycle management, data provenance, permission scopes, contract tests, retries, dead-letter handling and reconciliation.
- Unified APIs accelerate coverage but can hide provider-specific gaps. Native connectors remain appropriate for high-value transactional domains. Passthrough/custom API and local agents cover exceptions and legacy systems.
- External runtimes must pass commercial-license, hosted-service, white-label, security, tenant-isolation, support and exit-strategy review before embedding.

**G. AI agents**
- Intercom Fin, Salesforce Agentforce, Microsoft Copilot Studio, Google Gemini Enterprise and ServiceNow demonstrate agent configuration, knowledge grounding, testing, deployment, workflow actions, human handoff, monitoring and governance.
- Product implication: Bortys Assistant is an execution layer, not merely a chatbot. It may propose or request actions, but authoritative services must validate tenant, identity, permission, business rules and current state before committing transactions.
- Maintain evaluation datasets, prompt/tool versions, action audit trails, usage budgets, fallback, quality metrics and safe escalation.

**H. Public-sector and institutional interoperability**
- Conecta gov.br, Compras.gov.br, Transferegov, SEI/Barramento, SIAFIC, NFS-e Nacional, RNDS and GOV.BR signature/identity expose distinct authorization, credential, homologation and legal boundaries.
- Product implication: separate public-data ingestion from authenticated institutional operations. Government APIs are not automatically available to private SaaS vendors; some are restricted to public bodies or formally authorized integrations.
- Government deployments require individual identities, least privilege, segregation of duties, immutable audit evidence, data lineage, environment separation, retention and formal homologation.
- SIAFIC and clinical/health integrations require domain-specific compliance and must not be represented as generic connectors.

### 37.3 Domain extensions and reusable capabilities

The audit supports the following capability families. These are architectural capabilities, not a mandate to build every vertical product immediately:

1. **Universal Service Execution:** requests, estimates, approvals, work orders, assignment, resources, field evidence, completion and warranty.
2. **Subscription & Entitlement:** subscriptions, prepaid packages, credits, vouchers, gift cards, benefit eligibility, consumption limits, renewals and arrears.
3. **Commission & Compensation:** versioned rules, split allocation, assistant participation, calculation memory, approval and professional transparency.
4. **Customer Benefits & Loyalty:** points, tiers, partner benefits, shared network benefits and redemption ledger.
5. **Revenue & Capacity Optimization:** utilization, idle capacity, controlled dynamic pricing, profitability and yield indicators.
6. **Customer Recovery & Conversion:** abandoned quotes, missed calls, canceled bookings, inactive customers, failed renewals and payment recovery.
7. **Supplier & Procurement:** supplier registry, quote collection, purchase approvals, purchase orders, receiving and cost allocation.
8. **Multi-Party Operations:** contracting parties, beneficiaries, sellers, partners, subcontractors, units and revenue allocation.
9. **Reputation & Trust:** reviews, responses, dispute workflows, verified transaction context and moderation.
10. **Institutional Interoperability:** organization-controlled credentials, formal authorization, protocol adapters, homologation evidence and segregated execution.

Before creating a new engine, map it against existing Universal Business Core, Process Studio, Context Graph, Work Items, Event Fabric, Integration Fabric and financial ledgers. Extend existing contracts where possible; avoid parallel ledgers and duplicated workflow runtimes.

### 37.4 Transactional and financial invariants

- Every transaction has a tenant-scoped idempotency key and a durable lifecycle.
- Reservation, order, quote acceptance and financial state transitions are server-authoritative.
- Payment state and settlement state are separate.
- Split distribution is not complete until the provider confirms settlement for each recipient.
- Refund and chargeback events must reconcile against the original charge and any split recipients.
- External event delivery is at-least-once unless the provider contract explicitly guarantees otherwise; consumers must deduplicate and reconcile.
- Webhook payloads must tolerate additive fields and unknown enum values without breaking ingestion.
- Failed notifications must not silently roll back a committed business transaction.
- Financial records use append-only evidence/ledger patterns; corrections are compensating entries, not destructive edits.

### 37.5 Product boundaries and exclusions

- Bortys is not automatically a full accounting, tax, payroll, clinical-record, banking, payment-institution, government identity or public procurement system.
- Specialist capabilities may be connected, embedded through licensed providers, or implemented as regulated domain extensions after legal and operational validation.
- A public API, public dataset or published documentation does not imply permission to write, transact, authenticate citizens, access restricted data or act on behalf of an institution.
- No connector is considered production-ready merely because its API was discovered or documented.

### 37.6 Market audit evidence register

Primary evidence reviewed in this audit includes:
- Service operations: https://www.servicetitan.com/features ; https://www.getjobber.com/features/field-service-management-software/ ; https://www.getninjas.com.br/central-de-ajuda/geral/quem-somos/como-funciona-o-getninjas
- Vertical operations: https://negocios.trinks.com/solucoes/ ; https://www.iclinic.com.br/funcionalidades/
- CRM and AI service: https://www.rdstation.com/produtos/crm/ ; https://www.intercom.com/help/en/articles/7120684-fin-ai-agent-explained
- Commerce: https://developers.vtex.com/docs/guides ; https://developer.woocommerce.com/docs/apis/rest-api/v3/webhooks/
- Payments: https://docs.asaas.com/docs/visao-geral ; https://docs.asaas.com/docs/payment-events ; https://www.mercadopago.com.br/developers/pt/docs/split-payments/split-1-1/integration-configuration/integrate-marketplace
- Workforce: https://apidoc.factorialhr.com/docs/getting-started ; https://www.gupy.io/ ; https://www.senior.com.br/produtos-e-segmentos
- Education/construction/real estate/logistics: https://www.totvs.com/educacional/totvs-educacional/ ; https://store.sienge.com.br/products/sienge-plataforma ; https://www.kenlo.com.br/produtos/imob ; https://www.totvs.com/logistica/tms/
- Public/institutional: https://www.gov.br/nfse/pt-br/biblioteca/documentacao-tecnica/documentacao-atual ; https://www.gov.br/transferegov/pt-br/sobre/apis-integracao/sistemas-de-compras ; https://www.gov.br/governodigital/pt-br/infraestrutura-nacional-de-dados/interoperabilidade/conecta-gov.br ; https://www.planalto.gov.br/ccivil_03/_ato2019-2022/2020/decreto/d10540.htm ; https://manual-integracao-assinatura-eletronica.servicos.gov.br/pt-br/latest/index.html

**Audit status:** broad cross-market capability audit completed at product/category level using official product and technical documentation. This is not an exhaustive endpoint certification, pricing survey, customer-interview study or proof of demand. Detailed connector-level validation and implementation gates remain in Roadmap.


## 38. Functional Superiority Audit — End-to-End Journeys and Acceptance Contracts

### 38.1 Objective

This section converts the market audit into functional contracts. The objective is to make Bortys demonstrably stronger in complete business journeys, not merely broader in menu count. The audit distinguishes:
- **Market-proven pattern:** a capability documented by one or more market providers.
- **Bortys specified:** a related capability or architecture already exists in this Blueprint.
- **Gap to validate:** depth, lifecycle, exception handling, UX, integration or commercial proof still needs specification or testing.
- **Not a delivery claim:** Blueprint coverage does not mean implemented, tested or commercially available.

### 38.2 Service request-to-cash journey

Market evidence:
- Jobber distinguishes request, quote, job and visit; requests can collect custom fields, photos and measurements, and can be converted to assessment, quote or job.
- Jobber models one-off and recurring jobs with multiple visits, including scheduled, anytime and unscheduled visits; completion can trigger a follow-up visit.
- Client Hub enables quote approval, appointment visibility, invoice payment, receipts and new work requests.
- ServiceTitan adds dispatch, crew management, equipment history, technician tracking, job costing, purchasing, inventory, timesheets, change orders and customer portal.

Bortys decision:
- Define separate but linked entities: Service Request, Assessment, Quote, Quote Revision, Contract/Authorization, Job/Work Order, Visit/Appointment, Assignment, Resource Reservation, Work Evidence, Change Order, Completion, Invoice and Warranty Case.
- One Job may have multiple visits; one visit may have multiple assigned people/resources; one customer request may create multiple quote options; approved quote version is immutable evidence for execution.
- Allow scheduled, date-only/anytime and unscheduled work. Do not force all field operations into a fixed calendar slot.
- Completion must support partial completion, blocked work, rework, return visit and customer acceptance.
- Change orders must preserve original scope, revised scope, price delta, approval identity and timestamp.
- The customer channel must expose only permitted milestones, assigned arrival window, approved quote, invoice and evidence selected for customer visibility.
- Costing must reconcile labor, materials, travel, subcontractor, commission, discount and overhead assumptions.

Acceptance contract:
1. Request can be submitted from public form, customer channel, internal staff or integration.
2. Request intake supports conditional fields, attachments, address, site/property, preferred window, urgency and consent.
3. Request may be qualified, rejected, merged, converted to assessment or quoted.
4. Quote has version, line items, tax/discount treatment, expiry, optional alternatives and approval evidence.
5. Approval creates a job from the accepted version without losing quote provenance.
6. Job supports one-off/recurring schedules and multiple visits.
7. Visit assignment validates skills, working hours, territory, equipment and resource conflicts.
8. Field user can record arrival, start, pause, materials, photos, checklist, customer signature/approval and completion.
9. Incomplete visit can generate a return visit without duplicating the parent job.
10. Invoice/payment and follow-up are triggered only according to configured policy and authoritative transaction state.

### 38.3 Appointment, capacity and waitlist journey

Market evidence:
- Vagaro and Mindbody document appointment booking, waitlists, deposits, cancellation/no-show policies, memberships and packages.
- Jobber demonstrates that field-service work also needs date-only and unscheduled work, not only appointments.

Bortys decision:
- Keep appointment capacity and field-work capacity as compatible but distinct scheduling modes.
- Model service duration, buffers, staff, rooms, equipment, location, skills, operating hours, travel/transition time, booking horizon and cancellation policy.
- Waitlist is an allocation engine, not merely a text list: eligibility, requested windows, service compatibility, resource compatibility, priority, expiry and offer response must be explicit.
- Support simultaneous offers only under a deterministic claim/lock mechanism; otherwise use ordered offers. Never let notification race create double booking.
- Deposits and no-show fees are policy-controlled financial actions, not arbitrary manual penalties.

Acceptance contract:
1. Availability is computed from all required resources and buffers.
2. Booking uses temporary hold, expiry, server-side revalidation and atomic confirmation.
3. Duplicate submissions are idempotent.
4. Cancellation/release returns capacity and evaluates eligible waitlist entries.
5. Waitlist offer has TTL, response state, offer history and conflict-safe acceptance.
6. Deposit/no-show policy records disclosure, customer acceptance, cancellation window and payment outcome.
7. Time zone, daylight-saving transitions, recurring rules and resource-specific calendars are tested.

### 38.4 Subscription, package, entitlement and commission journey

Market evidence:
- Trinks differentiates recurring subscription club from one-time package.
- Subscription benefits can have quantity limits or unlimited use, monthly or fixed-date consumption periods, and item-level commission basis.
- Commission by service differs from a shared commission pool. In pool mode, a percentage of subscription revenue is allocated and distributed by service points; Trinks exposes monthly closure and professional-level reporting.
- Trinks documents lifecycle states including active, overdue, canceled with remaining consumption and ended.

Bortys decision:
- Separate Subscription Contract, Package Sale, Entitlement, Entitlement Balance, Consumption, Payment Obligation, Commission Accrual, Commission Pool and Payout Statement.
- Entitlement must be governed independently from payment status: paid, overdue, suspended, canceled and remaining consumption can have policy-specific behavior.
- Every consumption references customer, entitlement, service/product, unit, professional, appointment/job, timestamp and source transaction.
- Commission rules are versioned and applied to the relevant service event; historical calculation must not change when an administrator edits future rules.
- Support individual commission, team split, assistant participation, pooled allocation and fixed/variable bonus as different calculation strategies.
- Close periods with immutable calculation snapshots and controlled adjustments.

Acceptance contract:
1. One-time package and recurring subscription have different commercial lifecycle.
2. Entitlement has balance, validity, scope, unit, limits, eligible services/products/locations and transferability policy.
3. Consumption is atomic and cannot overdraw unless explicit policy allows it.
4. Failed/canceled service can reverse or compensate consumption according to policy.
5. Delinquency changes entitlement availability only according to the published contract.
6. Commission statement shows formula version, source revenue, eligible service, points/weights, participants, deductions and adjustment history.
7. Period close locks the calculation snapshot; correction creates a traceable adjustment.

### 38.5 Payment, split and settlement journey

Market evidence:
- Asaas distinguishes payment confirmed from funds available/received.
- Payment lifecycle includes authorization, capture, confirmation, receipt, overdue, refund, partial refund, chargeback and dispute.
- Split has separate divergence, cancellation and settlement events; a split divergence may block funds and require correction within a limited period.
- Asaas webhook delivery is at least once; event IDs must be used for idempotency.

Bortys decision:
- Separate Commercial Order, Payment Intent/Charge, Provider Transaction, Settlement, Recipient Allocation, Refund, Dispute and Reconciliation Case.
- Keep provider raw event, normalized event and resulting domain transition.
- Unknown event types are stored and quarantined for safe handling, not discarded.
- Financial state transition requires a valid transition rule and evidence; do not infer settlement from payment confirmation.
- Split allocations are recipient-specific, with expected amount, fee basis, net amount, provider status, settlement timestamp and reconciliation difference.
- Refund/chargeback must trace back to original transaction and affect entitlements, commissions, marketplace balances and accounting export under explicit policy.

Acceptance contract:
1. Webhook signature/authentication is validated before processing.
2. Durable inbox persists payload before acknowledging delivery.
3. Duplicate event ID produces no duplicate financial mutation.
4. Event processing is replayable and observable.
5. Payment confirmation and available balance are separate states.
6. Split divergence creates an actionable case with deadline and owner.
7. Recipient settlement requires provider evidence.
8. Daily/periodic reconciliation detects missing, delayed, duplicate and mismatched events.
9. Manual adjustments require role, reason, evidence and immutable audit.

### 38.6 Customer engagement, support and recovery journey

Market evidence:
- Intercom combines AI agent with human inbox, tickets, workflows, omnichannel, help center, reporting and outbound messaging.
- Fin supports training, testing, deployment, analysis and human handoff, and reports deflection, resolution and customer-experience indicators.
- RD Station CRM webhooks send a provider-defined immutable payload when configured events occur; custom webhook payload shaping is not available in that documented flow.

Bortys decision:
- Distinguish marketing campaign, sales conversation, support conversation, ticket, service request and recovery opportunity, while linking them through shared customer context.
- Model consent and contact preferences by person, channel, purpose and jurisdiction.
- Ticket lifecycle includes classification, queue, owner, SLA clock, priority, status, escalation, linked entity, resolution code and reopen reason.
- Recovery engine identifies abandoned quote, missed call, canceled appointment, failed renewal, inactive customer and overdue payment; every recommendation includes source event, eligibility and suppression check.
- AI agent must have test sets, versioned instructions/tools, confidence/permission checks, human handoff, transcript/action audit and resolution-quality reporting.
- Outbound AI actions are constrained by customer consent, channel policy, rate limit, frequency cap and business hours.

Acceptance contract:
1. Conversation and ticket can link to customer, order, quote, booking, job and subscription.
2. Ticket routing supports skill/queue, availability, priority and SLA.
3. Escalation preserves full context and avoids duplicate customer requests.
4. Campaign suppression checks opt-out, channel consent and recent contact frequency.
5. Recovery action is idempotent and stops after conversion, opt-out or invalid state.
6. AI resolution metrics distinguish answer, assisted resolution, full resolution, deflection and handoff.
7. Customer feedback and reopen rate feed quality evaluation.

### 38.7 Marketplace and commerce journey

Market evidence:
- VTEX OMS describes multiple order flows and integration with ERP/back office.
- WooCommerce and Mercado Livre rely on event notifications/webhooks; Mercado Livre explicitly requires HTTPS and origin validation to protect webhook endpoints.
- GetNinjas uses request/lead distribution and quote negotiation rather than mandatory immediate checkout.

Bortys decision:
- Provide three transaction modes: direct purchase, capacity-backed reservation and quote/lead negotiation.
- Product catalog and service catalog share discoverability but retain different pricing, stock, fulfillment and availability semantics.
- Marketplace seller identity, catalog ownership, inventory source, offer eligibility, sponsored ranking, dispute, cancellation, refund and commission must be explicit.
- Order lifecycle and service-job lifecycle are linked but not collapsed into one status field.
- External marketplace event ingestion uses source validation, idempotency, replay and reconciliation.

Acceptance contract:
1. Search result distinguishes available-to-buy, request-only and bookable offers.
2. Direct purchase validates stock/price and reserves inventory atomically.
3. Reservation uses capacity holds and conflict-safe confirmation.
4. Quote request supports seller eligibility, offer limits, expiry and negotiation history.
5. Seller order updates are reconciled with source system.
6. Sponsored ranking is labeled and does not silently override relevance.
7. Cancellation, refund, dispute and seller suspension have auditable workflows.

### 38.8 Workforce and domain extensions

Market evidence:
- Factorial API supports employee/organization, time tracking, attendance, leave/absence, payroll variables, recruitment and finance.
- Its payroll integration separates employee lifecycle, approved absences and variable pay inputs from the external payroll engine's calculation and payslip outputs.
- TOTVS Protheus documentation states that standard APIs may not cover every customer requirement; custom REST development can be required.

Bortys decision:
- Workforce core owns assignment, skills, availability, task/work evidence and operational time references.
- Specialist HR/payroll remains authoritative for statutory payroll calculations, labor events and eSocial unless a dedicated compliance program is approved.
- Connector capability is per operation, not per product label: a vendor may support read for one object, write for another and no events for a third.
- Vertical extensions preserve domain invariants (clinical, education, construction, real estate, logistics) without contaminating universal primitives.

### 38.9 AI agent build-test-operate lifecycle

Market evidence:
- Microsoft Copilot Studio combines agent/workflow authoring, tools, human review, testing/evaluation, analytics, administration and cost management.
- Microsoft documentation recommends environment separation, RBAC, data policies, gated releases, evaluation strategy, ALM, transcript review and consumption controls.
- Intercom documents test and analysis cycles for its AI agent.

Bortys decision:
- Bortys Assistant requires a lifecycle: Draft → Configured → Tested → Approved → Published → Monitored → Suspended/Retired.
- Each agent version pins model, prompt, knowledge sources, tools, policies, channel, limits and evaluation suite.
- Tool authorization is separate from conversational access; service layer validates actor, tenant, resource, action and current state.
- Production release requires regression evaluation, permission tests, abuse tests, cost budgets, fallback and rollback.
- Agent inventory records owner, business purpose, data classification, connected tools, audiences, cost center and review date.

### 38.10 Bortys superiority principles

Bortys should aim to outperform competitors through:
1. Cross-domain continuity: one customer and transaction context across discovery, contracting, execution, payment and aftercare.
2. Operational completeness: explicit lifecycle, exception and recovery handling rather than a collection of disconnected screens.
3. Customer participation: a self-service channel that allows approvals, requests, status, payments, evidence and follow-up without requiring app installation.
4. Integration neutrality: use Bortys as primary, connected or hybrid system without forced replacement.
5. Governed intelligence: AI can act through approved tools, with evaluation, traceability and rollback.
6. Transparent economics: profitability, commissions, entitlements and settlement reconcile to source evidence.
7. Configurable without uncontrolled customization: versioned processes, policies, forms and presets with sandbox and impact analysis.

### 38.11 Competitive boundaries

- ServiceTitan's depth in field-service and trade operations is not matched by a generic work-order form; Bortys must validate resource scheduling, dispatch, job costing, equipment history, procurement and mobile field workflows before claiming comparable depth.
- Jobber's client portal and quote-to-job-to-visit flow should be treated as minimum reference quality for service businesses, not a unique Bortys differentiator.
- Trinks' subscription consumption and commission pool are deeper than a simple recurring payment flag; Bortys needs entitlement and calculation ledgers.
- Intercom's agent quality lifecycle and service reporting are mature references; a generic AI chat does not constitute equivalent capability.
- Asaas financial event granularity and split reconciliation require provider-specific adapters; a generic payment status field is insufficient.
- Microsoft Copilot Studio's governance/evaluation lifecycle is a reference for agent operations; Bortys must implement equivalent controls before positioning its Assistant for enterprise-critical execution.

**Status:** functional contracts specified at architecture level. Implementation, usability validation, automated acceptance tests and commercial superiority remain to be demonstrated.


## 39. Strategic Relevance Filter — Core Product, Commercial Leverage and Scope Boundaries

### 39.1 Product decision

Bortys must not attempt to reproduce every capability found across ERP, CRM, vertical SaaS, commerce, iPaaS, HR, public-sector and AI vendors. The product advantage is the coordinated lifecycle across business operations, customer relationships and external systems. Build the shared capabilities that make this lifecycle work; integrate or defer specialist functions.

### 39.2 Six capabilities that define the product

1. **Customer and Commercial Lifecycle:** identity/context, discovery, lead/request, quote, approval, contract/order, booking and customer-visible status. Support direct purchase, capacity reservation and quote negotiation as distinct transaction patterns.
2. **Operations and Service Execution:** work item/job, visits/tasks, resource and workforce assignment, execution evidence, materials/costs, completion, return work and aftercare. Keep domain extensions for regulated or technically specialized operations.
3. **Customer Channel and Retention:** self-service, communication preferences/consent, conversations, support tickets, SLA/escalation, approvals, payment/status visibility, follow-up and recovery opportunities.
4. **Integration and Orchestration:** Integration Fabric, Context Graph, durable workflows, event handling, human work items, source-of-truth policies, idempotency, reconciliation and controlled local connectivity.
5. **Financial and Entitlement Integrity:** commercial order vs charge vs receipt vs settlement; subscription/package rights; consumption ledger; commissions and adjustments; exports/reconciliation with specialist finance providers.
6. **Governed Intelligence:** Bortys Assistant and agents using authorized tools, versioned knowledge/prompts, evaluations, budgets, audit, human handoff, staged rollout and rollback.

These are capabilities over shared entities and services, not six isolated applications or mandatory menu items.

### 39.3 Shared foundation required across all six

- Tenant/institution isolation, identity, RBAC/ABAC and action-level authorization.
- Canonical identity and relationship graph with external identifiers and provenance.
- Versioned schema, process, policy and configuration contracts.
- Durable event inbox/outbox, idempotency, replay, retry and reconciliation.
- Audit trail for actor, delegated actor, service identity, decision, data and outcome.
- Observability, SLO, cost attribution and operational support tooling.
- Customer-facing responsive web/PWA and secure deep links; native app is not a prerequisite for initial customer access.

### 39.4 Commercially relevant but not universal core

Provide as configurable capabilities, add-ons or domain extensions when a validated segment requires them: advanced field dispatch/route optimization; equipment and vehicle maintenance history; procurement and supplier portals; advanced loyalty/partner benefits; vertical catalog and domain-specific pricing; advanced marketing campaign automation; specialist analytics; education, construction, real estate, logistics and healthcare administration extensions; public-sector protocol adapters.

### 39.5 Integrate rather than rebuild prematurely

Keep specialist systems authoritative where regulation, established network effects or deep domain logic make replacement uneconomic: statutory accounting/tax and payroll; banking and payment processing; government identity/signature and official protocol systems; clinical records and clinical decision-making; mature e-commerce fulfillment networks; specialized HR/recruiting; sector-specific ERP/MES/WMS/PMS where the customer already depends on them.

Bortys may own selected operational records and orchestrate across these systems, but authority must be defined per entity/field and operation. Never imply that a connector makes Bortys the legal or authoritative system of record.

### 39.6 Scope admission test

A proposed capability enters shared core only when it satisfies all of the following:
- Reused by multiple materially different segments or essential to platform safety/reliability.
- Solves a demonstrated high-frequency, high-cost or high-risk problem.
- Has a clear owner, lifecycle, permission model and source-of-truth policy.
- Can be measured by customer outcome and operating cost.
- Does not duplicate a mature specialist service without a defensible reason.

Otherwise classify it as a preset, optional module, connector, partner integration or deferred vertical extension.

### 39.7 Product success measures

Measure complete outcomes, not module counts: time from request to confirmed commitment; quote conversion; booking/dispatch conflict rate; on-time completion; first-time resolution; repeat contact and rework; customer effort; payment-to-settlement reconciliation; manual data re-entry; connector freshness/error recovery; customer retention; gross margin and support cost per tenant.

**Decision:** Bortys competes through cross-domain continuity and execution, not by claiming parity with every specialist vendor. Product scope must remain evidence-led and commercially staged.
## 40. Bortys Modular Operations, Adaptive Data Onboarding & Agent Event Network

### 40.1 Strategic product definition

Bortys Modules is the commercial and runtime model for activating reusable business capabilities inside a tenant. Modules are not independent applications or thin UI wrappers. Each module packages a governed business domain: data model, lifecycle, operations, permissions, workflows, events, integrations, reports, audit, APIs and support boundaries.

The platform must support three adoption modes without creating separate products or code forks:

1. **Native mode:** Bortys owns the relevant operational records and executes the module's workflows.
2. **Connected mode:** an external system remains authoritative; Bortys reads, interprets, orchestrates and selectively writes through explicitly authorized operations.
3. **Hybrid mode:** authority is assigned by entity, field and operation. Bortys may own operational tasks while an ERP owns accounting balances, or own customer requests while an external system owns inventory.

The same module can operate in all three modes. Its capabilities must be declared per operation, not inferred from a connector or vendor name.

### 40.2 Universal module catalog and domain boundaries

The catalog is intentionally extensible. Initial capability families include:

- Finance and financial operations: receivables, payables, cash visibility, payment references, expenses, budgets, reconciliation cases and exports. Statutory accounting, tax determination, banking rails and regulated financial services remain integrated specialist domains unless separately validated.
- People and HR operations: employee/contractor records, onboarding tasks, documents, absence, leave, skills, operational time and approved payroll variables. Statutory payroll and labor compliance remain specialist-authoritative by default.
- Inventory: products/materials, SKU, barcode, lot, serial number, expiry, locations, available/reserved/quarantined quantities, receipts, issues, transfers, counts, adjustments and reorder policies.
- Sales and commercial operations: leads, offers, quotes, orders, discounts, approvals, returns, commissions and customer lifecycle.
- Procurement: requisitions, supplier catalog, quote comparison, purchase orders, receipts, invoice references and supplier performance.
- Assets and property: asset register, ownership, custody, location, condition, warranty, maintenance, depreciation reference and disposal workflow.
- Teams and workforce: skills, availability, assignment, shifts, workload, tasks, time evidence and operational performance.
- Materials and consumables: requisition, reservation, consumption, waste, job costing and replenishment.
- Contracts: parties, versions, obligations, milestones, renewal windows, approvals, amendments and evidence.
- Analytics and performance: governed metrics, targets, variance, cohorts, operational scorecards and explainable recommendations.
- Additional extensible families: logistics, maintenance, quality, facilities, supplier portals, customer support, franchise operations and vertical extensions.

A module may be universal in its primitives while adapting labels, units, states, policies, forms, dashboards and workflows to a business segment. Presets accelerate onboarding; they must not fork the shared core.

### 40.3 Module package contract

Every installable module must publish a versioned Module Manifest with:

- Stable module ID, name, owner, version, lifecycle status and compatibility range.
- Declared entities, fields, identifiers, relationships and data classification.
- Commands/actions, queries, events emitted and events consumed.
- Permission scopes, actor types, approval requirements and segregation-of-duties constraints.
- Dependencies, optional capabilities, feature flags and conflicts.
- UI routes, navigation contributions, dashboards and configurable terminology.
- Workflow definitions, timers, SLAs, exception paths and compensation rules.
- Integration adapters, source-of-truth expectations and operation-level capability matrix.
- Usage dimensions, resource budgets, support tier and operational SLO.
- Migration, rollback, export, retention and deactivation behavior.
- Automated contract, security, migration and compatibility test suites.

The Module Catalog, Entitlement Manager, Module Runtime, UI Extension Framework, Permission Contract, Event Contract Registry, Integration Fabric, Usage Metering and Lifecycle Manager are shared platform services. A module must not create its own tenant identity, billing ledger, event bus, credential vault or authorization bypass.

### 40.4 Shared business context and canonical data mapping

Context Graph and Schema Registry provide shared identity and relationship context. They do not force every industry into one flat universal schema.

- Canonical primitives cover party, organization, location, product/service, offer, request, quote, order, booking, work item, payment reference, asset, inventory movement, contract, conversation and external-system link.
- Domain-specific entities retain their own semantics and invariants.
- External IDs are namespaced by tenant, provider, connection, entity type and source scope.
- Each field or operation has an explicit authority policy: Bortys authoritative, external authoritative, shared with conflict policy, derived/read-only, or manually governed.
- Mapping preserves source values, units, timezone, currency, status codes, provenance and transformation version.
- Unknown fields and source extensions are retained safely or quarantined; they are not silently discarded.
- Data lineage must identify source record, connector, mapping version, import/sync run and subsequent transformation.

### 40.5 Adaptive Data Onboarding and Time-to-Value

Bortys must turn an export or authorized connection into useful operational insight through a repeatable pipeline:

1. **Acquire:** upload file, connect API/database, receive webhook or use approved Local Connector Agent.
2. **Profile:** detect format, schema, volume, nulls, duplicates, distributions, date/unit/currency patterns and candidate identifiers.
3. **Classify:** infer likely entities and segment patterns using evidence from data, user-provided context and approved reference catalogs.
4. **Map:** propose source-to-canonical mappings, field transformations, relationship links and source-of-truth policies.
5. **Validate:** run quality checks, sample previews, totals/count reconciliation, ambiguity detection and permission checks.
6. **Approve:** require human confirmation for low-confidence mappings, destructive changes, financial/stock opening balances, sensitive data and write-back.
7. **Activate:** load or synchronize into the selected module mode, preserving import batch and source lineage.
8. **Analyze:** produce a baseline, anomalies, missing-data report, operational indicators and prioritized opportunities.
9. **Operate:** schedule incremental sync, process webhooks, reconcile gaps and monitor freshness.

The onboarding assistant may suggest mappings and explain anomalies, but may not invent missing values or silently alter authoritative source records. Confidence is field- and mapping-specific, with explainable evidence and a review queue.

**Time-to-value target:** simple, clean, well-described files should be eligible for first useful profile and preliminary insights within minutes. This is a product objective, not a universal SLA. Complex schemas, poor-quality data, large migrations, regulated records and ambiguous ownership require staged validation and may take longer.

### 40.6 Bortys Event Fabric and cross-module coordination

Modules coordinate through versioned domain events and commands, not direct table access or unstructured agent-to-agent conversation.

Each event contract includes:
- event ID, event type, schema version, source, tenant and subject;
- occurred-at and recorded-at timestamps;
- correlation ID, causation ID, workflow ID and idempotency key where applicable;
- actor/delegated actor or service identity;
- entity identifiers and relevant version/sequence;
- data classification and minimal payload;
- schema reference, provenance and trace context.

Events represent facts that have occurred (for example, SaleConfirmed, InventoryReserved, StockMovementPosted, PaymentCaptured, GoodsReceived, ContractRenewalDue). Commands request an action and may be rejected; events record accepted facts. A command must never be represented as a completed event before its domain transaction commits.

Core delivery behavior:
- Transactional outbox at the source domain and durable inbox at each consumer.
- At-least-once delivery with consumer-side deduplication and idempotent handlers.
- Per-entity ordering/version checks where ordering matters; no global ordering assumption.
- Retry with bounded exponential backoff and jitter, rate limits and circuit breakers.
- Dead-letter/quarantine with owner, reason, replay controls and alerting.
- Replay from retained event history or source reconciliation; replay must not duplicate financial or inventory effects.
- Schema compatibility rules, deprecation windows and contract tests.
- Backpressure, tenant-aware quotas, priority classes and workload isolation.
- Event retention and payload minimization according to data classification and legal retention.

Do not promise end-to-end exactly-once delivery. Aim for effectively-once business effects through durable records, idempotency, constraints and reconciliation.

### 40.7 Cross-module agent network

Agents are specialized operators over approved module capabilities. They are not autonomous database writers and do not own authoritative business state.

**Domain agents** may include Sales, Inventory, Procurement, Finance, Workforce, Contracts, Customer Service, Assets, Analytics and Performance agents.

**Cross-cutting agents** may include Anomaly Detection, Opportunity Discovery, Compliance/Obligation Monitoring and Operational Coordination.

Each agent version must declare owner, purpose, audience, model, prompt/instruction version, knowledge sources, tools, permissions, data classifications, budget, evaluation suite, escalation policy and rollback version.

Execution pattern:
1. A domain event or explicit user request triggers an eligible agent/workflow.
2. Context Graph resolves authorized context and source-of-truth policy.
3. Agent interprets and proposes a typed action or recommendation.
4. Policy and permission services validate actor, tenant, resource, action, state and approval requirements.
5. Deterministic module service executes the accepted operation.
6. Result emits a new domain event and updates the workflow.
7. Audit captures input references, decision, tool call, version, approval, outcome, cost and trace.
8. Evaluation measures correctness, completion, latency, cost, handoff and downstream impact.

Agents may coordinate through workflow state, typed messages, commands and events. They must not negotiate business truth through free-form messages. Conflicting proposals are resolved by domain authority and explicit policy, not by model confidence alone.

### 40.8 Example: pharmacy sale across Sales, Inventory, Finance and Procurement

1. Sales validates product, price, customer/channel policy and stock availability.
2. Inventory reserves the required quantity atomically. If reservation fails, the sale follows an out-of-stock or alternative workflow.
3. The order confirmation and stock reservation are committed under a defined transaction boundary. Where domains are separate, a durable workflow coordinates the steps and uses compensation if a later step fails.
4. SaleConfirmed and InventoryReserved events are published through the outbox.
5. Inventory posts the stock movement once, producing the new balance (for example, 60 to 59) and preserving lot/expiry/location where applicable.
6. Finance creates the correct receivable/payment reference and later processes payment, receipt and settlement as distinct states; a sale does not automatically mean funds have settled.
7. Analytics updates sales, margin and stock-turn metrics from validated domain events.
8. Procurement evaluates reorder point, lead time, supplier constraints, demand and budget. It may draft a purchase requisition; purchase approval and order submission remain permission- and policy-controlled.
9. Reversal, cancellation, return, refund, damaged goods and inventory correction are explicit compensating or follow-up transactions, never silent deletion.

If an external ERP is authoritative for stock, Bortys must either reserve/confirm through a supported external operation or clearly label the local view as pending/stale. It must not show an unverified local decrement as authoritative inventory.

### 40.9 Performance, consistency and service objectives

Performance is defined by operation class, not one global latency promise.

- **Synchronous critical path:** validation, authorization, price/availability checks, reservations and commit. Keep it deterministic and small; no LLM call is required to commit a standard sale.
- **Near-real-time propagation:** committed events update subscribed modules and operational screens. Define tenant- and connector-specific freshness targets.
- **Analytical path:** aggregates, forecasts and large reports run asynchronously and expose data freshness.
- **AI path:** recommendations and complex interpretation run asynchronously when possible, with explicit pending/completed/failed states and cost budgets.

Measure separately:
- API and command latency (p50/p95/p99);
- event publish-to-consumer lag and end-to-end propagation time;
- queue depth, retry rate, dead-letter count and replay age;
- transaction conflicts, duplicate suppression and reconciliation differences;
- import throughput, mapping review rate, quality score and time-to-first-insight;
- agent task completion, factual/tool accuracy, handoff, cost per outcome and regression rate;
- module activation time, migration duration, availability and support incidents;
- tenant-level CPU, storage, event volume, AI consumption and gross margin.

Initial SLO values must be set after workload baselines and pilot measurements. Do not publish arbitrary universal latency or uptime claims before load testing.

### 40.10 Failure isolation and recovery

- Failure of an AI provider must not stop deterministic sales, stock movements or basic module operations.
- Failure of one module consumer must not block unrelated event subscribers.
- External connector outages must expose last successful sync, stale-data warning, pending writes and recovery state.
- Critical events must persist before acknowledgment; exhausted retries enter a durable dead-letter/quarantine path.
- Reconciliation compares Bortys records with authoritative sources and creates cases rather than silently overwriting discrepancies.
- Compensation is domain-specific: cancel reservation, release stock, reverse accrual or create refund request; never assume every action can be physically undone.
- Circuit breakers and tenant-aware backpressure prevent one failing integration from exhausting shared capacity.
- Rollback of a module/agent release must preserve in-flight workflow compatibility and data migration safety.

### 40.11 Module lifecycle, subscription and economics

Module lifecycle: Available → Trial/Provisioning → Active → Suspended → Deactivation Pending → Inactive/Archived, with explicit upgrade/downgrade and reactivation paths.

- Entitlements are distinct from platform plan, user role and technical feature flag.
- Bundles may include modules, quotas and support rights; no double-charge for shared Core, Assistant, connector or storage capabilities already included in a plan.
- Meter by attributable dimensions: users, locations, records, operations, storage, sync volume, agent outcomes or premium capabilities.
- Usage ledger is immutable and idempotent; technical retries and failed non-delivered operations do not create duplicate commercial charges.
- Deactivation stops new module operations but preserves records, audit and legally required retention; export, deletion and reactivation follow contract and policy.
- Migrations are versioned, tenant-safe, resumable and reversible where feasible.
- Price tiers must reflect support, complexity, volume and variable infrastructure cost, not only the number of screens.

### 40.12 Performance intelligence and operational outcomes

Analytics and Performance are cross-module capabilities, not merely report screens. They consume governed events and authoritative snapshots to calculate metrics with a documented formula, owner, unit, time window, freshness and lineage.

Examples:
- Finance: cash commitments, overdue receivables, expense variance, gross margin and reconciliation exceptions.
- Inventory: stockout risk, turnover, expiry exposure, dead stock, shrinkage and reorder quality.
- Sales: conversion, average order value, discount leakage, repeat purchase and pipeline aging.
- Procurement: supplier lead time, price variance, fulfillment rate and emergency purchases.
- Workforce: capacity utilization, on-time work, workload balance, skill coverage and approved productivity measures.
- Assets: utilization, downtime, maintenance compliance, lifecycle cost and warranty recovery.
- Contracts: renewal exposure, missed obligations, value at risk and approval delays.

Recommendations must show the metric, source records, time period, assumptions, confidence, expected impact and required approval. Performance scores must not become opaque employee surveillance or be used for high-impact employment decisions without appropriate legal, human and governance review.

### 40.13 Security, privacy and regulated-domain safeguards

- Tenant isolation applies to records, events, search, embeddings, agent memory, caches, analytics and replay.
- Least-privilege scopes are enforced at every tool/action boundary.
- Agents inherit no authority from the user prompt; permissions are resolved server-side at execution time.
- Sensitive fields are minimized, classified, masked and excluded from model context unless approved and necessary.
- Customer-specific credentials remain in the credential vault and never enter prompts, event payloads or logs.
- Human approval is required for configured high-impact actions: payments, purchase commitments, payroll changes, destructive inventory adjustments, contract execution and external write-back.
- Regulated domains use specialized extensions, professional authority and institution-specific controls; generic adaptation does not confer legal or regulatory compliance.

### 40.14 Implementation boundary and reuse rule

Before adding a new service, determine whether the requirement is already covered by:
- Universal Core / Context Graph / Schema Registry;
- Process Studio / Durable Orchestration / Human Work Items;
- Event Fabric / Inbox-Outbox / Reconciliation;
- Integration Fabric / Local Connector Agent;
- AI Gateway / Agent Lifecycle / Usage Metering;
- Tenant Isolation / Permission Engine / Audit / Observability;
- Module Catalog / Entitlements / Lifecycle Manager.

Prefer extending an existing contract over creating a parallel subsystem. Introduce a new component only when it has a distinct lifecycle, scaling boundary, security boundary or independently measurable responsibility.

**Architecture decision:** Bortys evolves as a composable business operating layer: adaptive data onboarding feeds governed modules; modules emit domain events; durable workflows coordinate operations; specialized agents interpret and recommend; deterministic services enforce business truth; analytics measures outcomes. All capabilities remain available in native, connected and hybrid adoption modes.

**Status:** architecture and acceptance requirements specified. Module implementations, agent behavior, performance targets, cross-module reliability and time-to-value remain to be validated through executable pilots.

## 41. Bortys Network Effects, Independent Business Channels & Marketplace Distribution

### 41.1 Strategic principle: two complementary distribution environments

Bortys must create value for a business even when that business does not participate in the public Bortys Marketplace. The platform provides both:

1. **Business-owned commercial infrastructure:** the company's own public presence, storefront/pages, domain options, customer channel, customer relationships, catalog, campaigns, shareable links, booking/quote/order flows and operational modules.
2. **Bortys network distribution:** optional discovery and acquisition through the shared Marketplace, where consumers can find, compare, contact and contract participating businesses.

These are complementary channels, not mutually dependent products. Marketplace participation must not be a prerequisite for using Bortys Modules, Business Web Engine, Customer Channel or business-owned customer relationships.

### 41.2 One operational foundation, multiple acquisition channels

Both environments should reuse the same authorized business data and operational services wherever applicable:
- Business identity, locations, catalog, offers, pricing policies and service areas.
- Inventory, schedule, capacity and availability, with explicit source-of-truth and freshness.
- Customer identity, consent, preferences, relationship history and communication permissions.
- Quote, booking, order, payment reference, service execution and after-sales lifecycle.
- Campaigns, attribution, analytics, reputation and customer recovery.

A business may publish different subsets of its catalog or availability by channel. Channel-specific rules, pricing, eligibility, capacity and campaign settings must be explicit and auditable. Public pages and Marketplace listings are projections of authorized source data, not independent copies that silently drift from operational truth.

### 41.3 Business-owned channel capabilities

A company using Bortys should be able to operate:
- A branded public profile, website/storefront and, where supported by plan and configuration, a custom domain.
- Public service/product pages and location pages suitable for search indexing.
- Direct contact, customer portal and Customer Channel.
- Shareable links and QR codes for a specific product, service, quote request, booking or order.
- Campaigns and promotions with defined audience, consent, budget, duration and attribution.
- Its own customer relationship history, follow-up, service status and retention workflows.
- Its own operational modules and connected systems, whether or not the company is listed in Marketplace.

The business controls publication, content, channel availability and authorized customer communications. Bortys must not imply that it owns the business's customer relationships or may use them for unrelated marketplace marketing.

### 41.4 Marketplace as an optional distribution network

Marketplace participation adds:
- Cross-business discovery by category, intent, location, service area, availability and other relevant filters.
- Comparison of public offers and transparent business information.
- Contact, quote, booking, order or purchase journeys appropriate to each category.
- Verified reputation and eligible transaction feedback.
- Clearly labeled sponsored placement, separated from organic relevance.
- Attribution that distinguishes Marketplace-originated demand from the business's direct, external, referral and campaign traffic.

A business may participate in Marketplace while continuing to use its own site, social channels, messaging providers, existing CRM and other acquisition sources. No artificial exclusivity or forced migration is required.

### 41.5 Identity, attribution and data boundaries

- Maintain channel/source attribution across impression, click, contact, quote, booking/order, completion, payment state and repeat purchase, subject to consent and applicable privacy requirements.
- Distinguish a customer's direct relationship with a business from a Marketplace-discovered relationship.
- Share with Marketplace only the business and offer information authorized for public distribution.
- Do not expose private customer lists, internal notes, staff data, confidential pricing or operational records to other businesses.
- Provide business-level controls for data export, channel connection, campaign participation, listing publication and revocation.
- Respect customer consent, communication preferences, opt-out and purpose limitation.
- Support multi-location and enterprise ownership boundaries without cross-unit leakage.

### 41.6 Commercial model and packaging

Business-owned infrastructure and Marketplace distribution are separate sources of value:
- Bortys Modules and platform plans monetize operational capability, seats, locations, limits, support and integrations.
- Optional premium storefront, domain, campaign, analytics and distribution capabilities may be packaged separately.
- Marketplace transaction or lead fees may be considered only where Bortys creates measurable value and the commercial, payment and legal responsibilities are explicit.
- Sponsored placements must be labeled and must not silently override organic relevance.
- Basic discoverability should not become a pay-to-win ranking system.
- Avoid duplicate charges for shared Core, identity, catalog, customer channel or capabilities already included in a plan.

### 41.7 Network liquidity and launch discipline

Network effects are not established by registered businesses or consumer accounts alone. Measure liquidity at the level of geography, category, service and time:
- Relevant and actually available supply for a consumer's search.
- Search success and no-result rate.
- Search-to-contact and search-to-transaction conversion.
- Response time and fulfillment quality.
- Cancellation, no-show, dispute and refund rates.
- Repeat use and consumer/business cohort retention.
- Incremental customers and revenue attributable to Marketplace.
- Acquisition cost, support cost and contribution margin by segment.

Launch with sufficient supply and demand in selected category/region combinations. Use businesses already adopting Bortys SaaS, their own customer channels, QR codes and shareable links as distribution seeds. Expand only when liquidity, trust, service quality and unit economics support it.

### 41.8 Architecture reuse and implementation boundary

This strategy extends, rather than duplicates:
- Business Identity and Business Web Engine;
- Consumer Marketplace and Discovery;
- Customer Channel and Customer Relationships;
- Catalog, Booking & Commerce and Operations Hub;
- Growth, Campaigns, Attribution and Analytics;
- Integration Fabric, Context Graph, permissions, consent and audit.

No separate CRM, storefront engine, customer database or parallel transaction system should be created solely for this strategy. Implement channel-aware publication, attribution and permission contracts on the existing shared foundation.

**Architecture decision:** Bortys is both business-owned commercial infrastructure and an optional network distribution channel. A business can capture value from its own channels without joining the Marketplace, and can activate Marketplace distribution without surrendering its own channels, customer relationships or data control.

**Status:** strategic architecture specified. Independent channel operation, cross-channel attribution, Marketplace liquidity and commercial outcomes require implementation and pilot validation; they are not claims of current production capability.


## 42. Bortys Start & Guide — Zero-Blocker Adoption, Guided Setup and White-Label Governance

### 42.1 Product objective and adoption principle

Bortys Start is the unified onboarding and activation experience that takes a newly contracted business from account creation to its first useful operational outcome. Bortys Guide is the persistent guidance capability that helps administrators, managers, professionals, employees and, where applicable, consumers understand and use the platform throughout its lifecycle.

The two capabilities are complementary but distinct:
- **Bortys Start:** orchestrates organization provisioning, initial configuration, data onboarding, integration and progressive activation.
- **Bortys Guide:** provides contextual explanations, interactive walkthroughs, role-specific learning, recommendations and ongoing assistance after onboarding.

**Zero-Blocker Adoption:** a business must be able to contract and begin using the native Bortys capabilities included in its plan without first integrating an external system, migrating all historical data, installing a local agent or completing every optional setup task. Security, authorization, data integrity and legal requirements remain mandatory and cannot be bypassed to reduce friction.

### 42.2 Contract-to-first-value journey

The default customer journey is:

1. **Contract:** select plan, modules, limits, units, users and applicable add-ons with transparent entitlements.
2. **Create organization:** verify account ownership, create tenant and initial administrator membership.
3. **Provision environment:** automatically create the tenant workspace, baseline configuration, permissions, module entitlements and audit context.
4. **Configure business:** collect only missing information such as activity, locations, operating model, identity and relevant preferences; recommend a suitable preset.
5. **Prepare team:** invite staff, assign roles and scopes, and allow nonessential invitations to be deferred.
6. **Configure services and processes:** guide the business through relevant catalog, workflows, forms, schedules and operational rules using segment presets and reusable templates.
7. **Connect or import data:** offer supported SaaS connectors, APIs, files, databases or Local Connector Agent as appropriate; allow the business to skip this step and begin natively.
8. **Review and activate:** show readiness, unresolved issues, permissions, data authority and module-level activation choices; activate independently where dependencies permit.
9. **Operate and improve:** retain setup history, surface next steps and transition from Start into persistent Guide assistance.

Provisioning and configuration must reuse existing Tenant/Organization, Module Catalog and Entitlements, Business Identity, Process Studio, Integration Setup Assistant, Adaptive Data Onboarding, Integration Fabric and permission/audit foundations. Do not create duplicate tenant provisioning, connector, mapping or workflow engines.

### 42.3 Adaptive six-stage setup experience

The customer-facing setup should present a clear, resumable journey:

1. **Create your organization.**
2. **Configure your business.**
3. **Prepare your team.**
4. **Configure your services and processes.**
5. **Connect or import your data.**
6. **Activate your operation.**

The progress indicator must reflect actual persisted state, not tutorial views or clicks. Each stage contains required, recommended and optional tasks. The system may mark a stage as not applicable when the business does not need that capability. Users can pause, resume, delegate permitted tasks and skip optional work. The experience must clearly explain dependencies and the operational consequences of deferring a task.

The six stages are a user-facing navigation model, not a rigid technical pipeline. A business may activate a ready module while another stage remains incomplete.

### 42.4 Automatic provisioning and guided configuration

Automate wherever safe and deterministic:
- Tenant workspace and baseline resources.
- Initial administrator membership and secure access.
- Contracted module entitlements and navigation.
- Default roles and permission templates, subject to administrator review.
- Segment-relevant presets, sample configuration and empty states.
- Initial dashboards and task lists.
- Setup progress persistence and notifications.

Do not ask the customer to re-enter information already collected during checkout or verified account setup. Do not create fictitious business records or activate permissions beyond the selected plan and authorized roles. Presets are editable starting points, not assumptions that override the customer's actual operating rules.

### 42.5 Adaptive onboarding and installation paths

Bortys Start recommends the lowest-friction supported path based on the customer's environment:

- **Native start:** no external system; use Bortys modules directly.
- **SaaS connection:** official API/OAuth or supported connector, with explicit scopes and source-of-truth choices.
- **Event-based connection:** webhooks or event subscriptions when supported.
- **Database/legacy connection:** authorized database access, CDC or Local Connector Agent where technically and contractually permitted.
- **File onboarding:** CSV, XLSX, XML, JSON and supported document formats with profiling, mapping and reconciliation.
- **Hybrid adoption:** activate selected Bortys domains while other domains remain authoritative in external systems.
- **Migration:** phased migration with coexistence, validation, reconciliation and rollback planning.

The hierarchy of preferred methods remains official API/OAuth, webhooks/events, supported CDC, incremental polling, structured files, specialized local adapter/agent and RPA only as a last resort. The guide must not imply universal compatibility or instant integration. Unsupported systems, vendor restrictions, poor data quality and regulated environments may require specialist work.

### 42.6 Local Agent installation experience

When a local component is required, the setup assistant must:
- Explain why the agent is needed and which specific capability depends on it.
- Detect or ask for supported operating system, runtime and deployment prerequisites.
- Provide a signed, versioned installer from an authenticated source.
- Guide installation with least-privilege service identity and explicit system/data scopes.
- Establish outbound encrypted communication; do not expose an unrestricted inbound network port.
- Pair the device securely with the tenant and allow revocation.
- Test connectivity, permissions, source compatibility and synchronization before activation.
- Show health, version, last successful sync, pending work and actionable errors.
- Support safe upgrades, rollback, credential rotation and uninstall/revocation.

Installation must be optional unless a selected integration genuinely requires it. A local agent failure must not stop unrelated native Bortys modules.

### 42.7 Progressive activation and readiness

Activation is capability- and module-aware, not a single all-or-nothing launch. A module can become operational when its own required dependencies, permissions, data and configuration are valid, even if unrelated onboarding tasks remain incomplete.

Before activation, show:
- What is ready and what remains incomplete.
- Which data will be read, created, changed or written back.
- Source of truth by entity, field and operation where applicable.
- Mapping confidence, unresolved conflicts and data-quality warnings.
- Required permissions, external dependencies and known limitations.
- Which capabilities will remain unavailable if a task is deferred.

No critical mapping, destructive operation, external write-back or bidirectional synchronization may be silently activated. Require explicit approval for sensitive or consequential changes. Preserve a reversible activation path where technically possible.

### 42.8 Bortys Guide — persistent, role-aware assistance

Bortys Guide is available throughout the product and has five connected capabilities:

1. **Step-by-step orientation:** explain tasks, prerequisites, outcomes and next actions.
2. **Contextual guidance:** provide in-product explanations, walkthroughs and help at the point of need.
3. **Contextual recommendations:** identify relevant missing configuration, underused contracted capabilities, integration problems and operational improvement opportunities.
4. **Assisted execution:** prepare or execute authorized configuration actions through deterministic services and existing module APIs, with confirmation for consequential actions.
5. **Continuous support:** answer product questions, diagnose setup issues, link to versioned documentation and escalate to human support when necessary.

Guide behavior must be grounded in the tenant's actual plan, enabled modules, user role, permissions, product version and current system state. It must not present unavailable features as active, invent configuration state or pressure customers to purchase add-ons.

### 42.9 Role-specific and segment-aware experience

Guidance adapts to the user's role and the business context:
- Administrators: organization, modules, team, permissions, integrations, security and billing.
- Managers: workflows, operational controls, indicators and exceptions.
- Professionals and employees: assigned work, customer interactions, schedules and task execution.
- Consumers: instructions for using the business's customer-facing channels, where applicable.

Segment presets may provide relevant examples and recommended setup paths for clinics, retail, field services, workshops, professional services and other validated segments. They must not create separate product forks or force irrelevant fields and steps.

### 42.10 White-label identity and Bortys attribution policy

White label is a configurable presentation and distribution capability, not a transfer of ownership of Bortys software or intellectual property. Each tenant controls its own brand presentation within its plan and contractual rights; Bortys retains its platform, software, trademarks and underlying technology rights. Customer data ownership, processing roles, export and permitted use remain governed separately by contract and applicable law.

Support plan-governed attribution modes:
- **Standard attribution:** discreet “Tecnologia Bortys” or “Powered by Bortys” identification in approved surfaces such as footer, login or selected customer-facing pages.
- **Advanced attribution:** configurable placement and presentation, with approved surfaces and brand rules.
- **Enterprise white label:** contractual option to remove visible Bortys attribution from agreed surfaces, without removing required legal notices, security disclosures, processor/controller information, contractual notices or technical identifiers required for support and compliance.

The exact surfaces, default visibility, domain behavior, email sender identity, mobile/PWA presentation, support branding and removal rights must be explicit in plan entitlements and contract. Do not insert Bortys branding into customer communications or domains where it would mislead recipients about who provides the service. Conversely, do not promise complete invisibility where infrastructure, app-store, payment, legal or regulatory disclosures require identification.

Recommended default wording in Brazil is **“Tecnologia Bortys”**: concise, understandable and less intrusive than a prominent co-brand. “Todos os direitos reservados” identifies the relevant rights holder for the specific content or brand; it must not imply that Bortys owns the customer's content, customer data or business brand. Use separate, accurate notices, for example: “© [ano] [Empresa]. Todos os direitos reservados.” and, where applicable, “Tecnologia Bortys.” Contractual terms should identify Bortys' software/IP rights independently.

### 42.11 Analytics, quality and acceptance criteria

Measure the onboarding and guidance system by outcomes:
- Contract-to-workspace provisioning time and failure rate.
- Time to first useful operational outcome and first completed business workflow.
- Completion and abandonment by stage, role, segment and deployment mode.
- Percentage of customers starting without human implementation assistance.
- Connector setup success, time to connection, mapping review and reconciliation errors.
- Local Agent installation success, health and recovery time.
- Number of support interventions and support hours per onboarding.
- Activation and adoption of contracted modules.
- Guide usefulness, task completion, escalation and repeated confusion.
- Retention and customer outcomes by onboarding cohort.

Acceptance requirements:
- A business can start using eligible native capabilities without an external integration.
- Setup state persists and can be resumed or delegated with proper permissions.
- Optional and inapplicable tasks do not block activation.
- A ready module can be activated independently of unrelated incomplete modules.
- No unauthorized data access, write-back, destructive change or critical low-confidence mapping.
- A local agent is only requested when a selected integration requires it.
- All guide actions are permission-checked server-side and auditable.
- White-label presentation follows tenant entitlements and contractual attribution rules.
- No implementation, ease-of-use, time-to-value or integration-coverage claim is considered proven without real-user tests and measured evidence.

**Architecture decision:** Bortys Start orchestrates the path from contract to first operational value; Bortys Guide remains the persistent orientation and adoption layer. Both reuse the existing platform foundations and preserve native, connected and hybrid deployment choices.

**Status:** product and architecture requirements specified. UI, provisioning automation, guided installation, role-aware assistance, attribution entitlements and measured onboarding outcomes require implementation and validation; this section does not imply production availability.


## 43. Global Experience System — Themes, Internationalization & Consistent Interfaces

**Objective:** deliver one coherent Bortys product experience across consumer, business, employee, public-sector and internal administration surfaces, with controlled visual identity and language adaptation. Personalization must not fragment the product into tenant-specific forks or change the universal information architecture.

### 43.1 Universal interface architecture

Bortys shall maintain shared interaction patterns, navigation principles, component contracts and design-system foundations across all tenants and sectors. The same capability should behave consistently regardless of whether the tenant is a private company, clinic, public UBS, UPA, public clinic or hospital.

- Maintain a shared design system with semantic tokens, reusable components, responsive patterns, accessibility states and documented interaction behavior.
- Separate information architecture and functional behavior from tenant presentation settings.
- Do not create a separate application or navigation model for each industry, public entity or customer.
- Allow role- and permission-based differences in visible actions and workspaces; this is authorization and task relevance, not arbitrary interface forks.
- Keep public-facing consumer journeys, employee workspaces, organization administration and Bortys internal administration as distinct surfaces with consistent design language.

### 43.2 Theme system: light, dark and system

- Support Light, Dark and System (follow device preference) modes.
- Store preference per user/account, with cross-device persistence where authenticated.
- Provide tenant-level brand tokens independently from each user's light/dark preference.
- Ensure semantic colors remain legible in both modes; do not derive accessibility solely from arbitrary customer brand colors.
- Cover charts, tables, forms, validation, overlays, navigation, notifications, empty/loading/error states and embedded components.
- Define contrast and keyboard/focus requirements; respect reduced-motion preferences.
- White-label themes must use constrained tokens and validated palettes, not arbitrary CSS or executable tenant code.

### 43.3 Tenant identity and white-label presentation

Each organization may configure its permitted brand presentation across the surfaces covered by its plan and contract:
- logo and approved brand assets;
- primary/secondary/accent colors within accessible token constraints;
- typography from supported font sets;
- organization name, descriptions and approved terminology;
- approved domain/subdomain and attribution presentation;
- public pages, customer portal and organization-facing communication templates where entitled.

Brand configuration must be tenant-scoped, versioned, previewable and reversible. It must not alter the shared product's core navigation, security boundaries, data model, permission rules or functional contracts. A tenant cannot inject arbitrary scripts, stylesheets, tracking code or executable content into privileged application surfaces.

The same white-label system applies to future public-sector tenants. A municipal or state health authority may apply its official identity and approved institutional presentation to its authorized organization surfaces, while Bortys retains shared components, consistent workflows, accessibility and security controls. Public-sector branding must not imply government endorsement beyond the actual contract and authorization.

### 43.4 Public-sector and health-service interface profiles

Support configurable institutional profiles for public entities and their units, including UBS, UPA, public clinics, outpatient services and hospitals.

- Allow organization, department, unit and service-level identity where authorized by the public entity's governance.
- Support approved institutional logos, color palettes, terminology, contact information, service notices and localized content.
- Preserve consistent patient/citizen journeys and staff workflows across units, while exposing only services and actions authorized for each unit and role.
- Support municipal/state/federal hierarchy where applicable without assuming every deployment has the same governance structure.
- Keep public-service eligibility, clinical/administrative rules, records access and operational workflows in governed domain configuration and authorization—not in visual theme settings.
- Apply stricter review and approval to official marks, public notices, emergency messaging and changes that could be mistaken for authoritative government communication.
- Meet accessibility requirements applicable to public digital services and test with assistive technologies and low-bandwidth/mobile contexts.

A visual profile does not itself establish integration with GERCON, e-SUS, national systems or any municipal platform. Each interoperability claim requires a separately tested connector, data-sharing agreement, authorization and technical acceptance.

### 43.5 Internationalization and localization

- Architect interface strings, validation messages, notifications, emails, help content and system-generated documents for localization from the start.
- Initial supported interface languages: Brazilian Portuguese and English.
- Store language preference per user; allow an organization to define a recommended/default language without overriding a user's permitted preference.
- Separate language from country, legal jurisdiction, currency, timezone, tax rules and data residency.
- Localize dates, times, number formats, pluralization, calendars and currencies through locale-aware formatting.
- Store timestamps consistently and render them in the relevant user's or unit's timezone; preserve the timezone context for appointments and operational events.
- Do not translate customer-entered names, legal identifiers, clinical records or source data automatically as if the translation were authoritative.
- Ensure Bortys Assistant and Guide respond in the selected language while preserving source terminology, permissions and factual context.
- Avoid hard-coded UI text and unreviewed machine translation in legal, financial, public-sector, safety-critical or regulated communications.

### 43.6 Governance, quality and acceptance

- Maintain versioned theme tokens, locale catalogs and translation review status.
- Validate every supported surface in both themes and both initial languages.
- Test responsive behavior, contrast, keyboard navigation, screen readers, text expansion and long localized labels.
- Verify tenant isolation of brand assets, language preferences and templates.
- Provide preview, staged publication and rollback for tenant brand changes.
- Track theme errors, localization gaps, accessibility defects and user-reported inconsistencies.

**Architecture decision:** one universal Bortys interface system, multiple controlled tenant identities, per-user theme/language preferences and explicit institutional profiles. Public-sector presentation is a governed configuration of the shared platform, not a separate product fork.

**Status:** architecture and product requirements specified. Themes, localization, accessibility qualification and public-sector identity profiles require implementation and validation; no availability or government integration is implied.

## 44. Bortys Platform Control Center & Central Policy Governance

**Objective:** provide Bortys with a secure internal command and governance environment for operating the platform, managing commercial rules, releases, modules, agents, support, incidents and compliance—without exposing global control to customer organizations or bypassing domain services.

### 44.1 Two strictly separated administration domains

1. **Bortys Platform Control Center:** internal Bortys-only administration for authorized platform owners and staff. Controls platform-wide operations, product availability, commercial catalog, global policies, incidents and support workflows.
2. **Business Admin Panel:** tenant-scoped administration for each customer organization. Controls that organization's users, units, roles, brand, contracted modules, operational settings, integrations and customer relationships.

These are separate authorization domains, not merely different menu items. Tenant administrators must never gain access to global platform controls, another tenant's records, internal support data or platform-wide secrets. Internal staff access to tenant data must be purpose-limited, approved where appropriate and audited.

### 44.2 Platform Control Center capability domains

The internal center shall progressively provide:
- **Organizations and tenants:** provisioning, lifecycle, contractual status, units, deployment mode and tenant health.
- **Users and access:** internal staff identities, privileged roles, account status, sessions, MFA and access review.
- **Plans and monetization:** plans, prices, add-ons, quotas, credits, usage, discounts, billing states and contract-specific entitlements.
- **Agents and AI services:** registry, technical health, homologation, provider/model configuration, limits, availability, cost and staged release.
- **Modules and features:** catalog, implementation status, compatibility, feature flags, tenant/plan eligibility, rollout, suspension and rollback.
- **Platform health:** API, database, queues, storage, event fabric, connectors, synchronization, latency, SLOs, cost and incidents.
- **Complaints and reports:** intake, classification, assignment, evidence, investigation, decision, appeal and closure.
- **Refunds and disputes:** transaction lookup, eligibility, evidence, review, approval, payment-provider execution, reconciliation and confirmation.
- **Support operations:** tickets, SLA, escalations, service history and authorized tenant context.
- **Announcements and notices:** global, segment, plan, tenant, role and incident-targeted communications with scheduling and delivery status.
- **Terms, rules and policies:** versioned documents, approval, effective date, scope, acceptance evidence and supersession.
- **Global configuration:** operational parameters, provider settings, security controls and governed feature configuration.

### 44.3 Central Platform Configuration & Policy Engine

Create a shared policy/configuration capability used by the Control Center and enforced by backend services. It should support:
- global defaults;
- country/jurisdiction policies where legally and operationally appropriate;
- plan and entitlement rules;
- module and feature policies;
- segment and deployment-mode settings;
- tenant-specific contractual exceptions;
- quotas, limits, thresholds and service availability;
- version, owner, approval, effective period and change reason.

The engine must resolve precedence deterministically and expose the effective policy and its provenance. Tenant-level settings cannot override platform security, isolation, integrity, legal or financial invariants. Configuration must not become arbitrary code execution or a substitute for tested software changes.

### 44.4 Agent, module and feature lifecycle governance

All capabilities approved in the Blueprint and Roadmap are part of the pre-pilot build scope. The lifecycle controls maturity and exposure, not whether an approved capability will be built. Modules may be completed and internally homologated while remaining unavailable to specific tenants until commercial release, entitlement, dependency and rollout conditions are met.

Do not represent an agent or module as simply on/off. Track distinct states such as designed, implemented, tested, security-reviewed, homologated, commercially released, entitled, enabled for a tenant, operational, degraded and suspended.

- Feature flags control exposure and rollout; they do not prove implementation, quality or homologation.
- Support internal-only, allowlisted tenant, plan-based, percentage and staged rollout.
- Provide canary, health gates, kill switch, rollback and compatibility checks.
- Enforce plan entitlements and usage limits server-side.
- Never advertise a capability as available merely because it exists in a registry or development environment.

### 44.5 Commercial and monetization governance

- Version plans, prices, add-ons, quotas, credit packs, discounts, commissions and Enterprise terms.
- Define effective dates, new-customer versus existing-contract applicability, grandfathering, notice and acceptance requirements.
- Preserve the terms of active contracts; do not silently or retroactively change prices, limits or entitlements without contractual basis and required communication/consent.
- Maintain immutable change history, before/after values, actor, reason and approval.
- Reconcile subscription, invoice, usage ledger, payment provider and entitlement state.
- Require explicit authorization and confirmation for refunds, credits, charge reversals and financial adjustments.

### 44.6 Security and administrative control model

- Require MFA and strong session controls for privileged users.
- Use granular roles and separation of duties: view, configure, approve and execute are distinct permissions.
- Apply dual control to critical operations such as price/contract changes, mass suspension, privileged access, refunds above configured thresholds, global policy changes and destructive actions.
- Maintain append-only audit events for actor, target, tenant scope, reason, request, approval, execution result and correlation ID.
- Provide rollback or compensating actions where technically safe; never imply that every financial or external action can be reversed.
- Use time-bounded, justified break-glass access with alerts and mandatory review.
- Mask sensitive data by default and require purpose-bound access for support or investigations.
- Never allow unrestricted direct database editing from the Control Center. Changes must pass through authorized domain services and validations.
- Test cross-tenant isolation and internal privilege escalation as release blockers.

### 44.7 Operational health, incidents and customer protection

- Correlate service health with tenant, module, connector and provider impact without exposing one tenant's data to another.
- Define incident severity, owner, timeline, affected capabilities, customer communication and post-incident review.
- Allow safe suspension of a faulty agent, connector, model, module or feature while preserving unrelated native operations.
- Track complaint and refund handling time, outcomes, repeat incidents and appeal rates.
- Separate customer reports from verified policy violations; preserve evidence and human review for consequential decisions.

### 44.8 Acceptance and scope boundaries

The Control Center is accepted only when:
- global and tenant administration are technically isolated;
- every privileged action is authorized and audited;
- critical changes support approval and effective dating;
- feature flags cannot bypass release/homologation state;
- prices and entitlements reconcile with contracts and billing;
- refund workflows reconcile with the payment provider;
- tenant-impacting incidents are observable and communicable;
- policy precedence is deterministic and testable;
- rollback/compensation behavior is documented for each critical operation.

**Architecture decision:** the Control Center is the internal operational surface; the Policy Engine is the shared enforcement/configuration capability; the Business Admin Panel remains tenant-scoped. They must reuse identity, entitlements, audit, billing, module registry, observability and domain services rather than create parallel sources of truth.

**Status:** target architecture and governance requirements specified. Internal console, policy engine, financial workflows, operational integrations and security controls require staged implementation, penetration testing and operational validation.

---

## 45. Paridade competitiva como princípio permanente

O Bortys combina a amplitude de uma plataforma horizontal com a profundidade operacional de soluções verticais, sobre um único Core adaptativo (sem produtos, bancos ou motores por nicho). Em cada segmento atendido, os fluxos essenciais devem ter profundidade equivalente ou superior às alternativas consolidadas, comprovada por implementação, teste e integração; paridade e superioridade nunca são declaradas a partir de documentação ou plano. Lacunas são registradas com impacto, gravidade, dependências, esforço, prioridade e decisão (implementar, integrar, melhorar, adiar ou excluir com justificativa); ausência que impede a operação fundamental de um segmento-alvo é bloqueador. Matriz, critérios de aceitação e registro vivo: [PARIDADE_COMPETITIVA.md](PARIDADE_COMPETITIVA.md). Esta seção não altera decisões anteriores nem amplia as seis ondas; define critério de aceitação e prioridade dentro delas.


## 15. Núcleo adaptativo — dados, presets e automações

O núcleo adaptativo é uma capacidade horizontal da Bortys. Ele configura a operação de cada empresa sem criar uma versão do produto, um conjunto de telas ou um código separado por segmento.

### 15.1 Invariantes

- A mesma estrutura de navegação, módulos, componentes e contratos atende todos os segmentos.
- A adaptação acontece por dados versionados e configurações validadas, não por forks de código.
- Um preset é um ponto de partida operacional; nunca é uma barreira para configuração manual nem uma imposição permanente.
- A empresa pode usar a Bortys como sistema principal ou como camada integrada, sem perder a identidade do núcleo compartilhado.

### 15.2 Registro de campos configuráveis

Cada definição pertence a uma empresa, entidade e escopo de tipo quando aplicável. O registro controla chave estável, rótulo, tipo, obrigatoriedade, opções, estado ativo e versão.

Tipos iniciais: texto, número, data, booleano e escolha controlada. O banco valida o valor; o frontend apenas apresenta o controle adequado. A definição de tipo é imutável depois de criada. Uma alteração incompatível exige nova chave, não conversão silenciosa.

Os valores carregam a versão da definição que os validou. Desativar um campo impede novos usos, mas não apaga nem reinterpreta o histórico. A evolução inicial cobre ativos vinculados a clientes e ordens de serviço; novas entidades entram pelo mesmo contrato, sem um mecanismo paralelo.

### 15.3 Presets de atividade

O catálogo de presets é versionado e centralizado. Cada empresa registra a versão aplicada por preset. A aplicação é idempotente e aditiva:

- cria apenas definições e itens que ainda não existem;
- registra o vínculo entre o item do preset e o registro criado;
- preserva nomes, preços, durações, campos e escolhas que a empresa já personalizou;
- apresenta versões posteriores como atualização disponível, sem sobrescrever dados;
- permite aplicar mais de um preset quando a operação for híbrida.

Os presets iniciais cobrem clínica, pet shop, oficina e lavanderia. A seleção aparece na configuração inicial da empresa e pode ser ignorada; a aplicação não substitui dados existentes.

Receitas de materiais e níveis mínimos de estoque não devem ser inventados. Quantidade de insumo varia por procedimento, produto, porte, equipamento, unidade e fornecedor. O motor admite receitas versionadas quando houver uma composição validada; regras de estoque dependem dos itens e limites reais de cada unidade. Até lá, o preset cria campos e serviços de referência, com preço inicial neutro.

### 15.4 Automações por evento

A automação é declarativa, limitada e auditável. A empresa escolhe um evento de um catálogo autorizado, condições simples e uma ação de uma lista fixa.

Princípios obrigatórios:

- execução idempotente por empresa, regra e evento;
- versão da regra registrada em cada execução;
- histórico append-only e auditoria;
- limite de regras e de execuções por empresa;
- condições validadas, sem expressões arbitrárias;
- ações sem SQL, código, URL ou webhook fornecido pelo usuário;
- proteção contra ciclos: ações internas não emitem novamente os eventos de domínio que as acionaram.

A primeira entrega permite tarefas internas de acompanhamento e notificações internas. Não envia mensagens ao cliente nem altera ordens, estoque ou financeiro. Novas ações exigem contrato, permissão, auditoria e testes próprios.

### 15.5 Critério de universalidade e evolução

A capacidade só é considerada adaptativa quando dois segmentos materialmente diferentes operam com o mesmo esquema, as mesmas telas e os mesmos serviços de aplicação, diferenciando-se por definições e presets — sem alteração de código por cliente.

Toda nova versão deve provar: isolamento entre empresas e unidades, preservação do histórico, aplicação idempotente, ausência de sobrescrita de personalizações, limites de execução e auditoria. A sequência de implementação é campos configuráveis → presets versionados → automações por evento.

## 46. Central de Links e Documentos, Fechamento, Pagamentos e Acompanhamento externo do cliente

Reconciliação com a implementação real (2026-12-16). Distingue o que **existe** (implementado e testado em banco descartável; nada implantado) do que é **desenho**.

### 46.1 Princípio
Todo ponto em que a empresa dá ao cliente um endereço para agir ou acompanhar passa por **um contrato único de link**, e não por soluções soltas: código aleatório de 256 bits com só o resumo guardado e mostrado uma vez; **classe de poder declarada** (ver, pagar, aceitar), nunca implícita; vencimento obrigatório; revogação com motivo; resposta idêntica para qualquer link que não valha; limites por link, por código desconhecido e global; compartilhamento **declarado** (nunca "mensagem enviada" enquanto não houver canal); histórico imutável. Um link nunca concede poder de outro tipo, e nunca dá acesso ao ambiente interno.

### 46.2 Fechamento
Proposta versionada com termos, Link de Aceite sem login, aceite (ou aceite assistido pela equipe), formalização, efetivação e ordem de serviço, cada passo separado: **Proposta, Aceite, Formalização, Pagamento, Efetivação e Conclusão não se confundem.** A regra de cada empresa define o que é exigido antes de efetivar. **Existe:** banco, telas da equipe e página pública do cliente. **Não existe:** envio ativo do link pelo Bortys (depende de canal externo).

### 46.3 Pagamentos e integração financeira
O ciclo de pagamento reutiliza **um** núcleo financeiro: recebíveis, tentativas de pagamento, eventos do provedor, conciliação. Sinal, saldo, parcial e cobrança avulsa são recebíveis; o link cria uma tentativa do núcleo e **só um evento assinado do provedor baixa o recebível** (nunca o navegador, nunca um redirecionamento). Não existe segundo motor, segunda estrutura de recebíveis nem confirmação paralela. **Existe:** provedor simulado e sandbox. **Depende de terceiros:** provedor real (credenciais, contrato, taxas) e as decisões comerciais de valores, políticas e condições, que não são definidas aqui.

### 46.4 Central de Links e Documentos
**Existe:** a tabela comum e a leitura única (`links_overview`) que reúne o Link de Aceite e os tipos novos; tipos construídos: cobrança (poder de pagar), acompanhamento da ordem (somente leitura), resposta a um pedido da empresa (poder de responder, uma vez) e remarcação/cancelamento de uma reserva (poder de gerenciar só aquela reserva). Sobre eles, o canal operacional do cliente: andamento publicado, pedidos de informação e aprovação, documentos compartilhados (só nome, sem download), regras de remarcação por unidade e fila de mensagens independente de provedor ([CANAL_DO_CLIENTE](CANAL_DO_CLIENTE.md)). **É desenho, não implementado:** download de evidências pelo cliente (exige armazenamento privado e varredura), envio real por canais externos. Detalhes dos mecanismos em [CENTRAL_DE_LINKS](CENTRAL_DE_LINKS.md).

### 46.5 Acompanhamento externo do cliente
Somente leitura e um recado curto: situação da ordem, contratação, serviços contratados, agendamento e resumo financeiro. Nunca custo, margem, equipe, notas internas, dados de outros clientes nem controles administrativos. Não é acesso externo ao sistema interno. **Não construído ainda:** anexos visíveis ao cliente, pedido de informação e aprovação dentro do acompanhamento.

### 46.6 Modalidades do Solo
Individual, Essencial e Operacional operam o ciclo completo (atendimento, proposta, aceite, pagamento, execução, materiais, resultado, relacionamento) sobre o mesmo motor de direitos; a diferença é qual módulo está concedido, nunca código separado. A auditoria do ciclo e as lacunas estão em [SOLO_CICLO](SOLO_CICLO.md) e [SOLO_MODALIDADES](SOLO_MODALIDADES.md). Preços, limites e franquias são decisão comercial e **não** estão definidos neste documento.

### 46.7 Relação com o núcleo adaptativo
A Central e o Fechamento não têm regra por segmento: o que varia (termos, política de sinal, tipos de item) vem de configuração e presets do núcleo adaptativo (seção 15), não de código por cliente.

