# Auditoria consolidada e fechamento técnico — Onda 1

- **Data da auditoria:** 2026-12-06
- **Base do repositório:** main, commit e5034a5df4020ac752096f9fcc9958ead04267f3 (integração dos PRs #68 e #69)
- **Branch de correção documental:** audit/onda-1-consolidacao-2026-12-06
- **Autoridade:** [Blueprint](../BLUEPRINT.md), [Roadmap](../ROADMAP.md), [Plano de Ondas](../ROADMAP_ONDAS.md), [Governança de execução](../EXECUTION_GOVERNANCE.md)
- **Escopo:** requisitos estruturais da Onda 1, código/contratos/banco posteriores que materializaram esses requisitos, concorrentes horizontais e divergências documentais.
- **Limite:** esta auditoria não equivale a pentest independente, homologação de produção, parecer jurídico ou teste de carga.

## 1. Resultado executivo

**O gate técnico do modelo de referência da Onda 1 está concluído.** As três decisões do ADR-0009 foram implementadas no SQL de referência, contratos e testes. A CI histórica da Onda 1 registrou 596/596 testes PostgreSQL 17 e 290/290 sabotagens detectadas. A Onda 1 permanece com 29 de 33 marcações originais porque quatro itens comerciais/de descoberta foram deliberadamente transferidos para gates pré-piloto e piloto; não são quatro falhas de código.

A Onda 1 não deve ser reaberta para reconstruir a fundação já entregue. O trabalho desta auditoria foi:
1. confrontar a especificação com a evolução real do produto;
2. corrigir afirmações documentais superadas;
3. explicitar limites do Schema Registry e da autorização atual;
4. registrar lacunas que pertencem a ondas posteriores;
5. preservar os gates de segurança e dados reais.

**Não foi encontrada evidência nesta passagem que justifique reescrever o modelo SQL da Onda 1.** Foram encontradas lacunas de governança do inventário de consumidores e achados de segurança/configuração que precisam permanecer rastreados. Defeitos de jornadas operacionais encontrados na Onda 3 serão corrigidos na auditoria daquela onda, sem misturar escopos.

## 2. Rastreabilidade Blueprint → Onda 1 → implementação

| Requisito do Blueprint | Especificação da Onda 1 | Evidência atual | Avaliação |
|---|---|---|---|
| §4 — configuração antes de customização; Core compartilhado; isolamento; privacidade; modularidade | §18-A, §22-A, §24-A, §32.2 e ADRs | contratos compartilhados, hierarquia, módulos, RLS, versionamento e testes | aderência estrutural boa; não prova runtime completo |
| §6 — identidades, empresas, unidades, vínculos e permissões | ADR-0003, ADR-0008, ADR-0009; contratos de identidade | tenants, legal_entities, units, memberships, papéis, permissões e atribuições | implementado no modelo e materializado nas migrações |
| §7 — multi-tenancy, banco compartilhado, RLS, autorização no servidor, auditoria e eventos | §22-A, §24-A e §32.2 | isolamento por tenant, RLS em tabelas públicas, funções de domínio, auditoria, outbox e worker | implementado em camadas; revisão de segurança independente ainda pendente |
| §8 — APIs, conectores, fonte de verdade, sincronização e agente local/CDC | external_links, contrato de fonte de verdade e ADRs | vínculo externo e direção/fonte de verdade definidos; runtime completo, reconciliação e agente local permanecem em ondas posteriores | contrato inicial presente; capacidade de integração ainda não completa |
| §9 — segurança, privacidade e conformidade | classificação de dados, requisitos LGPD e regras de acesso | classificação, consentimento, pedidos de titulares, retenção e trilhas posteriores | fundação técnica parcial; validação jurídica e controles operacionais ainda são gates |
| §12 e §15 — escopo completo, qualidade e Definition of Done | regras de fechamento e testes de referência | testes PostgreSQL, sabotagens, CI e critérios de aceite | adequado para gate de modelo; não é homologação de produto em produção |
| §17 — plataforma horizontal adaptativa | capacidades compartilháveis e contratos de domínio | entidades universais com domínios explícitos; catálogo e fluxos operacionais usam composição | direção coerente; adaptação em runtime e extensões ainda não são um motor genérico |
| §26 — capacidades compartilhadas | §18-A e ADR-0006 | inventário de identidade, organização, fluxo, eventos, comunicação, integração, contexto, auditoria, workforce, IA e documentos | evita duplicação conceitual; várias capacidades continuam alocadas a ondas futuras |
| §32.2 — contratos mínimos de plataforma | documento 06 e contratos JSON/SQL | identidade, limites, clientes, catálogo, solicitações, orçamentos, agenda, OS, estoque, financeiro, conversas e vínculos externos | contratos congelados com versionamento; evolução posterior deve manter compatibilidade |

### 2.1 O que está realmente entregue

Na branch de auditoria (baseada na `main` no commit indicado acima):
- `contracts/schema-registry.json`: 74 entidades, versão global do registro 2.
- Consumidores declarados: 56 — 41 telas (screen), 11 automações (automation), 3 integrações (integration) e 1 workflow. Os dois handlers HTTP também estão registrados.
- As 157 funções únicas referenciadas pelos consumidores foram conferidas contra o Supabase: todas existem; nenhuma é executável por `anon`; todas são executáveis por `authenticated`; 150 usam `SECURITY DEFINER` com `search_path` explicitamente vazio.
- A consulta global encontrou 212 funções públicas: 205 `SECURITY DEFINER`, nenhuma executável por `anon`, 206 executáveis por `authenticated` e nenhuma função `SECURITY DEFINER` sem `search_path` vazio. Há 55 funções sem consumidor registrado: 49 executáveis por `authenticated` e 6 funções internas de worker sem execução por sessões comuns.
- contracts/event-envelope.schema.json e contracts/state-machines.json: contratos versionados.
- Migrações do banco: 44 registradas no projeto Supabase de teste conectado em 2026-12-06, incluindo a revisão e a preservação controlada das 49 RPCs sem consumidor web.
- Projeto Supabase: PostgreSQL 17.12, ativo; 84 tabelas observadas (74 em public, 10 em app).
- As 74 tabelas de public observadas têm RLS habilitado.
- CI do commit atual da main: fluxos app e auditoria concluídos com sucesso ([app run 47591079066](https://github.com/gusborba9-star/Bortys-/actions/runs/47591079066), [auditoria run 47591079426](https://github.com/gusborba9-star/Bortys-/actions/runs/47591079426)).
- A aplicação Next.js em web/, os painéis e os fluxos operacionais pertencem às ondas seguintes; não devem ser retroativamente contados como entregas originais da Onda 1.

**Distinções obrigatórias:** contrato definido ≠ código implementado; código implementado ≠ teste aprovado; teste aprovado ≠ homologação; homologação ≠ liberação comercial; preview restrita ≠ produção.

## 3. Potencialização e lacunas da fundação

### P1 — tornar explícito o limite do Schema Registry

O comando `schema_check.py impact` lista relações e consumidores registrados. A CI valida tipos/campos, identidade única, versão global e compatibilidade das dependências. O teste `test_every_next_route_page_and_handler_is_registered` exige cobertura exata de todas as 41 páginas `page.tsx` e dos 2 handlers `route.ts` do App Router.

**Limite remanescente:** o inventário ainda não liga automaticamente funções exportadas de server actions, relatórios, jobs internos e consumidores externos sem rota aos seus contratos.

**Decisão:** manter o Schema Registry como inventário vivo; a próxima evolução deve rastrear server actions, relatórios e jobs com referências estáveis, sem usar contagem frágil de arquivos como substituto de dependência real.

### P1 — autorização: combinar controles sem alegar um motor universal

O modelo atual já ultrapassa RBAC puro: combina papéis, permissões, empresa legal, unidade, estado, entitlements e relações específicas de clientes. A carteira por profissional, supervisão por unidade e compartilhamento pontual demonstram controles relacionais concretos.

Ainda não existe um motor universal que aplique ABAC/ReBAC por objeto, campo, finalidade e equipe a todas as telas, RPCs, exportações, automações e integrações.

**Decisão:** preservar o modelo atual e evoluir a avaliação comum de autorização por dependência. Não criar um framework genérico antes de mapear os consumidores reais; toda nova capacidade deve reutilizar as mesmas regras do banco e do servidor.

### P1 — RPCs sem consumidor registrado

A consulta global de `pg_proc` encontrou 55 funções públicas sem consumidor web registrado: 49 RPCs privilegiadas e 6 funções internas de worker. As 49 RPCs foram revisadas estaticamente por categoria e finalidade: controle da plataforma (23), ciclo de vida do tenant (15), financeiro pós-encerramento (6), relatórios/privacidade (3) e operações (2). Os corpos usam guardas diretas ou delegadas: `require_platform` com MFA AAL2; permissões/ownership e escopo do tenant; vínculo ativo do cliente; ou `app.post_closure_begin` com módulo financeiro, permissões, motivo, idempotência e estado da unidade. Os wrappers de liberação da plataforma delegam a `app.set_block_release`/`app.set_operation_release`, que exigem equipe Bortys com AAL2, motivo e trilha de auditoria. Essa revisão estática identifica a intenção e o caminho de autorização, mas não substitui testes negativos reais para cada função.

**Decisão:** manter as 49 como exceções explicitamente inventariadas e protegidas por guardas de domínio, sem acesso por `anon` ou `PUBLIC`. A suíte real de integração usa parte delas para provisionamento de cenários, convites e validação de MFA; a revogação indiscriminada quebraria esses fluxos e não seria uma correção aceitável. A migration `20261206120342_revoke_unconsumed_rpc_execute` foi seguida pela migration `20261206120804_restore_reviewed_rpc_authenticated_execute`; o estado final verificado é 49/49 executáveis por `authenticated`, 0/49 por `anon` e 49/49 pelo proprietário `postgres`. A allowlist permanece uma exceção temporária: qualquer exposição comercial/operacional requer consumidor web registrado e testes negativos rastreáveis. Os seis workers permanecem exclusivos do worker.

### P1 — governança de eventos e integrações

O contrato de envelope, outbox, inbox e worker existem. O banco consultado tinha zero eventos em outbox_events no momento da inspeção; isso não prova falha, mas significa que não há evidência de volume operacional ou de consumidores externos em execução.

**Decisão:** tratar o runtime como infraestrutura implementada, mas ainda sem evidência de carga/uso real. Antes de produção, comprovar idempotência, ordem por agregado, retry, dead-letter, reconciliação, monitoramento de atraso e recuperação.

### P2 — extensão de domínio sem enfraquecer o Core

O registro de esquemas e a checagem de sinônimos ajudam a impedir duplicação de fontes de verdade. A extensão em runtime, validação dinâmica e governança completa de campos pertencem a ondas futuras.

**Decisão:** não transformar entidades centrais em JSON genérico. Manter domínios explícitos e extensões tipadas, versionadas e classificadas.

### P1 — segurança e dados reais

O advisor do Supabase em 2026-12-06 sinalizou:
- seis tabelas internas do schema `app` sem RLS;
- 199 funções `SECURITY DEFINER` de `public` executáveis por `authenticated`: 150 associadas aos consumidores registrados e 49 exceções inventariadas;
- proteção contra senhas vazadas desativada;
- 39 tabelas com RLS habilitado e sem políticas: 35 em `public` e 4 em `app`.

A inspeção confirmou que `anon` não tem USAGE no schema `app`; nem `anon` nem `authenticated` têm CRUD direto nas seis tabelas internas sem RLS ou nas 39 tabelas com RLS sem políticas. `authenticated` tem USAGE em `app` e EXECUTE em 25 helpers (20 `SECURITY DEFINER`), necessários para funções invoker e políticas RLS. A exposição efetiva de schemas do PostgREST é configuração externa ao repositório e precisa ser conferida no painel antes da liberação; a configuração local não governa esse ajuste do projeto conectado.

A revisão estática das 150 RPCs `SECURITY DEFINER` associadas aos consumidores encontrou guardas de identidade/permissão/escopo em 148; as duas exceções delegam a `app.open_entry` e `app.is_responsible`, helpers cuja implementação também foi inspecionada. Nas 49 exceções, 45 chamam guardas de domínio diretamente e quatro wrappers delegam a `app.set_block_release`/`app.set_operation_release`, ambos exigindo papel Bortys owner, AAL2, motivo e auditoria. O teste de regressão verifica que as 199 funções `SECURITY DEFINER` executáveis por `authenticated` contêm um helper de identidade/permissão ou uma delegação reconhecida; esse teste detecta ausência de guarda aparente, mas não prova a semântica do helper. As 49 exceções da allowlist foram revisadas por grupo: 23 de plataforma com papel Bortys e AAL2; 15 de ciclo de vida do tenant com identidade, ownership/permissões e escopo; 6 financeiras pós-encerramento com módulo, permissão, motivo, idempotência e estado; 3 de relatórios/privacidade com permissões ou vínculo ativo; 2 operacionais com guardas de domínio. Os cinco usos de SQL dinâmico foram inspecionados; identificadores são fixos/quotados ou vêm de tabela interna sem grants para sessões comuns, e valores são vinculados. Isso é análise estática; não equivale a teste negativo exaustivo ou pentest.

A migration `20261206120342_revoke_unconsumed_rpc_execute` foi aplicada e imediatamente seguida por `20261206120804_restore_reviewed_rpc_authenticated_execute`, após identificar dependências legítimas da suíte de integração. Três migrations adicionais passaram a auditar leituras de dados de responsáveis, relatórios de clientes, caixa de pedidos de privacidade e avisos de incidentes, registrando apenas contagem/escopo e sem copiar conteúdo pessoal para a trilha. O estado final foi verificado: 49/49 executáveis por `authenticated`, 0/49 por `anon`, 49/49 pelo proprietário `postgres`. A allowlist v2 mantém a exceção explicitamente documentada e condiciona exposição comercial a consumidor registrado e testes negativos rastreáveis.

**Runtime e homologação:** os sete jobs `bortys-*` estão ativos; o histórico consultado registrava zero execuções falhas. Isso não prova entrega de e-mail: os secrets `email_worker_url` e `email_worker_secret` não existem no Vault; não há Edge Functions Supabase implantadas; o conector Vercel atual não expôs projeto Bortys, embora exista registro histórico de prévia restrita em `docs/onda-2/02-hospedagem.md`; deployment e variáveis não foram revalidados. A fila de e-mail estava vazia e só aceita lembretes de privacidade e agenda. A rota de worker existe no repositório, mas sua implantação e credenciais não foram homologadas. Avisos de incidente são gravados para consulta autenticada no portal, sem trigger de e-mail/outbox. Portanto, entrega transacional e alerta proativo de incidente permanecem pendentes.

**Decisão:**
1. não aplicar RLS nas seis tabelas internas sem revisar as funções que dependem delas;
2. executar e manter teste negativo por RPC para as 49 exceções e ampliar a cobertura por identidade, tenant, papel, unidade, MFA, vínculo, estado, parâmetros e efeitos colaterais nos 199 RPCs;
3. habilitar proteção contra senhas vazadas no Supabase Auth; o conector atual não oferece operação de alteração dessa configuração;
4. configurar e homologar o worker de e-mail, segredos e aviso proativo de incidentes;
5. obter revisão independente de segurança e LGPD por terceiro qualificado, inclusive bases legais e prazos de retenção;
6. executar teste de carga, recuperação e homologação ponta a ponta em ambiente de pré-produção;
7. não interpretar CI verde como autorização de produção.

## 4. Comparativo competitivo — fundação de plataforma

A comparação abaixo avalia arquitetura e governança, não lista de funcionalidades comerciais.

| Capacidade | Salesforce Platform | Odoo 19 | Zoho One | Bortys atual |
|---|---|---|---|---|
| Multi-tenancy e isolamento | kernel multitenant e camada de dados/metadata madura | banco com múltiplas empresas, regras por empresa e consistência relacional | organização centralizada com apps e diretório | tenant compartilhado, RLS e autorização por contexto; maturidade e escala ainda não equivalentes |
| Modelo de dados | metadados de objetos/campos, customizações e APIs em runtime | modelos de aplicação e extensões modulares | dados distribuídos entre aplicações da suíte | esquema relacional explícito + Schema Registry; sem runtime genérico de objetos/campos |
| Permissões | perfis, papéis, compartilhamento e controles de plataforma maduros | ACLs e record rules, incluindo regras globais por empresa | papéis administrativos, permissões customizadas e gestão por aplicação | papéis/permissões, unidade, empresa legal, módulos e relações específicas; política universal ainda parcial |
| Administração e provisionamento | plataforma administrativa e ecossistema de extensões | administração centralizada da base e empresas | painel central, usuários, grupos, papéis, apps e provisionamento SCIM | Control Center e módulos implementados; provisionamento externo e ecossistema ainda em evolução |
| Integração | APIs e ecossistema AppExchange maduros | APIs e módulos, com intercompany e sincronizações configuráveis | provisionamento central e integrações entre apps/terceiros | external_links e contratos iniciais; conectores, CDC e reconciliação completos ainda futuros |
| Personalização | muito madura, metadata-driven | modular, extensível e configurável | configuração de apps e custom roles | presets e módulos são a direção; runtime de extensão e customização ainda não alcançam esses concorrentes |

### 4.1 Leitura estratégica

- **Salesforce:** é referência de arquitetura metadata-driven, não um alvo a reproduzir integralmente agora. O Bortys ainda não tem runtime de metadados equivalente, nem precisa inventar isso antes de validar a necessidade e o custo.
- **Odoo:** demonstra que multiempresa, registros compartilhados/segregados, regras por empresa e transações intercompany são requisitos reais e complexos. O Bortys escolheu uma separação explícita por empresa legal para clientes; não deve afrouxá-la sem caso de uso e política de compartilhamento auditável.
- **Zoho One:** demonstra o valor de administração central, papéis administrativos, grupos, atribuição de apps e provisionamento entre sistemas. O Bortys deve evoluir onboarding e provisionamento, sem duplicar um diretório externo antes de haver necessidade.
- **Oportunidade do Bortys:** não é afirmar que a plataforma horizontal é inédita. É conectar Core operacional, contexto por segmento, relacionamento bilateral com o cliente, canal próprio e IA transversal numa arquitetura comum. Essa diferenciação ainda precisa ser comprovada em jornadas completas.

### 4.2 Baseline de paridade funcional — estado do Bortys

O Blueprint recebeu uma regra explícita: a Bortys não precisa copiar a arquitetura dos concorrentes, mas deve entregar capacidade funcional equivalente nas necessidades que afirma atender. A avaliação atual da fundação é:

| Capacidade mínima | Salesforce / Odoo / Zoho | Bortys observado | Estado e ação |
|---|---|---|---|
| Organização, usuários, empresas e unidades | hierarquia organizacional e multiempresa | tenants, empresas legais, unidades, memberships, convites e papéis | **Base implementada**; ampliar provisionamento conforme segmento/porte |
| Administração central | consoles de administração, usuários, papéis e políticas | Control Center, ciclo de vida de módulos, rollout, direitos, suspensão, incidentes e suporte com consentimento | **Base implementada**; ainda precisa de revisão de permissões e governança de mudanças |
| Permissões e acesso a registros | perfis/papéis, ACLs, record rules e compartilhamento | RBAC, escopos por empresa/unidade, RLS e relações específicas de carteira/compartilhamento | **Parcialmente equivalente**; falta política universal por registro, equipe e relação |
| Segurança por campo | field-level security e controles de dados | classificação de campos no Schema Registry; sem enforcement universal de leitura, escrita, filtro e ordenação | **Lacuna P1** antes de expor dados confidenciais em módulos avançados |
| Auditoria e governança | trilhas administrativas, auditoria e histórico | audit events, logs de acesso, eventos e trilhas de privacidade | **Base implementada**; falta fechar revisão, retenção e consulta/exportação em nível de plataforma |
| APIs e integrações | APIs, webhooks, conectores e ecossistemas | contratos internos, outbox, external_links e worker | **Parcial**; falta API externa versionada, OAuth, webhooks, rate limits, SDK e reconciliação |
| Automação | workflows, regras e ações automáticas | state machines, eventos, outbox, cron e Sentinela | **Parcial**; não há construtor visual/no-code e o runtime precisa de prova de carga/recuperação |
| Configuração e extensibilidade | módulos, metadados, apps/extensões | módulos, presets e Schema Registry tipado | **Parcial**; runtime genérico de objetos, SDK e sandbox ainda não existem |
| SSO e provisionamento corporativo | opções enterprise de federação e provisionamento variam por produto/plano | não há evidência de SSO/SCIM homologados | **Não entregue**; gate antes de comercializar oferta enterprise que prometa isso |
| Portabilidade e migração | importação/exportação e APIs | importação CSV de clientes e exportação de dados de titular | **Parcial**; falta migração/exportação ampla de dados operacionais |

**Decisão de arquitetura:** não criar agora um motor genérico de metadados, um low-code completo ou um diretório corporativo paralelo. A prioridade é fechar os contratos e controles que impedem vazamento, inconsistência e dependência de integrações frágeis. Capacidades enterprise como SSO/SCIM entram quando o plano e o ICP exigirem, mas devem estar previstas no desenho sem comprometer o Core.

**Critério de substituição comercial:** antes de afirmar que Bortys substitui uma suíte ou produto, comparar os fluxos críticos, exceções, permissões, relatórios, integrações e obrigações legais da categoria. O nome de um módulo não comprova paridade.

### 4.3 Fontes oficiais consultadas

- Salesforce — [Multitenant Architecture](https://architect.salesforce.com/docs/architect/fundamentals/guide/platform-multitenant-architecture): kernel multitenant, dados e metadados por organização, customização e APIs.
- Odoo — [Multi-company](https://www.odoo.com/documentation/19.0/applications/general/multi_company.html) e [Multi-company Guidelines](https://www.odoo.com/documentation/19.0/developer/howtos/company.html): dados compartilhados ou específicos por empresa, consistência relacional e regras de segurança.
- Zoho One — [Admins and Roles](https://help.zoho.com/portal/en/kb/one/admin-guide/admins/articles/zohoone-admins-and-roles-overview), [Provisioning](https://help.zoho.com/portal/en/kb/one/admin-guide/applications/configuring-provisioning/articles/provisioning-overview) e [Users APIs](https://www.zoho.com/one/api/v2/users/): administração, papéis, grupos, usuários e provisionamento.

## 5. Achados transversais identificados durante a rastreabilidade

Estes itens não devem ser atribuídos artificialmente à Onda 1. Foram encontrados ao seguir os contratos até as ondas que os implementaram.

| ID | Achado | Prioridade | Onda de correção |
|---|---|---|---|
| X01 | Conversão de solicitação em orçamento pode permitir duplicação ou estado parcial se as operações não forem atômicas e não houver unicidade no banco | P0 — integridade | Onda 3 |
| X02 | Agendamento usa serviço do catálogo para duração, mas a reserva não persiste a referência do serviço; perde contexto para histórico, relatório, pacote e comissão | P1 — modelo operacional | Onda 3 |
| X03 | Financeiro atual é livro operacional, não ciclo completo de contas a pagar/receber, conciliação, centros de custo, DRE e obrigações fiscais | P1 — fronteira de produto | Onda 3/5 |
| X04 | Compras/fornecedores e ciclo completo de abastecimento ainda não estão completos | P2 | Onda 5 |
| X05 | Runtime completo de conectores, agente local e CDC ainda não está entregue | P2 | Onda 5/6 |
| X06 | Proteção contra senhas vazadas desativada no projeto Supabase | P1 — antes de usuários externos | Onda 2 / configuração do responsável |
| X07 | Revisão independente das funções privilegiadas e das seis tabelas internas sem RLS permanece pendente | P1 — antes de dados reais | transversal |
| X08 | Inventário de consumidores: páginas e handlers agora têm cobertura CI; ainda falta rastrear server actions, relatórios, jobs e consumidores externos | P1 | governança da plataforma |

X01 e X02 devem ser tratados na auditoria e correção da Onda 3, com testes de concorrência, repetição, rollback e invariantes no banco. Não alterar esses fluxos dentro desta correção documental da Onda 1.

## 6. Divergências documentais corrigidas nesta branch

| Documento | Problema | Correção |
|---|---|---|
| onda-1/README.md | ADR-0009 aparecia concluído no topo/fechamento e pendente na seção de correção obrigatória | gate marcado como concluído, com evidência e distinção da homologação posterior |
| onda-1/README.md | afirmava que não existia aplicação ou migração implantada, sem delimitar a data histórica | texto explicitamente histórico e snapshot atual em 2026-12-06 |
| onda-1/05-contexto-schema-autorizacao.md | afirmava que só havia automações e uma integração registradas | atualizado para 74 entidades e 54 consumidores; completude do inventário declarada como não garantida |
| onda-1/05-contexto-schema-autorizacao.md | dimensões de autorização eram descritas apenas como não implementadas nas ondas antigas | atualizado para refletir controles relacionais, carteira, finalidade/consentimento e limites ainda não universais |
| onda-1/09-validacao-supabase.md | snapshot de 30/11 dizia zero migrações, embora o mesmo arquivo documentasse aplicações em 01/12 | snapshot antigo marcado como histórico e substituído por estado verificado em 06/12 |
| onda-1/10-roteiro-de-revisao.md | texto dizia que não havia aplicação sem deixar claro que era um retrato de 30/11 | aviso explícito de vigência histórica |

## 7. Decisão de fechamento

**Estado após a integração dos PRs #68 e #69:** o PR #68 foi integrado em `0c142ff6e1d025807965618f9e1256f287b9b7f5`; o PR #69 foi integrado por squash em `e5034a5df4020ac752096f9fcc9958ead04267f3`. Os workflows `auditoria` e `app` do PR #69 passaram integralmente, incluindo PostgreSQL 17, proteções, sabotagens da aplicação, navegador e Supabase descartável. Os workflows equivalentes disparados no push de `main` estão sendo reexecutados como verificação pós-merge. O gate de consolidação da Onda 1 está concluído; isso não equivale a liberação para usuários externos.

**Gate de segurança pré-usuários externos — parcialmente fechado:** 49 RPCs excepcionais foram revisadas estaticamente e mantidas apenas para sessões `authenticated`, com 0 execução por `anon`; a suíte E2E executa tentativas negativas cross-tenant para as 49. Esse teste é uma barreira de regressão, mas não substitui fixtures válidas e cobertura semântica individual de todos os argumentos, efeitos colaterais e cenários. As 150 RPCs registradas e as 49 exceções foram analisadas estaticamente quanto a guardas diretas/delegadas. O advisor continua sinalizando 199 funções `SECURITY DEFINER` autenticadas; o alerta não prova exploração, mas exige verificação contínua da autorização por função e cenário.

**Gates operacionais e independentes — bloqueiam qualquer liberação externa:** o projeto Supabase está na organização Free, plano no qual a proteção HaveIBeenPwned contra senhas vazadas não está disponível; o worker de e-mail não tem URL/segredo no Vault nem Edge Function implantada; avisos de incidente não têm entrega proativa comprovada; revisão independente externa de segurança/LGPD e validação jurídica de retenção ainda não ocorreram; testes de carga/recuperação e homologação ponta a ponta em deployment pré-produção ainda não foram executados. O projeto Vercel conectado não contém um projeto Bortys (somente `ile-conecta`), portanto não foi alterado nem tratado como deployment Bortys. O ambiente Supabase consultado continua sendo de teste, não produção.

**Decisão de escopo:** a Onda 1 está concluída como definição, contrato, baseline estrutural e consolidação técnica integrada. Os gates residuais acima passam a ser gates transversais de identidade, segurança, conformidade e release, não pendências de desenho da Onda 1. A plataforma permanece **não liberada para produção, dados pessoais reais ou usuários externos** até que sejam fechados. Isso não exige reabrir o desenho do Core.
