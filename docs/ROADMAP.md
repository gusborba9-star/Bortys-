# BORTYS — Roadmap do Produto
**Versão:** 1.2  
**Data:** 2026-12-10  
**Status:** backlog completo vigente — sequência de execução governada por ADR-0011

> **Dono do status (2026-12-10):** o andamento real (estado, evidências, pendências) vive no [PAINEL_DE_PROGRESSO](PAINEL_DE_PROGRESSO.md) e na [MATRIZ_FECHAMENTO](MATRIZ_FECHAMENTO.md). Os banners de «Progresso» abaixo são **históricos** e não refletem o estado atual.


> **Progresso (2026-11-30):** Onda 1 com 29 de 33 marcações do plano original. Os quatro itens de descoberta/comercial foram reclassificados para os gates pré-piloto e piloto; não bloqueiam a Onda 2. As três decisões de borda do ADR-0009 foram implementadas no SQL/contratos e validadas com 596/596 testes PostgreSQL 17 e 290/290 sabotagens na CI `auditoria` (run 46541133521); a homologação na aplicação pertence à Onda 2. Evidências em onda-1/README.md; ordem de execução em ROADMAP_ONDAS.md. Item marcado = definição ou modelo de referência verificado; não significa funcionalidade em produção.

> **Diretriz estratégica permanente (2026-12-11):** [BLUEPRINT §4.1](BLUEPRINT.md) — amplitude de plataforma empresarial, profundidade de soluções especializadas e inteligência de ecossistema integrado. Vale para todas as etapas ainda não concluídas; etapas concluídas não são reabertas sem lacuna crítica. A pesquisa competitiva é conduzida fora do desenvolvimento e chega como instruções por domínio e etapa; sem mudança de sequência ou de escopo por si só.

> **Confronto com o mercado (2026-12-02):** etapa fixa antes de cada construção; primeira rodada em [COMPARATIVO_MERCADO_ONDAS_2_3.md](COMPARATIVO_MERCADO_ONDAS_2_3.md): 9 lacunas, 4 pontos que o Blueprint não previu e 5 decisões de arquitetura para o responsável.

> **Onda 3 (2026-12-02):** fatia 1, carteira de clientes (banco: modo por empresa, guarda quando o profissional sai, indicadores sem conteúdo) e fatia 2, telas de Clientes (lista, busca, cadastro, ficha, itens, consentimento por canal), testadas e na prévia fechada da Vercel (módulo de clientes ligado só na empresa de demonstração). Fatia 3 (registro de quem consultou, entrega em lote e tela da guarda) construída e testada. Fatia 4 (nome de exibição de quem sai, segundo responsável pela tela) construída e testada. Fatia 5 (importação de clientes por planilha, com conferência de todas as linhas e desfazer) construída e testada. Fatia 6: importação completa só os campos vazios de quem já existe (e o desfazer devolve só o que ela completou) e o registro de [diferenciais](DIFERENCIAIS.md) passa a ser atualizado a cada fatia. Fatia 7: a proprietária escolhe como a equipe é chamada (profissional, vendedor, cuidador, técnico, atendente) nas telas de carteira, guarda e ficha. Fatia 8: supervisão por unidade (o gerente vê a carteira da equipe; a proprietária não herda; só leitura; com registro). Fatia 9: ficha única do cliente (linha do tempo que respeita carteira, permissão e unidade). Fatia 10: perfil de contador e consultor externo (convite em um passo com papel só de leitura do financeiro, acesso com prazo que vence sozinho e «Minhas empresas» com o financeiro de todas as empresas atendidas). Fatia 11: compartilhamento pontual da ficha com alguém de fora (por e-mail da conta, só as seções escolhidas, vence sozinho, revogável, com registro de aberturas). Fatia 12: acompanhamento depois do atendimento (modelos, tarefas com prazo, fila por pessoa respeitando a carteira, desfecho e indicadores de continuidade). Fatia 13: união de cadastros duplicados, por vínculo e reversível. **Trilha de clientes fechada em 2026-12-03** ([fechamento](onda-3/14-fechamento.md)); o gate da Onda 3 inteira do plano de referência não é afirmado aqui. Adiantadas como trilhas futuras: lado do paciente e módulo clínico (§15-A) ([índice](onda-3/README.md)). **Onda 4, fatia C1 (2026-12-03):** canal do cliente — vínculo por e-mail, mensagem que vira tarefa, consentimento por finalidade e encerramento, tudo desligado por padrão ([documento](onda-4/01-canal-do-cliente.md)). **Fatia C2:** convite de balcão (QR de uso único), carteira do paciente, histórico de acessos. **Fatia C3 (2026-12-03):** QR fixo da recepção com aprovação da equipe e sugestão de cadastro existente ([documento](onda-4/04-qr-fixo-da-recepcao.md)). **Fatia C4 (2026-12-03):** conversa em duas vias com histórico único, resposta que baixa a tarefa e «lida pelo cliente» ([documento](onda-4/05-conversa-em-duas-vias.md)). Próximas: SLA e fila, check-in respondido, indicadores de resposta e abandono.

> **Progresso (2026-12-01):** Onda 2 em execução: etapas 1 a 8 concluídas (a 8, cópia e restauração ensaiadas com cópia própria), prévia de fechamento na Vercel conferida (`previa/onda-2`); Onda 2 concluída, Onda 3 só com o aval do responsável ([índice](onda-2/README.md)). O que já foi testado e validado, e o que falta, está em «Situação da fundação», na Fase 1. Nenhuma produção liberada; só dado sintético.

