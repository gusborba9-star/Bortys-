# Etapa C — Relatório final consolidado (2026-12-14)

**Classificação: CONCLUÍDA** dentro do escopo definido (backup e restauração lógicos do banco do Bortys, validados em PostgreSQL 17 e em Supabase local real; verificador com cobertura ampliada de papéis e extensões). **Não integrada à `main`** (PR #111 aberto, sem merge; aguardando revisão e autorização) e **sem nenhuma operação no Supabase hospedado, Vercel ou produção.** A primeira conexão/backup reais no hospedado continuam dependendo de autorização específica (ver §8).

## 1. O que foi implementado
`backup_full.sh` (backup cifrado com age, snapshot consistente, hashes e manifesto síncronos, marcador INCOMPLETO), `restore_verify.sh` (destino descartável provado, extensões estritas, donos, verificação, comparação do cron), `verify.sql` (SHA-256 por linha em fluxo, estrutura, ACL, donos, papéis do conjunto dinâmico, versão e schema das extensões), `papeis.sql`, `papeis_confere.py` (pré-teste de papéis pré-existentes e normalização documentada), `acl_plataforma.sql`, `propriedade.sql`, `limpa_defaults.sql`, `cron_compare.py`, e o ensaio (`rodar_ensaio.sh`, `volume.sh`, `deteccao.sh`, `seed_origem.py`, `supabase_real.sh`). Workflow `etapa-c-validacao.yml` (push na branch de validação e todo `pull_request` para a `main`, sem filtro de caminhos, sem segredos, Supabase CLI 3.6.0 e actions fixadas por SHA).

## 2. O que foi corrigido nesta rodada (defeitos reais)
| Defeito | Onde apareceu | Correção |
|---|---|---|
| Schema `supabase_migrations` inexistente em destino novo do Supabase local; `pg_restore` falhava | Supabase real (CI) | `restore_verify.sh` cria estrutura+dados quando ausente |
| Objetos restaurados nasciam com grants de `anon`/`authenticated`/`service_role` (inclusive EXECUTE em funções) que a origem não tem: regressão de segurança | Supabase real (CI): 133 ACLs de objeto e 358 funções divergentes | `limpa_defaults.sql` antes do `pg_restore`; `acl_plataforma.sql` zera e reaplica no fim; teste de regressão R8 (com a correção passa; sem ela falha, provado) |
| `verify.sql` dependia do `search_path` do papel (`postgres` × `supabase_admin`): columns/constraints/indexes divergiam só por isso | Supabase real (CI) | `set search_path = pg_catalog` |
| (rodada anterior) ACL do próprio dono não era comparada | ensaio sintético | comparação inclui o dono |
| `verify.sql` só fingerprintava 7 papéis: `dashboard_user`/`supabase_admin` (donos e grantees de ACL) e outros do conjunto dinâmico passavam sem conferência | revisão de compatibilidade (CI `49396802592`, casos 1 e 3) | pap = 7 fixos + conjunto dinâmico de `papeis.sql`; uma linha `papel:` por papel |
| `verify.sql` comparava só a versão das extensões de usuário, não o schema | idem, caso 4 | `extensao:<nome>` = versão@schema |
| `papeis.sql` não corrige papéis pré-existentes e nada avisava | idem, caso 3 | **pré-teste obrigatório** (`papeis_confere.py pre`): divergência de atributo ou participação em papel já existente interrompe com saída 2 citando papel e atributo, antes de qualquer alteração; papéis da plataforma nunca são alterados automaticamente; aceite só por `PAPEL_DIVERGENCIA_ACEITA` |
| **Achado novo ao ampliar a cobertura:** `bortys_dono` perdia a participação em `anon`, `authenticated`, `service_role` e `bortys_worker` na restauração (o `papeis.sql` só concedia participação aos 7 papéis fixos) | ensaio PG17/PG16 (R1 reprovou com a verificação ampliada) | `papeis.sql` concede participação entre todos os papéis do conjunto |
| CI não reproduzível: `supabase@latest`, actions por tag, filtro de `paths` no workflow | revisão do PR | CLI `3.6.0`, actions por SHA completo (checkout v7.0.1, upload-artifact v4.6.2), sem `paths`; teste estático CI1 |
Nenhum teste foi enfraquecido. Diffs: `diffs/fechamento_*.diff` (contra `3f0f8cd`) e `diffs/*.diff` (contra a versão anterior).

## 3. Testes e resultados (CI do PR #111 sobre o código final `f9a9244a1e0bdf6c1e210d762ccfaeea0afc29af`; evidência em `ensaio/ci_resultados/`)
- **PostgreSQL 17.12 (64 testes: os 57 do fechamento anterior + 7 de membership transitiva TM1–TM6 e RP4):** backup, sabotagens (age/sha/dump/versão/SIGTERM), manifesto adulterado/ausente/incompleto/chave errada, restauração nos dois modos, donos e ACL, destino (10 recusas), extensões (5), pg_cron (5), escritas concorrentes, detecção por mutação (30+, com 5 casos novos: papel fora dos sete por atributo, participação e connection limit; extensão por schema e por versão), R8, **RP1–RP3** (papel pré-existente divergente interrompe; participação divergente interrompe; aceite explícito), **U1–U2** (normalização) e **CI1** (CI reproduzível) e **TM1–TM6/RP4** (membership transitiva e encadeada, ver §3D) → **64 OK, 0 falhas**.
- **Supabase local real (CLI 3.6.0, PostgreSQL 17.12), origem e destino em projetos Docker separados — 52 verificações (47 anteriores + P7–P11), 0 falhas:** além das anteriores (71 migrations, isolamento, GoTrue/TOTP/Storage reais, backup real, restauração `DADOS: APROVADO`, pg_cron, Auth após restauração), **P1–P2** (a verificação da origem contém `papel:dashboard_user`, `papel:supabase_admin` e `extensao:…@extensions` das três extensões de usuário), **P3–P5** (no destino REAL, `dashboard_user` sem `createdb` e `dashboard_user` membro de `anon` interrompem a restauração com saída 2 citando papel e atributo/`membros`, sem restaurar nada e sem alterar o papel) e **P6** (destino igual à origem nos papéis da plataforma).
- **Volume PostgreSQL 17.12:** nenhum ensaio adicional foi criado (nenhuma alteração toca o motor de resumo por linha: o diff de `verify.sql` só acrescenta CTEs de papéis/extensões e duas linhas de saída). O workflow já executa `volume.sh` a cada rodada e ele passou (5/5 OK, 1 e 3 milhões de linhas); a medição detalhada de memória/tempo está na execução `49194097860`.
- **PostgreSQL 16.15 local:** 64 testes OK (antes do push).
- **Autoteste do verificador:** aprovado (reprova todas as adulterações; esperados atualizados para 64/52/5).

## 3B. Testes negativos das novas verificações
Branch temporária `etapa-c-negativo-verificacao` (fora do PR). Commit `d396a86`: `verify.sql` volta aos 7 papéis fixos e à extensão sem schema, e o pré-teste de papéis do `restore_verify.sh` é desligado. Execução `49407279225`: **vermelha** — PG17: 53/57 (RP1, RP2, RP3 e DET reprovados: DET detectou 4 dos casos novos como não detectados), Supabase: 39/47 (P1, P2, P3, P4, P5, R1, R2, R3 reprovados), verificador: "REPROVADO: código de saída 1 / aprovados 53 de 57 / 39 de 47". Revertido (`84a62f6`, gatilho mantido em `4d11861`): execução `49408182246` **verde** (autoteste, pg17 e supabase). As lacunas anteriores — papel fora dos sete (atributo e participação), schema de extensão e papel pré-existente divergente — agora são detectadas (DET, RP1–RP3, P1–P5).

## 3C. Compatibilidade Supabase hospedado × local (leitura; CI `49396802592`)
Fingerprints idênticos (diff vazio) para extensões instaladas (nome, versão, schema) e para os 9 papéis do conjunto dinâmico (os 7 fixos + `dashboard_user` + `supabase_admin`); PostgreSQL 17.12 nos dois. Evidência: `ensaio/ci_resultados/COMPAT_LOCAL_X_HOSPEDADO.txt` e `hospedado_fingerprint.txt` (capturado por consulta somente leitura no projeto "bortys-teste"; nenhuma escrita). Gerenciados pelo Supabase: anon, authenticated, authenticator, service_role, supabase_auth_admin, supabase_storage_admin, dashboard_user, supabase_admin; específico do Bortys: `bortys_worker`. Extensões de usuário (versão e schema comparados): btree_gist 1.7, pgcrypto 1.3, uuid-ossp 1.1 (schema `extensions`); geridas pela plataforma (presença tratada na restauração): pg_cron 1.6.4, supabase_vault 0.3.2, pg_stat_statements 1.11, plpgsql 1.0. Classificação: nenhuma incompatibilidade; diferença normal de plataforma: nenhuma observada.

## 3D. Membership transitiva (fechamento pontual, 2026-12-14)
**Lacuna:** um papel personalizado que só aparece *concedido a* um papel do conjunto (sem ser dono nem grantee de ACL/default ACL) ficava fora do conjunto dinâmico; o `grant` de `papeis.sql` exige os dois papéis no conjunto e a participação se perdia sem aviso.
**Correção:** `papeis.sql` (criação e participações) e `verify.sql` (linhas `papel:`) usam a MESMA seleção: base (7 fixos, donos, grantees de ACL/default ACL) + **fecho transitivo** das participações (CTE recursiva com `UNION`, que também encerra ciclos). Papéis `pg_*` e `postgres` nunca entram. Limite documentado: papéis que são apenas *membros* de um papel do conjunto (sentido inverso) não entram. No hospedado (leitura): base 9 = fecho 9, conjunto inalterado (anon, authenticated, authenticator, bortys_worker, dashboard_user, service_role, supabase_admin, supabase_auth_admin, supabase_storage_admin).
**Testes (origem sintética: `bortys_grupo_pai` → `bortys_grupo_teste` → `bortys_worker`, nenhum dono/grantee):** TM1 controle (não são donos nem grantees); TM2 `papeis.sql` cria os dois e reaplica as duas participações; TM3 controle sem a proteção (sem fecho: 0 participações, prova da lacuna); TM4 `pg_monitor` concedido ao worker não entra; TM5 destino restaurado tem os dois papéis (sem login) e as duas participações; TM6 a verificação da origem tem as linhas dos dois e o worker lista o grupo; RP4 papel transitivo pré-existente divergente interrompe (saída 2); DET +4 casos (revogar worker←grupo, revogar pai←grupo, `createdb`, connection limit). Supabase real: P7 (origem), P8 (destino real divergente recusa), P9 (restauração reproduz), P10 (sabotagem: worker sem o grupo é detectado, e os dois papéis saem do conjunto do destino, acusados como ausentes), P11 (reaplicar iguala).
**CI no código `f9a9244…`:** `etapa-c-validacao` `49418662603` (autoteste, pg17 64/0, supabase 52/0), `auditoria` `49418662585`, `app` `49418662591`. **Negativo** (branch `etapa-c-negativo-transitivo`, fora da PR; commit `d4da17b` remove o fecho): execução `49418686254` **vermelha** — pg17 47/64, supabase 43/52 (TM2, TM4–TM6, RP4, P7–P11 entre os reprovados). A execução `49417664395` (commit anterior) ficou vermelha só por uma expectativa errada do próprio P10 (corrigida no commit seguinte; a proteção funcionava).

## 3A. Correção de governança do CI (2026-12-14; contagens históricas 51/41/5, hoje 64/52/5)
Defeito: o workflow usava `set +e` e registrava códigos de saída sem reprovar o job; um ensaio com falha terminava em verde. Correção (sem alterar testes nem resultados esperados):
- `ensaio/verificar_resultados.sh` reprova por arquivo ausente/vazio, código de saída ausente ou diferente de 0, linha de resumo ausente, contagem diferente de **51 aprovados (PG17)**, **41 (Supabase)** e **5 verificações de volume**, qualquer FALHA, ou resumo inconsistente com as linhas de teste.
- Os passos de ensaio propagam o código de saída (`|| rc=$?` ... `exit $rc`); `supabase_real.sh` e `volume.sh` agora saem com código diferente de 0 se houver FALHA; o volume também tem o código de saída validado.
- Passos de verificação e `upload-artifact` rodam com `if: always()` (diagnóstico preservado mesmo com falha); grupo de concorrência por SHA (sem cancelar execuções).
- `ensaio/autoteste_verificador.sh` (job próprio) prova que o verificador reprova 11 adulterações de propósito.
- **Teste negativo no CI** (commit temporário `45bf149`, revertido em `430067b`): esperados quebrados de propósito em B2 (PG17), V3 (Supabase) e uma verificação de volume. Execução `49193515137`: **vermelha** (pg17 e supabase: failure; mensagens "REPROVADO: ... código de saída 1 / aprovados 50 de 51 / 40 de 41 / volume 4 de 5"). Restaurado: execução `49194097860` **verde** (51/0, 41/0, volume 5/0).
- Execução verde anterior à correção (`49193005651`, SHA `b22dba7`): verde, 51/41/5.

## 4. Matriz: comprovado × simulado × não testado
| Item | Comprovado (real) | Apenas simulado | Não testado |
|---|---|---|---|
| PostgreSQL 17 | 17.12, 64 testes e volume | — | 17.x em outra distribuição |
| Supabase local real | CLI 3.6.0, GoTrue, Storage, pg_cron, papéis, donos, ACL | — | outras versões da CLI/imagem |
| Auth após restauração | login, TOTP, senha errada | — | OAuth/SSO (não usados) |
| Storage | metadados; binário fora do escopo; reenvio funciona | — | restauração do binário (não existe) |
| Hospedado (Supabase) | extensões e papéis comparados em leitura (idênticos ao local) | — | **conexão do operador, `pg_dump` de auth/storage com o papel `postgres` e backup reais do hospedado** |
| Volume | até 1,2 GB / 3 milhões de linhas | — | volume real de produção |

## 5. Versões efetivamente testadas
PostgreSQL 17.12 (clientes e servidor), PostgreSQL 16.15, Supabase CLI 3.6.0, Docker 28.0.4 (runner do GitHub, Ubuntu 24.04), age (pacote do Ubuntu 24.04).

## 6. Branches, SHAs e CI vinculado ao PR
- Candidata: `etapa-c-final`, PR #111 aberto, pronto para revisão, sem merge, para `main` (`667f81ead187205c6f18316eab73f0a43a1211b4`, intacta). Histórico sobre a `main`: `55e5530` (implementação e validação), `4966191` (CI com reprovação real), `d9edaff` (gatilho `pull_request`, relatório e controle), `cc487bd` (estado do PR no relatório), `df19c2a` (cobertura de papéis/extensões, pré-teste de papéis, CI reproduzível), `7f286fe` (documentação do fechamento anterior), `e7c493a`/`547b199`/`f9a9244` (membership transitiva) e o commit documental final (este relatório, evidências, manifesto e ZIP).
- **SHA definitivo = o head do PR #111.** Um arquivo não pode conter o SHA do próprio commit; o SHA definitivo e as execuções de CI vinculadas a ele estão nos *checks do commit*, no comentário de fechamento do PR e na mensagem de entrega. Como o commit final só altera documentação, evidências, manifesto e ZIP, a validação funcional do código está vinculada a `f9a9244a1e0bdf6c1e210d762ccfaeea0afc29af` (CI `49418662603` etapa-c-validacao, `49418662591` app, `49418662585` auditoria) e o CI completo é repetido no SHA final.
- Os workflows rodam em `pull_request` para a `main`: `etapa-c-validacao` sem filtro de caminhos; `app` e `auditoria` também.
- Referências históricas (não substituem a do PR): `etapa-c-validacao-ci` (`49188373737`, `49193005651`, negativa `49193515137`, `49194097860`); compatibilidade `etapa-c-compat-hospedado` (`49396802592`); negativo/restauração `etapa-c-negativo-verificacao` (`49407279225` vermelha, `49408182246` verde).

## 7. Validação funcional × integração × implantação
| Dimensão | Estado |
|---|---|
| Validação funcional | **Aprovada**: PG17 64/0, Supabase local real 52/0, volume 5/0, autoteste do verificador aprovado, testes negativos das novas verificações (vermelho → verde). |
| Integração | **Pendente de revisão e merge**: PR #111 aberto, pronto para revisão, sem merge, `main` intacta. CIs `app` e `auditoria` rodam no PR. |
| Implantação | **Nenhuma**: são scripts operacionais, sem migration nem deploy. Supabase hospedado: somente consultas de leitura de extensões e papéis; nenhuma migration, backup ou escrita. Vercel não tocada. |

## 8. Pendências, por criticidade
**Críticas (bloqueiam a integração):** nenhuma.
**Altas (antes do primeiro uso real no hospedado):** (1) primeira conexão (3A, leitura) e primeiro backup (3B) no hospedado, com as suas credenciais e a sua chave age, autorização específica para cada uma; ainda não foi exercitado se o papel `postgres` do hospedado lê `auth` e `storage` no `pg_dump` (o ensaio local usa `postgres` e funcionou); (2) merge do PR #111, só com autorização específica.
**Médias:** restaurar uma cópia REAL do hospedado só em destino local descartável (nunca no hospedado); registrar a decisão de aceitar divergência de papel (`PAPEL_DIVERGENCIA_ACEITA`) se um dia ocorrer.
**Baixas:** o workflow `etapa-c-validacao` é caro (~10 min) e roda em todo PR para a `main`; `app` e `auditoria` já usavam actions por SHA.

## 9. O que o procedimento garante e o que está fora do escopo
Garante cópia lógica cifrada do Postgres, consistente por snapshot e verificável linha a linha; restauração só em destino descartável provado; backup incompleto ou adulterado nunca é aceito; falhas interrompem sem falso sucesso. **É um backup lógico do Postgres, não um backup integral do projeto Supabase.** Os papéis do conjunto dinâmico são conferidos atributo a atributo e por participação; em PostgreSQL puro (`banco_vazio`) o `papeis.sql` não cria superusuário, então só a participação dos papéis que são superusuário na origem (ex.: `supabase_admin`) é comparada, com aviso. Fora do escopo: binários do Storage, Auth externo (OAuth/SSO), secrets, Edge Functions, configuração do Auth, SMTP, domínios, Vercel, senhas dos papéis, PITR.
