# BORTYS — Roadmap do Produto
**Versão:** 1.0  
**Data:** 2026-11-28  
**Status:** Planejamento inicial — fases e gates propostos

> Roadmap orientado a resultados e critérios de saída, não a promessas de datas. As durações serão estimadas depois da definição de equipe, stack, orçamento e disponibilidade.

## Visão de entrega

A ordem recomendada é: **fundação segura → fluxo operacional vendável → validação em empresas reais → presença digital e relacionamento → inteligência e integrações → marketplace**.

Não desenvolver todos os seis pilares em paralelo. O risco de dispersão é maior do que o benefício de amplitude no estágio inicial.

## Fase 0 — Definição e redução de risco
**Prioridade:** P0  
**Objetivo:** converter a visão em decisões implementáveis.

Entregas:
- [ ] escolher 2–3 segmentos-piloto;
- [ ] entrevistar pelo menos 5–10 empresas por segmento candidato;
- [ ] mapear jornadas reais e exceções;
- [ ] definir ICP e comprador;
- [ ] selecionar o fluxo principal do MVP;
- [ ] definir stack, ambientes e estratégia de deploy;
- [ ] definir modelo de dados inicial;
- [ ] definir requisitos LGPD e classificação de dados;
- [ ] definir hipótese de preço e disposição a pagar;
- [ ] criar ADRs das decisões técnicas centrais.

Gate de saída:
- problema e usuário comprador definidos;
- pelo menos um fluxo ponta a ponta priorizado;
- segmentos-piloto justificados por evidência;
- arquitetura e stack aprovadas;
- escopo MVP congelado para o primeiro ciclo.

## Fase 1 — Fundação da plataforma
**Prioridade:** P0  
**Objetivo:** criar base multi-tenant segura, observável e evolutiva.

Entregas:
- [ ] estrutura do repositório, padrões e CI;
- [ ] ambientes local, staging e produção;
- [ ] autenticação e gestão de sessão;
- [ ] organizações/tenants e unidades;
- [ ] memberships, convites e RBAC;
- [ ] RLS e testes negativos de isolamento;
- [ ] auditoria de ações críticas;
- [ ] storage privado e políticas de acesso;
- [ ] configuração por tenant;
- [ ] feature flags e entitlements;
- [ ] logs, métricas e monitoramento de erros;
- [ ] backups e teste de restauração;
- [ ] documentação de segurança e threat model inicial.

Gate de saída:
- dois tenants de teste não conseguem acessar dados um do outro;
- permissões são verificadas no servidor;
- fluxos de login, convite, revogação e recuperação funcionam;
- restauração de backup foi testada;
- CI bloqueia falhas críticas.

## Fase 2 — MVP operacional
**Prioridade:** P0  
**Objetivo:** permitir que uma empresa opere um processo real dentro da Bortys.

Entregas:
- [ ] cadastro de clientes e contatos;
- [ ] catálogo de serviços/produtos;
- [ ] agenda, disponibilidade e solicitações;
- [ ] leads e pipeline comercial simples;
- [ ] orçamento/proposta;
- [ ] ordem de serviço ou fluxo de execução;
- [ ] tarefas, equipe e atribuições;
- [ ] registros financeiros operacionais;
- [ ] painel com indicadores essenciais;
- [ ] notificações transacionais;
- [ ] importação/exportação CSV;
- [ ] histórico e auditoria;
- [ ] testes de ponta a ponta.

Gate de saída:
- empresa-piloto completa o fluxo sem planilhas paralelas para o processo escolhido;
- dados e estados são consistentes;
- usuários conseguem executar tarefas sem assistência contínua;
- métricas de ativação e falhas estão instrumentadas.

## Fase 3 — Pilotos pagos e adequação produto-mercado inicial
**Prioridade:** P0  
**Objetivo:** provar valor e viabilidade comercial antes de expandir.

Entregas:
- [ ] onboarding assistido e templates por segmento;
- [ ] implantação em 5–10 empresas piloto;
- [ ] telemetria de uso e funis de ativação;
- [ ] entrevistas de acompanhamento;
- [ ] correção de fricções e bugs;
- [ ] suporte e base de conhecimento;
- [ ] teste de preços e empacotamento;
- [ ] medir retenção, uso recorrente e disposição a pagar;
- [ ] documentar processos que exigem extensões de domínio.

