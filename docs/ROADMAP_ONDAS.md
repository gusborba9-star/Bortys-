# BORTYS — Plano de execução em ondas

**Versão:** 1.1

****Estado atual (2026-12-16):** o estado de `main`, produção, banco hospedado, migrations pendentes e a cadeia de PRs está em [CONTROLE_DE_IMPLANTACAO §0](CONTROLE_DE_IMPLANTACAO.md) (`main` = `c762217`; produção em `89dcb5f`, 51 commits atrás; banco hospedado com 71 migrations, seis posteriores só em branches). Os números e snapshots abaixo são históricos e **não** descrevem o estado atual.

**Status (reconciliado em 2026-12-06):** o status oficial, por capacidade e por onda, está em [PAINEL_DE_PROGRESSO.md](PAINEL_DE_PROGRESSO.md); este documento define apenas ordem e gates. Resumo: Ondas 1, 2 e 3 construídas e testadas na CI (PRs #1–#69 e entregas seguintes); nada homologado, liberado ou operacional; Ondas 5 e 6 não iniciadas; Onda 4 (pilotos) bloqueada por regra. Os PRs intitulados «Onda 4/4.1» (#47–#73) pertencem à trilha do canal do cliente, não à Onda 4 de pilotos. Nenhuma produção ou acesso externo liberado.

**Direção aprovada:** construir e homologar o escopo completo definido no Blueprint e no Roadmap antes dos pilotos externos. Os pilotos serão realizados com 1 a 2 empresas de dois nichos distintos. A ativação comercial de módulos será progressiva e governada pelo painel administrativo; isso controla exposição e contratação, não reduz o escopo de construção.

Este documento define a ordem de execução. O Roadmap mantém o backlog detalhado, itens e gates. Os identificadores das ondas são estáveis; a ordem efetiva considera dependências e não precisa coincidir com a numeração.

## Ordem efetiva de execução

Onda 1 → Onda 2 → Onda 3 → Ondas 5 e 6 em trilhas paralelas conforme dependências → Onda 4.

- Onda 1 fecha definições, contratos e modelo.
- Onda 2 entrega a fundação executável.
- Onda 3 entrega o núcleo operacional integrado.
- Ondas 5 e 6 completam presença digital, relacionamento, inteligência, integrações, marketplace e capacidades de escala/ecossistema, com paralelização somente quando contratos e dependências estiverem estáveis.
- Onda 4 é a validação externa final do escopo completo; não é o gatilho para decidir se funcionalidades já especificadas serão construídas.

## Diretriz permanente de paridade competitiva (2026-12-08)

Vincula todas as ondas: [PARIDADE_COMPETITIVA.md](PARIDADE_COMPETITIVA.md). Nenhum segmento é considerado competitivo sem fluxos essenciais implementados, testados e integrados com profundidade equivalente ou superior à das alternativas consolidadas; lacunas têm registro e decisão (§7 do documento). **Sequência dentro das Ondas 5 e 6** (sem criar onda nova): (1) «Receber e faturar» (pagamentos, conector fiscal, conciliação mínima); (2) «Serviço comercial» (comissão/repasse, pacotes e assinaturas, lista de espera, sinal, recorrência, avisos); (3) «Campo e evidência» (app/offline, checklist e foto, veículo/ativo tipado); (4) pacotes verticais sobre o Core (saúde, vet/pet, lavanderia); API/conectores e Assistant em paralelo quando os contratos de eventos estiverem estáveis. Piloto (Onda 4) só em segmento sem bloqueador no §5 do documento.

**Estado do bloco A (2026-12-08):** A1 (contas a receber sem gateway) e A1b (parcelas, histórico, reagendamento, cancelamento com motivo, relatório, conferência e estrutura para o A2) estão **implementados e testados localmente**, sem integração externa e sem homologação (em produção desde 2026-12-09, sem uso externo); modelo em [MODELO_RECEBIVEIS.md](MODELO_RECEBIVEIS.md). A2 (pagamento integrado, caixa de webhooks, conciliação, reembolsos/chargebacks e ciclo fiscal com adaptadores e simulador) está **implementado e testado localmente** em 2026-12-09, sem provedor real. **Pendente:** provedor de pagamento e fiscal, credenciais, certificado e homologação (responsável); (a tela de cobrança e de notas foi entregue no A3; A3 a A5 estão concluídos como descrito abaixo); blocos B–F permanecem abertos.

**A3 (2026-12-09): ciclo de dinheiro como produto (simulador) implementado e testado localmente** — tela de cobrança, conciliação e notas com fluxo ponta a ponta em navegador; provedor/emissor reais, lembretes, link ao cliente, ficha do cliente e relatórios continuam pendentes (ver `MATRIZ_CAPACIDADES.md`). **A4 (2026-12-09): financeiro ligado ao cliente e caixa** implementado e testado localmente (empilhado sobre o A3). Próximo: A5 contas a pagar, compras e estoque; depois comissão/repasse e DRE.

**A5 (2026-12-09): compras e contas a pagar implementado e testado localmente** — ver [MODELO_COMPRAS](MODELO_COMPRAS.md); NF-e, envio ao fornecedor e extrato bancário são classe B; lotes/validade e portal do fornecedor, classe C.

## Diretrizes permanentes de execução e diferenciação (2026-12-09)

Vinculam todas as ondas: entrega completa por capacidade, pendências A/B/C, níveis L1–L5 com três maturidades e regra de deploy em [EXECUTION_GOVERNANCE.md §8](EXECUTION_GOVERNANCE.md); superioridade e otimização em [PARIDADE_COMPETITIVA.md §1A](PARIDADE_COMPETITIVA.md). Não criam onda nova nem alteram a sequência.

## Regra de ativação de módulos

Seguindo a seção 44.4 do Blueprint, cada módulo percorre estados próprios: projetado → implementado → testado → revisado em segurança → homologado → liberado comercialmente → contratado → ativado no tenant → operacional (ou degradado/suspenso). O painel admin só ativa o que foi liberado. Feature flag, tela oculta ou registro no banco não comprovam prontidão.

A plataforma pode ter módulos concluídos e homologados ainda desativados para determinado tenant por plano, direito, dependência, rollout ou decisão administrativa. A desativação não pode contornar autorização no backend nem comprometer histórico e integridade.

## Progresso documental e de referência

> **Histórico.** A tabela abaixo conta marcações do plano, não entregas. O progresso real (implementado, testado, homologado) está no [painel](PAINEL_DE_PROGRESSO.md); os números abaixo não devem ser citados como porcentagem de conclusão.

| Onda | Concluídos | Situação |
|---|---:|---|
| 1 — Definições | 29 de 33 marcações originais | Modelo de referência e ADR-0009 fechados; PR #68 integrado. PR #69 (integrado, `e5034a5`) consolidou a revisão de RPCs, autenticação, LGPD e homologação. A fundação estrutural está pronta; os gates de segurança/identidade/entrega e revisão independente continuam abertos antes de dados reais ou acesso externo. |
| 2 — Fundação | 5 de 190 marcados no plano de referência | Os números são marcações do plano, não entregas. Etapas executáveis 1–8 foram concluídas em 2026-12-01; acesso externo permanece bloqueado pelos gates transversais. |
| 3 — Núcleo operacional | 4 de 124 marcados no plano de referência | modelo/contratos iniciais; não representam fluxos de aplicação executáveis |
| 5 — Expansão e capacidades de produto | 0 de 314 | construir antes dos pilotos; paralelizar por dependência |
| 6 — Ecossistema e escala | 0 de 339 | construir antes dos pilotos; dependências externas registradas |
| 4 — Pilotos | 0 de 37 | última onda; inicia após escopo completo homologado |

Os números representam marcações documentais e de modelo de referência no Roadmap, não software já entregue. Itens marcados nas Ondas 1, 2 e 3 não comprovam aplicação, API, tela ou implantação em produção. O status executável deve ser demonstrado por código integrado e evidência de homologação.

## Onda 1 — Definições (33 itens)

Fechar decisões, contratos e modelo de referência que condicionam a fundação. A auditoria competitiva sustenta a validação da categoria e orienta a cobertura de capacidades; a Onda 1 não depende de entrevistas comerciais.

**Registro histórico do fechamento original:**
- Concluídos no plano original: 29 de 33 marcações; os quatro itens comerciais/de descoberta foram transferidos para gates posteriores, não apagados.
- Decisões de borda do ADR-0009: política aprovada e implementada no SQL/contratos; 596/596 testes PostgreSQL 17 e 290/290 sabotagens aprovados na CI `auditoria` (run 46541133521).
- O fechamento original autorizou iniciar a Onda 2 após a integração das PRs #1, #2 e #4. Essa autorização histórica não substitui a revisão por onda agora adotada.

**Atualização da auditoria de 2026-12-06:**
- O modelo de referência e as três decisões do ADR-0009 permanecem fechados; não foi identificada necessidade de reescrever o SQL-base.
- PR #68 foi integrado à `main` (merge commit `0c142ff6e1d025807965618f9e1256f287b9b7f5`). O PR #69 (integrado) corrigiu documentação e adiciona migrações de ACL, inventário de exceções RPC, teste cross-tenant para as 49 RPCs e teste de regressão para os 199 `SECURITY DEFINER` autenticados.
- Revisão SQL atual: 212 funções públicas; 205 `SECURITY DEFINER`; 0 executáveis por `anon`; 206 executáveis por `authenticated`; 0 `SECURITY DEFINER` sem `search_path` fixado. 49 RPCs excepcionais foram revisadas estaticamente por guardas e categorias; a suíte de integração usa parte delas.
- Autenticação e pré-produção não estão fechadas: proteção contra senhas vazadas desativada; política MFA de proprietários/gestores não definida; limite de tentativas por IP compartilhado; cadastro público precisa de confirmação no painel; e-mail/worker sem credenciais/implantação; alerta proativo de incidentes não homologado.
- Revisão independente externa de segurança/LGPD, validação jurídica dos prazos e bases, teste de carga/recuperação e E2E em deployment pré-produção continuam gates.
- PR #69 está integrado e a CI está verde. **Permanece vedado liberar usuários externos antes do fechamento dos gates de segurança/identidade.** As Ondas 2 e 3 foram construídas depois desta auditoria sem violar a regra, pois seguem com dados sintéticos e sem acesso externo.

## Onda 2 — Fundação (190 itens)

Empresas isoladas, autenticação, permissões, auditoria, painel admin, ativação de módulos, eventos, observabilidade, temas e idiomas.

- Marcações do plano: 5 de 190 (histórico, ver painel). As etapas executáveis 1 a 8 estão concluídas conforme [onda-2/README](onda-2/README.md), incluindo ensaio de backup/restauração em banco descartável; isso não substitui cópia real do plano contratado nem a revisão de segurança/LGPD antes de dados reais.
- Gate: dois tenants de teste isolados; permissões no servidor; login, convite e revogação; backup restaurado; CI bloqueando falhas; módulo de exemplo ativa/desativa sem vazamento nem perda de histórico. A revisão jurídica/operacional LGPD deve estar concluída antes de qualquer uso de dados pessoais reais; desenvolvimento e homologação anteriores usam dados sintéticos.

## Onda 3 — Núcleo operacional (124 itens)

Clientes, catálogo, agenda, orçamento, ordem de serviço, estoque, financeiro operacional, importação, links seguros e perfil público básico.

- Marcações do plano: 4 de 124 (histórico). Construídas e testadas as fatias 1–18 da [trilha da Onda 3](onda-3/README.md); perfil público (O3-11, só a base) e origem do dado construídos e testados; **abertos:** leitura de `.xlsx` (O3-4), reconciliação de pagamentos (O3-9), evolução comercial do perfil e homologação, que segue bloqueada (ver painel).
- Gate: fluxos dos dois nichos funcionam ponta a ponta em teste; nenhuma dupla reserva ou duplicidade de estoque/lançamento sob concorrência e repetição; estados e auditoria íntegros.
- Esta onda entrega o núcleo operacional, não autoriza iniciar os pilotos externos.

## Onda 5 — Expansão e capacidades de produto (314 itens)

Portal e site completos, relacionamento, atendimento, pagamentos, assinaturas, comissões, crescimento, Assistant, agentes e capacidades comerciais.

- Concluídos: 0 de 314.
- Entra após contratos e serviços-base da Onda 3; trilhas podem executar em paralelo quando não houver dependência não resolvida.
- Gate: cada capacidade prevista no Roadmap implementada, integrada, testada, revisada em segurança e homologada em ambiente representativo; recursos ainda não liberados permanecem protegidos por ciclo de vida e entitlements.

## Onda 6 — Ecossistema e escala (339 itens)

Integrações, agente local, CDC, low-code governado, marketplace, escala Enterprise e capacidades para setor público.

- Concluídos: 0 de 339.
- Entra após os contratos de Core, eventos, autorização, conectividade e observabilidade; trilhas independentes podem ser paralelizadas.
- Gate: capacidades da Bortys implementadas e testadas; conectores com sandbox/contratos disponíveis homologados; dependências de terceiros (credenciais, contratos, certificações e autorização pública) registradas separadamente e nunca simuladas como concluídas. Recursos sem autorização externa permanecem indisponíveis para produção.

## Onda 4 — Pilotos externos (37 itens)

> **Nomenclatura.** «Onda 4» designa exclusivamente esta onda de pilotos. Os PRs #47–#73 e a pasta `docs/onda-4/` usam «Onda 4/4.1» como rótulo histórico da trilha do canal do cliente (antecipação de parte da Onda 5 e de gates da Onda 2). Ver [painel, seção 3](PAINEL_DE_PROGRESSO.md).

Validar o produto completo com 1 a 2 empresas de pelo menos dois perfis operacionais distintos. Pet shop e assistência técnica/manutenção são referências iniciais, não limites de mercado; clínicas e outros segmentos podem ser selecionados quando controles, jornadas e implantação estiverem prontos.

- Entra somente após Ondas 1, 2, 3, 5 e 6 concluídas nos respectivos gates; escopo completo integrado e homologado; segurança e recuperação demonstradas; revisão jurídica LGPD e contratos de tratamento concluídos para os dados usados; onboarding, suporte e métricas preparados.
- Antes de entrar: ICP/comprador e hipótese de preço documentados; seleção dos pilotos justificada por cobertura de jornadas, potencial econômico, custo de servir, maturidade regulatória e capacidade de implantação. Dados de mercado e auditoria competitiva são insumos; entrevistas não são requisito fixo.
- Sai: empresas conseguem operar os fluxos pertinentes sem sistemas paralelos indevidos; uso, confiabilidade, ativação, retenção inicial, suporte, custo de implantação e disposição a pagar são medidos. Observação e entrevistas estruturadas são usadas apenas para explicar lacunas reveladas pela telemetria ou pela operação.
- Correções: defeitos, lacunas comprovadas e ajustes de usabilidade identificados nos pilotos são corrigidos antes da liberação comercial ampla. Os pilotos não são usados para decidir se capacidades já aprovadas no Blueprint serão construídas.

## Transversal — vale em todas as ondas

- Blocos com itens (37): Roadmap §§10, 12, 13, 30.1, 31.10 e 32.6.
- Isolamento, autorização, concorrência, idempotência, privacidade, auditoria, observabilidade e recuperação fazem parte de cada entrega.
- Contratos e dependências devem ser fechados antes de iniciar a fatia que os consome.
- Paralelizar trabalho somente quando interfaces, ownership, migrações e critérios de aceite estiverem estáveis.
- Uma auditoria consolidada por etapa; reabrir revisão apenas por mudança material, falha ou evidência nova.

**Cobertura de referência:** 1.037 itens distribuídos nas ondas + 37 transversais = 1.074 itens do Roadmap.

## Decisão D7 e histórico

A D7 aprovada em 2026-11-29 permanece vigente: construir o escopo completo antes dos pilotos e usar o MVP como marco de prontidão para entrada nos pilotos. A interpretação de que a entrega incremental deveria adiar capacidades para depois dos pilotos, registrada na ADR-0010, foi parcialmente supersedida pela ADR-0011.

Registro original: ADR-0001. Decisão atual: ADR-0011.


## Sequência do bloco A (reconciliada em 2026-12-09)

Executado, na ordem: **A1/A1b** contas a receber; **A2** pagamento integrado e ciclo fiscal (sem provedor real); **A3** ciclo de dinheiro como produto (simulador); **A4** financeiro na ficha do cliente e relatório de caixa; **A5** compras, recebimento, estoque e contas a pagar (ver [MODELO_COMPRAS](MODELO_COMPRAS.md)). Todos em produção desde 2026-12-09, sem homologação e sem uso externo.

Itens antes numerados como A4/A5/A6 e ainda **não** feitos, agora sem letra fixa e tratados no programa de fechamento ([MATRIZ_FECHAMENTO](MATRIZ_FECHAMENTO.md)): comissão/repasse e pacotes; relatórios gerenciais e DRE; pacotes verticais por demanda de piloto; Assistant (leitura e preparação); mobile/offline com o campo. Cada entrega informa maturidade técnica e de produto; só vira «funcional» com fluxo utilizável na interface.
