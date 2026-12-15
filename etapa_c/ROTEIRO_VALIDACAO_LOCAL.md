# Roteiro de validação local (máquina do usuário) — Etapa C

> **Estado (2026-12-14):** as Partes 1 e 2 já foram **executadas no CI do GitHub** (PostgreSQL 17.12 e Supabase CLI 3.6.0 com Docker, origem e destino em projetos separados): resultados em `ensaio/ci_resultados/`. Este roteiro serve para repetir a validação na sua máquina (`ensaio/rodar_ensaio.sh`, `ensaio/volume.sh`, `ensaio/supabase_real.sh`). A Parte 3 continua bloqueada.

Fecha os itens PENDENTE EXTERNO. Nada aqui toca o Supabase hospedado, a Vercel ou o GitHub. Tudo é descartável e local.

## Pré-requisitos
- Docker em execução, Supabase CLI, PostgreSQL 17 (cliente e servidor: `pg_dump`/`initdb` versão 17), `age`, `python3`, `curl`, `jq`.
- Repositório na candidata `667f81ead187205c6f18316eab73f0a43a1211b4` mais a pasta `etapa_c/`.

## Parte 1 — PostgreSQL 17 (ensaio completo)
```
cd etapa_c/ensaio
./rodar_ensaio.sh <caminho-do-repositorio> /usr/lib/postgresql/17/bin
./volume.sh /usr/lib/postgresql/17/bin
```
Esperado: última linha `=== RESUMO: 50 OK, 0 FALHA`; volume: método antigo falha com `out of memory` em 4 milhões de linhas, método novo conclui com pico < 400 MB.
Aprovado se: 0 falhas e nenhuma exceção de versão. Qualquer falha → NÃO APROVADO, enviar `RESULTADOS.txt`.

## Parte 2 — Supabase local real (GoTrue e Storage), com origem e destino isolados
Princípio: origem e destino são **dois projetos locais distintos** (pastas, `project_id`, portas e volumes Docker próprios). Não se usa `supabase stop --no-backup` + `supabase start` como prova de banco novo: só vale o que for comprovado pelos comandos abaixo.

### 2.0 Versão do PostgreSQL (PG_BIN explícito, só para este procedimento)
`tools/backup.py` usa `/usr/lib/postgresql/16/bin` quando `PG_BIN` não está definido, e o `restore_verify.sh` repassa esse padrão. Por isso, nesta validação **toda** execução do backup e da restauração deve ocorrer no mesmo terminal em que se definiu:
```
export PG_BIN=/usr/lib/postgresql/17/bin
"$PG_BIN/psql" --version; "$PG_BIN/pg_dump" --version; "$PG_BIN/pg_restore" --version     # esperado: 17.x nas três
```
Com `PG_BIN` exportado, `backup_full.sh`, `restore_verify.sh` e `tools/backup.py` (dump/restore) usam `psql`, `pg_dump` e `pg_restore` da versão 17. O padrão 16 do Bortys **não é alterado** e a aplicação não passa a depender do 17; isto vale só para esta validação.
Confirmar também a versão dos dois servidores locais (a chave `major_version` em `[db]` do `config.toml` de cada projeto deve ser igual nos dois e suportada pelo seu CLI): `select version()` na origem e no destino; esperado: mesma versão maior. O `backup_full.sh` recusa `pg_dump` mais antigo que o servidor (saída 2).

### 2.1 Criar os dois projetos
```
mkdir -p ~/bortys-val/origem ~/bortys-val/destino
cd ~/bortys-val/origem  && supabase init && sed -i 's/^project_id = .*/project_id = "bortys-val-origem"/'  supabase/config.toml
cd ~/bortys-val/destino && supabase init && sed -i 's/^project_id = .*/project_id = "bortys-val-destino"/' supabase/config.toml
```
Portas diferentes: em `config.toml` do destino, somar 100 em todas as portas (`api`, `db`, `shadow_port`, `studio`, `inbucket`, `analytics`, `pooler`). Conferir que nenhuma porta se repete:
```
grep -hE '^(port|shadow_port|smtp_port|pop3_port)' ~/bortys-val/origem/supabase/config.toml ~/bortys-val/destino/supabase/config.toml | sort | uniq -d
```
Esperado: nenhuma linha (sem duplicatas).

### 2.2 Subir a origem e preparar os dados
```
cd ~/bortys-val/origem && supabase start
```
Aplicar as 71 migrations do Bortys **somente na origem**. Criar 2 usuários de teste pelo GoTrue local (`POST /auth/v1/signup`, e-mails `teste1@exemplo.invalid`, senha de teste descartável), cadastrar e confirmar um fator TOTP no usuário 1, e subir 1 objeto de teste no Storage. Registrar: login por senha dos 2 usuários (HTTP 200) e o segredo/código TOTP do usuário 1.
Marcar a origem: `psql "postgresql://postgres@127.0.0.1:54322/postgres" -c "comment on database postgres is 'origem-val'"` (senha local do Supabase CLI via `PGPASSFILE`).