Gate de saída:
- empresas utilizam o produto em operação recorrente;
- há evidência de disposição a pagar;
- retenção e ativação apresentam tendência aceitável;
- custo de implantação e suporte é conhecido;
- principais lacunas do MVP estão priorizadas por impacto.

## Fase 4 — Presença digital e portal do cliente
**Prioridade:** P1  
**Objetivo:** conectar operação interna à experiência pública.

Entregas:
- [ ] Business Identity Engine v1;
- [ ] homepage/perfil público por empresa;
- [ ] catálogo público sincronizado;
- [ ] formulários e captação de leads;
- [ ] páginas indexáveis com SSR/SSG/revalidação;
- [ ] SEO técnico, sitemap e metadados;
- [ ] portal do cliente;
- [ ] solicitações e status;
- [ ] agendamento ou orçamento público;
- [ ] domínio próprio como upgrade;
- [ ] regras de publicação e privacidade por campo.

Gate de saída:
- conteúdo público é consistente com a fonte interna;
- dados privados não são expostos;
- leads e solicitações chegam ao painel com rastreabilidade;
- páginas passam por testes de indexação, performance e acessibilidade.

## Fase 5 — Customer Engagement Engine
**Prioridade:** P1  
**Objetivo:** aumentar recorrência e continuidade de relacionamento.

Entregas:
- [ ] follow de empresa pelo consumidor;
- [ ] carteira “Empresas que acompanho”;
- [ ] publicações institucionais cronológicas;
- [ ] comunicados e atualizações;
- [ ] preferências e gestão de notificações;
- [ ] consentimentos separados por finalidade;
- [ ] segmentação básica de clientes;
- [ ] campanhas autorizadas;
- [ ] estados comerciais independentes do follow;
- [ ] métricas de engajamento, retorno e descadastro.

Gate de saída:
- consumidor entende e controla o que acompanha;
- empresa diferencia comunicação operacional de marketing;
- revogação e preferências são respeitadas;
- o módulo demonstra impacto mensurável em retorno ou retenção.

## Fase 6 — Growth & Intelligence
**Prioridade:** P1/P2  
**Objetivo:** transformar dados operacionais em decisões melhores.

Entregas:
- [ ] funis e atribuição de leads;
- [ ] campanhas e cupons;
- [ ] analytics por serviço, equipe e unidade;
- [ ] relatórios de conversão e recorrência;
- [ ] alertas operacionais configuráveis;
- [ ] dashboards por segmento;
- [ ] exportação e agendamento de relatórios;
- [ ] recursos de IA assistiva com limites, explicabilidade e aprovação humana.

Gate de saída:
- métricas têm definições consistentes;
- usuários conseguem agir sobre os insights;
- custo de IA é mensurável e controlável;
- recomendações não executam decisões críticas sem aprovação.

## Fase 7 — Integrações e ecossistema
**Prioridade:** P2  
**Objetivo:** reduzir fricção de adoção e conectar sistemas existentes.

Entregas:
- [ ] API pública versionada;
- [ ] webhooks assinados;
- [ ] OAuth e gestão segura de credenciais;
- [ ] importadores adicionais;
- [ ] conectores priorizados por demanda real;
- [ ] sincronização idempotente e observável;
- [ ] registry de conectores;
- [ ] documentação e sandbox para parceiros;
- [ ] limites, quotas e monitoramento por tenant.

Gate de saída:
- integrações têm contratos e versionamento;
- falhas podem ser diagnosticadas e reprocessadas;
- segredos não são expostos;
- conectores têm testes de compatibilidade.

## Fase 8 — Consumer Marketplace
**Prioridade:** P2/P3  
**Objetivo:** criar descoberta e contratação quando houver densidade local suficiente.

Entregas:
- [ ] taxonomia de categorias e serviços;
- [ ] busca por localização e intenção;
- [ ] perfis públicos e filtros;
- [ ] solicitação de orçamento/reserva;
- [ ] avaliações verificadas;
- [ ] destaque patrocinado identificado;
- [ ] métricas de oferta, demanda e conversão;
- [ ] mecanismos antifraude e moderação;
- [ ] pagamentos e comissões apenas quando a transação for efetivamente intermediada.

