# BORTYS — Plano de execução em ondas

**Status:** aprovado em 2026-11-29. Onda 1 em andamento; nada está em produção.

**Direção definida:** construir todo o escopo, validar com 1 a 2 empresas de dois nichos distintos e ativar ferramentas e módulos pelo painel admin.

Este documento define a **ordem de execução**. O [Roadmap](ROADMAP.md) continua sendo o backlog detalhado: itens, gates e marcações de progresso ficam lá. `§N` é uma seção dele; sufixos indicam etapa ou trilha.

## Regra de ativação de módulos

Seguindo a seção 44.4 do [Blueprint](BLUEPRINT.md), cada módulo tem estado próprio: projetado → implementado → testado → revisado em segurança → homologado → liberado comercialmente → contratado → ativado no tenant → operacional (ou degradado/suspenso). O painel admin só ativa o que foi liberado. Feature flag não comprova que algo está pronto.

## Progresso

| Onda | Concluídos | Situação |
|---|---|---|
| 1 — Definições | 29 de 33 | 4 itens e parte do gate dependem de conversas com empresas ([evidências](onda-1/README.md)) |
| 2 — Fundação | 5 de 190 | próxima |
| 3 — Núcleo operacional | 4 de 124 | não iniciada |
| 4 — Pilotos | 0 de 37 | não iniciada |
| 5 — Expansão | 0 de 314 | não iniciada |
| 6 — Ecossistema | 0 de 339 | não iniciada |

## Onda 1 — Definições (33 itens)

Resolver os conflitos entre documentos; confirmar nichos, empresas e stack; modelo de dados e contratos que condicionam a fundação; registros de decisão (ADRs).

- **Concluídos:** 29 de 33 ([evidências](onda-1/README.md))
- **Entra:** agora.
- **Sai:** gate da Fase 0, ajustado às decisões abaixo.
- **Blocos:** Fase 0 · §18-A · §22-A · §24-A · §32.2

## Onda 2 — Fundação (190 itens)

Empresas isoladas, login, permissões, auditoria, painel admin com ativação de módulos, eventos, observabilidade, temas e idiomas.

- **Concluídos:** 5 de 190
- **Entra:** definições da Onda 1 que não dependem de empresas; as entrevistas seguem em paralelo.
- **Sai:** gate da Fase 1: dois tenants de teste isolados, permissões no servidor, backup restaurado e CI bloqueando falhas. Um módulo de exemplo ativa e desativa sem vazamento nem perda de histórico.
- **Blocos:** Fase 1 · §14 (fundação) · §18-B · §18-G · §24-B · §25-C · §25-E · §26.1 · §26.5 · §26.6 · §27.6 · §33.1 · §33.3 · §35.1 · §35.2 · §36.1 · §36.2 · §36.3 · §37.1 · §37.2 · §37.3 · §37.4 · §37.7 · §32.2 (runtime de integração)

## Onda 3 — Núcleo operacional (124 itens)

Clientes, catálogo, agenda, orçamento, ordem de serviço, estoque, financeiro básico e importação de dados, link seguro de aprovação e status e perfil público básico.

- **Concluídos:** 4 de 124
- **Entra:** saída da Onda 2.
- **Sai:** os dois fluxos dos nichos funcionam de ponta a ponta em teste; zero dupla reserva sob concorrência; evento repetido não duplica estoque nem lançamento. Aqui os estados financeiros (§30.3, §31.3) são só registro; provedores e split entram na Onda 5.
- **Blocos:** Fase 2 · §18-C · §19-3 · §22-C · §23-J · §24-E · §25-A · §25-B · §30.2 · §30.3 · §31.1 · §31.2 · §31.3 · §32.1 · §33.2 · §33.4 · §32.2 (canal do cliente)

## Onda 4 — Pilotos (37 itens)

1 a 2 empresas de dois nichos em uso real, com onboarding, orientação, métricas e correções.

- **Concluídos:** 0 de 37
- **Entra:** saída da Onda 3.
- **Sai:** gates das Fases 2 e 3: a empresa opera o processo sem planilha paralela; uso recorrente, disposição a pagar e custo de suporte medidos.
- **Blocos:** Fase 3 · §33.8 · §35.3 · §35.5 · §35.8

## Onda 5 — Expansão (314 itens)

Portal e site completos, canal de relacionamento, atendimento, pagamentos, assinaturas, comissões, crescimento, assistente e agentes.

