# Painel de progresso do Bortys

**Documento oficial de status.**

> **Estado atual (2026-12-16):** o estado de `main`, produção, banco hospedado, migrations pendentes e a cadeia de PRs está em [CONTROLE_DE_IMPLANTACAO §0](CONTROLE_DE_IMPLANTACAO.md) (`main` = `c762217`; produção em `89dcb5f`, 51 commits atrás; banco hospedado com 71 migrations, seis posteriores só em branches). Os números e snapshots abaixo são históricos e **não** descrevem o estado atual.

> **Estado atual medido em 2026-12-12:** `main` = `02ec2c4f81e15af38578d000abfdcb93988d11c8` (PR #107; a PR #102, da Etapa 3 adaptativa, foi mergeada em 2026-12-11 às 19:22 UTC, e a PR #106, da carteira, em 2026-12-12 às 03:45 UTC); Supabase hospedado com 71 migrations, última `20261212000000`, esquema idêntico ao da `main` nas 8 categorias da impressão digital; produção (Vercel) ainda em `89dcb5ff827c3fa8032a382f01fc3820492dfa18`, 37 commits atrás da `main`; PR #108 (somente documentação) aberta. Medições e limites em [CONTROLE_DE_IMPLANTACAO](CONTROLE_DE_IMPLANTACAO.md) §6. Pela regra da seção 1, I-1/I-2/I-3 passam a contar como estado 3 desde o merge da PR #102; **a contagem da seção 4 e os percentuais não foram recalculados** e continuam os de 2026-12-10. Tudo o que está abaixo desta faixa, até indicação contrária, é o **snapshot histórico de 2026-12-10**.

Snapshot de 2026-12-10, preservado como histórico (estado verificado então: `main` = `26e959888d59828a4cd05be6a688880e5a5f2ee5` (PR #101 integrado); PR #102 Draft na branch `etapa-3-adaptativo`, com I-1/I-2/I-3 em validação e fora da main; produção permanece em `89dcb5ff827c3fa8032a382f01fc3820492dfa18` (`dpl_3b7qbx4Ydt4FCz7i4ock2bbt27Yp`); Supabase hospedado com 66 migrations, última `20261210124417`; as três migrations adaptativas ainda não foram aplicadas). Atualizar a cada entrega integrada (regra no fim). Em caso de conflito com outro documento de status, este prevalece até que o outro seja corrigido; ele não altera decisões de produto, ADRs nem o histórico dos PRs.

## 1. Estados e regra de contagem

| # | Estado | Prova exigida |
|---|---|---|
| 1 | Planejada | Item no Roadmap/Blueprint |
| 2 | Especificada | Documento/ADR/contrato com critério de aceite |
| 3 | Implementada | Código/migration integrado à `main` |
| 4 | Testada | Testes automatizados (banco, unidade, navegador, sabotagem) verdes na CI |
| 5 | Revisada em segurança | Revisão **independente** (externa ao autor). Revisões internas e por outro agente de IA são registradas, mas **não** contam |
| 6 | Homologada | Fluxo exercido em ambiente representativo por quem opera, com registro (não é teste automatizado) |
| 7 | Liberada | Decisão de liberar para uso externo/comercial, com gates fechados |
| 8 | Operacional | Em uso real, com monitoramento |

Documento, migration, tabela ou feature flag não elevam o estado. Teste automatizado leva no máximo ao 4. Os estados são cumulativos: o estado de uma capacidade é o mais alto cujas provas existem, sem pular.

**Porcentagens deste painel** usam só a matriz da seção 4 (capacidades das Ondas 1 a 3 e da trilha do canal do cliente) e contam o que está no estado pedido ou acima. As marcações do `ROADMAP.md` (1.037 itens + 37 transversais) são históricas e **não** entram no cálculo.

## 2. Situação geral (snapshot histórico de 2026-12-10; o estado atual está na faixa do topo)

- **Construído e testado na main:** Ondas 1, 2 e 3 do plano de execução e a trilha do canal do cliente (PRs intitulados «Onda 4/4.1», ver seção 3) permanecem no estado documentado. **Etapa 3 adaptativa (I-1/I-2/I-3):** implementação presente na branch `etapa-3-adaptativo`, PR #102 Draft; CI e validação integrada ainda pendentes. Pela regra da seção 1, não contava como estado 3 até integrar à `main` (**integrada em 2026-12-11, PR #102**).
- **Homologado, liberado, operacional:** nada. Nenhuma capacidade passou do estado 4 para o 5 ou além. Não há usuário externo, dado real nem piloto.
- **Ondas 5 e 6:** não iniciadas como ondas (a trilha antecipada do canal do cliente cobre apenas uma parte do tema relacionamento/atendimento da Onda 5).
- **Onda 4 (pilotos externos):** bloqueada por regra até as demais ondas serem homologadas.
- **Banco hospedado `bortys-teste`:** 66 migrations aplicadas; última `20261210124417`. As migrations `20261210122523`, `20261210122536` e `20261210124417` pertencem ao trabalho integrado pelo PR #101. As novas migrations adaptativas `20261210150000`, `20261210160000` e `20261210170000` **não** constam no histórico hospedado e não foram aplicadas (**estado de 2026-12-10; em 2026-12-12 estão aplicadas, 71 migrations no hospedado**, ver [CONTROLE_DE_IMPLANTACAO](CONTROLE_DE_IMPLANTACAO.md) §6). Nenhum deploy da Etapa 3 adaptativa; dados sintéticos apenas.
- **Aplicação:** produção na Vercel (projeto `bortys`) está em `89dcb5ff827c3fa8032a382f01fc3820492dfa18` (`dpl_3b7qbx4Ydt4FCz7i4ock2bbt27Yp`, READY, 0 erros de runtime, deploy autorizado exatamente para esse SHA em 2026-12-09); inclui os blocos A1 a A5. Rollback de referência: `dpl_hKCq1CzCLJoNJvuVskAHQ5G6mAvS` (A3/A4, `2384903`). Sem liberação para uso externo, sem dado real, sem piloto.

### Contagem (matriz da seção 4) — percentuais históricos de 2026-12-10, não recalculados

Os números desta tabela são do snapshot de 2026-12-10 e **não** refletem a integração da PR #102 nem as entregas posteriores; só serão atualizados quando a matriz completa da seção 4 for recalculada.

| Medida | Resultado |
|---|---|
| Capacidades na matriz | 42 |
| No estado 3 ou acima (implementadas) | 39 de 42 (93%) |
| No estado 4 ou acima (testadas) | 38 de 42 (90%) |
| No estado 5 ou acima (revisão independente) | 0 de 42 (0%) |
| No estado 6 ou acima (homologadas) | 0 de 42 (0%) |
| Liberadas / operacionais | 0 / 0 |

Leitura: o progresso **construído** das ondas já entregues é alto; o progresso **homologado** do produto é zero, e é isso que separa o estado atual de qualquer uso externo. As Ondas 5 e 6 não têm matriz porque nenhuma capacidade própria delas foi implementada; contá-las aqui inflaria o denominador sem informação.

## 2.1 Implantação em produção (registro)

**Vigente (2026-12-10):** commit `89dcb5ff827c3fa8032a382f01fc3820492dfa18` (`main`, PR #98), `dpl_3b7qbx4Ydt4FCz7i4ock2bbt27Yp`, alvo production, região gru1, READY, 0 erros de runtime; deploy por `gitSource` no SHA exato, sem migrations nem configuração alteradas; `/entrar` responde 200 com cabeçalhos de segurança e CSP. Não validado em produção: telas autenticadas (exigiriam escrever no banco hospedado); cobertas por testes de banco, mutações, e2e e CI. Histórico anterior: A3/A4 em `2384903` (`dpl_hKCq1CzCLJoNJvuVskAHQ5G6mAvS`).

**Registro anterior (O3-11, 2026-12-07), mantido como histórico:**

Implantação vigente (O3-11 e revisão); a anterior (T-11 + T-12, `fa64426`, `dpl_7ezBca7334k4jYs9KM6L3EEFg91y`) é o ponto de reversão.

| Item | Valor |
|---|---|
| Commit | `78ce76b64ae49917f5953442f16d6844dc8b236e` (`main`, PR #84; HEAD da `main` idêntico ao commit autorizado) |
| Implantação | `dpl_EWJUskDE5j7D9DYxRbUojjXfjhwe` (READY, promovida; 0 erros de runtime) |
| Ambiente | Vercel, projeto `bortys`, alvo production, região gru1; variáveis existentes, nada alterado. Preview e Production apontam para o **mesmo** projeto Supabase (sem isolamento; a validação foi só de leitura) |
| Procedimento | Gerada sem atribuir domínio, validada só com leituras, promovida sem reconstruir, atribuição automática restaurada; autorização expressa limitada ao commit `78ce76b` |
| Validações | tsc, eslint, vitest (451), build e `npm audit` (0) sobre a `main`; CI `app` verde; 53 migrations hospedadas = repositório; `/p/<inexistente>` e slug malformado respondem 404 sem login; `/empresas` leva ao login; cabeçalhos de segurança e CSP presentes; 0 erros de runtime após a promoção |
| Não validado | Perfil publicado e fluxos autenticados na implantação (exigiria escrever no banco hospedado); cobertos por testes de banco, mutações, e2e e CI. A auditoria completa pós-merge estourou o tempo (limite de CI, corrigido com 8 partes) |
| Escopo | Deploy técnico; não é lançamento, piloto nem homologação |

## 2.2 Maturidade técnica × maturidade de produto (2026-12-09)

Dois indicadores separados. **Técnica:** banco, regras, APIs, segurança, testes, infraestrutura e integrações. **Produto:** telas, fluxos completos, automações, relatórios, usabilidade e paridade competitiva. Método, pontuação por capacidade e níveis (0–4) em [MATRIZ_CAPACIDADES.md](MATRIZ_CAPACIDADES.md).

| Indicador | Valor (21 capacidades) |
|---|---|
| Maturidade técnica | **62%** |
| Maturidade de produto | **35%** |

Leitura: a base técnica é ampla; o produto operável é estreito. Exemplo: cobrança integrada, conciliação e fiscal (A2) eram tecnicamente avançados e sem tela; o A3 deu a eles tela e fluxo ponta a ponta com o simulador (nível 2), ainda sem provedor real, lembretes, link ao cliente ou relatórios (produto 2–2,5/6). Nenhuma capacidade está em paridade (nível 3) ou diferencial (nível 4). **Regra a partir de agora:** toda entrega informa os dois indicadores das capacidades que tocou; uma capacidade só conta como «funcional» com fluxo real utilizável na interface. Próxima entrega (A3, ciclo de dinheiro como produto): ver MATRIZ §7.

## 3. Nomenclatura das ondas (resolução)

- **Onda 1–6 = plano de execução** em [ROADMAP_ONDAS.md](ROADMAP_ONDAS.md). **Onda 4 = pilotos externos** (última a executar). Essa numeração é estável.
- Os PRs #47 a #58 e #60 a #73 e a pasta `docs/onda-4/` usam «Onda 4» e «4.1» para o **canal do cliente, a camada jurídica (J1–J3) e itens de operação** (lembretes, e-mail, suporte, exportação). Isso é um **rótulo histórico**, não a Onda 4 do plano. Os títulos dos PRs e o nome da pasta não são alterados.
- Nos documentos de status, essa entrega chama-se **Trilha do canal do cliente (TCC)**. No plano de ondas ela é antecipação de parte da Onda 5 (relacionamento e atendimento) e de gates transversais da Onda 2 (LGPD, retenção, exportação). Nenhuma decisão de produto muda: o escopo e a ordem de execução permanecem os do plano.

## 4. Matriz de capacidades (Ondas 1 a 3, bloco A e TCC)

Evidências: PR (`#`), migration (`m:`), teste de banco (`tests/`), unidade (`web/tests`), navegador (`web/e2e`). Estado = seção 1.

| ID | Capacidade | Estado | Evidência | Falta para o próximo estado |
|---|---|---:|---|---|
| **Onda 1** | | | | |
| O1-1 | Modelo multiempresa, unidade, limites e ciclo de vida (ADR-0008/0009) | 4 | #1, #2, #6, #7; `test_isolation`, `test_unit_lifecycle`, `test_forced_closure`, `test_access_lifecycle` (matriz de acesso e de estado da empresa, 2026-12-09); CI 596 testes/290 sabotagens (2026-11-30) | Revisão independente (5) |
| O1-2 | Contratos de plataforma e registro de esquema (§32.2) | 4 | #1, #68; `test_schema_registry`; `contracts/` | Revisão independente (5) |
| O1-3 | Fechamento de ACL de RPCs e auditoria de leituras sensíveis | 4 | #68, #69; m:20261206120342…122636; `test_rpc_allowlist_security` | Revisão independente (5) |
| O1-4 | ICP/comprador e hipótese de preço | 1 | `onda-1/README` (reclassificado como gate pré-piloto) | Decisão do responsável com dados |
| **Onda 2** | | | | |
| O2-1 | Aplicação, login, sessão no servidor, isolamento por empresa | 4 | #8; `web/e2e/test_security`, `test_app` | Revisão independente (5); proteção de senha vazada (config externa) |
| O2-2 | Hospedagem (Vercel) e CI de ataques | 4 | #14, #15, #26 | Isolamento do Preview e regra WAF (gates P2) |
| O2-3 | Convite por e-mail, acessos, papéis e segundo fator da equipe | 4 | #17, #19, #27; `test_invitations`, `web/e2e/test_access` | Política de MFA para proprietárias/gestoras (decisão); provedor de e-mail |
| O2-4 | Painéis de módulos (empresa e Bortys) e ativação | 4 | #20; `test_modules`, `test_module_panel` | Homologação com operador (6) |
| O2-5 | Outbox, worker de eventos, saúde da fila, observabilidade | 4 | #22; `test_worker`, `test_events_audit` (inclui jitter), `web/tests/email-worker` (idempotência de envio); m:20261210122523 + m:20261210124417 (janela segura; somente HTTP 429 continua repetível após 20 h); diagnóstico em `onda-2/DIAGNOSTICO_FILAS.md` | Canal de alerta de incidente (externo) |
| O2-6 | Idioma e tema por pessoa (PT/EN) | 4 | #23; `test_preferences` | Homologação (6) |
| O2-7 | Cópia de segurança e restauração (ensaio em banco descartável) | 4 | #25; `test_backup_restore` | Backup real do plano contratado (externo/pago) |
| O2-8 | Limite de requisições (WAF) | 2 | #71; `contracts/vercel-waf.proposed.json` testado, **não aplicado** | Autorização para aplicar; verificação em produção |
| **Onda 3** | | | | |
| O3-1 | Carteira, guarda automática, entrega em lote, supervisão e rótulo por segmento | 4 | #28, #33, #36, #37; `test_customer_portfolio`, `test_team_supervision`, `test_team_term` | Homologação (6) |
| O3-2 | Clientes: lista, busca, ficha única, consentimento por canal | 4 | #29, #38; `test_customer_timeline`, `web/e2e/test_customers` | Homologação (6) |
| O3-3 | Registro de leitura inalterável | 4 | #32; `test_customer_access_log` | Revisão independente (5) |
| O3-4 | Importação por planilha (CSV/colar) com conferência e desfazer | 4 | #34, #35, #75; `test_customer_import`, `test_customer_origin` | Leitura de .xlsx; homologação (6) |
| O3-5 | União de duplicados reversível | 4 | #42; `test_customer_merge` | Homologação (6) |
| O3-6 | Contador/consultor externo e compartilhamento pontual da ficha | 4 | #39, #40; `test_accountant_profile`, `test_customer_shares` | Parecer jurídico sobre base legal do compartilhamento |
| O3-7 | Acompanhamento pós-atendimento | 4 | #41; `test_care_followups` | Homologação (6) |
| O3-8 | Catálogo, agenda, orçamento→ordem de serviço, sem dupla reserva | 4 | #66; `test_operations`, `web/e2e/test_sales`, `test_operations` | Homologação nos dois nichos (6) |
| O3-9 | Estoque e financeiro operacional | 4 | #66; `web/e2e/test_stock_finance` | Reconciliação com pagamentos (Onda 5); homologação (6) |
| O3-10 | Menu por papel e casca da empresa | 4 | #63, #66; `test_my_menu`, `web/e2e/test_roles` | Homologação (6) |
| O3-11 | Perfil público básico / site público (base: página, contato, serviços, cor, compartilhar, SEO opcional) | 4 (base) | `onda-4/26`; `test_public_profile` (18), `web/tests/profile.test.ts` (50), `web/e2e/test_z_profile`; m:20261207120000 | **C1a, C1b (PR #87, `0dbf365`) e C2 (PR #88, `d90cfa4`) feitas** (C2: agendamento público com disponibilidade real, retenção e confirmação pela equipe; `test_public_booking`, `booking.test.ts`, `availability.test.ts`, `test_zz_booking`; m:20261207160000 aplicada no Supabase hospedado pelo fluxo automático após o merge (tabelas com RLS conferidas em leitura); implementada e testada localmente, sem homologação, em produção desde o deploy de 2026-12-09 (`89dcb5f`); ver `onda-4/26`) (C1b: conversão do pedido em cliente + solicitação + orçamento rascunho, `test_public_contact_convert`; m:20261207150000, em produção desde o deploy de 2026-12-09 (`89dcb5f`)) (captação protegida: `request_public_contact`, caixa de entrada, quarentena; `test_public_contact`, `contact.test.ts`, `test_z_contact`; m:20261207140000, em produção desde o deploy de 2026-12-09 (`89dcb5f`)). Falta Turnstile, confirmação automática (regra comercial), aviso ao visitante (provedor), lista de espera, sinal/cancelamento, multi-serviço, orçamento online, logotipo, avaliações, métricas, domínio próprio: ver fila comercial em `onda-4/26`; homologação (6) |
| **Bloco A (financeiro e compras, 2026-12-08/09; dados sintéticos, nenhuma integração externa real)** | | | | |
| A1 | Contas a receber (recebível, baixa parcial/total idempotente, estorno, "atrasado" derivado) | 4 | `test_receivables` (18); bloco A1 abaixo | Homologação (6) |
| A1b | Parcelas, histórico append-only, reagendamento | 4 | bloco A1b abaixo | Homologação (6) |
| A2 | Pagamento e ciclo fiscal **simulados** (sem provedor, credencial, certificado ou dinheiro reais) | 4 | bloco A2 abaixo; m:20261209153855 | Provedor real e homologação fiscal (externos); homologação (6) |
| A3 | Ciclo de dinheiro (cobrança, taxa, reembolso, contestação, repasse, conciliação, nota) em simulador | 4 | bloco A3 abaixo | Integração real (externa); homologação (6) |
| A4 | Financeiro na ficha do cliente e caixa (CSV neutralizado) | 4 | bloco A4 abaixo; m:20261209162042 | Homologação (6) |
| A5 | Compras e contas a pagar (cotação→pedido→recebimento→estoque→pagar→caixa) | 4 | `test_purchasing` (11), `web/tests/purchasing.test.ts`, e2e `test_zz_purchasing`; m:20261209212652 | Consumo por venda/serviço alimentar o estoque (F3-4); homologação (6) |
| A6 | Materiais da ordem de serviço, custo de materiais e margem parcial (receita → baixa → custo conhecido → margem parcial → devolução) | 4 | `test_work_order_materials` (37), `web/tests/materials.test.ts` (31), e2e `test_zz_materials`; m:20261210122536 (aplicada ao Supabase hospedado; app não implantado) | Mão de obra na margem, baixa automática opcional, devolução ao fornecedor (F3-14); homologação (6) |
| **TCC (rótulo histórico «Onda 4/4.1»)** | | | | |
| T-1 | Canal do cliente C1–C4 (vínculo, convite de balcão, QR fixo, conversa em duas vias) | 4 | #43–#46; `test_customer_channel`, `test_channel_entry`, `test_channel_thread` | Homologação (6) |
| T-2 | Fila com prazo, sentinela, check-in, indicadores e encerramento (C5–C7) | 4 | #47–#49; `test_channel_sla`, `test_channel_sentinel`, `test_channel_closure` | Homologação (6) |
| T-3 | Limite de envios por pessoa | 4 | #51; m:20261204000029 | Revisão independente (5) |
| T-4 | Camada jurídica J1–J2: retenção, pedidos dos titulares, dependentes, incidentes, limpeza física | 4 | #53–#56; `test_legal_retention`, `test_data_requests`, `test_guardians`, `test_incidents` | Revisão jurídica externa (gate para dados reais) |
| T-5 | Fila e envio de e-mail; lembretes de agendamento | 3 | #57, #60, #61; `test_email_queue`, `test_email_dispatch`, `test_booking_reminders` testados, **envio desligado** (sem domínio nem provedor) | Provedor/domínio (externo), depois testar envio real |
| T-6 | Acesso do suporte com consentimento | 4 | #67; `test_support_access`, `web/e2e/test_support` | Revisão independente (5) |
| T-7 | Cópia completa da empresa ao fim do contrato, com prova de consistência | 4 | #72, #73; `test_company_export`, `web/e2e/test_z_export`; m:20261206130000 e 140000 | Revisão jurídica do conteúdo exportado; homologação (6) |
| T-8 | Origem do dado e importação com prévia (proveniência) | 4 | #75; `test_customer_origin`, `web/tests/import.test.ts`, `web/e2e/test_customers`; m:20261206150000 | Homologação (6); leitura de .xlsx |
| T-9 | Transferência entre profissionais | 4 | `onda-4/23`; `test_customer_transfer`, `web/tests/customers.test.ts`, `web/e2e/test_customers`; m:20261206160000 | Homologação (6); transferência em lote |
| T-10 | Trilha de direitos por empresa | 4 | `onda-4/24`; `test_company_features`, `web/tests/modules.test.ts`, `web/e2e/test_team_panels`; m:20261206170000 | Homologação (6); mais recursos no catálogo |
| T-11 | Anexos tipados (infraestrutura genérica, só metadados) | 4 | `onda-4/25`; `test_attachments` (16), `web/e2e/test_z_field`; m:20261207100000 | Armazenamento privado e varredura de malware (externos) antes de aceitar arquivo; homologação (6) |
| T-12 | Atendimento em campo (visita, check-in, desfecho, retorno, orientação ao cliente) | 4 | `onda-4/25`; `test_field_visits` (21), `web/tests/field.test.ts`, `web/e2e/test_z_field`; m:20261207110000 | Captura de coordenadas na interface; homologação (6) |

### 4.1 Paridade competitiva (diretriz permanente, 2026-12-08)

Estado: **avaliação concluída e registrada; nenhuma paridade ou superioridade comprovada contra concorrente em fluxo completo.** Matriz, bloqueadores por segmento, quantificação de substituição e registro de lacunas (G1–G20) em [PARIDADE_COMPETITIVA.md](PARIDADE_COMPETITIVA.md); evidência bruta em `pesquisa-competitiva/` (fontes oficiais limitadas: Reclame Aqui, G2 e Reddit inacessíveis; profundidade de agenda dos concorrentes pendente de trial/demo). Bloqueadores: fiscal, pagamentos, comissão/repasse, pacotes, prontuário e pacotes verticais. Segmento mais próximo: serviços externos/campo. Próximo: trilha «Serviço comercial».

**Bloco A1 — contas a receber (P0, 2026-12-08): implementado e testado localmente; sem homologação; em produção desde o deploy de 2026-12-09 (`89dcb5f`), sem uso externo.** Recebível (cobrança ou sinal) de orçamento aprovado, ordem sem orçamento ou avulso; baixa parcial/total idempotente por chave; estorno espelhado no ledger; cancelamento só sem baixas; "atrasado" derivado do vencimento; soma dos recebíveis ativos nunca passa do total do orçamento; o recebimento antigo de ordem concluída não se acumula com recebível; permissões finance.read/write/reverse e módulo de financeiro; cópia da empresa inclui as duas tabelas. Evidência: `tests/test_receivables.py` (18, com concorrência de baixas, chave repetida e estornos), `web/tests/receivables.test.ts`, `web/e2e/test_zz_receivables.py`, 22 sabotagens de banco e 5 do app detectadas; migração `20261208120000_receivables.sql` (aplicada no Supabase hospedado após o merge; histórico). Fora do escopo do A1 (continuam abertos): gateway/PIX e conciliação (A2, depende de provedor), nota fiscal, parcelamento em várias cobranças por origem, aprovação digital (A3), relatórios (A4). Limite conhecido: cliente com exclusão atendida (LGPD) não recebe mais escritas no recebível, por regra geral da guarda de exclusão.

**Bloco A1b — consolidação das contas a receber, antes do A2 (P0, 2026-12-08): implementado e testado localmente; sem homologação; em produção desde o deploy de 2026-12-09 (`89dcb5f`), sem uso externo, nenhuma integração externa.** O que o A1 deixava aberto foi fechado: (1) **parcelas** (1 a 60 por operação, vencimentos independentes, divisão com sobra na última ou valores informados, tudo ou nada; o limite de "uma cobrança ativa por orçamento" virou "uma parcela ativa por posição", e os recebíveis do A1 viraram parcela 1 de 1 sem mudar valor, vencimento, baixa ou lançamento); (2) **histórico** append-only de abertura, recebimento, estorno, reagendamento e cancelamento; (3) **reagendamento** com motivo; (4) **cancelamento** com motivo, por parcela ou por plano, recusado enquanto houver baixa, e **cancelamento do orçamento aprovado** que leva junto as parcelas sem baixa (e é recusado com dinheiro recebido); (5) **relatório** de recebíveis (em aberto, atraso, inadimplência, envelhecimento, recebido líquido por meio, maiores valores em atraso) e **conferência interna** recebível × baixas × ledger; (6) **estrutura para o A2 sem integração**: origem da baixa (manual/externa), taxa e vínculo com `payment_references`, com recebível, tentativa, transação, liquidação e documento fiscal separados em [MODELO_RECEBIVEIS.md](MODELO_RECEBIVEIS.md). Tela: parcelamento na criação e na cobrança do orçamento, reagendar, cancelar com motivo, cancelar todas as parcelas, histórico e relatório. Evidência: `tests/test_receivables.py` (18) e `tests/test_receivables_installments.py` (22, incluindo plano, histórico, quadro de atraso, cancelamento do orçamento em unidade em encerramento e estrutura externa), `web/tests/receivables.test.ts`, `web/e2e/test_zz_receivables.py` (3), 49 sabotagens de banco e de rota novas e 5 do app, migração `20261208200000_receivables_installments.sql` (aplicada no Supabase hospedado após o merge; histórico). **Motor de auditoria corrigido:** o isolamento não tinha `web/src`, então os testes de contrato de rotas e de RPCs literais reprovavam em qualquer sabotagem e a "detecção" era falsa; agora o isolamento copia `web/src`, uma conferência de sanidade reprova a auditoria se o isolamento não reproduzir o ambiente (ela já pegou um erro real, `open_receivable` sem guarda reconhecida), há sabotagens que provam a detecção de falha de rota, e a auditoria completa passou de 8 para 16 partes, sem reduzir cobertura. **Continua pendente (A2 em diante):** gateway/Pix/boleto, webhooks, conciliação externa, estorno e chargeback do provedor, nota fiscal, aprovação digital (A3), comissões/repasses (B), pacotes/créditos/assinaturas (C). Limites conhecidos: cliente com exclusão atendida (LGPD) não recebe mais escritas no recebível; as parcelas ainda não aparecem na linha do tempo do cliente (a união de cadastros não move recebíveis, que continuam no cadastro de origem).

**Bloco A2 — pagamento integrado e ciclo fiscal, sem provedor real (2026-12-09): implementado e testado localmente; sem homologação; em produção desde o deploy de 2026-12-09 (`89dcb5f`), sem uso externo, nenhuma credencial, certificado ou dinheiro reais.** Matriz de paridade e princípios em [A2_PARIDADE.md](A2_PARIDADE.md). Implementado: (1) **contas de provedor** por empresa/unidade, canal pagamento ou fiscal, só referência do segredo, modo `live` recusado pela estrutura; (2) **tentativas de pagamento** (Pix, boleto, cartão) presas ao saldo do recebível, idempotentes, uma viva por meio, criadas por um trabalhador com lease, recuo exponencial e desistência visível; (3) **caixa de entrada de eventos** com chave (conta, id do evento), entrega "pelo menos uma vez", tolerância à ordem (o estado só avança; atrasado é guardado como "stale"), eventos dependentes adiados, fila morta com pendência; (4) **baixa por pagamento confirmado** (origem externa, taxa, vínculo com `payment_references`, lançamento no ledger) que **não** equivale a liquidação; (5) **reembolso parcial/total e chargeback** espelhados no ledger sem passar de pago, contestação aberta/ganha/perdida; (6) **liquidação (repasse)** conciliada por tentativa; divergência de valor, taxa ou item desconhecido vira **pendência de conciliação**, nunca ajuste silencioso, e pagamento confirmado sem repasse no prazo aparece em varredura; (7) **documento fiscal** (NFS-e/NF-e/NFC-e) em máquina de estados com eventos append-only, rejeição com código, substituição, cancelamento solicitado/assíncrono e contingência, separado do pagamento (cancelar a cobrança é recusado com nota autorizada); (8) **camada TypeScript**: contrato de adaptador (`web/src/lib/payments`), simulador determinístico com assinatura HMAC, rota de aviso `/api/webhooks/payments/[conta]` (confere assinatura sobre o corpo cru, lista fixa de campos, resposta idêntica para conta inválida/desligada/modo live) e rota do trabalhador `/api/worker/payments` (Bearer + `PAYMENTS_PROCESSING=on`, desligada por padrão). Evidência: `tests/test_payments_a2.py` (22, com concorrência, ordem trocada, reembolso antes da confirmação, evento morto, conciliação, ciclo fiscal e isolamento entre empresas), `web/tests/payments.test.ts` (16), 8 sabotagens novas detectadas, 17 sabotagens existentes reapontadas para as funções recriadas, migração `20261209100000_payments_a2.sql` (aplicada no Supabase hospedado só após o merge e conferida somente por leitura). **Pendente e dependente do responsável:** escolha e contratação do provedor de pagamento e do fiscal, credenciais, certificado digital A1, política de taxas/prazos, homologação em sandbox real, agendamento do trabalhador e ligação da tela (a tela de cobrança por Pix/boleto e a lista de notas ainda não existem: as RPCs de leitura estão prontas e na lista de exposição sem consumidor). Limites: o simulador é a única implementação; adaptadores de provedor real exigem as credenciais acima; nenhum evento real foi recebido.

**Bloco A3 — ciclo de dinheiro como produto, simulador apenas (2026-12-09): implementado e testado localmente; sem homologação; em produção desde o deploy de 2026-12-09 (`89dcb5f`), sem uso externo.** Nova tela `financeiro/cobranca` (contas de provedor simuladas; cobrança por Pix/boleto/cartão/link a partir da parcela em aberto, com chave de idempotência; cancelamento; pagamento com taxa, reembolso parcial/total, contestação; repasse correto ou com taxa diferente; resumo de conciliação, pendências com resolução justificada e eventos não processados; nota fiscal com histórico, autorização/rejeição simuladas e cancelamento com motivo ≥15 caracteres) e atalho no financeiro. O painel do simulador só aparece com `PAYMENTS_SIMULATOR_UI=on`, segredo e URL do trabalhador, e cada ação passa antes por `payments_simulator_gate` (migration `20261209153855`: exige escrita no financeiro e conta ativa em modo simulador; modo real continua recusado). Evidências: `tests/test_payments_a2.py` (+gate), `test_isolation`, `test_schema_registry` (consumidor da tela, 12 funções saíram da lista de exposição pendente), `web/tests/payments-ui.test.ts`, e2e `web/e2e/test_zz_payments.py` (cobrança → pago com taxa → reembolso parcial → reembolso excedente vira pendência → repasse com taxa diferente → pendência resolvida → nota autorizada → cancelamento com motivo; isolamento entre empresas); o e2e achou e corrigiu a lacuna do substituto local (12 funções ausentes). **Limitações:** nenhum provedor, emissor ou certificado real; sem lembrete/reenvio automático, sem link de pagamento ao cliente, sem tela em ficha do cliente, sem relatórios próprios nem conciliação por extrato; A2/A3 não são comercialmente completos.

**Bloco A4 — financeiro ligado ao cliente e caixa (2026-12-09): implementado e testado localmente; sem homologação; em produção desde o deploy de 2026-12-09 (`89dcb5f`), sem uso externo.** Seção «Financeiro do cliente» na ficha (a receber, em atraso, já pago, último pagamento, parcelas, cobranças e notas, por unidade, só para quem lê o financeiro), tela `financeiro/caixa` (recebido, estornado, taxas do provedor, líquido, por forma e por dia, previsão das 8 próximas semanas, período de até um ano) com exportação CSV neutralizada contra fórmulas, e escolha do cliente na conta avulsa (com busca por nome, e-mail ou telefone). Migration `20261209162042` (`customer_finance`, `cash_report`: leitura, com permissão e isolamento). Evidências: `tests/test_finance_views.py` (3), `web/tests/cash-csv.test.ts`, e2e `web/e2e/test_zz_cash.py` (ficha, caixa, CSV, período inválido, outra empresa 404) e regressão dos e2e de recebíveis e pagamentos. **Limitações:** sem DRE, sem conciliação por extrato, sem lembretes de cobrança (dependem de provedor de envio). Classe B (dependência externa): provedor de pagamento/fiscal reais, envio de lembretes (e-mail/WhatsApp) e extrato bancário.

**Bloco A5 — compras e contas a pagar (2026-12-09): implementado e testado localmente; sem homologação; em produção desde o deploy de 2026-12-09 (`89dcb5f`), sem uso externo.** Ciclo necessidade → cotação → aprovação → pedido → recebimento → estoque → conta a pagar → caixa, com custo médio, aprovação por segunda pessoa acima do limite, parcelas, estorno e caixa com saídas. Migration `20261209212652` (14 tabelas, 25 funções). Evidências: `tests/test_purchasing.py` (11, com concorrência), `web/tests/purchasing.test.ts`, e2e `test_zz_purchasing.py`. Detalhes e classificação B/C em [MODELO_COMPRAS](MODELO_COMPRAS.md). Migration aplicada no Supabase hospedado em 2026-12-09 (versão `20261209212652`, conferida só por leitura) e código em produção no deploy `89dcb5f`.

## 5. Relatório por onda

### Onda 1 — Definições
- **Escopo aprovado:** definições, contratos, modelo de referência, ADRs, auditoria competitiva (33 itens do plano).
- **Concluídas (até estado 4):** O1-1, O1-2, O1-3. **Parcial:** nenhuma. **Não iniciada:** O1-4 (ICP/preço, reclassificado como gate pré-piloto).
- **Gates técnicos abertos:** revisão independente de segurança/LGPD; proteção contra senhas vazadas; política MFA; limite de login compartilhado; confirmação de cadastro público; credenciais de e-mail/worker; alerta de incidente (ver [onda-1/README](onda-1/README.md) e [onda-2/README](onda-2/README.md)).
- **Dependências externas:** revisor independente; Supabase (configuração de Auth); advogado.
- **Construção e testes:** concluídas. **Homologação:** não aplicável ao modelo isolado; vale pelas ondas seguintes. **Liberação externa:** não.
- **Critério objetivo de fechamento:** O1-1 a O1-3 no estado 5 (revisão independente registrada e achados tratados) e O1-4 decidida.

### Onda 2 — Fundação
- **Escopo aprovado:** empresas isoladas, autenticação, permissões, auditoria, painel admin, ativação de módulos, eventos, observabilidade, temas e idiomas.
- **Concluídas (estado 4):** O2-1 a O2-7. **Parcial:** O2-8 (proposta testada, não aplicada). **Não iniciado:** nenhum dos oito passos executáveis.
- **Gates abertos:** WAF não aplicado; isolamento do Preview não provado (P2); limite de login compartilhado; MFA de proprietárias/gestoras; senha vazada; cadastro público; provedor de e-mail; alerta de incidente; revisão independente; backup real; retenção de eventos.
- **Evidência:** PRs #5–#27, #71; testes `test_backup_restore`, `test_worker`, `test_invitations`; e2e de acesso e segurança.
- **Dependências externas:** domínio, provedor de e-mail, plano da Vercel/Supabase (pago, sem autorização), revisor independente.
- **Critério de fechamento:** gate do plano (dois tenants isolados, permissões no servidor, convite/revogação, backup restaurado, CI bloqueando) **mais** os gates acima fechados e a homologação (6) de O2-1 a O2-8 com dados sintéticos.

### Onda 3 — Núcleo operacional
- **Escopo aprovado:** clientes, catálogo, agenda, orçamento, ordem de serviço, estoque, financeiro operacional, importação, links seguros, perfil público básico.
- **Estado 4 (construídas e testadas, sem homologação):** O3-1 a O3-3, O3-5 a O3-8, O3-10; **O3-11 só na base** (a evolução comercial está na fila de `onda-4/26`). **Parciais, registrados separadamente:** O3-4 (importação `.xlsx` pendente; CSV e colar funcionam), O3-9 (reconciliação de pagamentos pendente, depende da Onda 5; prioridade alta no Roadmap assim que houver provedor de pagamento).
- **Gates abertos:** homologação dos fluxos dos dois nichos por quem opera; parecer jurídico sobre compartilhamento e contato pós-atendimento; decisões comerciais (tipos de assento).
- **Evidência:** PRs #28–#42, #63, #66; testes de banco e e2e listados na matriz.
- **Critério de fechamento:** gate do plano (fluxos dos dois nichos ponta a ponta sem dupla reserva ou duplicidade sob concorrência) homologado (6) e as pendências acima resolvidas. **A Onda 3 não está homologada nem encerrada:** faltam a leitura de `.xlsx` (O3-4), a reconciliação de pagamentos (O3-9) e a homologação externa, que segue bloqueada (pilotos e homologação externa são proibidos até decisão do responsável).

### Onda 4 — Pilotos externos (37 itens)
- **Escopo aprovado:** validar o produto completo com 1–2 empresas de dois perfis distintos.
- **Concluído:** 0. **Parcial:** 0. **Não iniciada.** O rótulo «Onda 4» nos PRs #47–#73 **não** é esta onda (seção 3).
- **Entrada somente após:** Ondas 1, 2, 3, 5 e 6 homologadas; revisão jurídica LGPD e contratos de tratamento; ICP/comprador e hipótese de preço; segurança e recuperação demonstradas.
- **Critério de fechamento:** o do plano (operação sem sistemas paralelos indevidos, métricas de uso/retenção/disposição a pagar medidas, defeitos corrigidos).

### Onda 5 — Expansão e capacidades de produto (314 itens)
- **Concluídas:** 0 de 314 como onda. **Antecipado:** T-1 a T-7 cobrem parte de relacionamento/atendimento (mensagens, lembretes), sem portal/site, pagamentos, assinaturas, comissões, crescimento, Assistant ou agentes.
- **Não iniciada:** portal e site completos, pagamentos, assinaturas, comissões, crescimento, Assistant e agentes.
- **Gate aberto:** o plano exige contratos da Onda 3 homologados (6) antes de abrir trilhas.
- **Dependências externas:** provedor de pagamento, domínio, provedores de IA (autorização e custo).
- **Critério de fechamento:** cada capacidade do Roadmap implementada, testada, revisada em segurança e homologada.

### Onda 6 — Ecossistema e escala (339 itens)
- **Concluídas:** 0. **Não iniciada.**
- **Dependências externas:** credenciais, contratos, certificações e autorizações de terceiros (registradas separadamente, nunca simuladas).
- **Critério de fechamento:** capacidades da Bortys implementadas e testadas; conectores com sandbox homologados.

## 6. Bloqueios reais

| Bloqueio | Responsável | Efeito |
|---|---|---|
| Revisão independente de segurança e LGPD | responsável (contratação) | Nada passa ao estado 5 |
| Homologação por quem opera | responsável + operador | Nada passa ao estado 6 |
| Domínio e provedor de e-mail | responsável | T-5 permanece desligado; convite e lembrete reais |
| Config. do Supabase Auth (senha vazada, cadastro público) e desligar auto-aplicação de migrations | responsável (painel) | Gates de Auth; aplicação controlada |
| Autorização para regra WAF e decisão sobre o Preview | responsável | O2-8 e P2 |
| Política de MFA, tipos de assento, preço | responsável | Decisões comerciais |
| Parecer jurídico (compartilhamento, contato pós-atendimento, exportação) | advogado | Gate de dados reais |
| Bucket privado e varredura de malware (envio real de arquivos); sem eles anexos guardam só metadados | responsável (infra) | T-11 não aceita bytes |
| Remoção dos ramos `docs/roadmap-em-ondas` e `catalogo-agenda` | responsável | Higiene |

## 7. Próximo marco de desenvolvimento

1. **Imediato (sem dependência externa):** base da Onda 3 construída e testada (T-9 a T-12 e O3-11 base; O3-4 `.xlsx` e O3-9 reconciliação abertas); próximo item do backlog 4.1 conforme dependências, mais pesquisa competitiva contínua. A experiência Solo/autônomo segue só especificada.
2. **Depois:** próximas capacidades do backlog 4.1 conforme dependências.
3. **Marco de homologação (depende do responsável):** rodada de homologação de O2-1 a O3-10 com dados sintéticos, operada por quem usa; é o que move a coluna 6 da matriz.
4. **Só então:** abrir trilhas da Onda 5 conforme o plano.

## 8. Regra de atualização

A cada entrega integrada: (a) ajustar o estado e a evidência da linha afetada na seção 4; (b) recalcular a contagem da seção 2 contando as linhas por estado; (c) mover bloqueios e próximo marco; (d) nunca subir um estado sem a prova da seção 1; (e) registrar rebaixamentos quando um defeito reabrir a capacidade. Os READMEs de cada onda e o `ROADMAP_ONDAS.md` apontam para este painel e não repetem porcentagens.

**Checkpoint de sincronização de migrations (2026-12-09, pós-A5).** O Supabase CLI casa cada arquivo com o histórico hospedado pelo **número de versão** (prefixo do nome do arquivo), não pelo nome. Três migrations aplicadas pelo MCP receberam versão do relógio do servidor, diferente da do arquivo: `payments_simulator_gate` (arquivo `…200000` → remoto `20261209153855`), `finance_customer_cash` (`…300000` → `20261209162042`) e `purchasing_payables` (`…400000` → `20261209212652`). Correção sem tocar no banco: os três arquivos foram renomeados para a versão que o Supabase registrou (a ordem relativa não muda, conteúdo idêntico, nenhum DDL reaplicado). O gate de migrações (`tools/migration_check.py`) recusa renomear migração integrada; a única exceção, só de nome, é `supabase/realigned.json` (conteúdo idêntico byte a byte ao da main, validado no CI e testado em `tests/test_ci_gates.py`). Verificação: 62 arquivos locais × 62 versões remotas, mesma versão e mesmo nome em todos; `supabase migration list` não deixa nenhuma como pendente. Regra daqui em diante: ao aplicar pelo MCP, nomear o arquivo local com a versão que `list_migrations` devolver, no mesmo PR.
