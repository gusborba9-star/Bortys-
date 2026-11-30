# BORTYS — Matriz de capacidades, dependências e execução

> O nome histórico do arquivo contém “reduction”; o conteúdo vigente não autoriza redução do escopo. A referência é a ADR-0011 e a governança em EXECUTION_GOVERNANCE.md.

**Versão:** 1.1  
**Data:** 2026-11-30  
**Status:** modelo de referência parcialmente implementado e testado; aplicação executável ainda não iniciada; escopo completo aprovado  
**Base:** Blueprint 1.1, Roadmap 1.1, Plano de Ondas 1.1 e artefatos da Onda 1.

> **Vigência:** esta matriz organiza dependências, profundidade e sequência de construção. Não reduz o escopo do Blueprint/Roadmap. Todo o escopo aprovado deve estar implementado, integrado, testado, revisado em segurança e homologado antes dos pilotos externos. A ativação por tenant e a liberação comercial continuam progressivas e governadas.

## 1. Decisão executiva

A Bortys será construída como **uma plataforma, um Core e duas experiências comerciais**:

- **Bortys Solo:** experiência simplificada para autônomos e microoperações. Prioriza captação, clientes, orçamento, agenda, execução, custos, recebimento e visão de resultado por serviço.
- **Bortys Business:** experiência para empresas com equipe, unidades, papéis, processos e maior volume operacional. Os módulos são ativados conforme a necessidade e o plano.

Não serão dois produtos, bancos ou aplicações independentes. Compartilham identidade, dados canônicos, permissões, motores, eventos, auditoria e conectividade. Solo não é o produto principal de uma empresa estruturada; é a porta de entrada de quem opera individualmente. O crescimento do cliente não exige migração de produto nem reconstrução dos dados.

**Diretriz de engenharia: escopo completo, construção por dependências e liberação governada.** Construir todas as capacidades aprovadas no Blueprint/Roadmap antes dos pilotos. Cada módulo deve ter contratos, estados, segurança, extensibilidade, observabilidade e testes próprios. A ativação progressiva controla exposição e direitos; não é justificativa para adiar a construção.

### Decisões de escopo

1. Marketplace, relacionamento e ecossistema de extensões permanecem no escopo aprovado e devem estar implementados/homologados antes dos pilotos; sua abertura ao público depende dos gates de densidade, segurança e governança.
2. O fluxo comercial ponta a ponta é o centro do primeiro produto.
3. Bortys Assistant entra cedo, mas como assistência contextual e ferramenta de trabalho com limites e aprovação; não como agente autônomo irrestrito.
4. Business Web inclui as capacidades previstas no Blueprint/Roadmap; a construção completa precede os pilotos, com publicação e recursos avançados liberados por gate.
5. Bortys Connect inclui a arquitetura e as capacidades de integração previstas, incluindo importação/exportação, APIs, webhooks, conectores, agente local, CDC quando suportado e Unified APIs justificadas; todas as entregas previstas são construídas antes dos pilotos.
6. Estoque e compras fazem parte do escopo; a profundidade e os presets variam por domínio, mas as capacidades aprovadas devem estar implementadas e homologadas antes dos pilotos.
7. Financeiro inicial é operacional/gerencial, não contábil, fiscal ou escrituração homologada.
8. O monólito modular continua sendo a arquitetura inicial. Não criar microserviços por engine.
9. A seleção de 1–2 empresas em dois nichos valida a plataforma completa; não limita o escopo, a profundidade aprovada nem a arquitetura horizontal.
10. Nenhum módulo será anunciado como disponível só por estar no Blueprint, no modelo SQL ou atrás de feature flag.

## 2. Matriz de capacidades, prioridade e profundidade

Legenda:
- **P0:** dependência estrutural e primeira ordem de implementação.
- **P1:** capacidade subsequente do escopo aprovado, ordenada por dependência e criticidade.
- **P2:** capacidade avançada/ecossistêmica do escopo aprovado, também construída antes dos pilotos. P0/P1/P2 definem sequência, não exclusão ou adiamento para depois dos pilotos.
- **Integrar:** não reconstruir uma especialidade madura quando um fornecedor adequado resolver melhor; a integração governada correspondente continua no escopo.
- **Estrutural agora:** contrato e limites precisam existir desde a fundação.
- **Evolução posterior:** significa etapa posterior dentro da construção pré-piloto, nunca adiamento automático para depois dos pilotos.