### 2.3 Backup da origem
`PG_BIN=/usr/lib/postgresql/17/bin PGHOST=127.0.0.1 PGPORT=54322 PGUSER=postgres PGDATABASE=postgres PGPASSFILE=<0600> BACKUP_AGE_RECIPIENT=<chave pública> PGSSLMODE=disable ./backup_full.sh <pasta-vazia>`

### 2.4 Subir o destino em projeto separado
```
cd ~/bortys-val/destino && supabase start
```
Não aplicar as migrations do Bortys no destino.

### 2.5 Provar a separação ANTES de restaurar (todas as provas devem passar)
```
# a) volumes Docker diferentes e sem interseção
docker volume ls --format '{{.Name}}' | grep -E 'bortys-val-(origem|destino)' | sort
docker inspect supabase_db_bortys-val-origem  --format '{{range .Mounts}}{{.Name}} {{.Source}}{{"\n"}}{{end}}' | sort > /tmp/mnt_origem.txt
docker inspect supabase_db_bortys-val-destino --format '{{range .Mounts}}{{.Name}} {{.Source}}{{"\n"}}{{end}}' | sort > /tmp/mnt_destino.txt
comm -12 /tmp/mnt_origem.txt /tmp/mnt_destino.txt        # esperado: vazio
# b) contêineres diferentes e portas diferentes
docker ps --format '{{.Names}} {{.Ports}}' | grep -E 'bortys-val-(origem|destino)'
# c) identidade física do cluster diferente
O=$(psql "postgresql://postgres@127.0.0.1:54322/postgres" -Atc "select system_identifier from pg_control_system()")
D=$(psql "postgresql://postgres@127.0.0.1:54422/postgres" -Atc "select system_identifier from pg_control_system()")
echo "$O" "$D"; [ "$O" != "$D" ] && echo SEPARADOS || echo IGUAIS-ABORTAR
# d) destino realmente vazio de dados do Bortys e sem a marca da origem
psql "postgresql://postgres@127.0.0.1:54422/postgres" -Atc "select count(*) from auth.users"   # esperado: 0
psql "postgresql://postgres@127.0.0.1:54422/postgres" -Atc "select count(*) from information_schema.tables where table_schema in ('public','app')"  # esperado: 0
psql "postgresql://postgres@127.0.0.1:54422/postgres" -Atc "select shobj_description(oid,'pg_database') from pg_database where datname='postgres'"  # esperado: vazio (não 'origem-val')
```
```
# e) papéis: o papeis.sql só CRIA papéis ausentes; não altera os que já existem. O restore_verify.sh agora confere os pré-existentes ANTES de alterar qualquer coisa e interrompe (saída 2) citando papel e atributo; PAPEL_DIVERGENCIA_ACEITA=<papel> só com justificativa. Comparar os papéis da plataforma nos dois lados ANTES de restaurar:
Q="select rolname, concat_ws(':', rolsuper, rolinherit, rolcreaterole, rolcreatedb, rolcanlogin, rolreplication, rolbypassrls, rolconnlimit) || ':' || coalesce((select string_agg(pg_get_userbyid(m.roleid), ',' order by pg_get_userbyid(m.roleid)) from pg_auth_members m where m.member = r.oid), '') from pg_roles r where rolname in ('anon','authenticated','service_role','authenticator','supabase_auth_admin','supabase_storage_admin') order by 1"
diff <(psql "postgresql://postgres@127.0.0.1:54322/postgres" -At -c "$Q") <(psql "postgresql://postgres@127.0.0.1:54422/postgres" -At -c "$Q") && echo PAPEIS-IGUAIS
```
Esperado: `PAPEIS-IGUAIS` (origem e destino são o mesmo CLI/imagem). `bortys_worker` não entra nesta comparação porque só existe na origem; o `papeis.sql` o cria no destino. Se houver diferença: **parar**, anotar papel e atributo, não corrigir à mão e enviar a saída do `diff`. Causa provável: versões diferentes do CLI/imagem entre os projetos (igualar as versões e recomeçar). Papéis gerenciados pela plataforma não devem ser alterados com `alter role` sem justificativa técnica registrada; se, mesmo com versões iguais, o `verify.sql` apontar a linha `papeis`, a correção mínima a avaliar é o `alter role` do atributo divergente apenas no destino descartável, o que exige revisão do `papeis.sql` e fica como pendência, não como ajuste autorizado.
Critério: (a) sem interseção, (c) `SEPARADOS`, (d) 0, 0 e sem a marca; (e) `PAPEIS-IGUAIS`. **Qualquer falha → parar; não restaurar.** O `restore_verify.sh` ainda reforça: recusa se `auth.users` tem linhas.

