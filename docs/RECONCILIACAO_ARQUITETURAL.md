# Reconciliação arquitetural e de infraestrutura (2026-12-15)

Complementa a [matriz executiva](MATRIZ_EXECUTIVA.md) (PR #115) e a corrige onde ela era só um primeiro levantamento. Fatos medidos em 2026-12-15 por leitura; nada foi aplicado, implantado ou alterado em Production, no banco hospedado ou em configurações externas. Estados: implementado · testado · homologado · integrado · implantado.

## 1. Banco e isolamento de ambientes

**Medido no banco hospedado `bortys-teste` (somente leitura):** 71 migrations; 1 empresa e 8 usuários, todos sintéticos; extensões `pg_cron`, `pgcrypto`, `supabase_vault`, `btree_gist`, `uuid-ossp`; **8 jobs `pg_cron` ativos** (outbox, cron-log, adulthood, purge, privacy-alerts, booking-reminders, email-dispatch, wallet-expiry). Advisors de segurança: 3 avisos (senha vazada desativada, que exige plano Pro; funções `SECURITY DEFINER` executáveis por `authenticated`, revisadas uma a uma no O1-3) e 1 informativo (RLS sem policy por desenho). As 5 funções executáveis por `anon` são só as da página pública e do agendamento público (O3-11), por desenho.

**Quem escreve no banco hospedado (inventário completo):**

| Escritor | Credencial / papel | Escreve? | Estado |
|---|---|---|---|
| Aplicação em Production (Vercel) | `SUPABASE_URL` + chave publicável (sem `service_role` em nenhum ambiente) | sim, pelas regras de RLS e RPCs do usuário logado | por desenho |
| Aplicação em Preview (Vercel) | mesmas duas variáveis no alvo Preview | sim, até o PR #114 ser integrado e a variável removida | **risco aberto**; mitigado por Preview desligado em `vercel.json`; resolvido por #114 + remoção autorizada |
| `pg_cron` (8 jobs) | executa dentro do banco | sim (fila, expurgo físico, vencimento da carteira, e-mail) | por desenho; sem instrumento nem e-mail real hoje |
| Sessões de IA com `apply_migration` | token MCP do projeto | sim, 12 migrations com e-mail da proprietária em `created_by` | só com autorização |
| Migrations sem autor (59 das 71) | sessão `postgres`, sem `created_by`, versão igual à do arquivo | sim | **mecanismo não comprovado** (hipótese: integração Supabase↔GitHub, ~36 s após o merge, com a verificação «Supabase Preview»; ADR-0012 a descreve). **Não afirmo a origem.** |
| Workflows do repositório (`app.yml`, `auditoria.yml`, `etapa-c-validacao.yml`) | nenhum segredo (`secrets.*` não aparece) | **não**: sobem Supabase local descartável; nenhum aponta para `*.supabase.co` | verificado por busca em workflows, testes e scripts |
| Testes (vitest, pytest PG17, e2e, ataques, sabotagens) | banco local/descartável | não no hospedado | `restore_verify.sh` recusa nomes de projeto hospedado |

**Conclusão sobre a pergunta «Production e testes compartilham o banco»:** os **testes automatizados não usam o banco hospedado**; o que é compartilhado é **o banco entre Production e Preview (aplicação) e os ensaios manuais por MCP**. O risco real é (a) Preview escrevendo no banco de Production, (b) migration chegando sozinha ao banco único, (c) jobs `pg_cron` agindo sobre dados reais no futuro. Concorrência/contaminação: sem dados reais hoje, perda possível = dados sintéticos; **com o primeiro dado real, (a) e (b) viram risco de perda e precisam estar fechados antes**.

**Sequência das 71 migrations (reconciliação):** lista hospedada (versão+nome) idêntica à do repositório; 59 sem `created_by`; 12 por `apply_migration`; impressão digital do esquema idêntica nas 8 categorias (medida em 12-12; a reconferência acompanha o próximo merge com migration).

**Isolamento definitivo (já implementado, falta integrar):**
- Production: dados reais, cliente real (Vercel + Supabase principal).
- Desenvolvimento e CI: Supabase local e PostgreSQL descartáveis (já é assim).
- Preview: API simulada e dados sintéticos, sem conexão ao banco hospedado (PR #114: implementado e testado, CI verde, 41 páginas, 22 E2E, 16 sabotagens; **não integrado, não implantado**).
- Nenhum segundo projeto Supabase hospedado (sem autorização, e não é necessário com o desenho acima).

**Governança da escrita automática (recomendação técnica, decisão externa sua):** manter a aplicação automática de migrations **somente se** a `main` exigir os três agregadores, porque então uma migration só chega ao banco por PR com CI verde, rastreável por commit. Hoje o ruleset ativo exige só `resultado`; por isso o ajuste do ruleset é pré-requisito. Alternativa: desligar a integração no painel do Supabase e aplicar por `apply_migration` com conferência de impressão digital. Eu não desligo nada sem a sua decisão.

## 2. PactFlow, Solo, Essencial e Operacional

**Achado de reconciliação:** os termos «PactFlow», «Link de Pacto» e «Pacto» **não existem** no Blueprint, Roadmap, ADRs, código ou migrations; o Blueprint define **Solo/Business** (EXECUTION_REDUCTION_MATRIX §1: um só produto, mesmos dados, motores e permissões; Solo = experiência simplificada). Por esta ordem sua, registra-se a decisão (sem substituir o Blueprint): **uma plataforma, três modalidades por entitlements**; PactFlow é a **experiência do Link de Pacto**, capacidade transversal, não produto à parte; «Business» do Blueprint passa a ser lido como Essencial e Operacional.

| Modalidade | Capacidades definidas | Existe no código (testado) | Só documentado | A construir |
|---|---|---|---|---|
| Solo | proposta, Pactos, clientes, cobrança, OS, evidências, resultado | orçamento (proposta), clientes/ficha, cobrança simulada (A2/A3), OS, anexos (só metadados), relatório de caixa e margem parcial | experiência Solo simplificada (Blueprint) | **Pacto e Link de Pacto** (proposta→aceite→execução→evidência→resultado compartilhável), evidência com arquivo, resultado por serviço |
| Essencial | CRM, agenda, equipes, OS, financeiro, estoque, compras, contratos | CRM 360, agenda/reserva, equipes e supervisão, OS, A1–A6, estoque, compras | — | **contratos** (recorrência, assinatura), comissão/repasse |
| Operacional | capacidade, rotas, campo offline, ativos, SLA, custos, governança | visita em campo, SLA/sentinela do canal, governança e auditoria, custo de materiais | ativos tipados, offline, rotas (Fase 7/Onda 6, Auvo) | capacidade, rotas, offline, ativo tipado |

**Motor de entitlements — o que existe e o que falta (uma única arquitetura):**
- Existe: `modules` + `module_dependencies` (sem ciclo), `tenant_entitlements` (módulo + vigência), `tenant_modules` (ativação), `module_allowlist`, `features`/`tenant_features` (T-10: direito por recurso, exceção com validade e motivo), `platform_set_entitlement` com auditoria, painel de módulos. **Limites contratados** (`tenant_limits`, `app.effective_limit`, trava `53400` ao exceder) e **redução agendada de limite** só efetivada quando a ocupação couber (`limit_changes`, histórico imutável), com `test_organization_limits` e `test_limit_reductions`. Upgrade já preserva dados e histórico, pois é o mesmo esquema e a mesma empresa.
- Falta: **catálogo de modalidades** (Solo/Essencial/Operacional como pacotes de módulos e recursos, hoje só módulo a módulo), **limites por volume** (os de usuário, unidade e empresa já existem), **consumo medido** (inclusive IA, franquia 100/500/1.700/3.400 já decidida), **add-ons** e regra de downgrade que **nunca apaga histórico** (padrão do T-10: retirar impede só registro novo). Preços e política comercial são seus e ficam fora do repositório.
- Regra de construção: estender `modules`/`features`/`tenant_entitlements`; **não criar tabela de planos paralela**.

## 3. As seis ondas, reconciliadas (cada capacidade contada uma vez)

Critério: conta-se na onda em que o escopo está no Roadmap; o que foi feito antes dela é **antecipado** e **não conclui a onda**.

| Onda | Escopo original | Implementado | Antecipado nela | Pendente | Depende de | Critério de conclusão |
|---|---|---|---|---|---|---|
| 1 Definições | modelo, contratos, ADRs | todo o técnico | — | revisão independente de segurança/LGPD; ICP e preço (sua decisão) | — | gates F1-1, F1-2, F1-4 fechados |
| 2 Fundação | empresas, auth, permissões, auditoria, painel, módulos, eventos, observabilidade, tema/idioma | todo o técnico | gates LGPD (retenção, titulares, exportação, suporte: TCC T-4/T-6/T-7) | WAF, backup real, domínio/e-mail, alerta de incidente, isolamento Preview (#114), **modalidades e limites do motor de entitlements** | decisões e contas externas | dois tenants isolados, backup restaurado, CI bloqueando, ambiente isolado |
| 3 Núcleo | carteira, agenda, OS, estoque, financeiro operacional, importação, duplicados | todo o técnico (+ adaptativo I-1..I-3) | — | .xlsx, extrato, devolução ao fornecedor, lotes; homologação dos dois nichos | Onda 2 gates | fluxo de dois nichos exercido por quem opera |
| 4 Pilotos | 1–2 empresas, dois perfis | nada (bloqueada por regra) | — | tudo | Ondas 1, 2, 3, 5 e 6 homologadas, parecer jurídico | piloto em ambiente real |
| 5 Expansão | site/portal, relacionamento, atendimento, pagamentos, assinaturas, comissão, Assistant, campo, verticais | **parcial, antecipada**: bloco A1–A6 (cobrança/fiscal simulados, compras, materiais), canal do cliente (TCC T-1..T-3), perfil/agendamento público (O3-11), anexos e campo (T-11/T-12), carteira | tudo isso é antecipação | **Pacto/Link de Pacto, comissão/repasse, contratos/assinaturas, DRE, Assistant, offline, WhatsApp/e-mail reais, pagamento/fiscal reais, verticais** | provedores externos (contrato do contrato real); simulador cobre o contrato | cada capacidade em nível 2+ com E2E, ataque e sabotagem, depois homologada |
| 6 Ecossistema | Connect, API pública, agente local/CDC, low-code, marketplace, Enterprise, setor público | só webhooks de entrada de pagamento | — | tudo | contratos de evento e autorização (existem), sandboxes de terceiros | conectores com sandbox homologados; externos registrados à parte |

Contagem: nenhuma capacidade aparece em duas ondas. «Onda 4/4.1» nos PRs = TCC, **não** a Onda 4 do plano. Nenhuma onda é declarada concluída por antecipação.

## 4. Nivelamento GitHub × Vercel × Supabase (medido)

| Plataforma | Estado real | Lacuna | Quem resolve |
|---|---|---|---|
| GitHub | `main` = `c762217`; ruleset `28759445` ativo: bloqueia deleção e force-push, exige PR e o check `resultado`; sem bypass; workflows com `contents: read`; governança G1–G6 verde; sem segredos nos workflows (fail-closed: o agregador exige `success` em todos os jobs) | faltam `resultado-auditoria` e `resultado-etapa-c` no ruleset; Dependabot alerts e permissões padrão do `GITHUB_TOKEN` não verificáveis (proxy nega Actions/ruleset PUT) | você, no GitHub |
| Vercel | projeto `bortys`; Production = `89dcb5f` (READY, 0 erros), **37 commits atrás da `main`**; 6 deploys anteriores, rollback candidato `dpl_hKCq…` e o atual; variáveis: Production e Preview com `SUPABASE_URL` e chave publicável, ambas encriptadas, sem `service_role`; WAF de 10 req/IP/300 s desenhado, **não aplicado** | Preview ainda com credenciais; produção defasada | autorização por SHA após homologação no Preview |
| Supabase | ver §1; Auth não legível por ferramenta (itens classe 5 do inventário); Storage sem uso real (anexos só metadados); backup real do plano e PITR não contratados; limites do plano Free | senha vazada (Pro), backup real, e-mail/SMTP, MFA | decisão/pagamento seus |

Rollback: Vercel mantém deploys READY promovíveis; banco só por backup lógico (Etapa C, 3A/3B não executadas) e migrations de reversão em `supabase/rollbacks`.

## 5. Paridade competitiva (sem refazer a pesquisa)

Base: [PARIDADE_COMPETITIVA](PARIDADE_COMPETITIVA.md), [MATRIZ_CAPACIDADES](MATRIZ_CAPACIDADES.md), [DIFERENCIAIS](DIFERENCIAIS.md). Nenhuma capacidade está em paridade (nível 3) ou diferencial (nível 4) comprovado; produto 35% × técnica 62%.

- **Pet shop / vet** (referência: SimplesVet, Trinks): faltam pacotes e assinaturas, comissão, lista de espera/sinal, lembretes por WhatsApp, prontuário/vacinas (pacote vertical sobre o Core). Já temos: agenda com árbitro, carteira do cliente com crédito/vale/sinal, ficha 360, canal do cliente.
- **Assistência técnica / oficina** (referência: Auvo, Jobber, sistemas de oficina): faltam orçamento com aprovação por link, checklist com foto/assinatura, ativo tipado (placa, equipamento), offline, rotas, SLA por tipo. Já temos: orçamento→OS, materiais e margem parcial, visita em campo, anexos, SLA do canal.
- **Substituir várias assinaturas:** ERP financeiro (receber, pagar, caixa, compras) ✔ simulado; agenda ✔; CRM ✔; campo ◐; cobrança e fiscal reais ✖ (externos); Assistant ✖.
- **Especialização por segmento:** núcleo horizontal adaptativo (campos, presets, automações, catálogo extensível) + **pacotes verticais** sobre ele; não telas genéricas. Especializações F3 ainda não construídas (documentadas em onda-3/21-22).
- **Diferenciais a preservar:** carteira auditável, canal com Sentinela/SLA e check-in, direitos do titular e exportação completa, isolamento e auditoria no banco, núcleo adaptativo declarativo, Preview seguro por simulação.

## 6. Execução e autorizações

**Executado nesta rodada (somente leitura/documentação):** inventário de escritores do banco, leitura das 71 migrations e dos 8 jobs, advisors, variáveis e deploys da Vercel, ruleset, busca de PactFlow/modalidades em docs, código e conversas anteriores.

**Plano executável sem esperar ninguém (começa agora, em branches próprios, sem tocar contrato validado):** (1) catálogo de modalidades + limites por volume + consumo sobre o motor de entitlements existente; (2) Pacto e Link de Pacto sobre orçamento, cobrança simulada, OS e anexos; (3) comissão/repasse e DRE; (4) contratos e assinaturas sobre o simulador de pagamento; (5) pacotes verticais pet e assistência; (6) contrato e simulador de WhatsApp/e-mail/IA. Tudo com migration compatível, E2E, ataque e sabotagem, sem declarar integração real.

**Autorizações realmente indispensáveis:**
1. Ajustar o ruleset da `main` (só você; o proxy nega).
2. Decidir a aplicação automática de migrations: manter com os três agregadores obrigatórios (recomendado) ou desligar no painel do Supabase.
3. Merge dos PRs na ordem #112, #114, #115 e deploy de Preview/Production por SHA, nos termos do modelo «construir, validar, integrar, implantar e conferir» do Ilê Conecta (autorização permanente que você precisa confirmar de forma expressa, porque as ordens anteriores a vedavam).
4. Externos: plano Pro (senha vazada), backup real, domínio e provedores (pagamento, fiscal, WhatsApp/e-mail, IA), revisão independente e parecer jurídico.
