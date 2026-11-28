# BORTYS — Blueprint Mestre do Produto
**Versão:** 1.0  
**Data:** 2026-11-28  
**Status:** Documento fundador — direção estratégica e funcional  
**Repositório:** `gusborba9-star/Bortys-`

> Este documento define o que a Bortys pretende ser, para quem existe, como deve ser estruturada e quais princípios não podem ser violados durante sua evolução. É uma especificação de direção, não uma afirmação de que funcionalidades já estejam implementadas.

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

### Estratégia de entrada recomendada

1. Validar o núcleo universal com pequenas e médias empresas.
2. Selecionar empresas-piloto com modelos operacionais diferentes, sem restringir o escopo arquitetural.
3. Implantar com empresas reais e acompanhar tarefas, frequência de uso, retenção e disposição a pagar.
4. Aprimorar presets, configurações e extensões a partir das diferenças observadas.
5. Expandir gradualmente aquisição, marketplace, transações e ecossistema de terceiros.

A escolha final dos segmentos-piloto permanece pendente de validação comercial.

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

Preços e limites não estão definidos neste blueprint. Precisam de pesquisa, entrevistas e testes de disposição a pagar.

## 12. Escopo recomendado do MVP

O MVP não é a plataforma inteira. Deve provar que empresas conseguem gerir um fluxo real de ponta a ponta.

### Incluído no primeiro MVP
- autenticação e onboarding;
- tenant, unidade e memberships;
- RBAC inicial;
- cadastro de clientes;
- catálogo de serviços;
- agenda ou solicitação de serviço;
- leads e pipeline simples;
- orçamento/proposta;
- ordem de serviço ou execução;
- tarefas e equipe;
- registros financeiros básicos associados à operação;
- painel com indicadores essenciais;
- notificações transacionais;
- homepage/perfil público básico;
- portal simples do cliente;
- auditoria e observabilidade;
- importação/exportação de dados.

### Explicitamente fora do primeiro MVP
- marketplace horizontal completo;
- pagamentos e split complexos;
- ERP contábil/fiscal completo;
- folha de pagamento;
- construtor visual no-code livre;
- automação arbitrária por scripts;
- rede social aberta;
- app nativo separado por segmento;
- IA autônoma para decisões críticas;
- microserviços prematuros;
- dezenas de integrações específicas.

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
- segmentos-piloto e país inicial;
- stack definitiva;
- provedor de autenticação, banco, storage e pagamentos;
- modelo de cobrança e preços;
- funcionalidades exatas do primeiro MVP;
- necessidade de app nativo versus PWA;
- estratégia de domínio e SEO;
- política de retenção e níveis de suporte;
- requisitos específicos para segmentos regulados;
- regras de marketplace e pagamentos.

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
- não houver segredos no código ou histórico.

## 16. Governança deste blueprint

Este é o documento mestre de direção. Alterações estruturais devem ser registradas em decisões arquiteturais (ADRs), com contexto, opções, decisão, consequências e data.

O roadmap detalha sequência e critérios de passagem. Nenhuma fase deve ser considerada concluída apenas por telas ou código produzido: exige integração funcional, testes e validação com usuários reais.

---
**Próxima revisão:** após seleção dos segmentos-piloto e decisão de stack/MVP.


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