| Engine / capacidade | Capacidade estrutural que deve existir | Primeira profundidade comercial | Evolução posterior | Prioridade |
|---|---|---|---|---|
| Universal Core / identidade | contas, empresas legais, unidades, usuários, memberships, papéis, permissões, tenant context, entitlements, auditoria, eventos, anexos e configurações | login, convite, tenant, unidade, papéis essenciais, trilha de ações críticas | SSO/MFA avançado, políticas Enterprise, segregação dedicada | P0 estrutural |
| Adaptive Business Model | entidades de domínio explícitas, campos e formulários configuráveis, estados/etapas, presets, regras versionadas e extensões delimitadas | presets iniciais para assistência/manutenção e pet shop; campos e etapas configuráveis sem código | editor de processos, regras condicionais avançadas, extensões verticais | P0 estrutural |
| CRM / Relationships | pessoas, empresas, contatos, relacionamento, histórico, origem, consentimento e deduplicação | cadastro/importação, timeline, busca, status e histórico de solicitações | segmentação, coortes, enriquecimento e campanhas | P0 |
| Intake / Lead Capture | formulários, links públicos, anexos, origem, validação, spam/rate limits e atribuição básica | link de captação por empresa, solicitação com descrição/fotos, criação de lead/solicitação | múltiplos formulários, roteamento, campanhas e atribuição multicanal | P0 |
| Catalog / Offer | serviços/produtos, preço, duração, variantes, disponibilidade e regras comerciais | catálogo simples de serviços e itens, preço base e duração | pacotes, créditos, memberships, combos, tabelas por unidade | P0 básico / P1 avançado |
| Quote / Sales | proposta versionada, itens, validade, descontos controlados, aprovação/recusa, histórico e conversão | orçamento rápido, edição, envio por link seguro, aceite rastreável e conversão em ordem | checkout, sinal, parcelamento, propostas complexas, assinatura integrada | P0 |
| Booking & Capacity | recursos humanos/físicos, disponibilidade, bloqueios, duração, buffers, concorrência, estados e idempotência | agenda simples, atribuição, prevenção de dupla reserva, remarcação/cancelamento | lista de espera, no-show, depósitos, recorrência, capacidade multiunidade e otimização | P0 básico / P1 avançado |
| Service Delivery / Work Orders | ordem ligada à origem comercial, responsável, etapas, tarefas, evidências, materiais e conclusão | ordem de serviço, checklist simples, status, fotos/anexos e aceite/conclusão | despacho, rota, offline, SLA, equipes externas e custo detalhado | P0 |
| Finance Operations | ledger imutável ou corrigido por lançamentos compensatórios, origem, categoria, contas, recebíveis/pagáveis, conciliação e auditoria | registrar recebimento e despesas/custos diretos vinculados à ordem; mostrar receita, custo direto e margem estimada | fluxo de caixa, recorrência, cobrança, conciliação PSP/bancos, centros de custo e previsões | P0 operacional / P1 |
| Inventory & Procurement | itens, unidades, saldo, movimentos, reservas, fornecedores, compras, recebimento, lote/validade quando necessário | estoque básico e baixa rastreável somente para piloto que dependa disso (pet shop) | compras, reposição, fornecedores, lotes, validade, múltiplos depósitos e inventário avançado | P1 por segmento |
| Workforce | usuários, colaboradores, papéis, habilidades, disponibilidade, atribuição e histórico | equipe, responsável pela ordem, agenda individual e permissões | escala, férias/ausências, comissões, metas, horas e capacidade avançada | P0 básico / P1 avançado |
| Bortys Assistant | Intelligence Core compartilhado, contexto autorizado, ferramentas tipadas, políticas, logs, custos, avaliação e aprovação | classificar solicitação, resumir histórico, extrair dados de áudio/imagem, preparar orçamento e responder perguntas operacionais simples; mutações exigem confirmação | especializações de financeiro, estoque, atendimento e gestão; ações delegadas com limites | P0 assistivo / P1 agentes |
| Business Web | identidade pública, perfil, catálogo publicado, formulário e roteamento para o Core | perfil público com contato e link de solicitação/orçamento | site completo, SEO avançado, páginas por unidade, domínio próprio e portal | P0 mínimo / P1 completo |
| Customer Portal | identidade externa segura, escopo de dados, status e ações permitidas | link seguro de aprovação e acompanhamento de status, sem exigir conta no primeiro fluxo | portal autenticado, documentos, remarcação, pagamentos e histórico | P0 mínimo / P1 completo |
| Bortys Connect | registry, contratos, mapeamento, validação, fonte de verdade, proveniência, idempotência e observabilidade | CSV/XLSX import/export, API versionada e webhooks essenciais; sem sincronização bidirecional genérica | conectores SaaS priorizados, sincronização incremental, agente local, CDC e Unified APIs | P0 básico / P1-P2 |
| Analytics | definições de métricas, eventos, filtros por tenant/unidade e trilha de cálculo | indicadores de solicitações, orçamentos, conversão, ordens, receita recebida, custos diretos e margem estimada | coortes, retenção, capacidade, previsões e benchmarks agregados | P0 básico / P1 |
| Notifications | preferências, templates, entrega, retry, opt-out e auditoria | e-mail e notificações transacionais essenciais; canal escolhido conforme custo/entrega | WhatsApp oficial via provedor, campanhas e orquestração multicanal | P0 básico / P1 |
| Commerce / Entitlements | planos, limites, módulos, add-ons, consumo e enforcement no backend | Solo e Business com limites simples, ativação de módulos e upgrade | marketplace de módulos, billing avançado e usage-based pricing | P0 |
| Control Center / Guide | provisionamento, planos, tenants, suporte, integridade e onboarding | criação de tenant, checklist guiado, configuração inicial, importação e ativação | onboarding self-service completo, migração assistida e parceiros | P0 básico / P1 |

