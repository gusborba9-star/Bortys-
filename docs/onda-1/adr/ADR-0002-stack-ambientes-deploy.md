# ADR-0002 — Stack, ambientes e deploy

- **Data:** 2026-11-29
- **Estado:** aceito (stack); custos de plano pendentes de decisão do responsável

## Decisão
| Camada | Escolha |
|---|---|
| Aplicação | Next.js 16 (App Router) com TypeScript, em Node.js LTS. Fixar a versão no lockfile e aplicar as correções de segurança. |
| Banco, autenticação e arquivos | Supabase (PostgreSQL), região de São Paulo |
| Hospedagem | Vercel, com funções na mesma região do banco |
| Arquitetura | Monólito modular; banco compartilhado com RLS (Blueprint §7.1 e §33.11) |
| Processos assíncronos | Outbox no PostgreSQL consumida por worker; sem broker externo até haver medida que justifique |

## Ambientes
| Ambiente | Banco | Dados |
|---|---|---|
| Local e CI | PostgreSQL descartável | sintéticos |
| Homologação | projeto Supabase próprio | sintéticos |
| Produção | projeto Supabase próprio | reais |

Enquanto não houver dado real, vale o banco único provisório do [ADR-0012](ADR-0012-banco-unico-provisorio-e-migracoes.md).

Nunca copiar dado real para desenvolvimento. Segredos ficam nas variáveis de ambiente dos provedores. `service_role` não recebe privilégio nas tabelas e funções do modelo: processos de servidor usam o papel `bortys_worker` ou concessão nomeada. O caminho do usuário usa o papel `authenticated`.

## Deploy
1. Mudança em branch com pull request.
2. CI obrigatório: tipos, testes, ataques de isolamento, varredura de segredos e dependências.
3. Migrações aditivas aplicadas antes do código; toda mudança incompatível tem plano de reversão.
4. Produção somente ao fim de uma etapa, após homologação.

## Verificação em projeto Supabase real
Feito em 2026-11-29 ([registro](../09-validacao-supabase.md)):
- privilégios padrão que o Supabase concede a `anon`, `authenticated` e `service_role` removidos pelo modelo e conferidos;
- avisos de segurança sem erros.

A verificar na Onda 2:
- `request.jwt.claims` e a claim `aal` se comportam, com o login real, como no modelo de referência;
- o schema `app` não é exposto pela API;
- primeira migração aplicada como `postgres`, com a conferência repetida;
- avisos de desempenho (relacionamentos sem índice).

## Custos
O plano gratuito (Hobby) da Vercel é restrito a uso pessoal e não comercial ([diretrizes](https://vercel.com/docs/limits/fair-use-guidelines)); o uso comercial exige plano pago. Custos de Supabase e Vercel por ambiente devem ser aprovados antes da criação dos projetos.
