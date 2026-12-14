# Etapa C — Relatório final consolidado (2026-12-14)

**Classificação: CONCLUÍDA** dentro do escopo definido (backup e restauração lógicos do banco do Bortys, validados em PostgreSQL 17 e em Supabase local real). **Não integrada à `main`** (PR #111 aberto, sem merge; aguardando revisão e autorização) e **sem nenhuma operação no Supabase hospedado, Vercel ou produção.** A primeira conexão/backup reais no hospedado continuam dependendo de autorização específica (ver §8).

## 1. O que foi implementado
`backup_full.sh` (backup cifrado com age, snapshot consistente, hashes e manifesto síncronos, marcador INCOMPLETO), `restore_verify.sh` (destino descartável provado, extensões estritas, donos, verificação, comparação do cron), `verify.sql` (SHA-256 por linha em fluxo, estrutura, ACL, donos), `papeis.sql`, `acl_plataforma.sql`, `propriedade.sql`, `limpa_defaults.sql`, `cron_compare.py`, e o ensaio (`rodar_ensaio.sh`, `volume.sh`, `deteccao.sh`, `seed_origem.py`, `supabase_real.sh`). Workflow `etapa-c-validacao.yml` (roda só em push na branch `etapa-c-validacao-ci`, sem segredos).

## 2. O que foi corrigido nesta rodada (defeitos reais)
| Defeito | Onde apareceu | Correção |
|---|---|---|
| Schema `supabase_migrations` inexistente em destino novo do Supabase local; `pg_restore` falhava | Supabase real (CI) | `restore_verify.sh` cria estrutura+dados quando ausente |
| Objetos restaurados nasciam com grants de `anon`/`authenticated`/`service_role` (inclusive EXECUTE em funções) que a origem não tem: regressão de segurança | Supabase real (CI): 133 ACLs de objeto e 358 funções divergentes | `limpa_defaults.sql` antes do `pg_restore`; `acl_plataforma.sql` zera e reaplica no fim; teste de regressão R8 (com a correção passa; sem ela falha, provado) |
| `verify.sql` dependia do `search_path` do papel (`postgres` × `supabase_admin`): columns/constraints/indexes divergiam só por isso | Supabase real (CI) | `set search_path = pg_catalog` |
| (rodada anterior) ACL do próprio dono não era comparada | ensaio sintético | comparação inclui o dono |
Nenhum teste foi enfraquecido. Diffs: `diffs/fechamento_*.diff` (contra `3f0f8cd`) e `diffs/*.diff` (contra a versão anterior).

## 3. Testes e resultados (execução do CI de 2026-12-14, verde com o CI corrigido: execução `49194097860`, SHA `dfdd1b81e5aa71b2b2356982678e919615f0abeb`; evidência em `ensaio/ci_resultados/`)
- **PostgreSQL 17.12 (51 testes):** backup, sabotagens (age/sha/dump/versão/SIGTERM), manifesto adulterado/ausente/incompleto/chave errada, restauração nos dois modos, donos e ACL, destino (10 recusas), extensões (5), pg_cron (5), escritas concorrentes, detecção por mutação (30+), R8 → **todos OK, 0 falhas**.
- **Volume PostgreSQL 17.12** (1 milhão e 3 milhões de linhas, 1,2 GB): método antigo `string_agg` → 881 MB com 1 milhão e **out of memory** com 3 milhões; método novo → 78 MB / 4,2 s e 258 MB / 12,9 s; verificação completa 17 s / 262 MB. O resumo é idêntico em repetição e muda ao alterar 1 célula, apagar 1 linha ou incluir 1 linha (4 verificações automáticas OK). A memória do novo método cresce com o volume (78 → 258 MB), então não se afirma memória constante.
- **Supabase local real (Supabase CLI 3.6.0, PostgreSQL 17.12), origem e destino em projetos Docker separados — 41 verificações, 0 falhas:** 71 migrations aplicadas pela CLI; volumes sem interseção; `system_identifier` distintos; `postgres` não é superusuário e `supabase_admin` é (`rolsuper = t`, conexão TCP); papéis da plataforma idênticos nos dois lados; signup, login, **TOTP** (inscrição, verificação) e Storage reais na origem; backup real com o usuário `postgres`; restauração com `supabase_admin`: `DADOS: APROVADO` (197 linhas de conferência idênticas, incluindo donos, ACL e default ACL); 8 jobs de pg_cron reais: AUSENTES no destino (nada agendado sozinho), recriados manualmente e comparados job a job: 8 EQUIVALENTES; **login por senha dos 2 usuários, TOTP com o mesmo segredo e senha errada recusada no destino**; metadado do objeto restaurado; **binário do Storage não restaurado** (download antes do reenvio falha, HTTP 500) e, após reenvio, o teste de integração devolve o mesmo conteúdo (SHA-256 igual); **segunda restauração em destino novo** aprovada (repetível); restaurar sobre banco já restaurado é recusado (saída 3); a origem continua intacta.
- **PostgreSQL 16.15 local:** 51 testes OK (antes e depois das correções).
O resultado inicial do CI (execuções anteriores) tinha falhas: elas estão registradas acima como defeitos corrigidos; a tabela mostra o estado final.

## 3A. Correção de governança do CI (2026-12-14)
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
| PostgreSQL 17 | 17.12, 51 testes e volume | — | 17.x em outra distribuição |
| Supabase local real | CLI 3.6.0, GoTrue, Storage, pg_cron, papéis, donos, ACL | — | outras versões da CLI/imagem |
| Auth após restauração | login, TOTP, senha errada | — | OAuth/SSO (não usados) |
| Storage | metadados; binário fora do escopo; reenvio funciona | — | restauração do binário (não existe) |
| Hospedado (Supabase) | — | — | **papéis, extensões e backup reais do hospedado** |
| Volume | até 1,2 GB / 3 milhões de linhas | — | volume real de produção |

## 5. Versões efetivamente testadas
PostgreSQL 17.12 (clientes e servidor), PostgreSQL 16.15, Supabase CLI 3.6.0, Docker 28.0.4 (runner do GitHub, Ubuntu 24.04), age (pacote do Ubuntu 24.04).

## 6. Branches, SHAs e CI vinculado ao PR
- Candidata: `etapa-c-final`, PR #111 aberto, pronto para revisão, sem merge, para `main` (`667f81ead187205c6f18316eab73f0a43a1211b4`, intacta). A branch tem quatro commits sobre a `main`: `55e5530` (implementação e validação), `4966191` (CI com reprovação real, teste negativo e evidência), `d9edaff` (gatilho `pull_request`, relatório e controle de implantação) e o commit documental final (correção do estado do PR no relatório).
- **SHA definitivo = o head do PR #111.** Um arquivo não pode conter o SHA do próprio commit; por isso o SHA definitivo e as execuções de CI vinculadas a ele estão nos *checks do commit* e no comentário de fechamento do PR, e na mensagem de entrega.
- O workflow `etapa-c-validacao` agora roda em `pull_request` para a `main` (além do push em `etapa-c-validacao-ci`), de modo que a validação específica da Etapa C é executada sobre o código apresentado para integração. Os CIs `app` e `auditoria` do repositório também rodam no PR.
- Validação anterior em outras branches (referência, não substitui a do PR): `etapa-c-validacao-ci`, execuções `49188373737` (base `61ccbc6`), `49193005651`, negativa `49193515137` (vermelha de propósito) e `49194097860` (SHA `dfdd1b81`). Os oito scripts centrais têm SHA-256 idêntico ao validado (conferido).
- Referências anteriores preservadas: `0dc55e4` (pacote inicial), `3f0f8cd` (ajustes do roteiro).

## 7. Validação funcional × integração × implantação
| Dimensão | Estado |
|---|---|
| Validação funcional | **Aprovada**: PG17 51/0, Supabase local real 41/0, volume 5/0, autoteste do verificador aprovado (CI do PR; ver §6). |
| Integração | **Pendente de revisão e merge**: PR #111 aberto, pronto para revisão, sem merge, `main` intacta. CIs `app` e `auditoria` rodam no PR. |
| Implantação | **Nenhuma**: são scripts operacionais, sem migration nem deploy. Supabase hospedado não tocado (nenhuma migration, backup, conexão ou escrita; uma consulta de leitura de papéis foi bloqueada pelo ambiente e não foi repetida). Vercel não tocada. |

## 8. Pendências externas verdadeiras
1. Comparar papéis e extensões do hospedado com os do local (leitura; precisa de autorização). Se divergirem, a restauração **reprova** (não aprova em silêncio) e o ajuste é feito com evidência.
2. Primeira conexão (3A, leitura) e primeiro backup (3B) no hospedado, com as suas credenciais e a sua chave age; autorização específica para cada uma.
3. Integração à `main`: merge do PR #111 só com autorização específica.

## 9. O que o procedimento garante e o que está fora do escopo
Garante cópia lógica cifrada do Postgres, consistente por snapshot e verificável linha a linha; restauração só em destino descartável provado; backup incompleto ou adulterado nunca é aceito; falhas interrompem sem falso sucesso. **É um backup lógico do Postgres, não um backup integral do projeto Supabase.** Fora do escopo: binários do Storage, Auth externo (OAuth/SSO), secrets, Edge Functions, configuração do Auth, SMTP, domínios, Vercel, senhas dos papéis, PITR.