## 3. Fluxo comercial mínimo que precisa funcionar

A primeira versão deve completar sem planilhas paralelas pelo menos este fluxo:

1. Empresa configura perfil, serviços, horário e usuários.
2. Cliente acessa link público e envia solicitação, descrição e fotos.
3. Bortys registra origem, cliente e solicitação; Assistant pode classificar e resumir.
4. Operador prepara orçamento manualmente ou com assistência de voz/IA.
5. Cliente recebe link seguro, visualiza a versão e aceita/recusa.
6. Aceite gera uma única ordem vinculada ao orçamento original.
7. Empresa agenda e atribui responsável/recurso, sem dupla reserva.
8. Execução registra status, checklist e evidências.
9. Recebimento e custos diretos são registrados e vinculados à ordem.
10. Painel mostra receita recebida, custos diretos e margem estimada, sem chamar isso de lucro líquido.
11. Cliente recebe atualização e a empresa consegue consultar todo o histórico.

### Fluxo alternativo por segmento

- **Assistência/manutenção:** solicitação → orçamento → aceite → agenda/ordem → execução/evidências → recebimento/custos → pós-serviço.
- **Pet shop:** cliente/animal → serviço ou venda → agenda → atendimento → cobrança; estoque básico só entra quando a operação realmente consumir/vender item.

O Core deve suportar ambos sem criar aplicações separadas. O preset muda nomenclatura, campos, etapas e módulos habilitados.

## 4. Limites técnicos e de produto que não serão simplificados

Estas propriedades são fundação, não “recursos avançados”:

- Isolamento multi-tenant validado no servidor, RLS e constraints; nenhum dado de tenant pode vazar por consulta, evento, arquivo, erro ou função privilegiada.
- Autorização por papel, unidade, recurso e operação; esconder botão não é autorização.
- Integridade transacional: orçamento aprovado não pode gerar ordens duplicadas; reservas e baixas precisam resistir a concorrência e repetição.
- Idempotência, transactional outbox quando necessário, retries seguros e reconciliação de falhas.
- Auditoria de ações sensíveis, versões de propostas, origem de lançamentos e evidências de aceite.
- Fonte de verdade definida por entidade/operação nas integrações; não habilitar bidirecionalidade genérica.
- Configuração adaptativa sem permitir que o tenant altere políticas de segurança ou execute código arbitrário.
- IA nunca grava diretamente em tabelas de domínio; usa serviços/contratos, escopo mínimo, confirmação e trilha.
- Operações críticas continuam funcionando quando o provedor de IA está indisponível.
- LGPD, retenção, consentimento por finalidade e proteção de anexos desde o início.

