# Escopo da cópia: o que é, o que não é e o que o procedimento NÃO restaura

Esta é uma **cópia lógica do banco PostgreSQL** do projeto Supabase. **Não é uma cópia integral do projeto.** Ela basta para
reconstruir os dados e a estrutura do banco; não basta, sozinha, para recriar o projeto Supabase inteiro nem o serviço no ar.

## 1. O que a cópia contém (e a verificação confere)

| Parte | Como | Conferido na restauração |
|---|---|---|
| `public` e `app` (dados e estrutura da Bortys, permissões, RLS, funções, gatilhos) | `pg_dump -Fc` | estrutura por categoria + soma de **todas as colunas de todas as linhas**, por tabela |
| `auth` (usuários, identidades, MFA, desafios, sessões, refresh tokens, auditoria, SSO/SAML se existirem) | `pg_dump -Fc` (esquema + dados) | soma de todas as colunas de todas as linhas, por tabela (inclui hash de senha e segredo TOTP, sem imprimi-los) |
| `storage` (**só metadados no banco**: buckets, objetos como linhas, migrations do Storage) | `pg_dump -Fc` | idem |
| `supabase_migrations` (ledger das migrations) | `pg_dump -Fc` | idem + comparação com o repositório |
| Agendamentos `pg_cron` (nome, horário, comando, ativo) | CSV cifrado | só a contagem é informada; recriar e conferir contra as migrations |
| Papéis: nome, atributos, participação em outros papéis | SQL gerado, **sem senha** | atributos e participação dos papéis do conjunto dinâmico (7 fixos + donos e grantees de ACL + fecho transitivo das participações, ex.: `dashboard_user`, `supabase_admin`); papel pré-existente no destino que diverge interrompe a restauração |
| Permissões de esquemas, tabelas, sequências e funções; privilégios padrão | SQL gerado | por nome de papel, em todos os esquemas cobertos |
| Extensões (nome, versão, esquema) | lista | versões das extensões de usuário |
| Sequências | dentro dos dumps | o último valor cobre o maior valor da coluna (o valor exato muda com o uso) |

Tudo é gravado **cifrado com `age`** (nenhum arquivo em claro com hash de senha ou segredo MFA vai ao disco) e a verificação de
origem sai do **mesmo snapshot** das cópias, então login de usuário durante o backup não gera falso alarme.

## 2. O que a cópia NÃO contém e o procedimento NÃO restaura

Cada item abaixo precisa de outra fonte (painel, exportação própria ou repositório) e **não é reconstruído por este procedimento**:

1. **Arquivos do Storage** (os objetos em si). Hoje há 0 objetos, mas a cópia não os cobre; havendo arquivos, é preciso cópia própria (API/S3 do Storage).
2. **Configuração do Auth**: provedores de login, Site URL e Redirect URLs, SMTP e modelos de e-mail, política de senha (inclui proteção contra senhas vazadas), regras de MFA, duração de sessão, CAPTCHA, limites de taxa, hooks. Ficam no painel, não no banco. Têm que ser documentadas e reaplicadas à mão.
3. **Segredos e chaves do projeto**: JWT secret/chaves de assinatura, chaves publicável e secreta (API keys), senha do banco, `CRON_SECRET` etc. Um projeto **novo** tem chaves e URL **novas**: as variáveis da Vercel precisam ser atualizadas e todos os tokens/sessões antigos deixam de valer (todos entram de novo; o MFA cadastrado continua, pois o segredo TOTP vem na cópia).
4. **Senhas dos papéis do banco** (`authenticator`, `postgres`, `bortys_worker` etc.): a cópia guarda nome e atributos, nunca a senha.
5. **Edge Functions e seus segredos**, **Vault** (`supabase_vault`: hoje 0 segredos, e o conteúdo é cifrado com chave do servidor), **webhooks de banco**, **drenos de logs**.
6. **Extensões gerenciadas pela plataforma** (`pg_cron`, `supabase_vault`, `pg_stat_statements`): não são recriadas por este procedimento; no Supabase já existem. O histórico de execuções do cron (`cron.job_run_details`) também não é copiado.
7. **Parâmetros do servidor e de papéis** (`ALTER ROLE ... SET`, ajustes do Postgres), publicações do Realtime, restrições de rede, SSL obrigatório, domínio próprio, tamanho/região do projeto, plano e backups do próprio Supabase.
8. **Fora do Supabase**: variáveis e domínios da Vercel, integração GitHub↔Supabase↔Vercel, regras do repositório. Estão no código/painéis, não aqui.
9. **Estado em tempo de execução**: conexões, sessões do pooler, jobs em andamento.

