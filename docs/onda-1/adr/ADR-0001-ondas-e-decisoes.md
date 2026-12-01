# ADR-0001 — Execução em ondas e decisões D1 a D7

- **Data:** 2026-11-29
- **Estado:** vigente para D1–D6; D7 reafirmada e corrigida pela ADR-0011 em 2026-11-30

## Contexto
O Roadmap tem 1.041 itens e conflitos entre MVP estreito, primeiro fluxo e número de segmentos. A direção definida é construir todo o escopo, validar com 1 a 2 empresas de pelo menos dois perfis operacionais distintos e ativar módulos pelo painel admin. Pet shop e assistência técnica são referências iniciais de cobertura, não limite de mercado.

## Decisão

> **Correção de vigência (2026-11-30):** a linha D7 e a sequência abaixo foram inconsistentes com a direção registrada no Roadmap de Ondas e com a decisão do responsável do produto. A D7 correta é construir o escopo completo antes dos pilotos. A interpretação de MVP estreito com pilotos ao fim da Onda 3 não foi mantida e está supersedida pela ADR-0011. Esta correção evita que este ADR histórico continue orientando execução incorreta.

| # | Decisão |
|---|---|
| D1 | Perfis de referência iniciais: pet shop e assistência técnica/manutenção. A seleção final dos pilotos considera cobertura de jornadas e diversidade operacional; clínicas e outros segmentos podem ser avaliados quando os controles aplicáveis estiverem homologados. |
| D2 | Assistência valida o fluxo de serviços (Roadmap §32.1); pet shop valida a cadeia com estoque (§33.4), no lugar da farmácia. |
| D3 | Onda 3 entrega link seguro de aprovação e status e perfil público básico; portal e site completos ficam na Onda 5. |
| D4 | Pilotos escolhidos por cobertura de jornadas, diversidade operacional, potencial econômico, custo de servir e prontidão regulatória. Entrevistas são complementares e acionadas para lacunas específicas, não exigência prévia nem gate de construção. |
| D5 | Itens P0 de ondas posteriores são especificados no início da própria onda; o que mudar o modelo de dados é antecipado. |
| D6 | Next.js, Supabase e Vercel (ver ADR-0002). |
| D7 | Construir e homologar todo o escopo aprovado no Blueprint e no Roadmap antes dos pilotos externos. O MVP é um marco técnico de integração, não redução do escopo. A ativação de módulos é governada pelo painel administrativo. |

## Sequência
Ondas 1 → 2 → 3 → Ondas 5 e 6 em paralelo conforme contratos e dependências → Onda 4 (pilotos), conforme [ROADMAP_ONDAS](../../ROADMAP_ONDAS.md). A Onda 2 não depende de entrevistas nem da definição final do ICP. A auditoria competitiva sustenta a validação da categoria; hipóteses operacionais são verificadas por contratos, testes representativos, telemetria e homologação. Entrevistas só são usadas quando houver uma pergunta relevante que não possa ser respondida por essas evidências.

## Consequências
- Maior investimento antes da validação externa. Mitigação: homologação interna por módulo, ciclo de vida próprio e liberação comercial governada (ADR-0005 e ADR-0011).
- Dois itens de implementação do §32.2 saem da Onda 1: runtime de integração (Onda 2) e canal do cliente no navegador (Onda 3).