## 5. Bortys Assistant — o que entregar sem transformar em chatbot

### V1 — entra na primeira composição comercial
- Interpretar solicitação textual e anexos, sugerindo categoria, urgência operacional e campos faltantes (sem inferir diagnóstico ou decisão regulada).
- Transcrever áudio e estruturar rascunho de orçamento/ordem.
- Resumir histórico de cliente e solicitações.
- Consultar agenda, ordens, propostas, recebimentos e custos conforme permissão.
- Responder perguntas com dados rastreáveis: “quais orçamentos estão aguardando?”, “quais serviços de amanhã ainda não têm responsável?”.
- Preparar ações (rascunho de orçamento, mensagem, tarefa, agendamento), mostrando prévia e pedindo confirmação.
- Registrar ferramenta acionada, usuário, contexto, resultado e custo.

### Não entra na V1
- agente com autonomia irrestrita;
- previsão financeira sem dados suficientes;
- alteração de preço, pagamento, estoque ou agenda sem validação determinística;
- decisões clínicas, fiscais, trabalhistas ou de crédito;
- memória opaca sem origem, política de retenção ou controle.

### Arquitetura
Um Intelligence Core compartilhado, especializações por domínio e ferramentas tipadas. Especializações não criam bancos, tabelas, permissões ou pipelines independentes. Chamadas passam por serviços do domínio. Provedor de IA é substituível; custo e latência são medidos por tenant e habilidade.

## 6. Bortys Connect — sequência pragmática

1. **Importação/exportação assistida:** CSV/XLSX com prévia, mapeamento, validação, deduplicação, relatório de erros e rollback lógico.
2. **API e webhooks essenciais:** autenticação, escopos, assinatura, versionamento, rate limit, idempotência e logs.
3. **Conectores SaaS priorizados:** somente após demanda comprovada; cada conector declara capacidades e lacunas.
4. **Agente local:** serviço outbound, identidade de dispositivo, segredo protegido, buffer, checkpoints, atualização assinada e revogação.
5. **CDC:** apenas quando a origem oferecer suporte confiável e o cliente autorizar. Caso contrário, API, webhook, polling ou arquivo.
6. **Unified APIs:** adotar apenas quando reduzirem manutenção sem esconder diferenças críticas. Não comprar abstração que force a Bortys a limitar o produto.

O cliente pode iniciar como sistema principal sem integrar nada. Integração não deve ser pré-requisito para contratar ou obter valor inicial.

## 7. O que reaproveitar do trabalho existente

| Artefato/capacidade existente | Decisão | Ação necessária |
|---|---|---|
| Blueprint Mestre | Fonte autoritativa | Preservar a visão completa; atualizar somente inconsistências e referências de execução |
| Roadmap detalhado | Backlog completo vigente | Usar como lista de capacidades a construir; P0/P1/P2 e gates ordenam dependências, não retiram itens do escopo pré-piloto |
| Plano de Ondas | Revisar | Reafirmar a decisão de construir todo o escopo antes dos pilotos; organizar dependências, contratos e gates sem postergar capacidades aprovadas |
| Modelo de referência e contratos | Preservar, auditar e completar conforme o escopo aprovado | Implementar os objetos previstos conforme dependências e consumidores definidos; não criar estruturas órfãs sem contrato |
| Testes de isolamento, autorização, concorrência e idempotência | Preservar | São gates obrigatórios em cada fatia funcional |
| Capacidades compartilhadas com Tysvora | Preservar no nível de especificação | Reusar contratos e padrões, sem compartilhar banco, deploy, dados ou serviço entre produtos |
| ADRs de organização, limites e ciclo de vida | Preservar | Não alterar invariantes comerciais/administrativas sem novo ADR |
| PR #1, PR #2 e PR #4 | Aguardam autorização explícita de merge | Integração na ordem #1 → #2 → #4. Após a #1, retarget #2 e #4 para `main` e reexecutar CI; as três branches estão sem conflito entre si e com a `main`. |
| 590 testes PostgreSQL 17 e 290 sabotagens | Evidência da versão de referência na CI `auditoria` (run 46539547793) | Distinguir versão, ambiente e escopo; não declarar aplicação pronta; repetir validação após mudanças relevantes; a integração das PRs deve preservar a evidência e reexecutar a suíte de CI |

