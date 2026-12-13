# Etapa C — Relatório final de fechamento (2026-12-13)

Candidata: `667f81ead187205c6f18316eab73f0a43a1211b4`. Nada foi alterado no Supabase hospedado, Vercel, GitHub, variáveis ou produção. Nenhum backup foi feito contra o hospedado. Sem migrations, deploy ou PR.

**Conclusão: Etapa C NÃO está concluída.** Os 7 pontos têm correção e prova em PostgreSQL 16 descartável, mas ficam pendentes `supabase start` real (GoTrue/Storage), PostgreSQL 17 e a primeira conexão real.

## 1. Arquivos finais (pasta `etapa_c/`)
| Arquivo | Função |
|---|---|
| `backup_full.sh` | Backup cifrado (age), snapshot consistente, hashes síncronos, manifesto, marcador INCOMPLETO |
| `restore_verify.sh` | Restauração em destino descartável provado, extensões estritas, donos, verificação, comparação do cron |
| `verify.sql` | Verificação em fluxo (SHA-256 por tabela), estrutura, ACL, donos |
| `papeis.sql`, `acl_plataforma.sql`, `propriedade.sql` | Geradores de papéis, permissões e donos a partir da origem |
| `cron_compare.py` | Comparação job a job do pg_cron |
| `LEIAME_ESCOPO.md` | Escopo, o que não é restaurado |
| `ROTEIRO_VALIDACAO_LOCAL.md` | Roteiro fechado para a sua máquina |
| `ensaio/` | `rodar_ensaio.sh` (50 testes), `volume.sh`, `deteccao.sh`, `seed_origem.py`, `RESULTADOS.txt`, `RESULTADO_VOLUME.txt` |
| `diffs/` | `backup_full.diff`, `restore_verify.diff`, `verify.diff` (contra a versão anterior) |

## 2. Correção de cada ponto
1. **Donos:** `--no-owner` entrega tudo a quem restaura (provado no controle P1). `propriedade.sql` reaplica donos (schemas, tabelas, funções, tipos); `verify.sql` compara dono, SECURITY DEFINER, `proconfig`, `leakproof` e ACL incluindo as do dono. Na origem hospedada (leitura): 537 funções SECURITY DEFINER do `postgres`, auth do `supabase_auth_admin`, storage do `supabase_storage_admin`. Achado durante os testes: a ACL do dono não era comparada (revogar `select` de `auth.users` passava); corrigido.
2. **Escalabilidade:** `string_agg` substituído por SHA-256 por linha, somado em 4 faixas (sem ordenação, memória constante).
3. **pg_cron:** `cron_compare.py` (equivalente/ausente/divergente/adicional por job); nunca agenda; não imprime o comando. Saída 4 = dados ok, cron pendente.
4. **Extensões:** sem `|| true`; falha real → saída 2. Gerida pela plataforma ausente em `plataforma_existente` → saída 2.
5. **Destino:** positivo: selo no comentário do banco, host loopback/socket, não réplica, superusuário, banco vazio, `auth.users` vazio, confirmação explícita. Saída 3 se não provado.
6. **Hashes:** FIFO síncrono; hash inválido/vazio, `.age` vazio ou sem cabeçalho, manifesto incompleto ou `sha256sum -c` falho → aborta e mantém INCOMPLETO.
7. **Compatibilidade:** mantida PENDENTE EXTERNO (roteiro, Parte 2); PG17 no roteiro, Parte 1.

## 3. Testes (esperado × obtido em `ensaio/RESULTADOS.txt`)
**50 OK, 0 falhas** (PostgreSQL 16.15, origem de 1.500 clientes e 71 migrations). Grupos: backup (B1–B5), sabotagem de hash/age/dump/versão/SIGTERM (8), restauração e donos (R, P), os dois modos e versão do Auth divergente (M), destino (D1–D10), extensões (X1–X5), adulteração/arquivo ausente/chave errada/manifesto incompleto (F1–F5), cron (C1–C5), escritas concorrentes (N1–N2), detecção por mutação (41 alterações detectadas, controles iguais).

**Volume** (`RESULTADO_VOLUME.txt`, 1,6 GB em 4 milhões de linhas):
| Método | Linhas | Duração | Pico de memória do servidor | Resultado |
|---|---|---|---|---|
| antigo (`string_agg`) | 1 M | 5,5 s | 905 MB | ok |
| antigo | 4 M | 17,9 s | 1.324 MB | **out of memory** |
| novo (fluxo) | 1 M | 5,9 s | 71 MB | ok |
| novo | 4 M | 23,3 s | 281 MB | ok |
| `verify.sql` completo | 4 M | 27,9 s | 285 MB | ok |

O pico do novo método sobe com o tamanho (71 → 281 MB), por cache/leitura do servidor, sem crescimento proporcional ao conteúdo; não é memória constante comprovada em termos absolutos. Não foi impresso o valor do resumo no teste de volume; a detecção de mudança (alterar célula, apagar, incluir linha) está provada nos testes em escala pequena (DET), não neste volume.

## 4. Matriz
| Item | Comprovado (PG16 descartável) | Só simulado | Não testado |
|---|---|---|---|
| 1 Donos/permissões | Restore reaplica donos; controle detecta; SECURITY DEFINER igual | Origem com donos `supabase_*` imitados | Donos reais do Supabase local |
| 2 Escala | Até 4 M linhas / 1,6 GB; antigo estoura | — | Volume real de produção; PG17 |
| 3 pg_cron | Comparação job a job (5 casos) | Extensão `cron` substituída por tabela de teste | Extensão pg_cron real |
| 4 Extensões | Falhas interrompem (5 casos) | — | Extensões reais da plataforma |
| 5 Destino | 10 recusas, positivo | — | Túnel de produção real |
| 6 Hashes | 8 sabotagens abortam | — | — |
| 7 Compatibilidade | — | DDL de auth/storage reproduzido | GoTrue/Storage reais, login, TOTP, PG17, conexão Session pooler com snapshot |

## 5. Classificação
| Item | Classificação |
|---|---|
| 1 Donos | PENDENTE EXTERNO (prova real no Supabase local) |
| 2 Escalabilidade | APROVADO até 4 M linhas; PENDENTE EXTERNO para PG17 e volume real |
| 3 pg_cron | PENDENTE EXTERNO (pg_cron real) |
| 4 Extensões | APROVADO |
| 5 Destino | APROVADO |
| 6 Hashes/manifesto | APROVADO |
| 7 Compatibilidade | PENDENTE EXTERNO |

## 6. O que o procedimento garante e o que não
**Garante:** cópia lógica cifrada do Postgres (public, app, auth, storage metadados, supabase_migrations, papéis, ACL, donos, extensões, lista de jobs), consistente por snapshot, verificável por hash por tabela; restauração só em destino descartável provado; backup incompleto nunca parece completo.
**Não garante/fora de escopo:** arquivos binários do Storage, secrets, Edge Functions, SMTP, domínios, configuração do Auth/Vercel, senhas de papéis, restauração para versão diferente de Auth/Storage, backup contínuo/PITR.

## 7. Pendências na sua máquina
Roteiro `ROTEIRO_VALIDACAO_LOCAL.md`: Parte 1 (PG17), Parte 2 (`supabase start`, GoTrue, TOTP, Storage), Parte 3 (bloqueada, só com autorização específica; 3A leitura sem dados, 3B backup separado).
