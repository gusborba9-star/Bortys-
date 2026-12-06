# BORTYS — Plano de execução em ondas

**Versão:** 1.1

**Status:** direção vigente reafirmada em 2026-11-30. Modelo de referência da Onda 1 corrigido e validado: 596/596 testes PostgreSQL 17 e 290/290 sabotagens detectadas (CI `auditoria`, run 46541133521). PRs #1, #2 e #4 integradas à `main`; Onda 2 em execução: em 2026-12-01 o modelo virou migrações e foi aplicado ao banco definitivo provisório (ADR-0012), só com dado sintético; o esqueleto do app (login, sessão e leitura isolada) está em `web/`, testado na CI e com prévia hospedada de acesso restrito (etapa 4 concluída); nenhuma produção foi liberada.

**Direção aprovada:** construir e homologar o escopo completo definido no Blueprint e no Roadmap antes dos pilotos externos. Os pilotos serão realizados com 1 a 2 empresas de dois nichos distintos. A ativação comercial de módulos será progressiva e governada pelo painel administrativo; isso controla exposição e contratação, não reduz o escopo de construção.

Este documento define a ordem de execução. O Roadmap mantém o backlog detalhado, itens e gates. Os identificadores das ondas são estáveis; a ordem efetiva considera dependências e não precisa coincidir com a numeração.

## Ordem efetiva de execução

Onda 1 → Onda 2 → Onda 3 → Ondas 5 e 6 em trilhas paralelas conforme dependências → Onda 4.

- Onda 1 fecha definições, contratos e modelo.
- Onda 2 entrega a fundação executável.
- Onda 3 entrega o núcleo operacional integrado.
- Ondas 5 e 6 completam presença digital, relacionamento, inteligência, integrações, marketplace e capacidades de escala/ecossistema, com paralelização somente quando contratos e dependências estiverem estáveis.
- Onda 4 é a validação externa final do escopo completo; não é o gatilho para decidir se funcionalidades já especificadas serão construídas.

## Regra de ativação de módulos

Seguindo a seção 44.4 do Blueprint, cada módulo percorre estados próprios: projetado → implementado → testado → revisado em segurança → homologado → liberado comercialmente → contratado → ativado no tenant → operacional (ou degradado/suspenso). O painel admin só ativa o que foi liberado. Feature flag, tela oculta ou registro no banco não comprovam prontidão.

A plataforma pode ter módulos concluídos e homologados ainda desativados para determinado tenant por plano, direito, dependência, rollout ou decisão administrativa. A desativação não pode contornar autorização no backend nem comprometer histórico e integridade.

## Progresso documental e de referência

| Onda | Concluídos | Situação |
|---|---:|---|
| 1 — Definições | 29 de 33 marcações originais | Os 4 itens originalmente ligados à descoberta comercial foram reclassificados: ICP/comprador e preço vão aos gates pré-piloto; jornadas específicas serão verificadas por telemetria e homologação/pilotos. Não bloqueiam a Onda 2. As três decisões ADR-0009 estão implementadas e validadas no modelo de referência; PRs #1, #2 e #4 integradas à `main`. |
| 2 — Fundação | 5 de 190 marcados no plano de referência | contratos/decisões preliminares; não representam aplicação, deploy ou fundação executável |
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
- A potencialização atual atualiza o Blueprint, Schema Registry v2, cobertura de páginas/handlers/RPCs e testes de segurança de funções públicas. A execução está concentrada no PR #68.
- Foram identificadas 49 funções públicas executáveis por `authenticated` sem consumidor no Schema Registry. Não há execução por `anon`, e todas as funções `SECURITY DEFINER` têm `search_path` vazio; a classificação dessas funções e a revisão de autorização interna continuam gates antes de usuários externos.
- **A Onda 2 só começa depois de o PR #68 passar na CI, ser revisado e integrado à `main`.** As pendências comerciais, jurídicas e de homologação permanecem nos gates apropriados.

## Onda 2 — Fundação (190 itens)

Empresas isoladas, autenticação, permissões, auditoria, painel admin, ativação de módulos, eventos, observabilidade, temas e idiomas.

- Concluídos no plano de referência: 5 de 190. As etapas executáveis são acompanhadas em [onda-2/README](onda-2/README.md): 1 a 7 concluídas em 2026-12-01; falta a 8 (cópia de segurança e restauração).
- Gate: dois tenants de teste isolados; permissões no servidor; login, convite e revogação; backup restaurado; CI bloqueando falhas; módulo de exemplo ativa/desativa sem vazamento nem perda de histórico. A revisão jurídica/operacional LGPD deve estar concluída antes de qualquer uso de dados pessoais reais; desenvolvimento e homologação anteriores usam dados sintéticos.

## Onda 3 — Núcleo operacional (124 itens)

Clientes, catálogo, agenda, orçamento, ordem de serviço, estoque, financeiro operacional, importação, links seguros e perfil público básico.

- Concluídos no plano de referência: 4 de 124.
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