**Atenção:** não existe aplicação executável nem operação em produção. O modelo SQL e seus testes são uma base de referência testada, não um produto funcional. A evidência atual combinada é 590/590 testes em PostgreSQL 17 e 290/290 sabotagens na CI `auditoria` (run 46539547793); a validação Supabase de 404 testes refere-se a uma versão anterior. A revisão integral dos fluxos de referência foi concluída e registrada em `docs/onda-1/10-roteiro-de-revisao.md`. O financeiro não está homologado para operações reais.

## 8. Fronteiras de domínio e decisões de implementação

### Construir após as dependências-base, ainda antes dos pilotos

A lista abaixo representa capacidades do escopo aprovado, não uma fila de funcionalidades opcionais para depois dos pilotos. A ordem exata é definida por dependências, critérios de aceite e maturidade externa.
- marketplace Bortys, feed institucional e descoberta horizontal;
- marketplace de extensões e programa de parceiros, com sandbox, revisão e governança;
- site builder e portal autenticado previstos no Blueprint;
- campanhas, fidelidade, memberships, gift cards e comissões;
- estoque avançado, compras, lotes e múltiplos depósitos;
- workforce avançado, escalas, ausências, horas e comissões;
- roteirização e despacho sofisticados;
- agente local e CDC quando suportados e autorizados;
- Unified APIs e conectores previstos, preservando diferenças dos fornecedores;
- analytics preditivo e benchmarking conforme disponibilidade e qualidade de dados;
- low-code visual governado e automações com políticas.

A lista indica dependência e ordem, não retirada do escopo. Recursos sujeitos a autorização externa só podem ser certificados/liberados com evidência correspondente.

### Integrar, não reconstruir
- emissão fiscal, escrituração contábil e obrigações legais;
- folha de pagamento;
- processamento de pagamento e adquirência;
- assinatura eletrônica qualificada quando exigida;
- provedores de e-mail/SMS/WhatsApp;
- mapas/roteirização especializada quando a demanda justificar.

### Decisões de implementação que reduzem retrabalho sem reduzir escopo
- uma experiência responsiva/PWA em vez de apps nativos por segmento;
- um monólito modular em vez de microserviços;
- poucos presets validados em vez de dezenas;
- regras configuráveis limitadas e versionadas em vez de construtor no-code irrestrito;
- Business Web completo conforme escopo, sem construtor arbitrário de código;
- margem estimada após custos diretos em vez de “lucro líquido” sem base fiscal/contábil;
- links seguros e tokenizados em vez de exigir conta de consumidor no primeiro contato.

## 9. Sequência de execução do escopo completo

| Etapa | Objetivo | Saída verificável |
|---|---|---|
| A — Consolidação documental | autoridade, decisões, contratos, inventário do existente e rastreabilidade | documentos coerentes, ADR-0011 vigente, backlog completo preservado |
| B — Fundação executável | identidade, tenant, memberships, RBAC, RLS, auditoria, storage, observabilidade, CI e deploy | fundação integrada e segura, com evidência reproduzível |
| C — Núcleo operacional | CRM, catálogo, captação, orçamento, aceite, agenda, OS, estoque, financeiro operacional e histórico | fluxos dos nichos completos em ambiente de teste, sem duplicidade e com rastreabilidade |
| D — Capacidades de produto | Business Web, portal, Workforce, Assistant, engagement, analytics, billing e demais módulos previstos | capacidades implementadas e integradas segundo contratos e gates do Blueprint/Roadmap |
| E — Ecossistema e escala | Connect, conectores, agente local/CDC quando aplicável, marketplace, Enterprise e setor público | contratos, testes, homologações e dependências externas explicitados; sem falsa certificação |
| F — Homologação integrada | regressão de ponta a ponta, segurança, carga, recuperação, migração, suporte e onboarding | todo o escopo aprovado demonstrado em ambiente representativo e pronto para pilotos |
| G — Pilotos externos | 1–2 empresas em dois nichos distintos | evidência de ativação, recorrência, confiabilidade, suporte, custo de servir e disposição a pagar |

