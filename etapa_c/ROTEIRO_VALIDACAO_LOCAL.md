# Roteiro de validação local (máquina do usuário) — Etapa C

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
`PGHOST=127.0.0.1 PGPORT=54322 PGUSER=postgres PGDATABASE=postgres PGPASSFILE=<0600> BACKUP_AGE_RECIPIENT=<chave pública> PGSSLMODE=disable ./backup_full.sh <pasta-vazia>`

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
Critério: (a) sem interseção, (c) `SEPARADOS`, (d) 0, 0 e sem a marca. **Qualquer falha → parar; não restaurar.** O `restore_verify.sh` ainda reforça: recusa se `auth.users` tem linhas.

### 2.6 Selar e restaurar no destino
```
psql "postgresql://postgres@127.0.0.1:54422/postgres" -c "comment on database postgres is 'bortys-descartavel:<selo de 16+ caracteres>'"
RESTORE_MODE=plataforma_existente RESTORE_SELO=<selo> RESTORE_CONFIRMO=destruir:postgres \
 PGHOST=127.0.0.1 PGPORT=54422 PGUSER=supabase_admin PGDATABASE=postgres AGE_IDENTITY_FILE=<chave privada> ./restore_verify.sh <pasta-do-backup>
```
O destino é o projeto de porta 54422; a origem (54322) deve permanecer em execução apenas para a comparação final e não é alvo de nenhum comando de escrita deste passo.

### 2.7 Provas finais (no destino, porta da API do destino)
Login por senha dos 2 usuários → HTTP 200; TOTP do usuário 1 → HTTP 200; download do objeto de teste do Storage → mesmo conteúdo (apenas os metadados vêm no backup; o arquivo binário não é restaurado, então esta prova depende de reenviar o objeto ou fica registrada como fora de escopo).
Esperado: `DADOS: APROVADO`; saída 0, ou 4 se houver jobs de cron na origem.
Encerrar: `supabase stop` em cada pasta; para apagar os dados, `supabase stop --no-backup` dentro de cada projeto separadamente, nunca em ambos de uma vez sem conferir a pasta.
Aprovado se: 2.5 passou integralmente, a restauração aprovou e os logins/TOTP funcionaram.

## Parte 3 — Primeiro contato real (etapa SEPARADA; NÃO autoriza backup operacional)
**A Parte 3 não faz parte da validação local e não é autorizada por este roteiro nem pela aprovação da Etapa C.** Ela só pode começar depois das Partes 1 e 2 aprovadas e depois de uma **autorização específica e escrita** do responsável para essa execução, informando data, quem executa e o ambiente.
- **Escopo da 3A (somente leitura, sem dados):** teste de conexão pelo Session pooler com `PGSSLMODE=require` e `PGPASSFILE` 0600; consultas `select version()`, `select pg_is_in_recovery()`, `select current_user`, leitura de `pg_extension` e do tamanho do banco, e a abertura de uma transação `repeatable read` com `pg_export_snapshot()` sem ler tabelas. **Proibido na 3A:** `pg_dump`, `backup_full.sh`, qualquer `insert/update/delete/ddl`, e qualquer escrita.
- **3B (primeiro backup operacional):** é outra etapa, que exige nova autorização específica após o resultado da 3A ser revisado. Não é executada em sequência automática.
- Nenhum arquivo deste pacote executa a 3A ou a 3B sozinho.

## Critério global
Etapa C pronta para validação local = Partes 1 e 2 aprovadas na sua máquina. A Parte 3 permanece bloqueada até autorização específica.