### 2.5b Usuário com privilégio de superusuário (verificar, não presumir)
A documentação do Supabase informa que o papel `postgres` **não é superusuário** (a CLI local conecta por padrão como `postgres:postgres`, porta do banco) e que `supabase_admin` é o superusuário de bootstrap. No Supabase CLI 3.6.0 (CI) o `supabase_admin` conecta por TCP com a mesma senha local e tem `rolsuper = t`; mesmo assim, verificar antes de restaurar.
```
psql "postgresql://postgres@127.0.0.1:54422/postgres" -Atc "select rolname, rolsuper from pg_roles where rolname in ('postgres','supabase_admin') order by 1"
# esperado na plataforma: postgres|f e supabase_admin|t
PGUSER=supabase_admin PGPASSFILE=<0600> psql -h 127.0.0.1 -p 54422 -d postgres -Atc "select current_user, rolsuper from pg_roles where rolname = current_user"   # esperado: supabase_admin|t
```
Critério: o usuário usado em `PGUSER` na restauração deve devolver `rolsuper = t`. Se `supabase_admin` não aceitar conexão TCP no seu CLI, **parar** e informar: o `restore_verify.sh` já recusa (saída 2) usuário que não seja superusuário, e a alternativa (conexão pelo soquete dentro do contêiner) não foi validada aqui e fica como pendência.

### 2.6 Selar e restaurar no destino
```
psql "postgresql://postgres@127.0.0.1:54422/postgres" -c "comment on database postgres is 'bortys-descartavel:<selo de 16+ caracteres>'"
PG_BIN=/usr/lib/postgresql/17/bin RESTORE_MODE=plataforma_existente RESTORE_SELO=<selo> RESTORE_CONFIRMO=destruir:postgres \
 PGHOST=127.0.0.1 PGPORT=54422 PGUSER=supabase_admin PGDATABASE=postgres AGE_IDENTITY_FILE=<chave privada> ./restore_verify.sh <pasta-do-backup>
```
O destino é o projeto de porta 54422; a origem (54322) deve permanecer em execução apenas para a comparação final e não é alvo de nenhum comando de escrita deste passo.

### 2.7 Provas finais no destino (API do destino)
**A) Restauração dos metadados (provada pelo pacote).** `DADOS: APROVADO` confirma auth, storage (metadados: buckets e linhas de `storage.objects`) e `supabase_migrations`. Login por senha dos 2 usuários → HTTP 200 e TOTP do usuário 1 → HTTP 200 confirmam o Auth restaurado.
**B) Arquivos binários do Storage: fora do escopo.** O pacote não armazena nem restaura o conteúdo dos arquivos; só os metadados. Portanto **não se exige** que o download funcione após a restauração. Depois da restauração, a linha do objeto existe em `storage.objects`, mas o binário está ausente no destino (esperado).
**C) Teste de integração (separado, não é prova de restauração do binário).** Reenviar o arquivo de teste ao Storage do destino e baixá-lo, para confirmar que Storage e banco restaurados funcionam juntos; resultado esperado: conteúdo igual ao arquivo reenviado. Registrar como "integração após reenvio".
Esperado final: `DADOS: APROVADO`; saída 0, ou 4 se houver jobs de cron na origem.
Encerrar: `supabase stop` em cada pasta; para apagar os dados, `supabase stop --no-backup` dentro de cada projeto separadamente, nunca em ambos de uma vez sem conferir a pasta.
Aprovado se: 2.5 e 2.5b passaram integralmente, a restauração aprovou e os logins/TOTP funcionaram (a prova C de Storage é apenas integração).

## Parte 3 — Primeiro contato real (etapa SEPARADA; NÃO autoriza backup operacional)
**A Parte 3 não faz parte da validação local e não é autorizada por este roteiro nem pela aprovação da Etapa C.** Ela só pode começar depois das Partes 1 e 2 aprovadas e depois de uma **autorização específica e escrita** do responsável para essa execução, informando data, quem executa e o ambiente.
- **Escopo da 3A (somente leitura, sem dados):** teste de conexão pelo Session pooler com `PGSSLMODE=require` e `PGPASSFILE` 0600; consultas `select version()`, `select pg_is_in_recovery()`, `select current_user`, leitura de `pg_extension` e do tamanho do banco, e a abertura de uma transação `repeatable read` com `pg_export_snapshot()` sem ler tabelas. **Proibido na 3A:** `pg_dump`, `backup_full.sh`, qualquer `insert/update/delete/ddl`, e qualquer escrita.
- **Implementação da 3A:** `diagnostico_3a.sh` + `diagnostico_3a.sql` (testados no ensaio, D1–D4). Força sessão somente leitura (cliente e conferência no servidor), não lê linhas de tabelas de negócio (só catálogo, contagens e privilégios; da `supabase_migrations` lê apenas contagem e última versão) e termina com `veredito|OK` (saída 0) ou `veredito|BLOQUEIO: …` (saída 3). **Papel mínimo:** `LOGIN` + `BYPASSRLS` + membro de `pg_read_all_data`, sem superusuário e sem `CREATE`; na Supabase hospedada o papel `postgres` já atende (não é superusuário). Não exige credencial administrativa da plataforma nem a chave `service_role`.
- **3B (primeiro backup operacional):** é outra etapa, que exige nova autorização específica após o resultado da 3A ser revisado. Não é executada em sequência automática.
- Nenhum arquivo deste pacote executa a 3A ou a 3B sozinho.

## Critério global
Etapa C pronta para validação local = Partes 1 e 2 aprovadas na sua máquina. A Parte 3 permanece bloqueada até autorização específica.