A implementação deve ser fatiada verticalmente: cada fatia inclui interface, serviço de domínio, persistência, autorização, testes, auditoria e observabilidade. Não construir primeiro todas as tabelas, depois todas as APIs e por último todas as telas.

## 10. Gates de produto e critérios de liberação

Um módulo só avança de estado quando cumprir:

1. **Projetado:** usuário, problema, jornada, regras, exceções e métricas definidos.
2. **Implementado:** interface e serviço de domínio integrados; não é apenas protótipo.
3. **Testado:** caminhos felizes, falhas, concorrência, repetição e permissões cobertos.
4. **Revisado em segurança:** isolamento, exposição, segredos e abuso avaliados.
5. **Homologado:** testado com dados e operação representativos.
6. **Liberado comercialmente:** documentação, suporte, limites, preço e monitoramento definidos.
7. **Contratado/ativado:** entitlement aplicado no backend e onboarding concluído.
8. **Operacional:** uso real medido; degradação e incidentes monitorados.

### Métricas mínimas da primeira versão
- tempo entre cadastro e primeira solicitação;
- tempo entre solicitação e orçamento;
- taxa de aceite de orçamento;
- ordens concluídas por empresa;
- percentual de fluxos concluídos sem planilha paralela;
- tempo administrativo por ordem;
- receita recebida e custos diretos registrados;
- margem estimada por ordem;
- usuários ativos por tenant;
- retenção em 30/60/90 dias;
- tickets de suporte por tenant;
- custo de infraestrutura e IA por tenant ativo.

Não declarar product-market fit com poucos pilotos. A meta inicial é validar que a operação usa o produto de forma recorrente, obtém valor e aceita pagar, além de identificar o custo de implantação e suporte.

## 11. Riscos e controles

| Risco | Controle |
|---|---|
| Cortar tanto que Bortys vire um micro-ERP genérico | preservar Core adaptativo, conectividade, Assistant e módulos compartilhados como estrutura; limitar apenas a profundidade inicial |
| Lentidão por ciclos longos e retrabalho | Definition of Ready, contratos congelados, fatias verticais, paralelização por ownership e uma revisão consolidada por etapa |
| Assistente virar chatbot decorativo | toda habilidade precisa consultar dados reais autorizados ou preparar uma ação real |
| IA causar mutação incorreta | confirmação, validação determinística, idempotência e auditoria |
| Financeiro apresentar lucro falso | mostrar receita, custos diretos e margem estimada; integrar contabilidade/fiscal |
| Estoque atrasar empresas sem estoque | tornar o módulo opcional e obrigatório apenas no preset que o exige |
| Integração consumir o cronograma | iniciar com importação/exportação, API e webhooks; conectores por demanda |
| Personalização gerar forks | presets, configuração limitada e extensões com contratos |
| Especificação parecer software pronto | manter status de implementação e evidência por módulo |
| Dependência de poucos pilotos | auditoria competitiva, sinais públicos de adoção, telemetria e métricas; observar jornadas reais nos pilotos e entrevistar apenas para lacunas específicas |

## 12. Critério de encerramento da consolidação documental

Esta revisão documental está concluída quando:
- a matriz de capacidades e prioridades está versionada;
- o fluxo de entrada e os gates estão definidos;
- a diferença entre Solo e Business está explícita;
- os invariantes técnicos estão preservados;
- todo o escopo aprovado está mapeado; dependências externas e exclusões reais de domínio estão identificadas;
- PRs existentes permanecem sem merge automático;
- a próxima execução é a fundação executável conforme Blueprint/Roadmap, sem reabrir decisões já aprovadas.

**Próximo trabalho técnico:** executar a Onda 2 com autenticação, tenant, memberships, RBAC, RLS, auditoria, storage, observabilidade, CI e deploy. O trabalho documental só reabre por inconsistência real, decisão nova, mudança de contrato ou evidência de falha.
