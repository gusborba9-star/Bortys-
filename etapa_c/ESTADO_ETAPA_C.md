# Etapa C — estado real (2026-12-14)

| Dimensão | Estado |
|---|---|
| Publicado | Branch `etapa-c-final` (candidata) e `etapa-c-validacao-ci` (validação); commits listados em `RELATORIO_FINAL_ETAPA_C.md` |
| Testado | PostgreSQL 17.12 (51 testes + volume) e Supabase local real, CLI 3.6.0, PostgreSQL 17.12 (41 verificações), no CI do GitHub; PostgreSQL 16.15 local (51 testes) |
| Integrado à `main` | **Não** (PR #111 aberto, sem merge; aguarda revisão e autorização) |
| Implantado | **Não** se aplica: são scripts operacionais, sem deploy na Vercel nem migration no Supabase hospedado |
| Executado no hospedado | **Não** (nenhuma conexão nem backup contra o Supabase hospedado) |

## O que é recuperável
Banco Postgres (public, app, auth, storage — metadados, supabase_migrations), papéis, permissões, donos, extensões, lista de jobs do pg_cron (recriação manual dos jobs, com comparação job a job), com verificação de todas as linhas.

## O que exige reconstrução externa
Arquivos binários do Storage; secrets, chaves e variáveis; Edge Functions; configuração do Auth (provedores, SMTP, URLs); domínios e Vercel; senhas dos papéis; backup contínuo (PITR).

## Defeitos reais encontrados só no Supabase real e corrigidos
1. `supabase_migrations` ausente no destino novo (restauração falhava).
2. Default privileges permissivos do Supabase davam `anon` EXECUTE em funções e privilégios de tabela aos objetos restaurados (regressão de segurança).
3. `verify.sql` dependia do `search_path` do papel.
4. Antes, no ensaio sintético: ACL do próprio dono não era comparada.

## Pendências externas verdadeiras
- Comparar os papéis do Supabase **hospedado** com os do local (consulta de leitura bloqueada pelo classificador do ambiente; precisa de autorização específica).
- Primeira conexão e primeiro backup reais no hospedado: só com autorização específica (3A leitura; 3B backup), com as credenciais do usuário.