> **Etapa 3 — núcleo adaptativo (2026-12-10; atualização 2026-12-12: PR #102 mergeada na `main` em 2026-12-11 às 19:22 UTC e as três migrations constam como aplicadas no banco hospedado, ver [controle](CONTROLE_DE_IMPLANTACAO.md) §6; o texto a seguir é o histórico de 2026-12-10/11):** I-1 (campos configuráveis), I-2 (presets versionados) e I-3 (automações por evento) foram implementados na branch `etapa-3-adaptativo`, PR #102 em Draft. Em 2026-12-11 foi acrescentado o registro declarativo de entidades extensíveis (F3), a decisão de privacidade das tarefas de automação e a auditoria competitiva ampliada (docs 21 e 22). Validação integrada na CI conforme o doc 20; não aplicar as migrations ao Supabase hospedado nem fazer merge sem autorização. Detalhes e limites em [onda-3/20](onda-3/20-nucleo-adaptativo-diagnostico-e-evolucao.md).
> **Carteira do cliente (2026-12-11, [modelo](MODELO_CARTEIRA.md)):** crédito, vale, sinal e pacote pré-pago sobre o financeiro, com livro de movimentações somente de acréscimo e saldo derivado. **Implementada e testada em banco descartável (PG16 local);** migration `20261211200000_customer_wallet.sql` **aplicada** no banco hospedado em 2026-12-12 às 03:46 UTC (cerca de 36 s depois do merge da PR #106 na `main`; origem e autoria não identificadas, ver [CONTROLE_DE_IMPLANTACAO](CONTROLE_DE_IMPLANTACAO.md) §6); **aplicação (Vercel) não implantada, não homologada, não liberada para uso real.** Inclui a reserva do pacote na agenda, a venda pela cobrança, a política de falta e cancelamento tardio, o uso entre unidades da mesma empresa, o reembolso explícito e a rotina de vencimento (o job `bortys-wallet-expiry`, diário às 05:25 UTC, está ativo no agendador do banco hospedado desde essa aplicação; hoje sem instrumentos, portanto sem efeito). Faltam os avisos automáticos ao cliente e a homologação com usuário real.
>
> **Fechamento da carteira (2026-12-12, branch `carteira-fechamento`, [modelo](MODELO_CARTEIRA.md)):** três pontos que ficaram como risco residual na integração. **Estado: implementado e testado em banco descartável; CI completa verde (30 de 30) antes da integração; integrado na main em 2026-12-12 (commit 02ec2c4, PR #107);** a migration `20261212000000_wallet_closure.sql` está **aplicada** no banco hospedado (2026-12-12 às 19:35 UTC, cerca de 36 s depois do merge da PR #107; origem e autoria não identificadas, ver [controle](CONTROLE_DE_IMPLANTACAO.md) §6; conferência de impressão digital sem divergência), **não implantada na aplicação (Vercel em `89dcb5f`), não homologada; carteira não liberada para uso real.** Critérios de conclusão (cada um só é marcado ao passar):
> - [x] **Concorrência:** uma ordem de travas única (recebível → instrumentos por id → baixa) nas quatro operações que juntam carteira e recebível. A ordem de travas tem testes concorrentes sem 40P01 (pagamentos cruzados com instrumentos, reembolso contra estorno da compra, troca de serviço contra reserva); isso comprova a ausência de impasse nesses cenários, não a repetição.
> - [x] **Repetição do impasse (40P01), implementação concluída:** repetição implementada no banco (as quatro operações) e no servidor web (a função `withRetry`, usada nas ações da carteira), com a mesma chave de idempotência. Concluído é o código; **a validação por teste integrado não está concluída (item seguinte)**.
> - [ ] **Repetição do impasse (40P01), cobertura de testes integrados, parcial (aberto):** no banco, um único teste de integração exercita a repetição da vítima de impasse, e só no **reembolso** (`test_deadlock_victim_is_retried_with_the_same_idempotency_key`); as outras três operações usam o mesmo molde, mas **sem teste próprio de repetição**. No servidor, a `withRetry` tem apenas teste unitário genérico com função simulada (`web/tests/retry.test.ts`); **nenhum teste exercita a repetição do servidor em uma operação da carteira**, nem no reembolso. Enquanto isso não existir em cada operação relevante, a proteção não é declarada integralmente validada.
> - [x] **Compensação entre unidades:** valor de cada consumo gravado no livro (rateio exato, a última unidade leva o resto), relatório por unidade e período (a receber, a pagar; por pacote o consumido, o devolvido ao cliente e o disponível, com reembolso e estorno de reembolso descontados e fora da compensação), sem tocar em caixa nem receita, isolado por empresa e por permissão.
> - [x] **Serviço no agendamento:** histórico de serviços (um ou mais) por agendamento; reserva de pacote exige serviço compatível; serviço do pacote não sai de agendamento reservado; agendamentos antigos ficam sem serviço e nada é presumido; pedido público grava o serviço escolhido.
> - [x] CI completa verde no SHA da PR (PG17 descartável, navegador, sabotagens, auditoria de mutações) e documentos conferidos.
> - Fora deste fechamento (continuam abertos): reembolso fora da compensação (decisão mantida: reembolso não vira dívida entre unidades), avisos automáticos ao cliente, aplicação no banco hospedado, implantação e homologação.

> Roadmap orientado a resultados e critérios de saída, não a promessas de datas. As durações serão estimadas depois da definição de equipe, orçamento e disponibilidade.

> **Direção vigente (2026-11-30):** construir e homologar o escopo completo deste Roadmap e do Blueprint antes dos pilotos externos. Executar a ordem definida em ROADMAP_ONDAS.md: Fase 0 → Fase 1 → Fase 2 → Fases 4 a 9 → Fase 3 (pilotos). A Fase 3 mantém seu identificador histórico, mas é executada por último. P0/P1/P2 definem prioridade e dependências, não itens que podem ser adiados para depois dos pilotos. Ver ADR-0011 e docs/EXECUTION_GOVERNANCE.md.

## Visão de entrega

A ordem de execução é: **definições → fundação segura → núcleo operacional → presença digital, relacionamento, inteligência, conectividade, marketplace e escala → integração e homologação do escopo completo → pilotos externos**.

O trabalho deve ser organizado por dependências e fatias verticais. Não reabrir decisões já aprovadas nem repetir auditorias sem mudança de código, falha ou evidência nova.
## Fase 0 — Definição e redução de risco
**Prioridade:** P0  
**Objetivo:** converter a visão em decisões implementáveis.

Entregas:
- [x] mapear e auditar categorias de soluções concorrentes, capacidades consolidadas, modelos de operação e sinais públicos de adoção; evidências em [`docs/COMPETITIVE_AUDIT.md`](COMPETITIVE_AUDIT.md) e [`docs/MARKET_INTELLIGENCE.md`](MARKET_INTELLIGENCE.md);
- [x] estabelecer método de mineração de avaliações, reclamações, fóruns, comentários técnicos e vagas, com primeira amostra rastreável; manter a inteligência de mercado como frente contínua, sem entrevistas obrigatórias nem bloqueio da construção;
- [x] estabelecer a tese de produto horizontal: Core adaptativo, experiências Solo/Business e operação nativa, conectada ou híbrida;
- [x] selecionar pet shop e assistência técnica/manutenção como perfis iniciais de referência para os fluxos operacionais, sem exclusividade de mercado ou limitação arquitetural;
- [x] selecionar o fluxo principal do MVP como marco técnico de integração;
- [x] definir stack, ambientes, estratégia de deploy e modelo de dados inicial;
- [x] definir requisitos LGPD e classificação de dados;
- [x] criar ADRs das decisões técnicas centrais.

Itens deliberadamente transferidos para gates posteriores:
- ICP, comprador e segmentos de entrada: definir antes da seleção/onboarding dos pilotos da Onda 4, usando auditoria competitiva, dados de produto, custo de servir e critérios objetivos de atratividade;
- hipótese final de preço/empacotamento: consolidar durante as Ondas 3 e 5, depois de conhecer custos reais de infraestrutura, suporte, implantação e uso; testar disposição a pagar na Onda 4;
- jornadas e exceções específicas de cada operação: validar por telemetria, testes representativos e observação assistida durante homologação e pilotos; entrevistas qualitativas são recurso complementar quando existir uma pergunta sem resposta nos dados, não uma etapa obrigatória nem bloqueio de construção.

Gate de saída:
- problema e categoria de solução sustentados pela auditoria competitiva e evidências de mercado;
- fluxo ponta a ponta priorizado como marco técnico;
- arquitetura, stack e escopo completo aprovados;
- dependências técnicas e regulatórias mapeadas;
- pendências comerciais e de validação externa transferidas para seus gates específicos, sem bloquear a fundação ou o núcleo operacional.

## Fase 1 — Fundação da plataforma
**Prioridade:** P0  
**Objetivo:** criar base multi-tenant segura, observável e evolutiva.

Entregas:
- [ ] estrutura do repositório, padrões e CI;
- [ ] ambientes local, staging e produção;
- [ ] manter registro contínuo de evidências públicas de mercado, com fonte, data, cluster, confiança, contraprovas e vínculo a requisitos; automação de coleta depende de revisão dos termos das fontes e privacidade;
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
- [ ] revisão jurídica e operacional LGPD: bases legais, finalidades, papéis controlador/operador, retenção, direitos dos titulares, contratos, compartilhamentos e resposta a incidentes; pode ocorrer em paralelo à implementação com dados sintéticos, mas deve estar concluída antes de processar dados pessoais reais em piloto/produção.

Gate de saída:
- dois tenants de teste não conseguem acessar dados um do outro;
- permissões são verificadas no servidor;
- fluxos de login, convite, revogação e recuperação funcionam;
- restauração de backup foi testada;
- CI bloqueia falhas críticas.

### Snapshot histórico da fundação — 2026-12-01 (não representa o estado atual)
Referência histórica: commit `68aa23e` (merge do PR #23) na `main`; CI [`auditoria`](https://github.com/gusborba9-star/Bortys-/actions/runs/46737422690) e [`app`](https://github.com/gusborba9-star/Bortys-/actions/runs/46737422682) aprovadas. A tabela registra o que estava validado naquela data e não deve ser usada como inventário vigente após as Ondas 2, 3 e 4.

Estado consolidado em 2026-12-06: ver [auditoria e fechamento da Onda 1](onda-1/12-auditoria-e-fechamento.md), [validação Supabase](onda-1/09-validacao-supabase.md) e os documentos de execução das ondas posteriores. As caixas do checklist acima só são marcadas quando o requisito inteiro e seu gate de saída estão concluídos; uma linha parcialmente implementada permanece desmarcada e é detalhada na tabela.

| Entrega | Testado e validado | Falta para marcar |
|---|---|---|
| Repositório, padrões e CI | PostgreSQL 17: 994 testes; 563 de 563 proteções retiradas detectadas; travas de segredos, contratos e migrações. App: lint, tipos, 210 testes, compilação, assinaturas de pacotes, nenhuma vulnerabilidade conhecida, 119 de 119 sabotagens detectadas, Gitleaks sem vazamento | `main` sem proteção de ramo: a CI não impede o merge |
| Ambientes | local; CI com bancos descartáveis; banco definitivo provisório com 8 migrações ([conferência](onda-1/09-validacao-supabase.md)); prévia na Vercel, na região do banco, fechada a quem não entra na Vercel ([etapa 4](onda-2/02-hospedagem.md)) | staging e produção separados (ADR-0012); regra de firewall antes de acesso externo; entrada com usuário na prévia |
| Autenticação e sessão | login, saída e renovação, sessão no servidor, recusa uniforme, cabeçalhos de segurança, segundo fator da equipe. Navegador contra o app compilado, com substituto local do servidor de login: 133 aprovados e 4 pulados; contra Supabase descartável real: 129 aprovados e 8 pulados; 83 de 83 proteções retiradas detectadas ([etapa 3](onda-2/01-aplicacao.md), [etapa 5](onda-2/03-acessos.md)) | recuperação de acesso, segundo fator para quem administra empresa, limite de tentativas por visitante, prazo do token |
| Organizações e unidades | modelo no banco com testes; app mostra empresas e unidades, só leitura | cadastro e administração na aplicação |
| Vínculos, convites e RBAC | convite por e-mail com link de uso único no banco (PR #17: CI no PostgreSQL 17 com auditoria completa; [banco do projeto conferido](onda-1/09-validacao-supabase.md)); telas de convite, aceite, suspensão, revogação e papéis, com fluxo ponta a ponta em duas empresas, na `main` com CI aprovada ([etapa 5](onda-2/03-acessos.md)) | apagar papel; envio por e-mail; recuperação de acesso |
| RLS e isolamento | testes negativos no modelo; no app, cada uma de duas empresas vê só a sua e a chave pública sozinha não lê nada; no banco do projeto, estrutura igual à local e 191 ataques numa transação desfeita, sem falha | o gate com os fluxos completos, convite e revogação incluídos |
| Auditoria de ações críticas | trilha no modelo, com testes | gravação e consulta a partir dos fluxos da aplicação |
| Entitlements e módulos | painel da empresa e painel da Bortys para liberar, ligar, suspender e encerrar módulo, com módulos de teste: sem vazamento entre empresas nem perda de histórico; [banco do projeto conferido](onda-1/09-validacao-supabase.md) ([etapa 6](onda-2/04-paineis.md)) | primeiro módulo de negócio; aprovação em dupla; provisionamento e limites pelo painel |
| Eventos e observabilidade | worker da fila dentro do banco, rodando sozinho a cada minuto no banco do projeto; falha, nova tentativa até a oitava, retenção do que vem depois e reprocessamento testados; painel da fila para a equipe da Bortys; identificador do pedido do navegador ao banco e à auditoria; registro do servidor sem dado pessoal ([etapa 7](onda-2/05-eventos-e-observabilidade.md)) | prazo de retenção; aviso fora do painel; primeiro consumidor de negócio |
| Cópia e restauração | cópia lógica de `public` e `app` restaurada em banco novo, igual em estrutura, conteúdo, sequências e permissões, com preparo e conferência obrigatórios; falhas, cópia cortada e sabotagens testadas ([etapa 8](onda-2/07-copia-e-restauracao.md)) | plano com cópia diária só no mercado real; prazo de retenção das cópias; restauração a partir de cópia real do plano antes de dado real |
| Temas e idiomas | português e inglês, tema claro, escuro e automático, por pessoa, em todas as telas, com contraste e texto sem tradução conferidos por teste; banco do projeto conferido ([etapa 7](onda-2/06-temas-e-idiomas.md)) | marca própria por empresa e idioma padrão da empresa (dependem dos direitos comerciais) |

No snapshot de 2026-12-01, ainda não havia evidência suficiente de validação da aplicação para storage privado, configuração completa por empresa, alertas externos e modelo de ameaças. A cópia/restauração já tinha ensaio técnico descrito na linha correspondente, mas ainda faltavam política de cópias reais e restauração pré-produção. A revisão jurídica LGPD e a revisão independente de segurança permaneciam pendentes. Esse parágrafo é histórico; não deve ser interpretado como status atual.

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
- tenant de teste completa o fluxo sem planilhas paralelas para o processo escolhido;
- dados e estados são consistentes;
- usuários conseguem executar tarefas sem assistência contínua;
- métricas de ativação e falhas estão instrumentadas.

## Fase 3 — Pilotos externos e validação final do produto completo
**Prioridade:** gate final  
**Dependência:** executar somente após as Fases 4 a 9 e os respectivos gates.  
**Objetivo:** validar valor, confiabilidade, implantação e viabilidade comercial do escopo completo antes da liberação comercial ampla.

Entregas:
- [ ] selecionar empresas-piloto por cobertura de jornadas e diversidade operacional, não apenas por rótulo setorial; considerar pet shop, assistência técnica/manutenção, clínicas e outros perfis compatíveis com os controles de dados e a maturidade do produto;
- [ ] confirmar que a revisão jurídica LGPD, contratos de tratamento, segurança, retenção e resposta a incidentes está concluída antes de inserir dados pessoais reais; sem isso, pilotos usam apenas dados sintéticos ou anonimizados de forma efetiva;
- [ ] definir ICP, comprador e segmento inicial de aquisição com base em evidência competitiva, telemetria, custo de servir e potencial econômico;
- [ ] consolidar onboarding assistido e templates por perfil operacional;
- [ ] implantar em 1–2 empresas de pelo menos dois perfis operacionais distintos; ampliar a amostra se necessário para testar jornadas materialmente diferentes;
- [ ] instrumentar telemetria, funis de ativação, sucesso por jornada e custo de implantação/suporte;
- [ ] observar operações reais e coletar feedback estruturado; realizar entrevistas apenas quando dados e observação não responderem a uma questão relevante;
- [ ] corrigir fricções e defeitos comprovados;
- [ ] testar preço e empacotamento e medir disposição a pagar;
- [ ] medir retenção, uso recorrente, expansão e custo de servir;
- [ ] documentar necessidades resolvidas por configuração, preset ou extensão de domínio.

Gate de saída:
- empresas utilizam o produto em operação recorrente;
- há evidência de disposição a pagar;
- retenção e ativação apresentam tendência aceitável;
- custo de implantação e suporte é conhecido;
- defeitos e lacunas comprovadas são priorizados e corrigidos antes da liberação comercial ampla; os pilotos não decidem se capacidades já aprovadas serão construídas.

## Fase 4 — Presença digital e portal do cliente
**Prioridade:** P1  
**Objetivo:** conectar operação interna à experiência pública.

Entregas:
- [ ] Business Identity Engine v1;
- [~] homepage/perfil público por empresa (O3-11: base construída e testada, [documento](onda-4/26-perfil-publico.md); captação protegida C1a e conversão C1b construídas e testadas; falta confirmação do contato/Turnstile (terceiros), agendamento com disponibilidade e o restante da evolução comercial listada ali, e a homologação);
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

## Fase 7 — Bortys Connect: conectividade SaaS e sistemas existentes
**Prioridade:** P1/P2  
**Objetivo:** permitir que a Bortys opere como sistema principal, conectado ou híbrido e também como camada adaptativa de operação/orquestração sobre sistemas concorrentes existentes, ampliando a capacidade do ecossistema sem obrigar a empresa a substituir imediatamente o que já funciona. A integração deve agregar contexto, continuidade, automação, governança e visão centralizada, respeitando a fonte de verdade e as permissões de cada domínio.

Entregas:
- [ ] definir contratos internos de integração e modelo de fonte de verdade por entidade/domínio;
- [ ] API pública versionada e webhooks assinados;
- [ ] OAuth e gestão segura de credenciais;
- [ ] importadores adicionais e sincronização incremental;
- [ ] Unified API Layer para categorias prioritárias, sem ocultar diferenças dos fornecedores;
- [ ] adaptadores nativos priorizados por demanda real;
- [ ] modo de operação complementar sobre SaaS concorrentes: conectar dados e fluxos autorizados, acrescentar capacidades Bortys e centralizar acompanhamento sem presumir que a Bortys substitui a fonte de verdade externa;
- [ ] Connector Registry com capacidades, versões e compatibilidade;
- [ ] mapeamento, validação, normalização e proveniência dos dados;
- [ ] sincronização idempotente, reprocessamento e resolução de conflitos;
- [ ] logs, métricas, alertas, quotas e monitoramento por tenant;
- [ ] documentação e sandbox para parceiros;
- [ ] avaliar componentes open-source e licenças antes de incorporá-los.

Gate de saída:
- integrações têm contratos, versionamento e capacidades documentadas;
- fonte de verdade e direção de sincronização estão definidas por domínio;
- falhas podem ser diagnosticadas e reprocessadas sem duplicidade;
- segredos não são expostos e o isolamento multi-tenant é testado;
- conectores têm testes de compatibilidade;
- o core da Bortys continua operando mesmo quando uma integração externa está indisponível.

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
- **P0:** fundação, invariantes e dependências que desbloqueiam a construção;
- **P1:** capacidades de produto que dependem do Core e devem estar prontas antes dos pilotos;
- **P2:** capacidades avançadas, ecossistema e escala previstas no escopo, também construídas antes dos pilotos;
- **P3:** itens condicionados por maturidade, autorização ou contrato externo. Não são descartados: construir e testar previamente tudo que está sob controle da Bortys; manter bloqueios externos explícitos e liberar produção somente após a condição correspondente. P0/P1/P2/P3 definem sequência e gates, não exclusão silenciosa do escopo.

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
| Lentidão e retrabalho de execução | contratos fechados antes de codificar, fatias verticais, ownership claro, CI seletiva por impacto e uma revisão consolidada por etapa |
| Customizações por cliente | presets, extensões e critérios de produto |
| Vazamento entre tenants | RLS, autorização server-side e testes negativos |
| Marketplace sem liquidez | lançar por região/categoria após densidade |
| Custos de comunicação/IA | quotas, medição e cobrança por consumo |
| Integrações frágeis | contratos versionados, idempotência e observabilidade |
| Exposição de dados pessoais | minimização, consentimento e controles LGPD |
| Roadmap guiado por opinião | auditoria competitiva, evidências de adoção, telemetria, métricas e observação de operação real; entrevistas apenas para lacunas específicas |

## Regra de execução

Não avançar de fase apenas porque o código foi escrito. Avançar quando os critérios de saída forem demonstrados em ambiente de teste ou com empresas reais, conforme o gate.

---
**Próxima revisão:** após conclusão e homologação do escopo completo, antes dos pilotos externos.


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



## 10-A. Diretrizes permanentes de execução e diferenciação (2026-12-09)

Todo item deste Roadmap segue, ao ser construído: o **Definition of Done, a classificação A/B/C de pendências, os níveis L1–L5 com três maturidades e a regra de deploy** de [EXECUTION_GOVERNANCE.md §8](EXECUTION_GOVERNANCE.md), e a avaliação competitiva em quatro dimensões de [PARIDADE_COMPETITIVA.md §1A](PARIDADE_COMPETITIVA.md). Itens classe **C** (melhoria não essencial) e **B** (dependência externa) são registrados aqui, com justificativa e prioridade, em vez de ficarem soltos.

- [ ] Para cada capacidade selecionada: levantamento competitivo direcionado → solução superior justificada → entrega completa → registro em DIFERENCIAIS.md.
- [ ] A cada marco coerente de produto/segurança: relatório da distância `main` × Supabase × produção e recomendação de checkpoint de deploy (sempre sujeito à autorização específica).

## 11. Trilha técnica transversal — agente local e CDC

Esta trilha complementa a Fase 7 e só deve avançar após a camada central de conectividade, segurança e sincronização estar estável. O agente local não é requisito para o MVP nem para empresas que adotarem a Bortys como sistema principal.

### Etapa A — Descoberta e prova técnica
- [ ] mapear bancos e sistemas legados relevantes entre clientes e pilotos;
- [ ] avaliar suporte CDC, permissões, logs transacionais e impacto operacional por banco;
- [ ] comparar componentes open-source (por exemplo, Debezium, motores de streaming e mensageria), licenças, maturidade e custo de operação;
- [ ] definir arquitetura do agente, protocolo de comunicação e modelo de atualização;
- [ ] definir threat model, escopo mínimo de acesso e política de dados locais;
- [ ] construir prova de conceito de leitura CDC em ambiente controlado.

**Gate:** demonstrar captura confiável, retomada após interrupção, checkpoint, ordenação necessária, idempotência e impacto aceitável no sistema de origem.

### Etapa B — Local Connector Agent v1
- [ ] agente instalável e registrado por tenant/ambiente;
- [ ] comunicação outbound-only com TLS e autenticação forte do dispositivo;
- [ ] armazenamento protegido de credenciais;
- [ ] configuração de fontes, tabelas, filtros e escopos autorizados;
- [ ] buffer local e checkpoints para indisponibilidade;
- [ ] telemetria de atraso, saúde, volume e falhas;
- [ ] atualização assinada, versionamento e revogação remota;
- [ ] execução inicialmente read-only;
- [ ] documentação de instalação, atualização e desinstalação.

**Gate:** agente recupera a operação após queda de rede sem perda ou duplicação lógica, respeita o escopo autorizado e pode ser revogado sem acesso físico.

### Etapa C — CDC e adaptadores de legado
- [ ] conectores CDC para bancos priorizados pela demanda real;
- [ ] polling incremental quando CDC não for suportado;
- [ ] importação/exportação de arquivos como alternativa;
- [ ] adaptadores locais específicos quando necessário;
- [ ] prevenção de loops de sincronização;
- [ ] política de conflitos, exclusões e reprocessamento;
- [ ] escrita controlada somente após validação de segurança e integridade.

**Gate:** sincronização testada em ambiente representativo, com auditoria, limites de carga, plano de rollback e procedimentos de recuperação.

### Regra de seleção tecnológica

Open-source será preferido quando oferecer maturidade, licença compatível, segurança, comunidade e custo total favorável. Não adotar múltiplos motores para a mesma função sem justificativa. A camada de abstração da Bortys deve permitir substituir componentes sem alterar a experiência do cliente ou os contratos dos módulos centrais.

## 12. Estratégia de adoção: sistema principal, conectado ou híbrido

- [ ] validar onboarding de uma empresa que utilize somente módulos nativos Bortys;
- [ ] validar uma empresa que mantenha um sistema externo e conecte um fluxo;
- [ ] validar um cenário híbrido com fontes de verdade diferentes por domínio;
- [ ] documentar migração gradual de dados e coexistência;
- [ ] garantir que falha de integração não interrompa funções nativas não dependentes dela.

**Critério de saída:** demonstrar os três modelos sem duplicar a aplicação, sem ambiguidade sobre propriedade dos dados e sem tornar o core dependente de terceiros.

## 13. Critérios comerciais para PMEs e evolução Enterprise

A entrada no mercado prioriza pequenas e médias empresas. O roadmap deve favorecer implantação simples, configuração autônoma, templates úteis, suporte eficiente e custo previsível.

- [ ] validar preço, onboarding e tempo até primeiro valor em PMEs;
- [ ] medir custo de implantação e suporte por perfil;
- [ ] evitar exigir agente local ou integrações complexas para ativar o produto;
- [ ] registrar requisitos Enterprise sem antecipar sua implementação;
- [ ] priorizar SSO avançado, isolamento dedicado, governança multinível e SLA customizado somente com demanda e contrato que justifiquem o investimento.

**Critério:** o produto deve ser vendável e operável para PMEs antes de investir em complexidade Enterprise, mantendo arquitetura capaz de evoluir.


## 14. Workforce, acessos profissionais e rede de relacionamentos
**Prioridade:** fundação P0; experiência e expansão P1  
**Objetivo:** permitir que uma organização distribua acessos profissionais individuais e mantenha relacionamentos digitais contínuos com seus clientes.

### Fundação — incorporar à Fase 1
> Antecipado no modelo de referência (2026-11-29): limites de unidades, acessos e empresas legais, alterados só pela Bortys ([ADR-0008](onda-1/adr/ADR-0008-hierarquia-e-limites.md)); estados da unidade, retenção de vaga por 30 dias, redução agendada, validação de CNPJ e operações financeiras após o encerramento ([ADR-0009](onda-1/adr/ADR-0009-ciclo-de-vida-da-unidade.md)). Categorias de usuário, adicionais, cobrança e telas seguem abertos.

- [ ] modelar organizações, unidades, memberships, profissionais e vínculos com escopos;
- [ ] separar identidade de autenticação, perfil profissional e vínculo institucional;
- [ ] implementar papéis e permissões por módulo, recurso, ação e unidade;
- [ ] criar entitlements para franquia de acessos, categorias de usuário e adicionais;
- [ ] suportar convite, ativação, suspensão, revogação e desligamento;
- [ ] garantir que a conta principal não receba acesso irrestrito a dados privados por padrão;
- [ ] criar testes negativos de isolamento entre organizações, profissionais e clientes;
- [ ] papel limitado a uma empresa legal inteira;
- [ ] controlar sessões e dispositivos, para tratar login compartilhado;
- [ ] medir volume por unidade, para detectar várias lojas lançando em uma só;
- [ ] validar no serviço de aplicação as operações financeiras de unidade encerrada (autenticidade do provedor e valores externos);
- [x] bloquear o retorno à operação depois de encerramento forçado, com liberação própria da Bortys ([ADR-0009](onda-1/adr/ADR-0009-ciclo-de-vida-da-unidade.md));
- [x] preservar datas, janela de retenção e autorizações de cada ciclo de encerramento;
- [x] escolher o alcance do bloqueio forçado (unidade, que é o padrão, empresa legal ou conta), com liberação no mesmo alcance e sem atalho por outro cadastro ([ADR-0009](onda-1/adr/ADR-0009-ciclo-de-vida-da-unidade.md));
- [x] ordenar por conta as gravações operacionais e as decisões sobre unidades, para que um lote não empate com a Bortys nem atrase os cadastros de outras contas ([ADR-0009](onda-1/adr/ADR-0009-ciclo-de-vida-da-unidade.md));
- [x] alinhar SQL de referência, contratos e testes às três decisões fechadas do ADR-0009 (CNPJ compartilhado, consumo de liberação e bloqueio de unidade encerrada); evidências no [índice da Onda 1](onda-1/README.md);
- [x] permitir bloqueio administrativo sobre unidade já encerrada, sem reabertura, sem reiniciar retenção e com efeito sobre tentativas futuras de reativação (ADR-0009, decisão de 2026-11-30; implementado no modelo de referência);
- [x] tratar CNPJ compartilhado entre contas como conflito de titularidade que exige decisão explícita e auditada, sem bloqueio silencioso de terceiro (ADR-0009, decisão de 2026-11-30; implementado no modelo de referência);
- [x] vincular consumo da liberação à conta bloqueada e aos titulares registrados, sem consumo por cadastro iniciado por terceiro (ADR-0009, decisão de 2026-11-30; implementado no modelo de referência);
- [ ] definir na aplicação tempo limite de transação e repetição quando o banco abortar uma operação por impasse;
- [x] conferir no projeto Supabase real os privilégios padrão de funções, tabelas e sequências, e fechá-los no modelo ([validação](onda-1/09-validacao-supabase.md));
- [x] repetir a conferência após a primeira migração aplicada como `postgres` ([registro de 2026-12-01](onda-1/09-validacao-supabase.md));
- [x] repetir no projeto Supabase de teste a validação da versão atual do modelo (estrutura e ataques, sem a suíte que apaga o modelo; [registro](onda-1/09-validacao-supabase.md));
- [x] conferir com o login real que `request.jwt.claims` e `aal` se comportam como no modelo, e manter o schema `app` fora da API (Supabase descartável na CI `app`; [etapa 3 da Onda 2](onda-2/01-aplicacao.md));
- [ ] criar índices para os relacionamentos que o analisador de desempenho do Supabase aponta sem cobertura, medindo com volume;
- [ ] efetivar automaticamente a redução agendada na data, mantendo-a pendente quando a ocupação não couber;
- [ ] avisar sobre prazo de encerramento, fim da retenção de vaga, redução agendada e rodízio de unidades ou acessos;
- [ ] painel da Bortys para limites, correção cadastral, liberação de vaga, prorrogação, encerramento forçado com escolha do alcance, consulta dos bloqueios e liberação ou revogação do retorno à operação e de cada bloqueio (Blueprint §44);
- [ ] adjudicação individual de CNPJ/raiz compartilhada no Control Center: visualizar contas/titulares alcançados, registrar decisão de incluir ou poupar cada par conta/raiz, exigir motivo, MFA e trilha de auditoria; não liberar terceiros por coincidência cadastral;
- [ ] telas da conta com capacidade contratada, em uso, retida e disponível, e fluxo de encerramento com pendências.

**Gate:** usuário só acessa os recursos e relacionamentos autorizados; suspensão e desligamento revogam acesso sem apagar registros legítimos; cobrança e direitos correspondem aos acessos ativos contratados.

### Experiência — incorporar às Fases 4 e 5
- [ ] painel institucional para convidar e administrar profissionais;
- [ ] ambiente profissional individual dentro da mesma aplicação;
- [ ] carteira de clientes por profissional e por organização;
- [ ] identidade pessoal única com vínculos isolados a múltiplas organizações;
- [ ] convites por link e QR Code com token individual, expiração, revogação e confirmação;
- [ ] conta pessoal gratuita para clientes convidados;
- [ ] área do cliente com lista de vínculos, documentos, solicitações, mensagens e status;
- [ ] notificações contextuais que abrem o relacionamento/atendimento correto após autorização;
- [ ] mensagens e interações vinculadas a um relacionamento específico;
- [ ] preferências, consentimentos quando aplicáveis e encerramento de vínculos;
- [ ] indicadores de convites, aceitação, ativação, recorrência e continuidade.

**Gate:** uma organização-piloto consegue convidar profissionais e clientes; os clientes aceitam o vínculo; profissionais atendem solicitações no contexto correto; testes comprovam que outros profissionais e organizações não acessam dados sem autorização.

### Monetização
- [ ] definir franquia de profissionais por plano;
- [ ] definir preço de acessos adicionais e perfis limitados;
- [ ] definir recursos premium por organização para acompanhamento, comunicação, automação e analytics;
- [ ] manter contas pessoais básicas gratuitas;
- [ ] validar disposição a pagar e elasticidade de expansão por profissional;
- [ ] medir custo de servir por usuário ativo, mensagem, armazenamento e acompanhamento;
- [ ] ligar a cobrança de unidades e acessos aos limites contratados;
- [ ] governar a estrutura dos planos (progressão, adicional de preço único, tetos e margem), com valores apenas em documentação privada ou no Platform Control Center;
- [ ] alertar, sem bloquear, quando o CNPJ informado divergir de dado público, mostrando fonte e data;
- [ ] consultar a situação cadastral do CNPJ em fonte oficial ou autorizada.

### Métricas
- profissionais ativos por organização;
- convites enviados e taxa de aceitação;
- clientes ativados e usuários ativos mensais;
- tempo entre convite e primeira interação;
- solicitações respondidas e tempo de resposta;
- continuidade e retorno por coorte;
- expansão de acessos e receita por organização;
- custo de comunicação e suporte por usuário.

## 15. Continuidade de acompanhamento e coordenação de jornadas
**Prioridade:** P1  
**Objetivo:** permitir que organizações e profissionais mantenham acompanhamento após atendimento, compra, serviço ou participação em programa.

Entregas:
- [x] planos/ciclos de acompanhamento configuráveis (modelos com passos e prazos; fatia 12);
- [ ] check-ins e formulários — a tarefa de verificação para a equipe existe (fatia 12); o formulário respondido pelo paciente depende do canal do cliente;
- [x] tarefas, lembretes e retornos (tarefas com responsável e prazo, lembrete avulso e passos de retorno; fatia 12);
- [ ] registro de ausências, solicitações e pedidos de contato;
- [ ] alertas operacionais configuráveis;
- [x] filas de trabalho e atribuição de responsáveis (fila por pessoa, passagem de tarefa, respeitando a carteira; fatia 12);
- [x] histórico de intervenções e desfechos (desfecho de lista fechada na ficha; fatia 12);
- [ ] indicadores de continuidade, resposta e abandono — continuidade e retorno entregues (fatia 12); resposta do paciente e abandono dependem do canal do cliente;
- [ ] regras de comunicação operacional separadas de marketing;
- [x] controles para que alertas não sejam apresentados como diagnóstico ou decisão clínica (só fatos de agenda e desfecho de lista fechada; fatia 12).

**Trilha clínica (futura, após parecer jurídico):** do relato do paciente, o profissional abre o prontuário e prescreve pela Bortys (ver Blueprint §23); IA nunca prescreve. Ainda não iniciada.

**Gate:** pilotos demonstram melhoria mensurável em continuidade, tempo de resposta ou redução de retrabalho, sem aumento inaceitável de carga para as equipes.

## 15-A. Trilhas adiantadas em 2026-12-03 (decisão do produto): lado do paciente e módulo clínico
**Prioridade:** P1, depois do Customer Channel (§19, etapa 1) e do parecer jurídico/regulatório; ambas dependem da fatia 12 (acompanhamento da equipe), já entregue.

**Lado do paciente (canal do cliente):**
- [ ] check-in e formulário de acompanhamento respondidos pelo próprio paciente, ligados à tarefa de verificação da equipe;
- [x] relato do paciente que cria, na fila da equipe, uma tarefa de retorno com prazo e responsável (nunca classificação clínica) — fatia C1 da Onda 4 ([documento](onda-4/01-canal-do-cliente.md)); desligado por padrão até o parecer jurídico;
- [ ] lembretes automáticos ao paciente (retorno, ausência) com consentimento por canal e separação de comunicação operacional e marketing;
- [ ] indicadores de resposta e abandono (completa o item de indicadores do §15);
- [ ] pedidos de contato e de remarcação feitos pelo paciente.

**Módulo clínico (somente clínicas, após parecer jurídico):**
- [ ] a partir do relato do paciente, o profissional abre o prontuário do paciente pela Bortys;
- [ ] o profissional registra a conduta e prescreve (nova medida, plano, receita) ele mesmo; a IA nunca prescreve nem classifica;
- [ ] acesso ao prontuário com permissão própria, registro de leitura inalterável e guarda definida;
- [ ] assinatura e requisitos regulatórios (CFM, SBIS-CFM, ICP-Brasil, Lei 13.787/2018, LGPD) cumpridos antes de qualquer uso real;
- [ ] nova prescrição gera, quando cabível, novo plano de acompanhamento.

**Gate:** parecer jurídico e regulatório aprovado; piloto em clínica com controles de acesso demonstrados. Nada disto está construído; o que existe é a base operacional da fatia 12.

## 16. Trilha futura — setor público e saúde institucional
**Prioridade:** descoberta P2; pilotos somente após gates de segurança, produto e conformidade  
**Objetivo:** avaliar a Bortys como infraestrutura de relacionamento e continuidade de acompanhamento para órgãos públicos, unidades de saúde e programas institucionais.

A Bortys poderá apoiar programas como cessação do tabagismo, diabetes, hipertensão, saúde mental, nutrição e grupos de acompanhamento, organizando convites, vínculos, check-ins, solicitações, ausências, retornos e filas de trabalho para equipes. Não substituirá prontuários oficiais, sistemas do SUS, protocolos, regulação ou decisões clínicas.

### Descoberta e validação
- [ ] levantar a evidência pública sobre as dores de gestores, equipes de UBS, profissionais e cidadãos e entrevistá-los nas lacunas que ela não responder, mantendo as consultas que a regulação ou o órgão exigir;
- [ ] mapear fluxos reais de programas e pontos de abandono;
- [ ] quantificar faltas, perda de seguimento, retrabalho e tempo de busca ativa;
- [ ] identificar sistemas oficiais e padrões de interoperabilidade aplicáveis;
- [ ] mapear requisitos de contratação pública, proteção de dados e governança;
- [ ] avaliar inclusão digital, acessibilidade e canais alternativos para pessoas sem smartphone;
- [ ] definir responsabilidades de controlador, operador e fornecedores;
- [ ] avaliar necessidade de relatório de impacto à proteção de dados;
- [ ] estabelecer indicadores e desenho de piloto com avaliação ética e institucional.

### Condições para piloto
- [ ] parecer jurídico e regulatório aplicável;
- [ ] autorização institucional e contratos necessários;
- [ ] análise de segurança e privacidade aprovada;
- [ ] interoperabilidade e fonte oficial de dados claramente definidas;
- [ ] governança clínica e responsáveis profissionais definidos;
- [ ] suporte, disponibilidade, SLA, continuidade e plano de saída definidos;
- [ ] fluxo alternativo para usuários sem acesso digital;
- [ ] avaliação de resultados antes de ampliar.

**Gate:** piloto autorizado e acompanhado por instituição responsável, com segurança demonstrada e evidência de melhoria em continuidade ou eficiência operacional. Não iniciar pelo setor público antes de validar o núcleo multi-tenant, os relacionamentos, a auditoria e a operação comercial em ambientes menos complexos.

## 17. Princípio de distribuição orgânica

Convites enviados por profissionais e organizações são um canal de distribuição do produto, não uma autorização para marketing. Medir o funil de convite até uso recorrente, manter conta pessoal básica gratuita e respeitar finalidade, preferências e revogação. Não contabilizar convites enviados ou cadastros inativos como aquisição efetiva.


## 18. Evolução transversal da plataforma — reaproveitamento de capacidades Tysvora

**Prioridade:** P1/P2, conforme dependências  
**Objetivo:** elevar a Bortys com mecanismos transversais já especificados no Tysvora, sem fundir os produtos nem ampliar desnecessariamente o MVP.

### Trilha A — contratos e arquitetura compartilhável
- [x] inventariar capacidades equivalentes nos dois Blueprints;
- [x] classificar cada item como Core Universal, Shared Capability, Bortys Composition ou Domain Extension;
- [x] definir ownership, contratos, eventos, schemas, permissões e versionamento;
- [x] identificar duplicidades em identidade, relacionamentos, workflow, tarefas, comunicação, integração, auditoria, documentos e analytics;
- [x] decidir o nível correto de reutilização: especificação, biblioteca, pacote ou serviço;
- [x] manter bancos, tenants, deploys e dados separados salvo decisão arquitetural explícita;
- [x] criar testes de compatibilidade e isolamento.

**Gate:** nenhuma capacidade compartilhada possui semântica ambígua, dependência circular ou acesso transversal não autorizado. Reutilização não exige microserviços.

### Trilha B — Context Graph, Data Quality e Reconciliation
- [ ] mapear entidades e relações entre cliente, organização, unidade, profissional, conversa, solicitação, catálogo, agenda, pedido, execução e sistema externo;
- [ ] definir proveniência, temporalidade e autoridade por entidade/atributo/operação;
- [ ] preservar source data, normalized data e canonical domain data;
- [ ] implementar deduplicação governada e resolução explícita de conflitos;
- [ ] expor contexto somente após autorização server-side.

**Gate:** divergências entre fontes são detectáveis e auditáveis; correções não destroem o valor original; o grafo não contorna permissões.

### Trilha C — Operations Hub, Capacity e Workforce
- [ ] consolidar tarefas, solicitações, atrasos, filas, reservas e falhas de integração em uma superfície operacional;
- [ ] modelar competência, recurso, disponibilidade, escala, ausência, alocação e capacidade;
- [ ] calcular disponibilidade com duração, buffers, recursos, unidade, território e restrições;
- [ ] implementar prevenção transacional de dupla reserva;
- [ ] sugerir alocação e horários sem confirmar operações fora das regras;
- [ ] distinguir colaborador, profissional, vínculo e credencial.

**Gate:** pilotos executam fluxos sem conflito de agenda; fila operacional tem responsável, próxima ação e histórico; dados e permissões permanecem segregados.

### Trilha D — Sentinela operacional
- [ ] definir catálogo inicial de sinais: atraso, ausência de resposta, proposta parada, agendamento não confirmado, serviço sem responsável, recorrência interrompida, sobrecarga e falha de integração;
- [ ] especificar origem, regra/modelo, versão, justificativa, prioridade, destinatário e ação esperada;
- [ ] criar deduplicação, supressão, limites de frequência e contestação;
- [ ] medir precisão, falsos positivos/negativos, ações tomadas e desfechos;
- [ ] separar sinais operacionais de qualquer sinal clínico ou regulado.

**Gate:** alertas geram ações úteis sem fadiga excessiva; desempenho e limitações são mensurados e explicáveis.

### Trilha E — Program & Journey Engine
- [ ] criar templates/playbooks versionados e clonáveis;
- [ ] suportar etapas, estados, formulários, tarefas, papéis, mensagens, metas, prazos e critérios;
- [ ] definir migração/versionamento para jornadas em andamento;
- [ ] entregar playbooks iniciais de pós-venda, retorno, recorrência, orçamento parado e satisfação.

**Gate:** uma jornada pode ser configurada e alterada sem fork de código; histórico e versão aplicada são rastreáveis.

### Trilha F — AI Gateway e Operational Copilot
- [ ] criar camada de provedores substituíveis, quotas, orçamento e telemetria;
- [ ] limitar contexto por tenant, usuário, função, relacionamento e finalidade;
- [ ] implementar busca fundamentada em fontes autorizadas e ferramentas internas;
- [ ] suportar resumo, extração, classificação, rascunho e sugestão de tarefas;
- [ ] exigir confirmação para ações de impacto e registrar autoria/execução;
- [ ] testar prompt injection, vazamento entre tenants, alucinação e comportamento de fallback.

**Gate:** respostas factuais são fundamentadas; ações respeitam permissões; custos, qualidade e incidentes são observáveis.

### Trilha G — infraestrutura documental
- [ ] padronizar metadados, classificação, versões, integridade e proveniência;
- [ ] aplicar autorização, retenção, exportação e auditoria por tipo documental;
- [ ] manter políticas específicas para documentos comerciais, operacionais e sensíveis.

**Gate:** documentos não são anexos opacos e não podem ser acessados fora do escopo autorizado.

## 19. Customer Channel — atendimento, autoatendimento e contratação contínua

**Prioridade:** fundação P1; expansão P1/P2  
**Objetivo:** transformar a conta pessoal e o relacionamento Bortys em um canal permanente pelo qual clientes possam iniciar e concluir novas jornadas com empresas.

O Customer Channel não é um chatbot independente. É a interface conversacional e transacional conectada ao Customer Relationships, Customer Portal, catálogo, agenda, disponibilidade, pedidos, serviços, pagamentos, Operations Hub e atendimento humano.

### Etapa 1 — canal e atendimento contextual
- [ ] unificar conversa e histórico por empresa/relacionamento;
- [ ] oferecer entrada por portal, link, QR Code e site público;
- [ ] permitir solicitações e mensagens vinculadas a cliente, empresa, unidade e profissional;
- [ ] criar fila de atendimento humano, atribuição, SLA, transferência e encerramento;
- [ ] apresentar ao atendente contexto e resumo para evitar repetição de informações;
- [ ] registrar eventos transacionais derivados da conversa, não apenas mensagens.

**Progresso (2026-12-03, fatia C1 da Onda 4, [documento](onda-4/01-canal-do-cliente.md)):** feitos, testados e desligados por padrão: entrada por link de convite preso ao e-mail do cliente; mensagens (pergunta, relato, pedido) ligadas ao cliente e à empresa, que viram tarefa com responsável e prazo na fila do acompanhamento; consentimento por finalidade revogável pelo próprio cliente; encerramento do vínculo pelos dois lados. **Fatia C2 (2026-12-03, [documento](onda-4/02-convite-de-balcao-e-transparencia.md)):** feitos e testados: entrada por QR Code/link de balcão de uso único com confirmação de identidade e vínculo com o profissional; carteira do paciente com várias empresas; acompanhamento fora do consentimento (parecer jurídico); histórico de acessos e compartilhamentos ativos visíveis ao paciente. **Fatia C5 (2026-12-04, [documento](onda-4/07-fila-e-prazo.md)):** construída e testada: prazo da primeira resposta por empresa (visível ao paciente com horário e aviso de urgência), fila com atraso e escalonamento calculados na leitura, pausa justificada com teto, transferência com motivo, silenciar que nunca esconde o atrasado e orientação com confirmação do paciente. **Fatia C6 (2026-12-04, [documento](onda-4/08-sentinela-e-checkin.md)):** construída e testada: Sentinela de continuidade (check-in sem resposta, contato sem resposta, plano concluído sem revisão, sem retorno) calculada na leitura, com regra explicada, tempo parado e decisão registrada que só adia por prazo fixo; regras por empresa; check-in respondido pelo paciente que baixa a tarefa de origem e leva o pedido de ajuda à fila; gancho da confirmação de visita; correção de vazamento do motivo interno de pausa/transferência ao paciente. **Fatia C7 (2026-12-04, [documento](onda-4/09-indicadores-e-encerramento.md)):** construída e testada: indicadores do canal sobre a carteira visível (recebidas, respondidas, no prazo, tempo mediano e 9 em 10, atrasadas, check-ins, sinais, encerramentos) em janelas de 7, 30 e 90 dias; carga por pessoa só para a gestão, sem ranking; encerramento do vínculo com aviso, motivo codificado, mínimo de 30 dias e plano de continuidade quando a decisão é da empresa, conclusão só após a data e aviso vencido listado na sentinela. **Limite de envios (2026-12-04, [documento](onda-4/10-limite-de-envios.md)):** contador por pessoa e por minuto no banco, nas tabelas de escrita do canal, recusa o excesso (53400); independe de plano da hospedagem. **Verificação (2026-12-04):** migrações 27 e 28 aplicadas e conferidas no banco hospedado (tabelas com RLS e sem acesso direto do cliente, funções sem execução para anônimos); prévia na Vercel da main em c7fb343 pronta. Pendências do dono para ligar o canal: abrir o cadastro de novas contas no Supabase, provedor de e-mail, MFA da equipe, limite de requisições e revisão jurídica do mínimo de 30 dias. Faltam desta etapa: site público, eventos transacionais derivados da conversa. **Decisões jurídicas (2026-12-04, [documento](onda-4/11-decisoes-juridicas-retencao-e-dependentes.md)):** registradas: tipo da empresa (saúde ou não) define a base legal; retenção por classe de dado; pedido de exclusão que apaga o acessório e retém o obrigatório; dependentes com responsável e declaração; aviso de incidente em 24 h da ciência; compromissos do contrato que o sistema deve cumprir. Próxima etapa a construir (J1). **Plano ampliado (2026-12-03, [documento](onda-4/06-plano-ampliado-saude-e-campo.md)):** fatias C5 (fila com SLA, tipos de mensagem, silenciar sem esconder o crítico), C6 (Sentinela de continuidade e check-in respondido) e C7 (indicadores e vínculo em camadas); depois, origem do dado, importação com prévia e anexos tipados; onda própria de atendimento em campo; trilha de direitos por empresa. **Fatia J1 (2026-12-04, [retenção e pedidos](onda-4/12-retencao-e-pedidos-dos-titulares.md), [dependentes e curatela](onda-4/13-dependentes-e-curatela.md), [incidentes](onda-4/14-incidentes-de-seguranca.md)):** construídos e testados (banco, telas do paciente, da empresa e da Bortys, e testes de navegador): tipo da empresa define a base legal; prazos de guarda por classe; fila de pedidos dos titulares com prazo de 15 dias e alertas no dia 10 e 14; estado neutro ao paciente com reiteração; exclusão executada pela empresa com histórico trancado; declaração do responsável com IP; maioridade com aviso de 30 dias; adulto sob curatela; registro de incidente com relógio de 24 h. Mesclada (#53 e #54) e conferida no banco hospedado: 4 migrações aplicadas, RLS ligada, nenhuma concessão ao aplicativo, rotina diária de maioridade agendada. Erro antigo corrigido no caminho: 15 sabotagens do canal e da conversa apontavam para código já substituído e sobreviviam também na main. **Fatias J2 e J3 (2026-12-05, [limpeza física](onda-4/15-limpeza-fisica.md), [fila de e-mail](onda-4/16-fila-de-email.md)):** mescladas (#56, #57) e conferidas no banco hospedado: limpeza diária que apaga o conteúdo ao fim da guarda e guarda a prova mínima por 5 anos; fila de avisos de prazo ao encarregado, com envio desligado até haver domínio. **Onda 4 fechada em 2026-12-05** ([fechamento](onda-4/17-fechamento-e-onda-4-1.md)); o que depende de domínio, provedor e advogado, mais acesso do suporte com consentimento, lembretes, site público e demais itens, vai para a **Onda 4.1**. **Onda 4.1, andamento (2026-12-05):** feitos, testados e conferidos no banco hospedado: lembretes automáticos de agendamento ([documento](onda-4/19-lembretes-de-agendamento.md), #60), trabalhador de envio de e-mail chamado pelo agendador do banco, porque o plano gratuito da hospedagem só aceita agendamento diário ([documento](onda-4/18-envio-de-email.md), #61), e regra automática que reprova sabotagem apontando para código substituído (#59). Envio real continua desligado até haver domínio, provedor e segredo. **Acesso do suporte com consentimento (2026-12-05, [documento](onda-4/20-acesso-do-suporte.md)):** a Bortys só vê o diagnóstico de uma empresa com a liberação da proprietária, por 1 a 72 horas, revogável na hora, com cada consulta registrada e visível a ela; tela «Suporte» na empresa; 20 sabotagens no banco e 6 no aplicativo detectadas. **Cópia completa da empresa ao fim do contrato (2026-12-06, [documento](onda-4/21-exportacao-ao-fim-do-contrato.md)):** só a proprietária baixa tudo o que a empresa tem (54 seções, em páginas com cursor, arquivo de texto com uma linha por registro), sem credenciais, cada cópia registrada na auditoria, com teto de uso e com teste que derruba a CI se uma tabela nova ficar sem decisão de exportação; tela «Cópia dos dados»; consistência por impressão digital das linhas de cada seção (detecta mudança durante a cópia, inclusive troca com a mesma contagem; não é retrato congelado); a trava cobre também tabela sem `tenant_id` ligada à empresa por chave estrangeira; 22 sabotagens no banco e 8 no aplicativo detectadas. **Anexos tipados e atendimento em campo (2026-12-07, [documento](onda-4/25-anexos-e-atendimento-em-campo.md)):** construídos e testados como uma só capacidade: anexos genéricos (metadados, estados pendente→limpo|bloqueado→removido, varredura pelo trabalhador, retenção por tipo, nomes escondidos ao apagar o titular, cópia da empresa) e visitas em campo (profissional atribuído, janela de ±12 h, localização só com consentimento, desfecho, retorno automático, orientação confirmada pelo cliente); dois recursos avulsos (`crm.attachments` ligado, `scheduling.field_visits` desligado); 37 testes de banco, 142 mutações detectadas, 11 sabotagens do aplicativo, e2e. Depende de fora para aceitar bytes: bucket privado e varredor de malware.

**Gate:** cliente consegue iniciar contato e acompanhar uma solicitação; equipe recebe contexto, responsável e próxima ação; conversas de tenants distintos permanecem isoladas.

### Etapa 2 — assistente baseada em dados reais
- [ ] configurar identidade, tom, idiomas, escopo, horários e regras da assistente;
- [ ] conectar fontes autorizadas: perfil, unidades, catálogo, preços, políticas e perguntas frequentes;
- [ ] consultar agenda, capacidade, status de pedidos e dados do próprio cliente por ferramentas autenticadas;
- [ ] fundamentar respostas em dados atuais, com indicação de indisponibilidade ou incerteza;
- [ ] transferir para humano quando não houver fonte confiável, permissão ou confiança suficiente;
- [ ] impedir invenção de preços, estoque, horários, prazos, políticas e compromissos;
- [ ] medir resolução correta, transferência, conversão, satisfação e custo por interação.

**Gate:** testes com perguntas reais demonstram respostas fundamentadas; nenhuma informação privada é exposta; a assistente não confirma ações sem transação válida.

### Etapa 3 — agenda global e reservas
- [ ] modelar calendários de unidade, profissional, recurso e equipe;
- [ ] configurar horários, feriados, exceções, duração, buffers, capacidade e bloqueios;
- [ ] considerar competências, requisitos, território e deslocamento quando aplicável;
- [ ] consultar disponibilidade atualizada e revalidar no commit;
- [ ] implementar reserva temporária, expiração, confirmação, remarcação, cancelamento e lista de espera;
- [ ] prevenir dupla reserva com consistência transacional;
- [ ] suportar sincronização externa sem abdicar da definição de fonte de verdade.

**Gate:** testes concorrentes não geram dupla reserva; disponibilidade respeita todos os recursos e regras; confirmação só ocorre após persistência válida.

### Etapa 4 — catálogo, orçamento, pedido e contratação
- [ ] conectar assistente e portal ao catálogo real de produtos/serviços;
- [ ] suportar compra direta, orçamento, solicitação, reserva sujeita à aprovação e atendimento humano;
- [ ] selecionar unidade, modalidade, endereço, horário e requisitos;
- [ ] criar pedido, proposta, reserva ou ordem de serviço com vínculo à conversa;
- [ ] integrar pagamento apenas por provedor aprovado e quando necessário;
- [ ] apresentar status e próximos passos ao cliente.

**Gate:** conversa gera entidade operacional consistente e rastreável; preços e condições são validados no servidor; nenhuma cobrança ocorre sem confirmação e integração adequada.

### Etapa 5 — coexistência omnicanal e canal próprio
- [ ] mapear canais externos prioritários e APIs oficiais disponíveis;
- [ ] centralizar interações suportadas sem violar políticas dos fornecedores;
- [ ] permitir continuidade no canal Bortys por link, portal e notificações;
- [ ] manter telefone, e-mail e mensageiros externos como canais complementares;
- [ ] separar aquisição, atendimento, continuidade e marketing;
- [ ] medir migração voluntária para o canal próprio, recorrência e custo por canal.

**Gate:** coexistência funciona sem perda de histórico ou duplicidade; limites das integrações estão documentados; o canal próprio demonstra conveniência e retorno sem exigir encerramento prematuro de canais existentes.

### Regras de escopo e prioridade
- Não incluir assistente autônoma, omnicanal completo ou checkout universal no MVP inicial.
- Entregar primeiro fluxo operacional confiável, relacionamento e solicitações; evoluir para atendimento assistido, agenda e contratação em etapas.
- O mesmo motor deve atender clínica, pet shop, veterinária, lavanderia, oficina, prestador e comércio por configuração e extensões justificadas.
- Domínios regulados exigem regras, permissões, governança e validação próprias; a assistente não substitui profissionais habilitados.
- Comunicação operacional solicitada pelo cliente é distinta de marketing e exige tratamento próprio de preferências e bases legais.

## 20. Métricas adicionais para as novas capacidades

- Customer Channel: primeira resposta, resolução correta, transferência, abandono, satisfação e custo por conversa.
- Conversão: conversa → solicitação → orçamento → reserva/pedido → conclusão → recompra.
- Agenda: ocupação, utilização por recurso, dupla reserva (meta zero), cancelamento, no-show e antecedência.
- Assistente: precisão factual, taxa de resposta sem fonte, taxa de escalonamento, ações confirmadas e custo por resolução.
- Operations Hub: pendências sem responsável, SLA, tempo em fila, reabertura e resolução.
- Sentinela: precisão, falsos positivos/negativos, alertas úteis e ações decorrentes.
- Integração e reconciliação: atraso, falhas, duplicidade, conflitos, reprocessamento e cobertura de proveniência.
- Customer Continuity: retorno, recorrência, retenção e conclusão de jornadas por coorte.

**Regra:** métricas devem ser definidas com denominadores, janelas e eventos explícitos. Não otimizar volume de mensagens, automações ou alertas sem medir resolução e resultado para cliente e empresa.


## 21. Bortys Assistant — produto, franquias, packs e economia de IA

**Prioridade:** fundação de medição e governança P1; comercialização progressiva P1/P2  
**Objetivo:** transformar a assistente do Customer Channel em módulo monetizável, incluído nos planos ou contratado separadamente, com consumo transparente e custo controlado.

### Etapa A — especificação comercial e unidade de consumo
- [ ] validar níveis de franquia de referência: 1.000, 2.000, 3.000 e 4.000 créditos/mês;
- [ ] validar os packs propostos de 200, 400 e 800 créditos e seus preços, mantidos fora do repositório;
- [ ] definir preço-base do módulo independente e quais recursos entram em cada nível;
- [ ] definir ciclo de renovação, validade de packs, rollover, ordem de consumo, reembolso e chargeback;
- [ ] definir claramente a unidade comercial "crédito de atendimento" e sua apresentação como mensagem;
- [ ] estabelecer política de não cobrança por falha técnica ou resposta não entregue;
- [ ] validar margem com custo total de servir, não apenas custo de tokens.

**Gate:** tabela comercial aprovada, regras compreensíveis, simulações de margem por perfil e política de consumo publicada antes da cobrança real.

### Etapa B — Usage & AI Metering Engine
- [ ] criar ledger de concessões, reservas, débitos, estornos e ajustes;
- [ ] vincular créditos a tenant, ciclo, módulo, canal e execução;
- [ ] implementar idempotência e liquidação atômica sob concorrência;
- [ ] separar franquia incluída, packs adquiridos e créditos promocionais;
- [ ] aplicar franquia incluída antes dos packs, conforme política aprovada;
- [ ] bloquear excedente automático sem autorização explícita;
- [ ] criar alertas de consumo e painel com saldo, histórico e origem dos créditos;
- [ ] integrar billing, entitlements, auditoria e suporte;
- [ ] reconciliar créditos consumidos com tokens, chamadas, ferramentas e custos dos provedores.

**Gate:** testes concorrentes não geram débitos duplicados; saldo e ledger são reconciliáveis; falhas de entrega não cobram; esgotamento segue a política sem cobranças surpresa.

### Etapa C — AI Gateway e roteamento de modelos
- [ ] abstrair provedores e modelos por contratos internos;
- [ ] avaliar modelos Claude Haiku e GPT disponíveis no momento da implementação, validando IDs, preços, disponibilidade, termos e política de dados;
- [ ] criar roteamento por tarefa, qualidade, latência, custo e política de dados;
- [ ] implementar fallback, circuit breaker, limites de contexto, tokens e orçamento;
- [ ] versionar prompts, ferramentas, configurações e avaliações;
- [ ] montar conjunto de testes com solicitações reais de diferentes atividades;
- [ ] medir qualidade, custo por resposta, custo por resolução e taxa de transferência;
- [ ] garantir substituição de fornecedor sem alteração da unidade comercial de crédito.

**Gate:** o roteador demonstra qualidade mínima por tarefa, fallback funcional, custos rastreáveis e ausência de dependência irreversível de fornecedor.

### Etapa D — experiência e lançamento comercial
- [ ] permitir ativar a assistente por tenant, unidade e canal;
- [ ] disponibilizar contratação independente com direitos e limites próprios;
- [ ] incluir franquias nos planos Bortys conforme tabela comercial aprovada;
- [ ] disponibilizar compra de packs e confirmação clara antes da cobrança;
- [ ] informar saldo, consumo, ciclo e alertas no painel;
- [ ] permitir upgrade, aquisição de pack e transferência para humano ao esgotar créditos;
- [ ] documentar recursos, limites, responsabilidades e tratamento de dados;
- [ ] testar atendimento, descoberta, agenda, catálogo, orçamento e contratação em perfis operacionais diferentes.

**Gate:** empresa consegue ativar, configurar, acompanhar consumo e contratar expansão; consumidor conclui uma jornada real; cobrança corresponde ao ledger e aos direitos contratados.

### Métricas de saída e operação
- margem bruta por plano, módulo e pack;
- custo por resposta entregue e por resolução concluída;
- créditos utilizados sobre créditos concedidos;
- taxa de compra de packs e upgrade;
- consumo excedente bloqueado sem autorização;
- latência, disponibilidade e fallback;
- resolução correta e transferência humana;
- conversão de conversa em solicitação, reserva, pedido e conclusão;
- incidentes de cobrança, divergência de ledger e consumo anômalo.

**Regra de lançamento:** começar com franquias e packs limitados em piloto, observar distribuição de consumo e margem por segmento e só então consolidar preços e limites. Não assumir que o custo baixo de tokens, isoladamente, garante margem sustentável.


## 22. Auditoria competitiva e evolução das capacidades de mercado

**Referência:** `docs/COMPETITIVE_AUDIT.md`  
**Objetivo:** transformar padrões comprovados por plataformas de mercado em capacidades Bortys completas, integradas e mensuráveis.

### Etapa A — lacunas estruturais antes de congelar o Core
- [x] especificar políticas avançadas de agenda, buffers, recursos, lista de espera, prioridade, aceite e reoferta;
- [x] especificar depósitos, pré-pagamento, cancelamento, no-show, reembolso e trilha de aceite;
- [x] definir checkout/POS básico, múltiplas formas de pagamento, caixa, estorno e conciliação;
- [x] definir ledger financeiro operacional e fronteiras com contabilidade/fiscal;
- [x] definir importação/migração com prévia, mapeamento, deduplicação, validação e rollback;
- [x] definir busca global com autorização e relevância contextual;
- [x] definir formulários, documentos, contratos e aceites eletrônicos.

**Gate:** contratos e regras estão documentados; estados e exceções são testáveis; nenhuma decisão estrutural depende de um segmento único.

### Etapa B — receita recorrente e retenção
- [ ] memberships, assinaturas, pacotes, créditos, gift cards e consumo parcial;
- [ ] validade, saldo, renovação, pausa, cancelamento, inadimplência, estorno e reembolso;
- [ ] fidelidade, pontos, recompensas e indicação/referral;
- [ ] jornadas lifecycle: orçamento abandonado, reativação, renovação, aniversário e pós-serviço;
- [ ] consentimento, frequência máxima, supressão e atribuição;
- [ ] medir receita incremental, recompra, retenção, churn e LTV.

**Gate:** operações comerciais são idempotentes e auditáveis; saldo e cobranças conciliam; pilotos comprovam efeito em recorrência ou receita.

### Etapa C — Booking & Capacity Intelligence
- [ ] recursos humanos e físicos, competências, buffers, deslocamento e restrições;
- [ ] lista de espera configurável e ofertas com janela de aceite;
- [ ] redução de lacunas e sugestão de horários;
- [ ] políticas de sinal, pré-pagamento, cancelamento e ausência;
- [ ] previsão de ocupação e capacidade.

**Gate:** testes concorrentes preservam dupla reserva zero; sugestões respeitam regras; preenchimento de lacunas é mensurado.

### Etapa D — Customer Service Management
- [ ] tickets, filas, categorias, prioridades, SLA e escalonamento;
- [ ] base de conhecimento pública/privada ligada ao Customer Channel;
- [ ] autosserviço para acompanhar, aprovar, remarcar e cancelar;
- [ ] transferência humano/IA com contexto e trilha de auditoria;
- [ ] medir resolução no primeiro contato, reabertura, tempo de resposta e satisfação.

**Gate:** solicitações possuem responsável e próxima ação; SLA é rastreável; IA não contorna autorização nem inventa status.

### Etapa E — Field Service e operação externa
- [ ] despacho, atribuição, território, rota e janela de chegada;
- [ ] checklists, fotos, materiais, despesas e prova de execução;
- [ ] aceite do cliente e atualização de status;
- [ ] modo offline e sincronização idempotente;
- [ ] integrar mapas, roteirização e pagamentos especializados quando vantajoso.

**Gate:** piloto de campo completa ordens com evidências, rastreabilidade e recuperação de falhas de conectividade.

### Etapa F — Financial Operations & Reconciliation
- [ ] contas a receber/pagar, fluxo de caixa, cobrança e inadimplência;
- [ ] conciliação de Pix, PSPs, taxas, estornos e recebíveis;
- [ ] fechamento de caixa e margem por serviço/produto/equipe/unidade;
- [ ] comissões versionadas e demonstrativos;
- [ ] conectores para contabilidade, fiscal, folha e bancos, sem reconstruir sistemas regulados.

**Gate:** divergências são detectáveis; valores conciliados têm origem e trilha; controles gerenciais não são confundidos com escrituração legal.

### Etapa G — Analytics e inteligência acionável
- [ ] coortes, retenção, LTV, churn, CAC/ROI e margem;
- [ ] ocupação, produtividade e receita por hora disponível;
- [ ] previsão de demanda/caixa e alertas com explicação;
- [ ] medir impacto líquido de recomendações e ações;
- [ ] benchmarks somente com agregação, proteção contra reidentificação e governança.

**Gate:** indicadores têm denominadores e janelas explícitos; recomendações são avaliadas por resultado, não por volume de alertas.

### Etapa H — Onboarding, extensibilidade e ecossistema
- [ ] configuração guiada, presets e checklist de ativação;
- [ ] importação/migração assistida e treinamento contextual;
- [ ] catálogo de conectores e extensões com versões, compatibilidade e permissões;
- [ ] sandbox, revisão de segurança e SDKs versionados;
- [ ] low-code controlado e parceiros de implantação.

**Gate:** redução demonstrável do tempo de implantação; extensões não quebram isolamento, auditoria ou contratos.

### Regra de execução
P0/P1/P2 definem a sequência de implementação e dependências, não a exclusão ou postergação de capacidades aprovadas. Todo item previsto no escopo deve atingir Definition of Done e homologação interna antes dos pilotos externos; os pilotos externos são um gate final de validação integrada.


## 23. Deep dive competitivo — Vagaro, Trinks e Mindbody

Referência: `docs/COMPETITIVE_AUDIT.md`, seções 10 e 11.

### Etapa I — motores comerciais e direitos de consumo
- [ ] definir Subscription & Entitlement Engine com contratos, ciclos, benefícios, saldo, consumo, validade, inadimplência, suspensão, renovação e cancelamento;
- [ ] distinguir pacote pré-pago de assinatura recorrente;
- [ ] definir ledger para créditos, gift cards, pontos e benefícios;
- [ ] suportar compartilhamento entre unidades/redes com escopo e reconciliação;
- [ ] criar regras versionadas de comissão/rateio e demonstrativo profissional;
- [ ] definir notificações de cobrança e recuperação de inadimplência.

**Gate:** ciclo completo de assinatura e pacote é testável, conciliável e auditável; direitos de consumo não são duplicados nem perdidos; alterações contratuais preservam histórico.

### Etapa J — lista de espera e capacidade
- [ ] lista de espera por serviço, profissional, unidade, data e recurso;
- [ ] políticas de prioridade configuráveis e transparentes;
- [ ] oferta sequencial/simultânea com prazo de aceite;
- [ ] reserva temporária, expiração e reoferta;
- [ ] depósitos, pré-pagamento, cancelamento e no-show;
- [ ] recursos físicos e humanos no mesmo motor de disponibilidade.

**Gate:** nenhuma dupla reserva sob concorrência; expiração e reoferta são idempotentes; políticas são apresentadas ao consumidor antes da confirmação.

### Etapa K — IA de recuperação e conversão
- [ ] integrar chamadas perdidas, mensagens e webchat ao Customer Channel;
- [ ] consultar disponibilidade, saldo, pacotes, assinatura, preço e regras autorizadas;
- [ ] transformar intenção em reserva/orçamento/pedido com confirmação;
- [ ] detectar necessidade de compra/renovação sem pressão ou cobrança indevida;
- [ ] transferência humana com contexto e trilha de auditoria.

**Gate:** transações exigem autorização e confirmação; IA não inventa estado/preço; todas as ações têm idempotência e registro.

### Etapa L — marketplace e otimização de receita
- [ ] filtros por categoria, intenção, localização, horário e disponibilidade;
- [ ] ofertas introdutórias, promoções e atribuição de origem;
- [ ] avaliações verificadas e moderação;
- [ ] recomendações de preenchimento de capacidade ociosa;
- [ ] modo de recomendação para preço/oferta com limites aprovados;
- [ ] medir conversão, margem incremental, retenção e custo de aquisição.

**Gate:** atribuição é auditável; ofertas respeitam preço/políticas publicados; recomendações demonstram ganho de margem ou ocupação sem degradar retenção.

### Etapa M — transparência profissional
- [ ] painel de serviços/vendas executados;
- [ ] memória de cálculo de comissão, rateio, custos e descontos;
- [ ] ajustes, estornos e valores pagos/pendentes;
- [ ] permissões por papel e unidade.

**Gate:** profissional e administrador veem os mesmos valores-base autorizados; divergências têm trilha de resolução.

A execução deve reutilizar Core, Context Graph, Booking, Billing, Workforce, Customer Channel, Growth e Connect. Não criar módulos isolados apenas para reproduzir recursos concorrentes.


## 24. Evolução competitiva — Zoho One, HubSpot, Bitrix24 e Odoo

**Referência:** `docs/COMPETITIVE_AUDIT.md`, seção 12; arquitetura detalhada em `docs/BLUEPRINT.md`, seção 31.

**Objetivo:** permitir que empresas configurem seus próprios processos, dados e interfaces sobre o Core Bortys, com integração e governança nativas, reduzindo customização sob demanda e tempo de implantação.

### Etapa A — fundação de contexto e schema (P0 estrutural)
- [x] definir catálogo de entidades canônicas e relações tipadas do Context Graph;
- [x] especificar cardinalidade, papéis, validade temporal, origem e proveniência das relações;
- [x] criar Schema Registry com versionamento, compatibilidade e migrações;
- [x] definir política para campos/entidades de extensão e detecção de redundância;
- [x] especificar autorização por objeto, campo, relação, finalidade, unidade, equipe e ação;
- [x] criar análise de impacto de schema sobre telas, relatórios, workflows, integrações e automações.

**Gate:** entidades e relações centrais possuem contratos e testes; extensões não duplicam fontes de verdade nem contornam isolamento; mudanças de schema têm plano de migração e rollback.

### Etapa B — Process Engine e Automation Runtime (P0 estrutural)
- [ ] definir State Machine com estados, transições, pré/pós-condições e exceções;
- [ ] suportar gatilhos por evento, estado, prazo, condição, canal e webhook;
- [ ] definir responsáveis, grupos, filas, SLA, prioridade e escalonamento;
- [ ] implementar idempotência, prevenção de loops, limites de encadeamento e quotas por tenant;
- [ ] definir retry, backoff, dead-letter, timeout, circuit breaker e observabilidade;
- [ ] integrar transactional outbox e trilha de execução;
- [ ] versionar processos e regras, com política de instâncias em andamento;
- [ ] criar sandbox/simulação antes de publicar automações.

**Gate:** reprocessamento não duplica efeitos; loops são bloqueados; falhas são recuperáveis e observáveis; execução respeita permissões, direitos e limites; rollback não corrompe instâncias ativas.

### Etapa C — Process Studio e App Composer (P1)
- [ ] construir editor visual de processos com gatilhos, condições, ramificações, ações e exceções;
- [ ] criar formulários, campos, validações e documentos configuráveis;
- [ ] personalizar listas, filtros, Kanban, calendário, páginas e dashboards por papel;
- [ ] permitir configuração in-context sem acesso direto ao banco ou código arbitrário;
- [ ] publicar versões com revisão, simulação, histórico e reversão;
- [ ] criar biblioteca inicial de templates por atividade como aceleradores, não como forks.

**Gate:** administrador não técnico configura e publica um fluxo de ponta a ponta em ambiente de teste; usuários veem apenas campos e ações autorizados; versão publicada é reproduzível e auditável.

### Etapa D — Approval Engine e Universal Work Item (P1)
- [ ] aprovações condicionais, sequenciais e paralelas;
- [ ] grupos, delegação temporária, segregação de funções e prevenção de autoaprovação;
- [ ] prazos, lembretes, escalonamento, rejeição e correção;
- [ ] Universal Work Item para tarefas, solicitações, incidentes, pendências e atividades;
- [ ] Operations Board em lista, Kanban, calendário e linha do tempo;
- [ ] distribuição por competência, disponibilidade, unidade, território e carga;
- [ ] métricas de SLA, fila, reabertura, qualidade e resultado.

**Gate:** ações sensíveis não avançam sem aprovação exigida; trilha preserva aprovadores e versão dos dados; visualizações representam o mesmo registro; distribuição não cria duplicidade.

### Etapa E — Sync Policy Manager e Data Quality Workbench (P0/P1)
- [ ] fonte de verdade por entidade, campo e operação;
- [ ] direção, mapeamento, filtros, precedência e política de conflito;
- [ ] sincronização explícita de associações e dependências;
- [ ] proveniência, divergências, exclusões e reconciliação;
- [ ] prévia de importação, validação, normalização e deduplicação;
- [ ] relatório de registros órfãos e relações não resolvidas;
- [ ] plano de rollback ou compensação para migrações.

**Gate:** reconciliação identifica divergências e relações ausentes; nenhuma sobrescrita silenciosa; importação é auditável e recuperável; testes comprovam comportamento sob falhas e reprocessamento.

### Etapa F — hierarquia empresarial e operações intercompany (P1)
> Antecipado no modelo de referência (2026-11-29): conta, empresa legal e unidade, com clientes separados por empresa legal ([ADR-0008](onda-1/adr/ADR-0008-hierarquia-e-limites.md)). O Blueprint §31.11 trata a hierarquia como P0. Os demais itens seguem abertos. Para franquias, a direção aprovada é uma conta própria por franqueada, reunidas por um grupo de rede ainda não implementado.

- [ ] distinguir tenant, grupo econômico, empresa legal, unidade, equipe e centro de responsabilidade;
- [ ] regras explícitas de compartilhamento de catálogo, contatos, profissionais e benefícios;
- [ ] segregação padrão de dados financeiros, contratos e documentos;
- [ ] operações intercompany com documentos de contrapartida e reconciliação;
- [ ] permissões e auditoria por empresa/unidade;
- [ ] testes negativos de isolamento entre tenants e positivos de compartilhamento autorizado dentro de grupo;
- [ ] grupo de rede para franquias: cada franqueada em conta própria, sem acesso automático da franqueadora;
- [ ] compartilhamento entre contas somente explícito, autorizado, com escopo definido e auditável.

**Gate:** compartilhamento ocorre apenas por política explícita; nenhuma relação cruza tenants indevidamente; operações intercompany são conciliáveis e auditáveis.

### Etapa G — SDK, extensões e ecossistema (P2)
- [ ] APIs, eventos e SDKs versionados;
- [ ] sandbox e credenciais por escopo;
- [ ] quotas, limites e observabilidade por extensão;
- [ ] revisão de segurança, assinatura de artefatos e compatibilidade;
- [ ] instalação, atualização, migração, desinstalação e rollback;
- [ ] catálogo de conectores e extensões com capacidades e limitações declaradas.

**Gate:** extensão não acessa dados fora do escopo; atualização não quebra contratos; instalação e reversão são testáveis; dependências e licenças estão documentadas.

### Métricas de sucesso
- tempo mediano para configurar e publicar um processo;
- percentual de alterações feitas sem desenvolvimento sob demanda;
- tempo de onboarding e time-to-value;
- falhas, duplicidades e loops por mil execuções;
- taxa de sucesso e latência de automações;
- divergências de sincronização e tempo de reconciliação;
- incidentes de permissão e exposição de dados (meta zero);
- adoção de templates e taxa de adaptação;
- custo de suporte por tenant;
- redução de retrabalho e tempo operacional no cliente.

### Regra de priorização e entrega
P0 representa contratos e decisões que condicionam a fundação. P1/P2 representam capacidades subsequentes do escopo completo, ordenadas por dependência. Todas devem ser implementadas e homologadas internamente antes dos pilotos externos. Não iniciar marketplace de extensões antes de APIs, permissões, sandbox, versionamento e suporte operacional estarem maduros.

**Definition of Done transversal:** especificação aprovada, implementação, testes funcionais e negativos de autorização, testes de concorrência/falha, observabilidade, documentação, piloto com cliente, métrica de resultado e status explícito de maturidade. Blueprint não equivale a entrega.


## 25. Orquestração empresarial, Event Fabric e governança avançada

**Referência:** `docs/COMPETITIVE_AUDIT.md`, seção 13; arquitetura detalhada em `docs/BLUEPRINT.md`, seção 32.

**Objetivo:** coordenar processos duráveis entre pessoas, unidades, empresas e sistemas externos, mantendo estado, autorização, evidência, recuperação e reconciliação.

### Etapa A — Durable Orchestration Engine (P0 estrutural)
- [ ] especificar instâncias duráveis, checkpoints, estados e contexto de execução;
- [ ] suportar etapas sequenciais, paralelas, condicionais, temporizadas e compensatórias;
- [ ] definir steps humanos, automáticos, de integração e aprovação;
- [ ] criar timeout, expiração, cancelamento, retomada e escalonamento;
- [ ] definir política de conclusão (todas, qualquer uma, quorum ou condição);
- [ ] versionar processos e regras, fixando versão em cada instância;
- [ ] definir migração explícita de instâncias ativas;
- [ ] separar identidade do solicitante, executor e serviço técnico;
- [ ] criar caminhos de falha e compensação sem presumir rollback de sistemas externos.

**Gate:** processos sobrevivem a reinício e indisponibilidade; instâncias retomam do checkpoint; ações irreversíveis têm estado explícito; versão e identidade de execução são auditáveis.

### Etapa B — Human Work Items e Work Guide (P0/P1)
- [ ] itens de trabalho atribuíveis a usuário, grupo, equipe ou fila;
- [ ] aceite, recusa, delegação e reatribuição;
- [ ] prazos, SLA, prioridade e escalonamento;
- [ ] claim/lease ou mecanismo equivalente para concorrência;
- [ ] formulários e evidências contextuais;
- [ ] histórico de atribuição, execução, conclusão e duração;
- [ ] Work Guide transversal com filas pessoais e coletivas;
- [ ] sincronização do estado quando outro membro concluir a tarefa.

**Gate:** duas pessoas não concluem a mesma etapa gerando efeitos duplicados; reatribuição preserva histórico; trabalho fica visível somente a usuários autorizados.

### Etapa C — Event Fabric e contratos de eventos (P0 estrutural)
- [ ] definir envelope padronizado e schemas versionados;
- [ ] catálogo de eventos, produtores, consumidores e finalidades;
- [ ] transactional outbox para publicação após transação;
- [ ] entrega pelo menos uma vez com deduplicação idempotente;
- [ ] checkpoints, replay, retry, backoff e dead-letter;
- [ ] retenção por classificação e política de dados;
- [ ] autorização por tenant, finalidade e escopo de assinatura;
- [ ] observabilidade de atraso, falha, duplicidade e consumidores atrasados.

**Gate:** replay não duplica efeitos; eventos não vazam dados entre tenants; consumidores recuperam atraso; APIs síncronas permanecem disponíveis para confirmação transacional imediata.

### Etapa D — Environment Lifecycle e Deployment Pipeline (P1)
- [ ] ambientes de desenvolvimento, homologação e produção;
- [ ] dados sintéticos/mascarados e credenciais segregadas;
- [ ] pacotes versionados de schemas, processos, formulários, conectores e políticas;
- [ ] validação de dependências e permissões antes da promoção;
- [ ] aprovação, publicação e rollback;
- [ ] migração de dados e política para instâncias em andamento;
- [ ] detecção de configuration drift e mudanças manuais;
- [ ] limites de conectores e recursos por ambiente.

**Gate:** uma versão pode ser promovida com rastreabilidade; falhas de promoção não deixam configuração parcialmente ativa; ambientes de teste não expõem dados reais sem política autorizada.

### Etapa E — Maker/Operator separation, Policy Simulator e DLP (P0/P1)
- [ ] separar maker, operador, process owner, security administrator e platform administrator;
- [ ] calcular acesso efetivo por tenant, unidade, equipe, papel, registro, campo, relação, finalidade e ação;
- [ ] simular concessões, heranças e conflitos antes da publicação;
- [ ] testar cenários positivos e negativos de permissão;
- [ ] classificar conectores e dados por risco;
- [ ] políticas para exportação, arquivos, canais, integrações e IA;
- [ ] proteger e rotacionar segredos; impedir exposição em logs;
- [ ] impor quotas e limites por tenant, ambiente e conector.

**Gate:** maker não ganha acesso automático aos dados; políticas são aplicadas também por API, busca, automação, exportação e IA; testes negativos demonstram bloqueio de acessos indevidos.

### Etapa F — Service Catalog e Service Operations (P1)
- [ ] catálogo de solicitações internas e externas;
- [ ] elegibilidade, formulários, pré-requisitos e documentos;
- [ ] aprovações, SLA, filas, prioridade e escalonamento;
- [ ] criação de caso, solicitação ou ordem de serviço;
- [ ] base de conhecimento e autosserviço;
- [ ] acompanhamento por solicitante e equipe;
- [ ] transferência IA/humano com contexto e evidência;
- [ ] métricas de resolução, reabertura, SLA e satisfação.

**Gate:** solicitação percorre criação, aprovação, execução e resolução; cliente acompanha status; a equipe mantém responsável e próxima ação.

### Etapa G — Business Service & Asset Graph e Data Products (P1/P2)
- [ ] grafo de serviços, equipamentos, instalações, sistemas, fornecedores e dependências;
- [ ] relações tipadas, validade, origem, proprietário e criticidade;
- [ ] reconciliação e proveniência de ativos/registros;
- [ ] análise de impacto em processos, reservas, clientes e SLAs;
- [ ] Data Product Registry com proprietário, schema, finalidade, qualidade, linhagem e acesso;
- [ ] Reconciliation Workbench para divergências e registros órfãos;
- [ ] marcar inferências com confiança, sem tratá-las como fatos confirmados.

**Gate:** indisponibilidade de um recurso identifica operações afetadas; origem e confiança dos dados são visíveis; acesso aos produtos de dados respeita finalidade e autorização.

### Etapa H — agentes e interoperabilidade (P2)
- [ ] catálogo de agentes e ferramentas autorizadas;
- [ ] identidade propagada e delegação de escopo mínimo;
- [ ] limites de custo, dados, tempo e execução;
- [ ] confirmação humana para ações sensíveis;
- [ ] trilha de plano, chamadas e resultados;
- [ ] avaliação de protocolos A2A ou equivalentes sem dependência obrigatória;
- [ ] validação de saída e autorização no serviço de domínio.

**Gate:** agente externo não acessa dados ou executa ações fora do escopo; chamadas são auditáveis; falhas e respostas inválidas são tratadas sem ação silenciosa.

### Métricas de sucesso
- percentual de processos retomados após falha;
- conclusão no prazo e duração por etapa;
- tarefas duplicadas por mil work items (meta zero);
- eventos duplicados com efeito de negócio (meta zero);
- atraso de publicação/consumo e taxa de replay bem-sucedido;
- tempo de promoção entre ambientes e falhas de deploy;
- incidentes de permissão e exposição (meta zero);
- conectores com credenciais/escopos revisados;
- tempo de resolução e cumprimento de SLA;
- processos e serviços com dependências/proveniência mapeadas;
- redução de interrupções, retrabalho e tempo operacional.

### Regra de execução
Construir as capacidades Enterprise previstas no escopo antes dos pilotos, respeitando dependências e evitando complexidade sem consumidor. P0 fixa contratos e decisões; P1/P2 definem a ordem de implementação por jornadas de negócio. O Event Fabric e a orquestração durável devem ser introduzidos onde a necessidade justificar, sem transformar todo CRUD em workflow assíncrono.

**Definition of Done:** especificação, implementação, testes de isolamento e autorização, concorrência, replay e falha, observabilidade, documentação, piloto, métrica de resultado e status de maturidade. Blueprint e roadmap não significam funcionalidade entregue.

## 26. Benchmark de cloud SaaS, isolamento adaptável e conectividade híbrida

**Objetivo:** transformar padrões observados em AWS, Azure e Google Cloud em decisões verificáveis para Bortys Core, Bortys Connect e operação SaaS. Esta seção organiza especificação e gates; não declara funcionalidades implementadas.

### 26.1 Etapa N — Tenant Isolation & Placement

**P0 — contratos antes de congelar a fundação**
- [ ] Formalizar modelo Pool, Bridge, Silo e híbrido por componente.
- [ ] Definir tenant placement e mapeamento tenant → célula/região/recursos.
- [ ] Definir fronteiras de Control Plane e Data/Execution Plane.
- [ ] Definir política de isolamento por módulo, dado e carga.
- [ ] Definir quotas, rate limits, noisy-neighbor protection e limites por tenant.
- [ ] Especificar migração entre modelos sem fork de código.
- [ ] Definir requisitos de teste negativo de isolamento em API, banco, storage, busca, IA, eventos e conectores.

**P1 — automação operacional**
- [ ] Provisionamento e desprovisionamento automatizados.
- [ ] Placement e migração assistidos por política.
- [ ] Provisionamento de chaves e recursos dedicados quando elegíveis.
- [ ] Relatórios de custo, capacidade e risco por modelo de isolamento.
- [ ] Verificação pós-migração e reconciliação de recursos.

**Gate de saída**
- Nenhum acesso cruzado entre tenants nos testes automatizados.
- Tenant e célula resolvidos no servidor; nunca confiados a parâmetros não validados do cliente.
- Migração de placement com plano, rollback e auditoria.
- Custo operacional de cada modelo conhecido e comercialmente sustentável.

### 26.2 Etapa O — Deployment Stamps, células e rollout

**P0 — desenho**
- [ ] Definir unidade de escala/célula e limites de capacidade.
- [ ] Definir catálogo de células, versões, regiões e estado de saúde.
- [ ] Definir política de blast radius e critérios para separar workloads.
- [ ] Definir compatibilidade de schemas, eventos, conectores e processos durante rollout.

**P1 — execução**
- [ ] Implantação independente por célula.
- [ ] Anéis de rollout, canary e feature flags por tenant/célula.
- [ ] Rollback de aplicação e configuração.
- [ ] Migração controlada de tenants entre células.
- [ ] Testes de recuperação e failover.

**Gate de saída**
- Atualização progressiva sem indisponibilidade generalizada.
- Rollback demonstrado em ambiente de homologação.
- Células têm SLO, capacidade, custos e alertas próprios.
- Uma falha de célula não compromete a integridade das demais.

### 26.3 Etapa P — Hybrid Agent Runtime

**P0 — contratos e segurança**
- [ ] Definir identidade única por instalação e ciclo de registro/rotação/revogação.
- [ ] Definir comunicação outbound, autenticação mútua e autorização por tenant/unidade/ambiente.
- [ ] Definir manifesto de capacidades e permissões por adaptador.
- [ ] Separar leitura, escrita e execução administrativa.
- [ ] Definir armazenamento protegido de segredos e proibição de segredos em logs.
- [ ] Definir buffer local criptografado, limites, expiração e comportamento offline.
- [ ] Definir checkpoints, retomada, deduplicação e prevenção de loops.
- [ ] Definir atualização assinada, rollback e janela de suporte.
- [ ] Definir sandbox, limites de recursos e proibição de shell arbitrário por padrão.

**P1 — produto operacional**
- [ ] Registro e pareamento self-service do agente.
- [ ] Painel de saúde, versão, atraso, consumo e falhas.
- [ ] Atualização remota e revogação.
- [ ] Catálogo de adaptadores com capacidades e compatibilidade.
- [ ] Modo degradado e fila de operações pendentes.
- [ ] Testes com rede intermitente, queda de energia, reinício e credenciais revogadas.

**Gate de saída**
- Agente não abre acesso remoto irrestrito.
- Perda de conexão não gera perda silenciosa nem duplicação de efeitos.
- Credenciais e identidade podem ser revogadas.
- Operações de escrita são autorizadas, auditadas e idempotentes.

### 26.4 Etapa Q — Conectividade por capacidade e CDC

**P0 — contratos**
- [ ] Padronizar manifesto de capacidades por conector.
- [ ] Definir semântica de CDC, cursores, checkpoints, schema changes e exclusões.
- [ ] Definir fallback API → webhook → CDC/polling → arquivo conforme origem.
- [ ] Definir fonte de verdade por entidade/campo/operação.
- [ ] Definir conflitos, reconciliação, idempotência e prevenção de loops.
- [ ] Definir versão e compatibilidade de adaptadores.

**P1 — execução**
- [ ] Implementar health checks e testes de conectividade.
- [ ] Monitorar atraso, completude, divergência e falhas por integração.
- [ ] Criar workbench de reconciliação e reprocessamento.
- [ ] Certificar adaptadores por versão e capacidades testadas.

**Gate de saída**
- Nenhuma sincronização bidirecional sem regra de propriedade e conflito.
- CDC não é tratado como política de sincronização.
- Divergências podem ser detectadas, atribuídas e resolvidas com evidência.

### 26.5 Etapa R — Reliable Event Delivery

**P0 — contratos**
- [ ] Padronizar Transactional Outbox para gravação de estado + evento.
- [ ] Definir Inbox/deduplicação por consumidor.
- [ ] Definir identificador, schema, sequência por agregado e compatibilidade de evento.
- [ ] Definir retry/backoff, dead-letter, replay e retenção.
- [ ] Definir política de compensação para efeitos externos não reversíveis.
- [ ] Definir quando operação exige confirmação síncrona.

**P1 — execução**
- [ ] Painel de outbox, inbox, filas e eventos bloqueados.
- [ ] Reprocessamento seguro com autorização e auditoria.
- [ ] Testes de crash entre commit e publicação, duplicidade, ordenação e indisponibilidade.
- [ ] Alertas de idade de fila, taxa de retry e dead-letter.

**Gate de saída**
- Não há evento perdido entre commit de negócio e publicação dentro do contrato.
- Consumidores repetem mensagens sem duplicar efeitos.
- Replay é rastreável e não altera indevidamente operações já concluídas.
- Não se promete exactly-once end-to-end.

### 26.6 Etapa S — Observability, SLO e FinOps por tenant

**P0 — instrumentação**
- [ ] Padronizar trace/correlation ID e contexto tenant/célula/módulo.
- [ ] Instrumentar workflows, conectores, eventos, sincronizações e agentes.
- [ ] Definir SLOs para reservas, APIs, notificações, sincronização e workflows.
- [ ] Definir classificação de severidade, alertas e runbooks.
- [ ] Definir alocação de custo compartilhado e custo unitário por tenant.

**P1 — operação e otimização**
- [ ] Painel de saúde e consumo por tenant/célula.
- [ ] Detecção de noisy neighbor e consumo anômalo.
- [ ] Error budgets e relatórios de confiabilidade.
- [ ] Relatórios de custo por módulo, operação, IA, storage e integração.
- [ ] Alertas preventivos de margem e orçamento.

**Gate de saída**
- Incidente pode ser rastreado do usuário à operação, evento, conector e sistema externo.
- Custo de servir por tenant pode ser estimado e reconciliado.
- SLOs possuem dados reais, alertas e responsáveis.

### 26.7 Sequência recomendada e restrições de escopo

1. Especificar tenant isolation, identidade, placement e políticas.
2. Consolidar Outbox/Inbox e idempotência nos fluxos críticos.
3. Definir o manifesto de capacidades e ciclo de vida do conector.
4. Projetar o runtime do agente local com segurança e modo offline.
5. Instrumentar observabilidade e custo unitário.
6. Somente depois, introduzir células e isolamento dedicado quando demanda real justificar.

**Não antecipar:** Kubernetes multi-cluster, multi-cloud ativo, uma célula por cliente, CDC universal, execução arbitrária no agente ou microserviços para todos os módulos. Essas decisões só entram quando métricas, contratos de cliente ou limites operacionais justificarem a complexidade.

**Critério geral de conclusão:** especificação aprovada não equivale a implementação. Cada item deve avançar por especificado → implementado → testado → homologado → operado em produção, com evidências e métricas.

## 27. Bortys Integration Fabric — conectores, Unified APIs, iPaaS e CDC

**Objetivo:** transformar Bortys Connect em uma experiência governada de integração, usando conectores nativos, provedores de APIs unificadas, APIs customizadas, agente local e runtimes de execução substituíveis.

### 27.1 Etapa T — Capability Matrix e contratos de integração

**P0 — especificação**
- [ ] Definir manifesto de capacidades por conector/fornecedor/versão.
- [ ] Padronizar estados Available, Limited, Beta, Auth-only, Unavailable e Degraded.
- [ ] Definir modelo canônico com extensões e proveniência do fornecedor.
- [ ] Definir Capability Matrix para leitura, escrita, webhooks, CDC, anexos, relações, exclusões e operações em lote.
- [ ] Definir versionamento de schemas, adaptadores e mapeamentos.
- [ ] Definir testes de contrato, compatibilidade e regressão.

**Gate de saída**
- A interface nunca apresenta integração parcial como completa.
- Operações e limitações são consultáveis por fornecedor e versão.
- Campos e semânticas específicas não são descartados silenciosamente.

### 27.2 Etapa U — Unified API e conectores nativos

**P0 — estratégia**
- [ ] Selecionar categorias prioritárias por demanda comercial.
- [ ] Comparar construção nativa, Unified API e integração customizada por custo total e cobertura.
- [ ] Definir fallback passthrough para operações não normalizadas.
- [ ] Definir regras para preservar campos personalizados e relações.

**P1 — execução**
- [ ] Integrar primeiro um provedor de Unified API em ambiente de prova.
- [ ] Construir conectores nativos para integrações críticas e de maior profundidade.
- [ ] Exibir cobertura, limitações, permissões e estado de maturidade.
- [ ] Medir tempo de integração, falhas, cobertura funcional e custo por conexão.

**Gate de saída**
- Pelo menos uma categoria testada com dois fornecedores diferentes.
- Operações equivalentes têm semântica validada.
- Recursos exclusivos continuam acessíveis quando necessário.
- Plano de substituição do provedor de Unified API documentado.

### 27.3 Etapa V — Integration Setup Assistant

**P0 — desenho**
- [ ] Definir fluxo de descoberta, autenticação, diagnóstico, preview e ativação.
- [ ] Definir confirmação explícita para escrita, exclusão e sincronização bidirecional.
- [ ] Definir exibição de escopos OAuth e dados acessíveis.
- [ ] Definir teste de conectividade, rate limits e permissões.

**P1 — produto**
- [ ] Assistente de configuração self-service.
- [ ] Descoberta de entidades e campos.
- [ ] Sugestão de mapeamentos com confiança e revisão humana.
- [ ] Simulação de sincronização e conflitos.
- [ ] Painel de saúde e reconexão.

**Gate de saída**
- Cliente consegue entender exatamente o que será lido e escrito.
- Nenhuma escrita é ativada sem autorização e confirmação adequadas.
- Mapeamentos podem ser revisados, versionados e revertidos.

### 27.4 Etapa W — CDC, incremental e reconciliação

**P0 — contratos**
- [ ] Definir full refresh, incremental por cursor, CDC, webhook, polling e arquivo.
- [ ] Definir snapshot inicial, offsets, checkpoints e schema history.
- [ ] Definir tratamento de INSERT, UPDATE, DELETE e tombstones.
- [ ] Definir backfill, retenção de logs, replay e schema drift.
- [ ] Definir reconciliação e política de conflito.

**P1 — execução**
- [ ] Testar CDC em bancos suportados e ambientes autorizados.
- [ ] Implementar polling incremental quando CDC não existir.
- [ ] Implementar reconciliação por contagem/chaves e fila de divergências.
- [ ] Testar queda, restart, expiração de logs e alteração de schema.

**Gate de saída**
- Reinício retoma do checkpoint válido.
- Exclusões e mudanças de schema têm semântica explícita.
- Divergências são detectadas e tratáveis.
- CDC não é requisito artificial para sistemas sem suporte.

### 27.5 Etapa X — Integration Workflow Runtime e SDK

**P0 — contratos**
- [ ] Definir runtime com filas, workers, quotas, isolamento e backpressure.
- [ ] Definir retry, circuit breaker, timeout, dead-letter e replay.
- [ ] Definir Connector SDK, manifesto, assinatura e versionamento.
- [ ] Definir sandbox e permissões de adaptadores de terceiros.
- [ ] Definir separação entre Process Studio e runtime técnico de integração.

**P1 — execução**
- [ ] Implementar execução assíncrona para integrações que justificarem.
- [ ] Implementar SDK e harness de testes.
- [ ] Implementar observabilidade por tenant/conexão/fornecedor.
- [ ] Implementar publicação e rollback de conectores.

**Gate de saída**
- Falhas de fornecedor não bloqueiam operações não dependentes.
- Execuções repetidas não duplicam efeitos.
- Conectores de terceiros não acessam recursos fora do manifesto.

### 27.6 Etapa Y — Credential Governance e política de dependências

**P0 — segurança e jurídico**
- [ ] Definir ciclo de vida de credenciais e conexões.
- [ ] Definir rotação, expiração, revogação e reconexão.
- [ ] Definir auditoria de autorização e execução.
- [ ] Criar processo obrigatório de revisão de licença, distribuição, white-label, hosted service e uso comercial.
- [ ] Criar inventário de dependências, SBOM e política de atualização.

**Gate de saída**
- Credenciais isoladas por tenant e ambiente.
- Nenhuma dependência externa é embutida sem aprovação de licença.
- Existe plano de saída/substituição para componentes críticos.

### 27.7 Sequência recomendada

1. Capability Matrix e modelo canônico com extensões.
2. Prova de conceito com Unified API e dois fornecedores reais.
3. Um conector nativo de alta prioridade para validar profundidade.
4. Integration Setup Assistant com diagnóstico e preview.
5. CDC/incremental/reconciliação para origens que justifiquem.
6. Runtime e SDK conforme volume e demanda de integrações.

**Não antecipar:** marketplace público de conectores, centenas de conectores, editor genérico de iPaaS, RPA como base, CDC universal ou runtime externo embutido sem licença validada.

**Critério geral:** medir cobertura real, custo total por conexão, tempo de implantação, confiabilidade, manutenção por fornecedor, suporte e valor comercial antes de ampliar o catálogo.

## 28. Interoperabilidade com o setor público e preparação para contratos governamentais

**Objetivo:** preparar a arquitetura Bortys para atender órgãos públicos e integrar sistemas governamentais, sem antecipar implementação antes de demanda, autorização e viabilidade comprovadas.

### 28.1 Etapa Z — Government Readiness & Capability Discovery

**P0 — especificação**
- [ ] Definir perfil Public sobre o Core compartilhado, sem fork de produto.
- [ ] Definir requisitos de segregação por órgão, secretaria, unidade, contrato e ambiente.
- [ ] Criar checklist de identidade institucional, credenciais, certificados, escopos e revogação.
- [ ] Definir matriz de responsabilidade controlador/operador, finalidade, base legal e retenção.
- [ ] Definir critérios de homologação, evidências, promoção para produção e rollback.
- [ ] Definir checklist de contratação pública: SLA, suporte, acessibilidade, continuidade, portabilidade, segurança, documentação e aceite.
- [ ] Criar inventário de sistemas públicos por domínio, ente, fornecedor, versão, documentação, canal de acesso e autorização necessária.

**Gate:** nenhum requisito de acesso, conformidade ou contratação é presumido; cada afirmação possui fonte, responsável e evidência.

### 28.2 Etapa AA — Brazilian Government Integration Landscape

**P0 — pesquisa e priorização**
- [ ] Mapear sistemas federais, estaduais e municipais em saúde, finanças, compras, processos, identidade e serviços ao cidadão.
- [ ] Identificar APIs oficiais, web services, formatos de arquivos, eventos, manuais, ambientes de homologação e processo de credenciamento.
- [ ] Classificar cada integração: API oficial, Unified API, arquivo, agente local ou indisponível.
- [ ] Registrar permissões, requisitos legais, certificados, custos, limites, suporte e dependência de contrato.
- [ ] Priorizar sistemas com reutilização entre municípios/órgãos e benefício operacional demonstrável.

**Gate:** ranking de conectores baseado em demanda, reutilização, custo total, esforço de manutenção, viabilidade de acesso e risco.

### 28.3 Etapa AB — Porto Alegre / RS: GERCON e ecossistema municipal de saúde

**P0 — descoberta documental**
- [ ] Documentar GERCON, GERINT, GERPAC, DIS, Sentinela e Prontuário do Cidadão como ecossistema, não conectores isolados presumidos.
- [ ] Mapear Agenda APS: disponibilidade de profissionais, especialidades, demanda espontânea, consultas programadas/agendadas e relação com 156+POA.
- [ ] Obter e revisar a versão vigente do manual GERCON - Serviços de Integração com a autoridade responsável; a referência pública localizada inclui versão 6.9, mas não confirma que seja a versão atual.
- [ ] Identificar requisitos formais de chave, termo, estabelecimento, homologação, massa de teste e evidências para produção.
- [ ] Separar dados e operações administrativos, regulatórios e clínicos; documentar fonte de verdade e limites de autorização.
- [ ] Avaliar integração complementar para continuidade e operação, sem duplicar prontuário nem substituir a regulação municipal.

**P1 — prova de conceito condicionada**
- [ ] Somente após autorização formal, construir adaptador em ambiente de homologação.
- [ ] Validar autenticação, escopos, schemas, idempotência, auditoria, erros, limites e reconciliação.
- [ ] Demonstrar que não há alteração indevida de fila, prioridade, agenda ou registro clínico.
- [ ] Solicitar produção somente após evidências e aprovação do órgão responsável.

**Gate:** nenhuma conexão de produção ou alegação comercial GERCON sem credencial institucional, autorização, homologação e aprovação aplicáveis.

### 28.4 Etapa AC — Saúde pública e interoperabilidade nacional

**P0 — mapeamento**
- [ ] Avaliar RNDS, guias HL7 FHIR R4, credenciamento e serviços web.
- [ ] Avaliar e-SUS Regulação, SISREG, e-SUS APS e modelos de informação aplicáveis.
- [ ] Mapear CNES, CNS, SI-PNI, BNAFAR e demais portfólios pertinentes por finalidade.
- [ ] Verificar a regra vigente de compartilhamento e interoperabilidade para cada domínio e ente.
- [ ] Não presumir acesso automático a dados da RNDS ou de sistemas municipais.

**P1 — implementação condicionada**
- [ ] Selecionar um fluxo autorizado com benefício operacional mensurável.
- [ ] Implementar validação FHIR/schema, certificado digital quando exigido, homologação e monitoramento.
- [ ] Validar minimização, proveniência, reconciliação, retenção e auditoria.

**Gate:** integração aprovada pelo responsável institucional e tecnicamente testada, sem exposição indevida de dados sensíveis.

### 28.5 Etapa AD — Government Deployment & Contract Evidence

**P0 — preparação**
- [ ] Criar matriz de requisitos e evidências para editais/contratos.
- [ ] Definir modelos de SLA, disponibilidade, suporte, incidentes e continuidade.
- [ ] Documentar segurança, privacidade, acessibilidade, portabilidade e encerramento.
- [ ] Inventariar subcontratados, licenças, dependências, localização de dados e responsabilidades.
- [ ] Definir implantação, treinamento, documentação, critérios de aceite e transferência operacional.
- [ ] Submeter exigências específicas à avaliação jurídica e técnica antes de proposta comercial.

**Gate:** não afirmar habilitação, certificação ou conformidade sem evidência auditável e aplicável ao edital/contrato.

### 28.6 Critérios de priorização

Pontuar cada candidato considerando:
1. demanda institucional demonstrada;
2. reutilização em outros órgãos/municípios;
3. acesso técnico e autorização viáveis;
4. cobertura funcional e qualidade da documentação;
5. benefício operacional e impacto no cidadão;
6. esforço de implementação e manutenção;
7. sensibilidade dos dados e risco regulatório;
8. custo de implantação e suporte;
9. dependência de fornecedor ou contratação específica;
10. possibilidade de homologação e operação sustentável.

**Regra:** o estudo de caso GERCON é uma referência de descoberta e não uma decisão de construir o primeiro conector. A primeira integração pública será escolhida somente após comparação com oportunidades federais, estaduais e municipais de maior reutilização e viabilidade.

## 29. Auditoria e portfólio de integrações multissetoriais — público e privado

**Objetivo:** construir uma matriz de conectividade que cubra múltiplos ecossistemas, priorizando valor comercial, reutilização, viabilidade e manutenção.

### 29.1 Etapa AE — Integration Landscape & Evidence Registry

**P0 — descoberta**
- [ ] Criar inventário unificado de sistemas públicos e privados por domínio, fornecedor, produto, versão e implantação.
- [ ] Cobrir ERP, contabilidade, fiscal, finanças, bancos, pagamentos, CRM, marketing, comunicação, agenda, comércio, marketplaces, logística, RH, documentos, assinatura, saúde, governo, educação, indústria e sistemas legados.
- [ ] Registrar documentação oficial, OpenAPI/SDK, autenticação, scopes, sandbox, webhooks, polling, CDC, quotas, planos, custos e termos.
- [ ] Registrar autorização necessária, elegibilidade, homologação e restrições por país/ente.
- [ ] Distinguir API pública de dados, API transacional, API privada e acesso sujeito a contrato.
- [ ] Atribuir evidência e data de verificação a cada capacidade.

**Gate:** nenhum conector recebe status de disponível sem documentação, autorização e teste compatíveis com o status declarado.

### 29.2 Etapa AF — Private Ecosystems: ERP, Finance & Payments

**P0 — validação**
- [ ] Omie: mapear serviços prioritários, OAuth/token, webhooks, limites, plano e operações de leitura/escrita.
- [ ] Bling: validar API v3, OAuth, homologação, rate limits e escopo por recurso.
- [ ] Conta Azul: validar OAuth, escopos, elegibilidade por plano, limites e estratégia de polling onde webhooks não estejam disponíveis.
- [ ] Asaas: mapear clientes, cobranças, Pix, boleto, cartão, assinaturas, split, subcontas e eventos.
- [ ] Mercado Pago: mapear OAuth por vendedor, pagamentos, checkout, webhooks, split e requisitos de marketplace.
- [ ] Comparar bancos/Open Finance apenas após avaliação regulatória, consentimento, participação e parceiro habilitado.

**P1 — primeira onda candidata**
- [ ] Construir conectores conforme demanda comprovada e cobertura mínima reutilizável.
- [ ] Criar testes de contrato, idempotência, reconciliação financeira e falhas/retries.
- [ ] Validar custo operacional por tenant e suporte.

**Gate:** não gravar lançamentos financeiros ou efetuar cobranças sem autorização explícita, idempotência e reconciliação.

### 29.3 Etapa AG — Private Ecosystems: CRM, Communication & Productivity

**P0 — descoberta**
- [ ] RD Station CRM: objetos, escopos, webhooks, planos e limitações.
- [ ] WhatsApp Business Platform: templates, opt-in, políticas, webhooks, qualidade, limites e custo por categoria/conversa conforme regra vigente.
- [ ] Google Calendar: OAuth, scopes, notificações, expiração de canais e recuperação de eventos perdidos.
- [ ] Microsoft Graph: calendário, usuários, grupos, permissões, change notifications e renovação de subscriptions.
- [ ] E-mail/SMS: provedores, reputação, opt-out, entregabilidade, limites e custo.
- [ ] Definir Customer Channel sem depender de um único canal ou provedor.

**Gate:** autorização granular, consentimento/base legal adequada, controle de frequência e auditoria de comunicação.

### 29.4 Etapa AH — Commerce, Marketplaces & Logistics

**P0 — descoberta**
- [ ] WooCommerce: Store API versus REST API administrativa, credenciais e webhooks.
- [ ] Shopify e VTEX: catálogo, estoque, pedidos, fulfillment, webhooks e modelo de app.
- [ ] Mercado Livre: OAuth por vendedor, pedidos, anúncios, mensagens, webhooks e políticas.
- [ ] Correios: separar APIs públicas de privadas/contratuais.
- [ ] Avaliar agregadores de frete e rastreamento.
- [ ] Mapear divergência de estoque, preço, cancelamento, devolução e split.

**P1 — implementação**
- [ ] Selecionar no máximo os conectores com maior demanda e capacidade de gerar transações reais.
- [ ] Testar reconciliação de pedido, estoque, pagamento e entrega.

**Gate:** nenhum pedido ou pagamento duplicado; divergências e cancelamentos reconciliáveis.

### 29.5 Etapa AI — Public Ecosystems: Government & Fiscal

**P0 — descoberta**
- [ ] Compras.gov.br: API de dados abertos, endpoints, frequência, licenças de dados e casos de uso.
- [ ] Transferegov.br: API e manual para integração de sistemas externos de compras; confirmar credenciamento e escopo.
- [ ] NFS-e Nacional: APIs de contribuintes, municípios, ADN e CNC; mapear papéis e requisitos.
- [ ] GOV.BR Identidade Digital: registrar restrição de elegibilidade; integração formal por órgão/gestor público, não conector privado genérico.
- [ ] SEI e sistemas estaduais/municipais de processo: identificar APIs por instalação, versão e órgão.
- [ ] SIAFIC e ERPs públicos: mapear fornecedores, padrões, contratos e integrações por ente.
- [ ] Documentar LGPD, LAI, Lei 14.133/2021, normas fiscais e exigências setoriais aplicáveis.

**P1 — primeira onda pública candidata**
- [ ] Priorizar dados abertos de compras para inteligência e descoberta, NFS-e conforme perfil elegível e integrações transacionais com sistemas que forneçam acesso formal.
- [ ] GERCON/RS e RNDS continuam como estudos de caso prioritários em saúde, condicionados a credenciamento/homologação.

**Gate:** separar consulta a dados públicos de ação transacional em nome de órgão; autorização formal antes de produção.

### 29.6 Etapa AJ — Health & Regulated Vertical Ecosystems

**P0 — descoberta**
- [ ] RNDS/FHIR R4: modelos, credenciamento, certificado, autenticação, homologação e operações.
- [ ] GERCON/GERINT/GERPAC: documentação vigente, órgão autorizador, chave, estabelecimento, ambiente e evidências.
- [ ] e-SUS APS, e-SUS Regulação, SISREG e sistemas estaduais/municipais: cobertura, versão e acesso.
- [ ] Saúde privada: ERPs/PEPs/laboratórios e plataformas de clínicas, com APIs e contratos específicos.
- [ ] Outros verticais: educação, oficinas, pet, construção, facilities, indústria e agronegócio, usando pesquisa de base instalada e demanda.

**Gate:** isolamento de dados sensíveis, finalidade, fonte de verdade, minimização, auditoria e governança setorial.

### 29.7 Etapa AK — Connector Portfolio Selection & Delivery

**P0 — seleção**
- [ ] Pontuar cada candidato por demanda, base instalada, reutilização, valor transacional, autorização, cobertura, estabilidade, custos, risco e manutenção.
- [ ] Separar conector nativo, Unified API, custom API, arquivo, agente local, CDC e indisponível.
- [ ] Definir primeira onda com poucos conectores de alta reutilização, não dezenas de integrações superficiais.
- [ ] Definir responsáveis, versionamento, suporte, SLA e política de descontinuação.

**P1 — execução**
- [ ] Implementar conectores selecionados com contrato versionado, sandbox/testes, observabilidade, idempotência, reconciliação e rollout.
- [ ] Publicar catálogo de capacidades e limitações.
- [ ] Medir ativações, taxa de sucesso, volume, falhas, latência, custo de manutenção e impacto no cliente.

**Gate:** conector só passa a Production após testes, autorização, segurança, observabilidade, documentação, suporte e plano de rollback.

### 29.8 Critério de saída da auditoria

A auditoria multissetorial só será considerada concluída quando houver:
1. inventário de sistemas e fornecedores por ecossistema;
2. evidência oficial de capacidade e condição de acesso;
3. matriz por endpoint/operação dos candidatos prioritários;
4. custo e esforço estimados de construção/manutenção;
5. ranking quantitativo com premissas explícitas;
6. plano de primeira onda e exclusões justificadas;
7. registro de lacunas e perguntas pendentes aos fornecedores.

**Regra:** amplitude de cobertura não significa construir todos os conectores. A Bortys precisa ser universal na capacidade de integração e seletiva na execução do portfólio.


## 30. Cross-Ecosystem Market Audit — Capability Validation & Delivery

This section operationalizes Blueprint section 37. The broad market audit identifies reusable capability patterns; it does not authorize building every module or connector. Work must be sequenced by validated customer demand, reuse, transaction criticality, compliance, delivery effort and support economics.

### 30.1 Audit completion and evidence classification

- [x] Map eight connected ecosystems: ERP/business management; CRM/marketing/customer service; vertical service operations/workforce; commerce/marketplaces; payments/finance/settlement; integration/automation; AI agents; public-sector/institutional interoperability.
- [x] Extend adjacent-domain coverage to education, construction, real estate, logistics, HR, healthcare and digital signatures.
- [x] Review official product/technical evidence for representative providers and identify transferable capabilities.
- [x] Record access boundaries for public APIs, partner APIs, government APIs, institutional credentials and regulated domains.
- [ ] Validate actual customer demand through interviews, pilot workflows and willingness-to-pay evidence.
- [ ] Complete endpoint-level capability matrices for selected integrations.
- [ ] Validate commercial terms, API quotas, pricing, legal roles and production access for each target account.

Evidence states must remain distinct: Discovered → Documented → Designed → Implemented → Tested → Certified/Homologated → Production. A category-level audit does not move any connector to Implemented.

### 30.2 P0 — Universal Service Execution

- [ ] Define canonical lifecycle for request, qualification, quote, revision, approval, booking, work order, assignment, resource reservation, execution, evidence, completion, invoice/payment and warranty.
- [ ] Support appointment, field-service, project-based and quote-first service models.
- [ ] Model teams, technicians, skills, equipment, rooms, vehicles, materials, travel buffers and capacity.
- [ ] Support change orders, customer approval, partial completion, rework, cancellation and no-show policies.
- [ ] Connect execution to customer history, costs, commissions, payment and follow-up.
- [ ] Validate with at least three materially different service scenarios before implementation is considered reusable.

**Gate:** no generic form-only implementation; lifecycle, invariants, resource concurrency, permissions, audit and recovery must be specified.

### 30.3 P0 — Financial lifecycle and settlement correctness

- [ ] Define provider-neutral payment/settlement state machine: order, charge, authorization, capture, confirmation, receipt, settlement, split, refund, chargeback and reconciliation.
- [ ] Implement durable webhook inbox, authentication, deduplication, idempotency, replay, unknown-field tolerance and reconciliation.
- [ ] Model recipient-level split allocation and settlement evidence.
- [ ] Separate Bortys commercial ledger from payment provider ledger and accounting ledger.
- [ ] Specify refund/chargeback effects on orders, entitlements, commissions and marketplace participants.
- [ ] Support partial and full refunds: several per transaction, cumulative limit, idempotency, provider reconciliation, financial history and audit (provider reconciliation depends on provider integration).
- [ ] **Required before any real financial operation:** allocate receipts explicitly to obligations (never by matching equal amounts); allocated value may exceed neither the receipt nor the open balance; keep the history of allocations, reversals and reconciliation; cover concurrency and duplication with tests.
- [x] Resolve what a closed unit left pending by reopening it only for resolution, without new sales or orders (ADR-0009).
- [x] A force-closed unit returns to operation only after an explicit, separate release by the Bortys owner (ADR-0009).
- [x] In a unit reopened for resolution, an approved quote that never originated a work order can be cancelled; approval and financial records are preserved (ADR-0009).
- [x] In a normal closing past its deadline, the account itself cancels an approved quote that never originated a work order, under the same restrictions (ADR-0009).
- [ ] Validate Asaas and Mercado Pago sandbox flows before production.
- [ ] Assess legal and operational role before Bortys offers marketplace payments, split or custody-like functionality.

**Gate:** no financial state may be inferred solely from request success; settlement and recipient payout must be evidenced.

### 30.4 P0 — Customer engagement, service and recovery

- [ ] Separate engagement campaigns, support tickets/conversations and sales/recovery workflows.
- [ ] Define shared customer context, consent, channel identity, contact preferences and suppression rules.
- [ ] Specify inbox, queues, assignment, SLA, escalation, human handoff and conversation/ticket linkage.
- [ ] Add abandoned quote, missed call, canceled booking, inactive customer, failed renewal and payment recovery use cases.
- [ ] Define AI evaluation: resolution, accuracy, escalation appropriateness, customer experience, conversion, latency and cost.
- [ ] Ensure outbound communication complies with channel policies, opt-in, templates and applicable privacy requirements.

**Gate:** automation must respect consent and customer state; AI actions require server-side authorization and auditable outcomes.

### 30.5 P1 — Subscription, entitlement, commission and benefits

- [ ] Consolidate subscription, package, prepaid balance, credit, voucher, gift card and benefit rights under a governed entitlement model.
- [ ] Define lifecycle, validity, renewal, consumption, pause, delinquency, cancellation, transferability and refund rules.
- [ ] Define commission rules with versioned formulas, split, assistant participation, discounts, cost basis and calculation memory.
- [ ] Define loyalty points, tiers, partner benefits, eligibility and redemption ledger.
- [ ] Validate across beauty/wellness, education, service providers and multi-unit networks.

**Gate:** separate commercial contract, payment status and right-to-consume; do not represent them as a single status field.

### 30.6 P1 — Workforce and operational profitability

- [ ] Define workforce availability, skill, assignment, shift, attendance evidence, absence, overtime reference and variable compensation.
- [ ] Integrate specialist HR/payroll systems rather than reproducing statutory payroll calculations prematurely.
- [ ] Define cost and profitability by service, work order, professional, team, customer and unit.
- [ ] Include labor, material, travel, commission, discounts, acquisition and overhead allocation with transparent calculation lineage.
- [ ] Test with field services, clinics/professional offices and multi-unit businesses.

**Gate:** calculations must disclose assumptions, source records, versioned rules and reconciliation differences.

### 30.7 P1 — Commerce and marketplace models

- [ ] Support direct checkout, reservation/booking and quote-request/negotiation as separate transaction patterns.
- [ ] Define seller onboarding, catalog ownership, availability, ranking, sponsored placement, dispute, cancellation, refund and attribution.
- [ ] Map Shopify, VTEX, WooCommerce and Mercado Livre operations, auth, webhooks, quotas and data rights.
- [ ] Separate product fulfillment/shipping from service execution and appointment capacity.
- [ ] Validate whether a marketplace category has sufficient local supply, demand density and transaction economics before expansion.

**Gate:** no marketplace launch without seller quality, dispute operations, consumer protection, payment responsibility and liquidity plan.

### 30.8 P1 — Integration portfolio validation

- [ ] Update Capability Matrix for Omie, Bling, Conta Azul, TOTVS, Senior, Asaas, Mercado Pago, RD Station, WhatsApp, Google Calendar, Microsoft Graph, Shopify, VTEX, WooCommerce, Mercado Livre, Correios and selected vertical platforms.
- [ ] Include endpoint-level CRUD, bulk, events, polling, CDC, scopes, rate limits, sandbox, commercial plan, data model, failure semantics and production approval.
- [ ] Assess Unified API coverage and provider-specific gaps; do not assume common models preserve all source capabilities.
- [ ] Assess local agents for legacy/on-prem systems, including credential isolation, outbound connectivity, update signing, revocation and audit.
- [ ] Keep RPA as a controlled temporary exception, not the preferred integration contract.
- [ ] Re-evaluate external runtime licenses and hosted-service restrictions before embedding.

**Gate:** build only connectors with validated demand and sustainable support economics.

### 30.9 P1 — Public-sector and regulated institutional readiness

- [ ] Create separate deployment and authorization patterns for public bodies, private suppliers and citizen-facing applications.
- [ ] Map Conecta gov.br, Compras.gov.br, Transferegov, SEI/Barramento, SIAFIC, NFS-e Nacional, RNDS and GOV.BR identity/signature access boundaries.
- [ ] Define tenant/institution segregation, named identities, segregation of duties, evidence retention, immutable audit, data lineage and formal approvals.
- [ ] Maintain environment-specific credentials and homologation evidence.
- [ ] Treat public datasets as read/analysis sources unless a separate authorization grants transactional operations.
- [ ] Validate each integration with the responsible institution and applicable legal/technical authority.

**Gate:** no production claim before formal authorization, homologation and institution-approved operating model.

### 30.10 P2 — Adjacent vertical presets and extensions

- [ ] Education: enrollment, class, schedule, contract, tuition, attendance, student/guardian communication and retention.
- [ ] Construction: project, worksite, procurement, contract, measurement, inventory, budget and post-sale.
- [ ] Real estate: property inventory, lead distribution, visits, proposals, contracts and rental lifecycle.
- [ ] Logistics: shipment, route, carrier, warehouse, tracking, proof of delivery and freight reconciliation.
- [ ] Healthcare: administrative continuity and integrations separated from clinical records and clinical decision-making.
- [ ] Build presets only after common primitives and at least one validated customer workflow exist.

### 30.11 Prioritization scorecard

Score each capability or connector from 1–5, with documented evidence:
- Customer pain and willingness to pay — 20%.
- Reuse across segments — 20%.
- Revenue/retention or measurable operational impact — 15%.
- Transaction criticality and strategic fit — 15%.
- Implementation and maintenance feasibility — 10%.
- Integration access, API maturity and vendor stability — 10%.
- Compliance/security risk (inverse score) — 10%.

A high total score is not sufficient if authorization, legal feasibility, data protection or unit economics fail. Any critical gate failure blocks production delivery.

### 30.12 Completion criteria

The cross-ecosystem audit is considered complete at the market/category level. The program is not complete for delivery until:
1. target customer workflows are validated;
2. selected capabilities have canonical contracts and lifecycle definitions;
3. integration candidates have endpoint-level matrices;
4. licensing, legal role, security and access have been validated;
5. implementation effort, support cost and expected value are estimated;
6. pilots demonstrate reliability and measurable customer outcomes;
7. the production gate and rollback plan are passed.

**Principle:** audit broadly, design reusable foundations, implement selectively, and certify only what has been tested in the real operating conditions of the customer.


## 31. Functional Superiority Program — End-to-End Validation

This program implements Blueprint section 38. It converts competitor workflows into Bortys acceptance contracts. The goal is not feature parity by checklist; it is validated end-to-end outcomes with reliable lifecycle, exception handling, customer experience and integration.

### 31.1 P0 — Service request-to-cash contract

- [ ] Specify canonical Request → Assessment → Quote/Revision → Approval → Job/Work Order → Visit(s) → Evidence → Completion → Invoice/Payment → Warranty/Follow-up.
- [ ] Support one job with multiple visits, recurring visits, date-only/anytime visits and unscheduled work.
- [ ] Define quote version pinning, approved scope, change order, partial completion, rework and return visit.
- [ ] Define resource constraints for skills, teams, equipment, rooms, vehicles, territories, working hours and buffers.
- [ ] Define customer-visible milestones and data exposure permissions.
- [ ] Define cost ledger inputs: labor, materials, travel, subcontractor, commission, discount and overhead.
- [ ] Build acceptance scenarios for a one-visit job, multi-visit project, recurring service, emergency callout and quote-first job.

**Gate:** no production-grade service execution claim until concurrency, assignment, scope change, field evidence, return visit and financial linkage pass tests.

### 31.2 P0 — Booking, capacity and waitlist

- [ ] Define appointment capacity separately from field-service scheduling while sharing resource primitives.
- [ ] Specify temporary hold, TTL, revalidation, atomic confirmation, idempotency and expiry.
- [ ] Model buffers, travel/transition, location, staff, room, equipment, skill, service duration and timezone.
- [ ] Define waitlist eligibility, priority, offer TTL, simultaneous vs sequential offers and conflict-safe acceptance.
- [ ] Define deposits, cancellation windows, no-show and fee disclosure/acceptance.
- [ ] Test DST/timezone transitions, recurring schedules, resource conflicts, retries and concurrent bookings.

**Gate:** zero double booking in concurrency tests; expired holds release capacity; waitlist cannot over-allocate.

### 31.3 P0 — Payment, split and settlement

- [ ] Define separate states for order, charge, authorization, capture, confirmation, receipt, settlement, recipient split, refund, chargeback and dispute.
- [ ] Build durable webhook inbox with signature validation, event-ID idempotency, replay and dead-letter handling.
- [ ] Store provider payload and normalized event; unknown event types must be retained and safely quarantined.
- [ ] Define recipient-level expected and settled amounts, provider fees, divergence, correction deadline and reconciliation.
- [ ] Map Asaas and Mercado Pago flows in sandbox, including duplicate/out-of-order events, partial refund, chargeback and split divergence.
- [ ] Define legal/operational model before Bortys assumes marketplace payment responsibilities.

**Gate:** no settlement state without provider evidence; reconciliation detects missing and mismatched transactions; duplicate events do not duplicate ledger entries.

### 31.4 P0 — Customer service and recovery

- [ ] Separate campaign, sales conversation, support conversation, ticket, service request and recovery opportunity.
- [ ] Define consent by person/channel/purpose, suppression, frequency cap and business-hour rules.
- [ ] Specify queue, skill routing, ownership, SLA, escalation, reopen and resolution codes.
- [ ] Implement test scenarios for abandoned quote, missed call, canceled booking, failed renewal, overdue invoice and inactive customer.
- [ ] Define AI test suites, action permissions, handoff, regression, quality reporting and budget controls.

**Gate:** recovery stops on opt-out, conversion or invalid state; ticket history and AI action audit remain complete.

### 31.5 P1 — Subscription, entitlement and commission

- [ ] Define separate subscription contract and one-time package sale.
- [ ] Model entitlements, validity, limits, unlimited consumption, eligible items/units/locations and delinquency policy.
- [ ] Specify atomic consumption, reversal/compensation and multiple concurrent entitlements.
- [ ] Implement versioned commission strategies: per service, team split, assistant share, points pool, bonus and adjustment.
- [ ] Produce immutable period-close statements with calculation memory and export.
- [ ] Test cancellation with remaining consumption, overdue subscription, benefit exhaustion, failed service and retroactive correction.

**Gate:** historical commissions do not change when future rules change; every consumption and payout is traceable.

### 31.6 P1 — Commerce and marketplace

- [ ] Support direct purchase, capacity-backed reservation and quote/lead negotiation as distinct flows.
- [ ] Define seller onboarding, offer ownership, inventory/availability authority, ranking, sponsored placement, disputes and refund responsibilities.
- [ ] Validate VTEX OMS, Shopify, WooCommerce and Mercado Livre event flows and synchronization semantics.
- [ ] Define order reconciliation, fulfillment vs service execution, marketplace commission and attribution.
- [ ] Validate local supply/demand density before marketplace rollout by category/region.

**Gate:** no public marketplace expansion without seller quality, consumer protection, dispute operations and transaction economics.

### 31.7 P1 — Workforce and vertical extensions

- [ ] Define workforce availability, skills, assignment, attendance evidence, leave and variable pay inputs.
- [ ] Integrate specialist payroll and HR providers; do not assume Bortys calculates statutory payroll.
- [ ] Test multi-unit service, field team and professional-office scenarios.
- [ ] Define extension contracts for education, construction, real estate, logistics and healthcare administration.
- [ ] Preserve regulated domain semantics and separate clinical/financial/public-sector authority.

### 31.8 P1 — AI agent lifecycle and governance

- [ ] Define Draft → Configured → Tested → Approved → Published → Monitored → Suspended/Retired lifecycle.
- [ ] Version model, prompt, knowledge, tools, policies, audience, channels and evaluation suite.
- [ ] Separate conversational access from transactional tool permission.
- [ ] Add test sets for accuracy, groundedness, permissions, unsafe actions, tool failures, cost and latency.
- [ ] Implement staged rollout, monitoring, rollback, inventory, owner, data classification and budget.
- [ ] Measure resolution, assisted resolution, deflection, escalation, customer experience, task completion and cost per outcome.

**Gate:** no enterprise-critical agent action without server-side authorization, audit, regression evaluation, budget and rollback.

### 31.9 Competitive proof and benchmark scorecard

For every target workflow, compare Bortys with at least two relevant products using the same scenario and evidence:
- Completion rate and time to complete.
- Number of manual handoffs and duplicate data entry.
- Error, retry and reconciliation rate.
- Customer effort and number of required steps.
- Operator effort and exception recovery time.
- Permission/audit completeness.
- Integration coverage and freshness.
- Total operating cost and support burden.

Scores must be based on test evidence or clearly labeled as specification-level assessment. Do not claim market superiority from a feature inventory.

### 31.10 Exit criteria

- [ ] Acceptance scenarios implemented and automated.
- [ ] Role/tenant/security tests passed.
- [ ] Failure and recovery tests passed.
- [ ] Usability tests with real operators and customers passed.
- [ ] Integration sandbox/production authorization validated.
- [ ] Performance and concurrency thresholds passed.
- [ ] Unit economics and support model approved.
- [ ] Documentation, support, monitoring and rollback ready.

**Principle:** design from the complete customer and operator journey; release only after the complete journey is tested, not when an individual screen is finished.


## 32. Relevance-Based Delivery Priorities — Build the Shared Advantage First

### 32.1 P0 — Prove one complete business lifecycle

- [ ] Select one initial service-business workflow with a real pilot customer; do not select a vertical solely because its competitor list is large.
- [ ] Deliver request/lead → quote → approval → booking/job → assignment → execution evidence → completion → invoice/payment status → follow-up.
- [ ] Support one customer-facing secure web journey for quote approval, status, documents/evidence and payment handoff.
- [ ] Define source of truth per entity/field and action; support primary, connected and hybrid customer deployments.
- [ ] Validate tenant isolation, role/action authorization, audit, idempotency, retries, outbox/inbox and recovery paths.
- [ ] Establish baseline metrics with the pilot before claiming productivity or conversion gains.

**Gate:** one real operator and customer can complete the full journey without spreadsheet/manual duplication for the agreed scope; failures are recoverable and auditable.

### 32.2 P0 — Shared platform contracts

- [x] Freeze minimum contracts for identity/relationships, customer, catalog/offer, request, quote, booking/capacity, job/work item, payment reference, conversation/ticket and external-system link.
- [x] Specify versioned process/policy configuration, permission evaluation, event contracts and source-of-truth registry.
- [ ] Implement the smallest reliable integration runtime: credentials vault, connector health, webhook inbox, polling checkpoint, idempotency, retry and reconciliation queue. _(movido para a Onda 2)_
- [ ] Ensure the customer channel works in mobile browser/PWA with secure expiring links. _(movido para a Onda 3)_
- [x] Define audit and observability fields consistently across UI, API, automation and AI actions.

**Gate:** contract tests, tenant-boundary tests, authorization tests, concurrency tests and failure/replay tests pass before broad module expansion.

### 32.3 P1 — Expand only where the first lifecycle proves reuse

- [ ] Add subscription/package entitlements and commission calculation when pilot economics or a second segment requires them.
- [ ] Add workforce skill/availability, multi-visit scheduling, field evidence and operational costing where execution complexity warrants it.
- [ ] Add customer recovery, SLA/ticket depth and AI-assisted resolution after consent, routing and quality measurement exist.
- [ ] Add direct commerce, marketplace lead distribution and seller governance only after supply, demand, dispute handling and payment responsibilities are validated.
- [ ] Add advanced financial reconciliation and provider-specific split flows when Bortys assumes the corresponding operational role.
- [ ] Add agent evaluation, staged release and rollback before enabling agents to execute consequential production actions.

**Gate:** each expansion must reuse shared contracts, have a named customer/problem, measurable benefit, support owner and sustainable unit economics.

### 32.4 P2 — Partner, preset or defer

- [ ] Prefer connectors for statutory accounting/tax, payroll, banking, government identity/signature, clinical records and mature vertical ERP systems.
- [ ] Defer deep fleet routing, truck replenishment, full WMS/MES/PMS, full LMS/SIS, full recruiting, advanced ad-tech and broad marketing automation until a paying segment requires them.
- [ ] Package vertical-specific semantics as governed extensions/presets, not forks of the universal core.
- [ ] Public-sector adapters require institution sponsorship, formal authorization, homologation, retention and procurement/security approval.

**Gate:** no specialist domain is represented as production-ready based only on a generic schema, mock screen or connector existence.

### 32.5 Feature admission scorecard

Score each proposal 1–5 on: cross-segment reuse (20%), customer pain/frequency (20%), revenue or retention impact (20%), strategic differentiation (15%), implementation and support affordability (15%), and risk/compliance manageability (10%). A high weighted score does not override a failed security, legal, source-of-truth or operational feasibility gate.

- 4.0–5.0: candidate for core/P0-P1, subject to gates.
- 3.0–3.9: optional module, preset or connector; validate demand.
- Below 3.0: defer or reject unless required by a signed strategic contract.

### 32.6 Required evidence before claiming superiority

- [ ] Baseline and post-deployment measurements from real workflows.
- [ ] Completion time, conversion, manual touches, error/rework and customer effort.
- [ ] Integration freshness, reconciliation accuracy and recovery time.
- [ ] Security/permission test results and audit completeness.
- [ ] Support burden, gross margin and cost per successful outcome.
- [ ] Comparison against at least two relevant alternatives using the same scenario.

**Operating rule:** do not expand the product surface faster than the team can implement, support, secure and measure it. The next release should deepen the first complete lifecycle before adding unrelated modules.
## 33. Modular Operations, Adaptive Onboarding & Agent Network

**Objective:** prove that existing Bortys foundations can support installable universal modules, rapid data onboarding and coordinated agents without parallel infrastructure or premature vertical forks.

### 33.1 P0 — Shared module contracts and commercial entitlements

- [ ] Define Module Manifest, module ID/version/compatibility, dependencies, capabilities and lifecycle.
- [ ] Define Module Catalog, activation, trial, suspension, deactivation, reactivation and archival states.
- [ ] Connect Subscription & Entitlement Engine to tenant plans, bundles, add-ons, quotas and user permissions.
- [ ] Prevent double charging for Core, Assistant, integrations, storage and shared capabilities already included in a plan.
- [ ] Define module data ownership, export, retention, migration and deactivation behavior.
- [ ] Define UI extension/navigation/dashboard contribution contracts.
- [ ] Create module compatibility, security, migration and contract-test gates.

**Gate:** activate and deactivate a sample module for multiple tenants without cross-tenant leakage, lost history, entitlement drift or unauthorized access.

### 33.2 P0 — Adaptive Data Onboarding and first-value pipeline

- [ ] Define acquisition adapters for CSV, XLSX, XML, JSON, API, database and Local Connector Agent.
- [ ] Build schema profiling, entity classification, duplicate detection, data-quality checks and provenance.
- [ ] Create mapping proposals with confidence, sample preview and human approval for ambiguous or sensitive mappings.
- [ ] Define source-of-truth policies per entity, field and operation.
- [ ] Reconcile record counts, totals, identifiers and import batches before activation.
- [ ] Generate first operational baseline, anomaly list and opportunity report from validated data.
- [ ] Expose freshness, mapping coverage, unresolved issues and last successful sync.
- [ ] Test simple clean-file onboarding for first useful insights within minutes; separately measure complex and poor-quality cases.

**Gate:** no silent data loss, fabricated values, unauthorized write-back or activation of low-confidence critical mappings. Record time-to-first-profile and time-to-first-useful-insight.

### 33.3 P0 — Event Fabric and module-to-module contracts

- [ ] Define event envelope: ID, type, version, source, tenant, subject, timestamps, correlation, causation, actor, schema and provenance.
- [ ] Separate commands from committed domain events.
- [ ] Implement transactional outbox and durable consumer inbox.
- [ ] Require idempotent handlers and deduplication for all inventory, finance, entitlement and booking mutations.
- [ ] Define per-entity ordering/version checks; do not assume global event order.
- [ ] Add bounded retries, jitter, dead-letter/quarantine, replay, backpressure and consumer isolation.
- [ ] Add schema compatibility, deprecation and contract tests.
- [ ] Add reconciliation between internal event-derived state and authoritative external systems.

**Gate:** inject duplicate, delayed, out-of-order and failed events; prove no duplicate financial or stock effect and demonstrate safe replay/reconciliation.

### 33.4 P0 — First complete module chain: Sales + Inventory + Finance + Procurement

- [ ] Build a pharmacy-style pilot scenario without hard-coding pharmacy semantics into the universal core.
- [ ] Model product, SKU, lot, expiry, location, available/reserved/quarantined quantity and movement ledger.
- [ ] Validate availability and reserve stock before order confirmation where the business policy requires it.
- [ ] Commit sale and stock reservation under a defined transaction boundary; use durable orchestration and compensation across separate domains.
- [ ] Publish SaleConfirmed, InventoryReserved, StockMovementPosted and PaymentStateChanged as distinct facts.
- [ ] Keep charge, payment confirmation, receipt/available balance and settlement as distinct financial states.
- [ ] Trigger analytics from committed events and preserve metric lineage.
- [ ] Generate reorder recommendation from minimum stock, demand, lead time, supplier and budget context.
- [ ] Require approval before purchase order submission or other binding external commitment.
- [ ] Test cancellation, return, refund, damaged goods, stock adjustment, partial fulfillment, duplicate webhook and external ERP outage.

**Gate:** demonstrate one sale through inventory, finance and analytics with a complete audit trail; demonstrate replenishment recommendation and approved purchase flow; no double decrement or false settlement.

### 33.5 P1 — Agent runtime and cross-module coordination

- [ ] Define agent inventory, owner, purpose, audience, version, model, prompt, knowledge, tools, scopes, budget and evaluation suite.
- [ ] Implement typed tool contracts and server-side action authorization.
- [ ] Bind agents to module events and durable workflows rather than direct database access.
- [ ] Add approval and human handoff for payments, procurement, payroll changes, destructive adjustments, contract execution and external write-back.
- [ ] Implement agent test sets, regression evaluations, staged release, monitoring, suspension and rollback.
- [ ] Add cross-cutting Anomaly, Opportunity and Obligation/Compliance monitoring agents.
- [ ] Measure task completion, factual/tool accuracy, handoff, latency, cost and downstream outcome.
- [ ] Ensure AI provider outage does not stop deterministic core operations.

**Gate:** agent may recommend and prepare actions; only authorized deterministic services execute accepted operations. Demonstrate auditability and rollback.

### 33.6 P1 — Expand universal module catalog

- [ ] Finance operations.
- [ ] HR/People operations and specialist payroll integration.
- [ ] Sales and commercial lifecycle.
- [ ] Procurement and supplier management.
- [ ] Assets/property and maintenance.
- [ ] Teams/workforce and skills.
- [ ] Materials/consumables and job costing.
- [ ] Contracts and obligations.
- [ ] Analytics and Performance.
- [ ] Customer Service, Logistics and Quality presets/extensions where demand validates them.
- [ ] Define shared primitives and domain-specific invariants for each module.
- [ ] Validate native, connected and hybrid modes for each candidate module.

**Gate:** add modules only when lifecycle, data authority, permissions, events, metrics, integration boundaries, support and unit economics are defined.

### 33.7 P1 — Operational intelligence and performance

- [ ] Create metric registry with formula, owner, unit, scope, time window, freshness and source lineage.
- [ ] Build cross-module dashboards and role-specific scorecards.
- [ ] Detect stockout risk, expiry exposure, dead stock, margin leakage, overdue receivables, supplier delays, capacity bottlenecks and contract renewal exposure.
- [ ] Attach evidence, assumptions, confidence and expected impact to each recommendation.
- [ ] Add human review and fairness/privacy controls for employee performance indicators.
- [ ] Track recommendation acceptance, action completion and measured outcome.

**Gate:** every production metric is reproducible from governed data and every recommendation is traceable to source evidence.

### 33.8 P1 — Performance, resilience and cost qualification

- [ ] Define workload profiles by tenant size, module count, event volume, integration type and agent usage.
- [ ] Benchmark API/command p50/p95/p99, event lag, consumer throughput, import throughput and reconciliation duration.
- [ ] Load-test burst sales, concurrent stock reservations, bulk imports, event replay and connector outages.
- [ ] Test tenant noisy-neighbor isolation, backpressure and priority queues.
- [ ] Attribute compute, storage, events, connector operations and AI costs by tenant/module/outcome.
- [ ] Establish SLOs only after baseline and pilot evidence; do not publish unsupported universal latency or uptime claims.
- [ ] Test provider/model outage, module consumer failure, schema migration and rollback.

**Gate:** agreed workload profile meets measured SLOs and gross-margin targets with no cross-tenant leakage or unrecoverable business effects.

### 33.9 P2 — Certified partner module ecosystem

- [ ] Publish SDK only after internal module contracts stabilize.
- [ ] Create sandbox, test fixtures, signing, permission review and compatibility certification.
- [ ] Define partner identity, ownership, support, billing, revenue share, security review and deprecation rules.
- [ ] Require tenant consent and least-privilege scopes for third-party modules.
- [ ] Establish module review, version pinning, rollback and incident response.

**Gate:** no public partner marketplace before certification, isolation, support and commercial governance are operational.

### 33.10 Cross-cutting acceptance scorecard

For every module/agent release, capture:
- Functional correctness and lifecycle coverage.
- Cross-module event correctness, deduplication and reconciliation.
- Data quality, provenance and authority clarity.
- Permission, tenant isolation and audit tests.
- Latency, throughput, freshness and failure recovery.
- Time-to-onboard and time-to-first-useful-insight.
- Agent quality, human handoff and cost per successful outcome.
- Customer adoption, retention, support burden and gross margin.

**Delivery principle:** reuse existing foundations first. The first objective is not to ship a large catalog; it is to prove one complete, reliable, measurable cross-module operation and then expand by reusing the same contracts.

**Status:** roadmap defined. No item in this section is considered implemented until code, automated tests, pilot evidence and operational measurements exist.

## 34. Independent Business Channels & Marketplace Network Growth

**Objective:** ensure every Bortys customer can use the platform as its own commercial and relationship infrastructure, while making participation in the shared Marketplace an optional additional distribution channel.

### 34.1 P0 — Define channel and data contracts

- [ ] Define channel taxonomy: business-owned website/storefront, direct links/QR, Customer Channel, external channels, referrals/campaigns and Bortys Marketplace.
- [ ] Add channel/source identifiers and attribution contracts to the customer lifecycle: discovery, click, contact, quote, booking/order, completion, payment state and repeat activity.
- [ ] Define publication permissions and data projections for business profile, catalog, offers, price, schedule, inventory and availability.
- [ ] Define business ownership and control of customer relationships, customer data export, consent, communication preferences and purpose limitation.
- [ ] Ensure Marketplace participation is not required to activate or use Business Web Engine, Customer Channel or Bortys Modules.
- [ ] Define channel-specific offer, pricing, eligibility, capacity and campaign rules without duplicating the operational source of truth.

**Gate:** a business can operate a complete direct customer journey without Marketplace listing; public and Marketplace views expose only authorized information and reflect source freshness.

### 34.2 P1 — Deliver business-owned distribution

- [ ] Provide branded business pages/storefront and supported custom-domain configuration.
- [ ] Publish indexable product/service/location pages with controlled metadata and publication lifecycle.
- [ ] Generate shareable links and QR codes for profiles, services, quote requests, bookings and orders.
- [ ] Connect direct customer journeys to Customer Channel, customer relationships and operational records.
- [ ] Provide campaign controls, consent-aware audience selection and source attribution.
- [ ] Support business-controlled publication, channel enablement, customer communication and data export.
- [ ] Measure direct-channel conversion, repeat activity, customer effort and cost by channel.

**Gate:** direct traffic can complete the relevant contact/quote/booking/order journey, with reliable attribution and no duplicate customer or operational records.

### 34.3 P1 — Connect optional Marketplace distribution

- [ ] Allow businesses to publish selected profiles, catalog items, offers and availability to Marketplace.
- [ ] Reuse authorized operational data and clearly display freshness or unavailable states.
- [ ] Support Marketplace discovery, contact, quote, booking and order flows according to category.
- [ ] Distinguish organic ranking from clearly labeled sponsored placements.
- [ ] Attribute Marketplace-originated leads and transactions separately from direct, external, referral and campaign sources.
- [ ] Ensure a business can pause or withdraw Marketplace publication without disabling its own site, links, customer channel or modules.
- [ ] Provide seller controls for content, offers, service areas, availability, response expectations and dispute handling.

**Gate:** Marketplace listing changes do not corrupt the business's own channel; source attribution is testable; sponsored placement does not masquerade as organic relevance.

### 34.4 P1 — Validate network liquidity by region and category

- [ ] Establish supply coverage and actual availability by geography, category, service and time.
- [ ] Measure search success, no-result rate, search-to-contact, response time and search-to-book/order.
- [ ] Measure completion, cancellations, no-shows, disputes, repeat use and cohort retention.
- [ ] Attribute incremental customers and revenue to Marketplace rather than counting all business transactions as Marketplace growth.
- [ ] Seed initial supply through Bortys SaaS customers and demand through their own customer channels, shareable links and QR codes.
- [ ] Expand regional/category coverage only when trust, service quality, liquidity and unit economics pass defined gates.
- [ ] Track acquisition, support and contribution costs separately for direct-channel and Marketplace value.

**Gate:** each launch region/category demonstrates sufficient relevant supply, consumer demand, fulfillment quality and sustainable contribution economics; registrations alone do not qualify.

### 34.5 Commercial packaging and governance

- [ ] Separate platform/module entitlements from optional storefront, domain, campaign, advanced analytics and Marketplace distribution features.
- [ ] Avoid double-charging shared Core, catalog, identity, Customer Channel or operational capabilities.
- [ ] Validate lead/transaction fees only where measurable incremental value and legal/payment responsibilities are defined.
- [ ] Preserve business data export, channel portability and non-exclusive participation.
- [ ] Define privacy, consent, sponsored ranking, review authenticity, complaints, fraud and dispute controls.

**Priority boundary:** P0 contracts and permissions precede broad rollout. P1 direct-channel and Marketplace capabilities are delivered in slices, validated with real businesses. Do not launch a broad national Marketplace before local/category liquidity and transaction economics are demonstrated.

**Status:** roadmap specified; no implementation or market validation is implied by this section.


## 35. Bortys Start & Guide — Low-Friction Onboarding, Progressive Activation and White-Label Governance

**Objective:** make Bortys easy to contract, receive, configure, integrate and operate, while maintaining security, data integrity and commercial clarity. Deliver one coherent onboarding experience and persistent product guidance rather than a collection of disconnected tutorials and implementation checklists.

### 35.1 P0 — Product journey and acceptance contract

- [ ] Define the contract-to-first-value journey: contract, organization creation, automatic provisioning, business configuration, team preparation, services/processes, data connection/import, review and activation.
- [ ] Implement the customer-facing six-stage progress model: Create your organization; Configure your business; Prepare your team; Configure your services and processes; Connect or import your data; Activate your operation.
- [ ] Persist progress and allow pause, resume and authorized delegation.
- [ ] Classify tasks as required, recommended, optional or not applicable; explain dependencies and consequences.
- [ ] Do not require external integration, full historical migration, local-agent installation or completion of optional setup before native eligible modules can be used.
- [ ] Reuse Tenant/Organization, Module Catalog and Entitlements, Business Identity, Process Studio, Integration Setup Assistant, Adaptive Data Onboarding, Integration Fabric, permissions and audit.
- [ ] Avoid a parallel provisioning, connector, mapping, workflow or knowledge engine.

**Gate:** a new business can contract, receive its tenant workspace, configure a minimum viable operation and complete one real workflow without mandatory human implementation assistance or an external integration, within the scope of the purchased modules.

### 35.2 P0 — Automated provisioning and progressive activation

- [ ] Provision tenant workspace, initial administrator membership, baseline security, module entitlements and audit context automatically.
- [ ] Reuse checkout/account data; ask only for missing information.
- [ ] Apply editable segment presets and role templates without inventing business records or granting excessive permissions.
- [ ] Build module/capability readiness checks and show prerequisites, unresolved issues and consequences.
- [ ] Allow a ready module to activate while unrelated onboarding tasks remain incomplete.
- [ ] Keep setup tasks resumable and make optional/inapplicable tasks non-blocking.
- [ ] Record activation, deferral, approval and rollback events.
- [ ] Test provisioning idempotency, retries, partial failure recovery, duplicate checkout/webhook events and tenant isolation.

**Gate:** repeated provisioning requests do not create duplicate tenants, memberships, entitlements or charges; a module cannot activate with missing critical dependencies or permissions.

### 35.3 P0 — Adaptive onboarding and installation routes

- [ ] Implement native-start path with no external dependency.
- [ ] Connect supported SaaS through official API/OAuth and explicit scopes.
- [ ] Support webhooks/events, CDC where safe and available, incremental polling and structured file import according to source capability.
- [ ] Reuse Adaptive Data Onboarding for profiling, classification, mapping confidence, preview, approval, provenance and reconciliation.
- [ ] Support connected and hybrid authority by entity, field and operation.
- [ ] Explain compatibility, unsupported features, vendor restrictions and expected customer involvement before setup.
- [ ] Do not claim universal or instant integration; route unsupported or complex cases to specialist onboarding.
- [ ] Keep native modules operational when an unrelated external connector is unavailable.

**Gate:** test at least one representative path for each supported method; demonstrate accurate readiness, authorization, reconciliation and failure recovery. Publish compatibility only for tested versions and capabilities.

### 35.4 P0/P1 — Bortys Local Agent guided installation

- [ ] P0: define signed installer, supported operating systems/runtimes, secure device pairing, outbound-only encrypted connection, least privilege, tenant binding and revocation.
- [ ] P0: create diagnostic checks for connectivity, credentials, permissions, source compatibility and synchronization.
- [ ] P1: deliver guided installation and update experience with version/health visibility, last successful sync, pending work, actionable errors and safe rollback.
- [ ] P1: test credential rotation, agent compromise response, uninstall, revocation, intermittent connectivity and recovery.
- [ ] Require the agent only for integrations that genuinely need local network or legacy access.

**Gate:** the agent cannot become an unrestricted inbound bridge; revocation stops further access; native modules remain usable during agent outage.

### 35.5 P0 — Bortys Guide foundation

- [ ] Define Guide as persistent product capability distinct from the time-bounded Start onboarding orchestrator.
- [ ] Build role-aware contextual help for administrators, managers, professionals/employees and relevant consumer-facing journeys.
- [ ] Create versioned, searchable product knowledge tied to actual released features and UI versions.
- [ ] Deliver contextual walkthroughs, task instructions, empty-state guidance and help entry points.
- [ ] Ground responses in tenant plan, entitlements, module availability, user role, permissions and actual system state.
- [ ] Add feedback, unresolved-question capture and escalation to human support.
- [ ] Ensure tutorials are skippable and never gate ordinary product access.

**Gate:** guidance accurately reflects the user's actual permissions and product version; unsupported features are not presented as available; users can complete key tasks without leaving the relevant workflow.

### 35.6 P1 — Recommendations and assisted execution

- [ ] Recommend relevant next steps based on incomplete configuration, module adoption, connector health and observed operational friction.
- [ ] Identify underused contracted capabilities without pressuring users to buy add-ons.
- [ ] Prepare configuration actions through existing module APIs and deterministic services.
- [ ] Require explicit confirmation for consequential changes, external write-back, destructive actions, sensitive data and permission changes.
- [ ] Record actor, recommendation, evidence, approval, action result and rollback reference.
- [ ] Evaluate recommendation precision, task completion, user effort, false positives and support deflection.

**Gate:** every executed action is server-authorized and auditable; Guide does not bypass module invariants or act as a direct database writer.

### 35.7 P0 — White-label and attribution entitlements

- [ ] Define plan entitlements for Standard attribution (“Tecnologia Bortys” / “Powered by Bortys”), Advanced configurable attribution and Enterprise contractual removal on agreed surfaces.
- [ ] Inventory attribution surfaces: business pages, portals, login, footer, email, notifications, PWA/mobile and custom domains.
- [ ] Make attribution placement and visibility configuration explicit, versioned and tenant-scoped.
- [ ] Preserve mandatory legal, security, privacy, processor/controller, payment and contractual disclosures regardless of visual white-label setting.
- [ ] Separate customer brand/content/data rights from Bortys software, trademark and intellectual-property rights in product terms and contracts.
- [ ] Use accurate copyright notices: customer notice for customer-owned content/brand and separate Bortys technology identification where applicable.
- [ ] Validate white-label behavior across themes, domains, templates, transactional messages and support workflows.

**Gate:** no tenant can exceed its contractual entitlement; removing visible branding does not remove required disclosures or alter IP/data ownership; customer content is never incorrectly attributed to Bortys.

### 35.8 P1 — Adoption analytics and continuous improvement

- [ ] Measure tenant provisioning time, setup completion, abandonment by stage and time to first useful operational outcome.
- [ ] Measure percentage of onboarding completed without human assistance and support hours per new tenant.
- [ ] Track connection success, mapping review, reconciliation errors, Local Agent installation and recovery.
- [ ] Track module activation/adoption, Guide task completion, escalation, repeated confusion and cohort retention.
- [ ] Segment results by business size, activity, role, deployment mode and integration complexity.
- [ ] Use observed friction to simplify product flows and improve presets, documentation and connector coverage.

**Gate:** publish no onboarding-speed, ease-of-use, support-reduction or integration-coverage claim without reproducible measurements from real customer cohorts.

### 35.9 Delivery sequence and scope discipline

- **P0 foundation:** journey/state model, automatic tenant provisioning, six-stage adaptive checklist, native-first activation, resumability, readiness and reuse of existing onboarding/integration contracts.
- **P0 Guide:** contextual documentation, role-aware help, version alignment and support escalation.
- **P0 security/commercial:** permission gates, audit, local-agent trust model and white-label entitlement/contract rules.
- **P1 experience:** guided local installation, richer interactive walkthroughs, recommendations and approved assisted execution.
- **P1 optimization:** cohort analytics, friction reduction, segment presets and measurable support deflection.

Do not build a separate AI agent, workflow engine, integration engine or duplicate knowledge platform solely for Start/Guide. Use the existing Bortys Assistant/AI Gateway where conversational interpretation is useful, while all consequential operations remain in deterministic, permission-checked services.

**Status:** roadmap and acceptance gates specified. Implementation, customer usability, integration coverage, support reduction and time-to-value remain unproven until tested with real businesses.


## 36. Global Experience System — Themes, Internationalization & Public-Sector White Label

**Objective:** deliver a consistent universal interface while supporting user preferences, tenant branding and institutional presentation across private and public-sector deployments.

### 36.1 P0 — Design-system and interface contracts

- [ ] Inventory the shared interface surfaces: consumer/user experience, business workspace, employee workspace, Business Admin Panel, public pages and internal Bortys administration.
- [ ] Define shared design tokens, component contracts, responsive behavior, accessibility states and navigation principles.
- [ ] Separate shared information architecture and functional behavior from tenant-specific presentation.
- [ ] Preserve role/permission-based workspace differences without creating customer-specific product forks.
- [ ] Establish visual regression and accessibility test coverage for the shared component library.

**Gate:** the same capability has consistent behavior across tenants and sectors; branding configuration cannot change authorization, navigation contracts or security boundaries.

### 36.2 P0 — Light/dark/system themes

- [ ] Implement Light, Dark and System modes.
- [ ] Persist theme preference per user and synchronize across authenticated devices.
- [ ] Define semantic tokens for text, surfaces, borders, status, charts, forms, overlays and focus states.
- [ ] Validate contrast and accessibility independently of tenant brand colors.
- [ ] Ensure white-label palettes use constrained, validated tokens rather than arbitrary CSS or scripts.
- [ ] Test all major surfaces, responsive breakpoints and loading/error/empty states in both themes.

**Gate:** no critical workflow, chart, notification or validation state becomes unreadable or ambiguous in either theme.

### 36.3 P0 — Portuguese/English internationalization foundation

- [ ] Externalize all interface strings, validation, notifications, emails, help and system-generated content.
- [ ] Launch initial interface locales pt-BR and en.
- [ ] Store language preference per user; allow organization defaults/recommendations without silently overriding user preference.
- [ ] Separate language from timezone, currency, country, legal jurisdiction, tax rules and data residency.
- [ ] Implement locale-aware date, time, number, pluralization and currency formatting.
- [ ] Preserve timezone context for appointments and operational events.
- [ ] Ground Bortys Assistant and Guide responses in the selected language and actual product state.
- [ ] Establish translation review for legal, financial, public-sector and safety-sensitive content.

**Gate:** no critical interface text is hard-coded; both locales pass functional, layout and terminology review across core journeys.

### 36.4 P1 — Tenant white-label and institutional profiles

- [ ] Extend Business Identity with validated logo, color, typography, terminology, domain and approved template settings.
- [ ] Provide preview, versioning, publication approval and rollback.
- [ ] Apply brand settings to entitled business workspace and customer-facing surfaces without changing shared functionality.
- [ ] Define public-sector identity profiles at authority, department, unit and service levels where governance permits.
- [ ] Support institutional profiles for UBS, UPA, public clinics, outpatient services and hospitals.
- [ ] Define approval for official marks, public notices, emergency communications and authoritative institutional language.
- [ ] Validate accessibility, mobile/low-bandwidth use and assistive technology compatibility.
- [ ] Preserve mandatory legal, privacy, security and technology disclosures.

**Gate:** a public or private tenant can apply its approved identity without a product fork; official branding cannot imply an endorsement or integration that has not been authorized and verified.

### 36.5 P1 — Localization and experience quality

- [ ] Add locale completeness, translation quality, layout overflow and user-reported terminology metrics.
- [ ] Test screen readers, keyboard navigation, contrast, text expansion and reduced motion.
- [ ] Test tenant asset isolation, brand rollback and cross-device preference persistence.
- [ ] Add further locales only with translation ownership, support and legal review.

**Delivery boundary:** theme, language and white-label are independent dimensions. Do not let tenant branding override per-user theme/language preferences or alter operational/legal settings. Public-sector visual profiles do not constitute system interoperability; each connector requires separate authorization and technical homologation.

**Status:** architecture and roadmap specified. UI implementation, localization, accessibility qualification and public-sector profile validation remain pending.

## 37. Bortys Platform Control Center & Central Policy Governance

**Objective:** build the internal command environment and policy enforcement foundation required to operate a multi-tenant SaaS safely, commercially and at scale, while preserving strict separation from customer administration.

### 37.1 P0 — Administration boundaries and security model

- [ ] Define Bortys Platform Control Center as internal-only and Business Admin Panel as tenant-scoped.
- [ ] Separate internal identity domain/roles from tenant memberships and permissions.
- [ ] Define privileged roles and distinct view/configure/approve/execute permissions.
- [ ] Require MFA, session controls, audit events and least privilege for internal operators.
- [ ] Add negative tests proving tenant administrators cannot access global controls or other tenants.
- [ ] Define purpose-bound, time-limited support access to tenant context.

**Gate:** no tenant privilege can escalate into platform administration; every internal access to tenant data has a legitimate scope and audit trail.

### 37.2 P0 — Control Center foundation

- [ ] Build tenant/organization lifecycle and health view.
- [ ] Build internal user/access administration and privileged-access review.
- [ ] Expose module catalog, release/homologation state, entitlements and feature-flag status.
- [ ] Integrate platform health, incident and service observability.
- [ ] Add append-only administrative audit search and correlation.
- [ ] Reuse existing identity, tenant, entitlement, module, billing and observability services; do not create parallel sources of truth.

**Gate:** operators can diagnose and administer supported platform states through authorized services without unrestricted production database editing.

### 37.3 P0 — Central Policy & Configuration Engine

- [ ] Define typed, versioned policy schemas and deterministic precedence.
- [ ] Support global, jurisdiction, plan, module, segment, deployment-mode and tenant-exception scopes.
- [ ] Record owner, reason, approval, effective dates, prior version and change outcome.
- [ ] Expose effective policy and provenance to enforcement services.
- [ ] Keep security, tenant isolation, financial integrity and legal invariants outside tenant-overridable configuration.
- [ ] Test conflicting rules, expiry, rollback, cache invalidation and concurrent updates.

**Gate:** policy resolution is deterministic, explainable, testable and enforced server-side; configuration cannot execute arbitrary code or bypass invariant checks.

### 37.4 P0/P1 — Feature, module and agent lifecycle

- [ ] Define separate implementation, test, security-review, homologation, commercial-release, entitlement, tenant-activation and operational-health states.
- [ ] Implement internal-only and allowlisted release controls.
- [ ] Add plan/tenant targeting, staged rollout, canary, health gates, kill switch and rollback.
- [ ] Enforce entitlement and usage limits in backend services.
- [ ] Prevent registry presence or feature flags from being interpreted as proof of production readiness.

**Gate:** only homologated and commercially released capabilities can be enabled for eligible tenants; emergency suspension does not disable unrelated services.

### 37.5 P1 — Commercial and monetization administration

- [ ] Manage versioned plans, prices, add-ons, quotas, credits, discounts and Enterprise contract terms.
- [ ] Define effective dates, grandfathering, customer notice and acceptance rules.
- [ ] Preserve active contract terms unless a valid contractual/legal process authorizes change.
- [ ] Reconcile billing, subscription, usage ledger, payment provider and entitlements.
- [ ] Implement refund/dispute review, approval, provider execution and reconciliation.
- [ ] Require dual control for sensitive financial adjustments and high-value refunds.

**Gate:** no silent retroactive price/entitlement change; every adjustment is attributable, approved and reconciled to the payment/billing source.

### 37.6 P1 — Support, complaints, communications and incident operations

- [ ] Implement complaint/report intake, classification, assignment, evidence, investigation, decision, appeal and closure.
- [ ] Implement support tickets, SLA, escalation and authorized tenant context.
- [ ] Target announcements by global scope, segment, plan, tenant, role or incident.
- [ ] Version terms/policies, approvals, effective dates and acceptance evidence.
- [ ] Correlate incidents with affected tenants/modules/connectors/providers and customer communications.
- [ ] Require human review for consequential complaint, enforcement and dispute decisions.

**Gate:** cases are traceable end-to-end; evidence and decisions are preserved; communications reach only intended audiences.

### 37.7 P0 security gate and P1 operational qualification

- [ ] Separate view, configure, approve and execute privileges.
- [ ] Apply dual control to critical global, financial, access and destructive actions.
- [ ] Add time-bounded break-glass access, justification, alerts and post-event review.
- [ ] Mask sensitive data by default and log purpose-bound access.
- [ ] Document rollback or compensating action for each critical operation.
- [ ] Pen-test internal privilege boundaries and cross-tenant isolation.
- [ ] Measure administrative action failure, policy propagation, incident response, refund reconciliation and support outcomes.

**Gate:** privileged actions are authorized and audited; critical actions have approval and recovery procedures; no direct unrestricted database editing is exposed to operators.

**Delivery sequence:** P0 administration boundaries, security, audit, policy schemas and core tenant/module/health views; P1 monetization, complaints, refunds, support, communications and advanced rollout operations. The Control Center is not considered implemented by the existence of static screens; each operation must be connected to tested domain services.

**Status:** architecture, scope and acceptance gates specified. Implementation, security qualification and operational readiness remain pending.

- **Casca (design e navegação) — concluída (#63, 2026-12-05):** menu lateral por papel, início da empresa, login com marca e ver senha; e2e da marca de consulta tolerante à virada da janela de 10 min. Produção atualizada (bortys.vercel.app). Próximo: Onda 3 — agenda + catálogo.
- **Onda 3 — catálogo e agenda (telas) (2026-12-05):** catálogo de serviços/produtos e agenda por unidade e recurso com conflito de horário garantido pelo banco, folgas, reserva provisória e passos de situação; testado (unitário, e2e, disputa no banco). [documento](onda-3/15-catalogo-e-agenda.md). Próximo: orçamento + ordem de serviço.
- **Onda 3 — solicitação, orçamento e ordem de serviço (telas) (2026-12-05):** pedido do cliente vira orçamento com linhas do catálogo, envio com validade, aprovação com permissão própria e ordem de serviço única; testado (unitário e e2e). [documento](onda-3/16-solicitacao-orcamento-ordem.md). Próximo: estoque e financeiro.
- **Onda 3 — estoque e financeiro operacional (telas) (2026-12-05):** saldo por unidade, movimentos e lançamentos sem duplicar, estorno espelhado, recebimento de ordem concluída; testado (unitário e e2e). [documento](onda-3/17-estoque-e-financeiro.md). Próximo: fechamento da Onda 3 (auditoria docs × código × banco) e Onda 4.1.
- **Casca — menu por papel (2026-12-05):** `my_menu` no banco (módulo ligado + permissão de leitura) e menu/início montados a partir dele; corrigido o leitor de segredos em commits de merge. [documento](onda-3/18-menu-por-papel.md).
- **Fechamento e Link de Aceite (banco, 2026-12-15):** proposta com retrato e hash, Link de Aceite sem login, aceite e formalização (por link ou assistidos), efetivação com política por empresa e a ordem de serviço a pedido, painel, linha do tempo e resultado; testado em banco descartável (23 testes), **não integrado, não homologado, não implantado**; telas e envio do link pendentes. [docs/FECHAMENTO.md]
- **Fechamento nas telas e Link de Aceite (trilha 3, 2026-12-16):** seção Fechamento no orçamento (fases, proposta, link com compartilhamento declarado, aceite assistido, formalização, efetivação, histórico), quadro de Fechamentos com sinais de atenção, regras e termos, página pública do cliente com aceite, pedido de ajuste e comprovante, e evidência de rede **declarada pelo app** (origem e limites em [FECHAMENTO §9](FECHAMENTO.md)). Testado em banco descartável, na web e no navegador; **não integrado, não homologado, não implantado.** Próximas: sinal pelo próprio link (sobre os recebíveis), resultado do Fechamento nos painéis, demais trilhas das Ondas 5 e 6. Regra permanente: [superioridade funcional](SUPERIORIDADE_FUNCIONAL.md).
- **Sinal pelo Link de Aceite (trilha 4, 2026-12-16):** o cliente vê e pede para pagar o sinal pelo mesmo link; o valor é o saldo do recebível, a cobrança é uma tentativa do núcleo A2 (provedor simulado), e só o evento assinado do provedor quita (ver [FECHAMENTO §10](FECHAMENTO.md)). Testado em banco descartável, na web e no navegador; **não integrado, não homologado, não implantado.** Próximas: Central de Links e Documentos ([projeto](CENTRAL_DE_LINKS.md)), resultado do Fechamento nos painéis, demais trilhas das Ondas 5 e 6.
- **Resultado do Fechamento nas telas (trilha 5, 2026-12-16):** o orçamento efetivado mostra recebido, em aberto, custo e margem (só com permissão financeira), com resultado parcial enquanto a ordem não conclui ([FECHAMENTO §11](FECHAMENTO.md)). Testado; **não integrado, não homologado, não implantado.**
- **Central de Links e Documentos (trilha 6, 2026-12-16):** infraestrutura comum de links (`document_links`), com cobrança por link (saldo ou valor parcial, sobre o núcleo A2) e acompanhamento da ordem pelo cliente (somente leitura e recado), mais a tela da Central (`links_overview`) e os botões nas contas a receber e nas ordens ([CENTRAL_DE_LINKS](CENTRAL_DE_LINKS.md)). Testado em banco descartável, na web e no navegador; **não integrado, não homologado, não implantado.** Migration `20261216200000_document_links` **não aplicada** no banco hospedado.
- **Canal operacional do cliente (trilha 7, 2026-12-17):** andamento da ordem por link (atualizações, pedidos de informação e aprovação com link de resposta próprio e uma resposta só, documentos compartilhados sem download), remarcação e cancelamento por link sobre a agenda existente (regras por unidade, histórico, conflito decidido pela restrição da reserva) e fila de mensagens independente de provedor (opt-out, lease, recuo, reprocessamento limitado, corpo apagado ao sair da fila) ([CANAL_DO_CLIENTE](CANAL_DO_CLIENTE.md)). Testado em banco descartável; migration `20261217100000_customer_channel_links` **não aplicada** no banco hospedado; **não integrado, não homologado, não implantado.** Pendências externas: armazenamento privado para download, provedores de envio, provedor de pagamento.

#### Situação por categoria (2026-12-16)

| Categoria | Itens |
|---|---|
| Implementado e testado em ambiente descartável | Modalidades do Solo; Fechamento (proposta, Link de Aceite, aceite, formalização, efetivação); telas do Fechamento; sinal pelo link; resultado do orçamento; Central de Links; cobrança por link; acompanhamento da ordem; canal do cliente (andamento, pedidos e respostas, remarcação por link, fila de mensagens) |
| Em desenvolvimento | Download de documentos pelo cliente (depende de armazenamento privado e varredura); adaptador de envio quando houver provedor |
| Aguardando decisão | Migrar o Link de Aceite para a tabela comum; regra de taxa por IP em `/aceite/*` e `/link/*`; prazo de validade padrão de links de cobrança |
| Dependente de terceiros | Provedor de pagamento real (credenciais, contrato, taxas); canais de envio (WhatsApp, e-mail, SMS); assinatura qualificada; revisão jurídica de retenção |
| Homologação futura | Tudo acima, no ambiente hospedado, depois de merge, migrations e deploy autorizados |