Gate de saída:
- densidade mínima de empresas por categoria/região;
- consumidores geram solicitações qualificadas;
- empresas respondem em SLA definido;
- qualidade e confiança são monitoradas;
- economia unitária do marketplace é sustentável.

## Fase 9 — Escala e oferta Enterprise
**Prioridade:** P2/P3  
**Objetivo:** suportar organizações maiores com governança e operação robustas.

Entregas:
- [ ] múltiplas unidades e hierarquias avançadas;
- [ ] permissões granulares e SSO quando necessário;
- [ ] auditoria e exportações avançadas;
- [ ] SLA e suporte premium;
- [ ] isolamento dedicado opcional;
- [ ] controles avançados de segurança;
- [ ] gestão de custos e quotas;
- [ ] alta disponibilidade e recuperação de desastre;
- [ ] testes de carga e capacidade;
- [ ] processos de implantação e migração.

Gate de saída:
- requisitos contratuais e de segurança atendidos;
- capacidade e recuperação testadas;
- suporte e operação dimensionados;
- custo de servir e margem conhecidos.

## Priorização contínua

Avaliar cada iniciativa por:
1. impacto no problema central do cliente;
2. frequência do uso;
3. potencial de retenção e receita;
4. número de segmentos beneficiados;
5. risco técnico/regulatório;
6. custo de construção e manutenção;
7. dependências.

Classificação:
- **P0:** necessário para provar e operar o MVP;
- **P1:** amplia adoção, retenção e valor após validação;
- **P2:** amplia integrações, escala e diferenciação;
- **P3:** expansão opcional ou dependente de maturidade do mercado.

## Indicadores de acompanhamento do roadmap

Revisar mensalmente:
- progresso dos gates, não apenas percentual de tarefas;
- ativação e retenção por coorte;
- uso recorrente por módulo;
- conversão de piloto em cliente pagante;
- churn e expansão;
- custo de implantação e suporte;
- incidentes de segurança e confiabilidade;
- custo de infraestrutura por tenant;
- qualidade e velocidade de entrega.

## Riscos principais e mitigação

| Risco | Mitigação |
|---|---|
| Escopo excessivo e produto genérico | MVP estreito e segmentos-piloto |
| Customizações por cliente | presets, extensões e critérios de produto |
| Vazamento entre tenants | RLS, autorização server-side e testes negativos |
| Marketplace sem liquidez | lançar por região/categoria após densidade |
| Custos de comunicação/IA | quotas, medição e cobrança por consumo |
| Integrações frágeis | contratos versionados, idempotência e observabilidade |
| Exposição de dados pessoais | minimização, consentimento e controles LGPD |
| Roadmap guiado por opinião | entrevistas, telemetria e métricas de resultado |

## Regra de execução

Não avançar de fase apenas porque o código foi escrito. Avançar quando os critérios de saída forem demonstrados em ambiente de teste ou com empresas reais, conforme o gate.

---
**Próxima revisão:** depois da seleção de segmentos-piloto, definição do MVP e decisão da stack.


## 10. Diretriz transversal: validar amplitude, não escolher um nicho para a arquitetura

A Bortys deve ser arquitetada desde o início como plataforma horizontal e adaptativa. A escolha de pilotos não significa verticalizar o produto nem restringir sua capacidade a 2–3 segmentos.

### Estratégia correta de validação

- [ ] Definir um conjunto diversificado de empresas-piloto, com operações materialmente diferentes.
- [ ] Testar ao menos um negócio baseado em agenda/atendimento, um baseado em pedidos/estoque e um baseado em execução/serviço de campo, quando viável.
- [ ] Demonstrar que todos usam o mesmo core e a mesma aplicação, com configurações e módulos distintos.
- [ ] Registrar quais necessidades são resolvidas por configuração, quais exigem preset e quais justificam extensão de domínio.
- [ ] Medir o custo de implantação e manutenção de cada perfil.
- [ ] Rejeitar customizações que criem forks ou exceções permanentes no núcleo sem justificativa arquitetural.

### Critério de saída adicional

O core será considerado validado em amplitude quando empresas de perfis operacionais distintos conseguirem concluir seus fluxos principais na mesma plataforma, sem duplicação do produto e sem comprometer segurança, integridade ou usabilidade.

A estratégia comercial pode começar por segmentos ou regiões com maior potencial de aquisição. Isso é uma decisão de go-to-market, não uma limitação da arquitetura.

