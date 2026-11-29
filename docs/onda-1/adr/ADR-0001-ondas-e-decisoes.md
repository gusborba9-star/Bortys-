# ADR-0001 — Execução em ondas e decisões D1 a D7

- **Data:** 2026-11-29
- **Estado:** aceito (D1 a D7 aprovadas pelo responsável do produto; a sequência foi delegada à engenharia)

## Contexto
O Roadmap tem 1.041 itens e conflitos entre MVP estreito, primeiro fluxo e número de segmentos. A direção definida é construir todo o escopo, validar com 1 a 2 empresas de dois nichos e ativar módulos pelo painel admin.

## Decisão
| # | Decisão |
|---|---|
| D1 | Nichos: pet shop e assistência técnica/manutenção. Empresas ainda indefinidas: depende de quais aderirem. |
| D2 | Assistência valida o fluxo de serviços (Roadmap §32.1); pet shop valida a cadeia com estoque (§33.4), no lugar da farmácia. |
| D3 | Onda 3 entrega link seguro de aprovação e status e perfil público básico; portal e site completos ficam na Onda 5. |
| D4 | Uma empresa por nicho; manter algumas entrevistas. |
| D5 | Itens P0 de ondas posteriores são especificados no início da própria onda; o que mudar o modelo de dados é antecipado. |
| D6 | Next.js, Supabase e Vercel (ver ADR-0002). |
| D7 | O MVP estreito passa a ser o marco de entrada dos pilotos, no fim da Onda 3. |

## Sequência
Ondas 1 → 2 → 3 → (4 em paralelo com 5) → 6, conforme [ROADMAP_ONDAS](../../ROADMAP_ONDAS.md). A Onda 2 não depende de segmento e pode começar enquanto as entrevistas acontecem. A Onda 3 só congela detalhes de fluxo depois de ouvir ao menos a primeira empresa de cada nicho; sem isso, é construída sobre hipóteses e isso fica registrado.

## Consequências
- Mais código sem validação de mercado do que em um MVP estreito. Mitigação: cada módulo tem estado próprio e só é liberado com evidência (ADR-0005).
- Dois itens de implementação do §32.2 saem da Onda 1: runtime de integração (Onda 2) e canal do cliente no navegador (Onda 3).