- **Concluídos:** 0 de 314
- **Entra:** saída da Onda 3; corre em paralelo com a Onda 4. Liberação a clientes só após os achados do piloto que afetem o módulo.
- **Sai:** o gate da seção original de cada módulo.
- **Blocos:** Fases 4, 5, 6 · §14 (experiência, monetização e métricas) · §15 · §18-D · §18-E · §18-F · §19-1 · §19-2 · §19-4 · §19-5 · §21-A · §21-B · §21-C · §21-D · §22-B · §22-D · §22-E · §22-F · §22-G · §23-I · §23-K · §23-M · §24-C · §24-D · §25-F · §30.4 · §30.5 · §30.6 · §31.4 · §31.5 · §31.7 · §31.8 · §32.3 · §33.5 · §33.6 · §33.7 · §34.1 · §34.2 · §35.6 · §35.7 · §36.4 · §36.5 · §37.5 · §37.6

## Onda 6 — Ecossistema (339 itens)

Integrações, agente local, low-code avançado, marketplace, escala Enterprise e setor público.

- **Concluídos:** 0 de 339
- **Entra:** núcleo validado na Onda 4. Itens externos dependem de credenciais, contratos e homologação de terceiros.
- **Sai:** o gate da seção original; nada é declarado disponível sem autorização e teste.
- **Blocos:** Fases 7, 8, 9 · §11-A · §11-B · §11-C · §16 · §22-H · §23-L · §24-F · §24-G · §25-D · §25-G · §25-H · §26.2 · §26.3 · §26.4 · §27.1 · §27.2 · §27.3 · §27.4 · §27.5 · §28.1 · §28.2 · §28.3 · §28.4 · §28.5 · §29.1 · §29.2 · §29.3 · §29.4 · §29.5 · §29.6 · §29.7 · §30.7 · §30.8 · §30.9 · §30.10 · §31.6 · §32.4 · §33.9 · §34.3 · §34.4 · §34.5 · §35.4

## Transversal — vale em todas as ondas

- **Blocos com itens (37):** §10 · §12 · §13 · §30.1 · §31.10 · §32.6
- Também valem as regras, métricas, riscos, critérios de priorização e sequências recomendadas sem itens marcáveis.
- Testes de isolamento, autorização, concorrência e falha fazem parte de cada onda.

**Cobertura:** 1037 itens nas ondas + 37 transversais = 1074 itens do Roadmap.

> **Rebaseline em 2026-11-30:** a decisão D7 abaixo foi supersedida pela **ADR-0010**. A direção ativa deixa de ser “construir todo o escopo antes dos pilotos” e passa a ser entrega incremental de um fluxo comercial completo, com expansão guiada por evidência. A [Matriz de redução de escopo e execução](EXECUTION_REDUCTION_MATRIX.md) é a referência de profundidade P0/P1/P2. Os totais de itens abaixo representam backlog mapeado, não volume que precisa ser implementado antes da primeira venda.

## Decisões aprovadas em 2026-11-29

| # | Questão | Decisão |
|---|---|---|
| D1 | Quais nichos e empresas? | Pet shop e assistência técnica/manutenção. Empresas dependem de quem aderir. |
| D2 | §32.1 pede um fluxo de serviços; §33.4 pede cadeia com estoque em cenário tipo farmácia. | Assistência valida §32.1; pet shop valida a cadeia de §33.4, no lugar da farmácia. |
| D3 | Blueprint §12 põe portal e página pública no MVP; o Roadmap, na Fase 4. | Onda 3: link seguro de aprovação e status, e perfil básico. Onda 5: portal e site completos. |
| D4 | Fases 0 e 3 falam em 2–3 segmentos, 5–10 entrevistas por segmento e 5–10 pilotos. | Dois nichos e 1–2 pilotos (já definido). Uma empresa por nicho; manter algumas entrevistas, pois a amostra é pequena. |
| D5 | Itens marcados como P0 em §26–§29, §30.4, §31.4, §34 e §35 ficam nas Ondas 4 a 6. | Especificar cada um no início da sua onda; antecipar para a Onda 1 o que alterar o modelo de dados. |
| D6 | Stack não definida. | Next.js, Supabase e Vercel. |
| D7 | README e Blueprint §12 pedem um MVP estreito antes de expandir; a direção é construir todo o escopo. | O MVP vira o marco de entrada dos pilotos (fim da Onda 3). |

Registro: [ADR-0001](onda-1/adr/ADR-0001-ondas-e-decisoes.md).