## 3. Duas formas de restaurar (ambas ensaiadas; a execução real só com o GoTrue/Storage reais é do seu computador)

- `RESTORE_MODE=banco_vazio` — PostgreSQL puro e vazio: a cópia cria `auth` e `storage`. Serve para provar integridade.
- `RESTORE_MODE=plataforma_existente` — Supabase local (`supabase start`): `auth`/`storage` já foram criados pelo GoTrue/Storage; só entram os **dados**. As tabelas de versão dos próprios serviços (`auth.schema_migrations`, `storage.migrations`) ficam as do destino; **se a versão local diferir da hospedada, a verificação reprova** e aponta a tabela. Essa é a prova de compatibilidade com o Auth real.

## 4. Pré-requisitos

- `pg_dump`/`pg_restore` na **mesma versão principal (17) ou maior** que o servidor; o script recusa versão menor.
- Session pooler (porta 5432) ou conexão direta; **não** o Transaction pooler (o snapshot único não existe nele).
- `age` instalado; chave pública no backup, chave privada guardada em outro lugar (gerenciador de senhas); sem ela a cópia é irrecuperável.
- Senha: arquivo de senhas do libpq (0600) ou digitada no terminal; nunca em argumento, URL, chat ou repositório.

## Atualização — fechamento da Etapa C
- **Donos (ownership):** `--no-owner` entrega tudo ao usuário que restaura. `propriedade.sql` (gerado da origem) reaplica donos de schemas, tabelas, funções (inclusive SECURITY DEFINER) e tipos; `verify.sql` compara dono, secdef, proconfig, leakproof e ACL (incluindo as do dono).
- **Verificação em fluxo:** SHA-256 por linha, somado em 4 faixas de 64 bits (independe de ordem, memória constante). Não usa `string_agg` em dados.
- **pg_cron:** `cron_compare.py` compara job a job (equivalente/ausente/divergente/adicional), nunca agenda nada e não imprime o comando. Saída 4 = dados aprovados e cron pendente.
- **Extensões:** falha real interrompe (saída 2); nada mascarado.
- **Destino:** validação positiva: `RESTORE_SELO` igual ao comentário do banco, host loopback/socket (ou `RESTORE_HOST_PERMITIDO`), não é réplica, superusuário, banco vazio, `auth.users` vazio, confirmação `RESTORE_CONFIRMO=destruir:<banco>`. Saída 3 = destino não provado descartável.
- **Hashes/manifesto:** síncronos; qualquer falha apaga o fluxo e mantém `INCOMPLETO`.
- **Fora do escopo:** configuração externa ao Postgres (Storage de arquivos binários, secrets, Edge Functions, SMTP, domínios, Vercel). GoTrue/Storage reais e PG17: ver `ROTEIRO_VALIDACAO_LOCAL.md`.

## Achados do Supabase local real (corrigidos)
- `supabase_migrations` não existe num destino novo do Supabase local: a restauração cria estrutura e dados dele quando ausente.
- Os default privileges de `public`/`app` do Supabase local davam grants a `anon`/`authenticated`/`service_role` aos objetos restaurados (inclusive EXECUTE em funções): `limpa_defaults.sql` os zera antes do `pg_restore`; os da origem voltam no fim.
- `verify.sql` fixa `search_path = pg_catalog`: `postgres` e `supabase_admin` leem as expressões de forma diferente.
- Binários do Storage **não** fazem parte do backup (só metadados); após restaurar, os arquivos precisam ser reenviados.
