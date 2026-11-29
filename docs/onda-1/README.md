# Onda 1 — Definições

**Situação em 2026-11-29:** 29 de 33 itens concluídos. Os 4 abertos dependem de conversas com empresas. Nada disto está em produção.

| Bloco | Concluídos | Evidência |
|---|---|---|
| Fase 0 | 6 de 10 | tabela abaixo |
| §18-A Reuso | 7 de 7 | [03](03-capacidades-compartilhadas.md), [ADR-0006](adr/ADR-0006-reuso-tysvora.md), testes |
| §22-A Regras estruturais | 7 de 7 | [04](04-regras-operacionais.md) (agenda e livro também testados) |
| §24-A Contexto e esquema | 6 de 6 | [05](05-contexto-schema-autorizacao.md), registro e verificador |
| §32.2 Contratos | 3 de 3 | [06](06-contratos-de-plataforma.md), modelo e testes |

Dois itens do §32.2 que exigem aplicação (runtime de integração e canal do cliente) passaram para as Ondas 2 e 3. Por isso a onda tem 33 itens, e não 35.

## Complementos
- [Fluxo principal e escopo dos pilotos](07-escopo-mvp.md)
- [Antecipações no modelo para ondas futuras](08-antecipacoes-do-modelo.md)
- [Empresa legal, unidades e limites contratados](adr/ADR-0008-hierarquia-e-limites.md)

## Fase 0
| Item | Situação |
|---|---|
| Escolher segmentos-piloto | ✅ pet shop e assistência técnica ([ADR-0001](adr/ADR-0001-ondas-e-decisoes.md)) |
| Entrevistar empresas | ⬜ [roteiro pronto](01-nichos-jornadas-e-entrevistas.md) |
| Mapear jornadas reais e exceções | ⬜ hipóteses prontas |
| Definir ICP e comprador | ⬜ proposta a aprovar e confirmar |
| Selecionar o fluxo principal | ✅ [fluxo e escopo](07-escopo-mvp.md) |
| Stack, ambientes e deploy | ✅ [ADR-0002](adr/ADR-0002-stack-ambientes-deploy.md) |
| Modelo de dados inicial | ✅ `db/reference` |
| LGPD e classificação | ✅ requisitos em [02](02-dados-e-lgpd.md); falta revisão jurídica |
| Hipótese de preço e disposição a pagar | ⬜ decisão do responsável |
| ADRs | ✅ [adr/](adr/) |

**Gate da Fase 0:** fluxo priorizado, arquitetura, stack e escopo de entrada dos pilotos definidos. **Segue aberto:** segmentos justificados por evidência e comprador confirmado.

## Testes
```
pip install pytest "psycopg[binary]" jsonschema
tools/test_db.sh -c tests/pytest.ini
```
Requer PostgreSQL 16 instalado. Cria um banco descartável e o remove ao final.

Cobrem isolamento entre contas e entre empresas legais, limites contratados, unidade desativada, privilégios, elevação de acesso, ativação de módulos, estados, concorrência (agenda, estoque, estorno, proprietários, eventos, idempotência), falha e repetição, auditoria, registro de esquemas e reversão do modelo.

São 204 testes. Também foram removidas ou enfraquecidas, uma por vez, 46 proteções do modelo; a suíte falhou em todos os casos (verificação feita à parte, ainda não automatizada no repositório).

## Falhas encontradas no próprio modelo e corrigidas
1. Convite podia virar acesso sem aceite, passando por “suspenso”.
2. Gatilhos privilegiados podiam revelar a situação de registros de outra empresa.
3. Total do orçamento em rascunho podia ser sobrescrito pelo cliente.
4. Quem atuava em uma unidade podia sondar a agenda e o estoque de outra.
5. Estado dos módulos de uma empresa era consultável por quem não era dela.
6. Data de criação podia ser forjada.
7. Orçamento podia ser enviado com validade infinita.
8. Ordem concluída podia ser alterada.
9. Quem não era da empresa podia segurar a trava de administração dela.
10. Não havia empresa legal: clientes eram compartilhados por toda a conta (Blueprint §31.8 não considerado no primeiro congelamento).
11. Não havia limite contratado: a conta criava unidades e acessos sem teto.
12. Na primeira versão do bloqueio de unidade desativada, uma função privilegiada sem vínculo do usuário (como um futuro link externo) gravaria mesmo assim.

## Limites conhecidos
- Testado em PostgreSQL local, não em um projeto Supabase.
- Não houve revisão nem teste de invasão por terceiro independente.
- Sem desempenho medido com volume.
- Os limites contratados não impedem várias lojas usando uma unidade cadastrada nem login compartilhado ([ADR-0008](adr/ADR-0008-hierarquia-e-limites.md)).
- Ainda não existem: limite de requisições, links seguros, cofre de segredos, arquivos, MFA para administradores de empresa, aprovação dupla, acesso de suporte controlado, retenção e eliminação de dados.
- Ver também os limites do [ADR-0003](adr/ADR-0003-multiempresa-e-autorizacao.md).
