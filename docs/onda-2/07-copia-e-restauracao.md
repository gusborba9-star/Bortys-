# Etapa 8 — Cópia de segurança e restauração

Decisão de 2026-12-01: a restauração é **ensaiada com cópia própria num banco descartável**. O plano pago (Supabase Pro, com cópias diárias e recuperação a qualquer instante) fica para quando a Bortys for ao mercado real.

## Definição
| Pergunta | Resposta |
|---|---|
| O que se copia | tudo que a Bortys possui: esquemas `public` e `app` (tabelas, dados, funções, regras de acesso, gatilhos, sequências, permissões) |
| O que não se copia | o esquema `auth` (contas e senhas), que é do Supabase: a cópia dele é a do plano do Supabase. Nada do modelo aponta para ele além do código do usuário |
| Como | `python3 tools/backup.py dump <banco> <arquivo>` (formato personalizado do `pg_dump`) e `python3 tools/backup.py restore <arquivo> <banco-novo>` |
| Onde se ensaia | `tests/test_backup_restore.py`, em banco descartável local e na CI (PostgreSQL 17), com 3000 clientes sintéticos |
| Quando | a cada mudança do repositório (a CI roda o ensaio); a cópia real, com plano, diária |

## Receita (a ordem importa)
1. Banco novo e vazio, com as permissões padrão da plataforma.
2. **Preparo obrigatório:** nada nasce concedido (`tools/backup.py`, `NOTHING_BY_DEFAULT`) e a extensão `btree_gist` no esquema `extensions`.
3. Restaurar tudo ou nada (`--single-transaction --exit-on-error --no-owner`), sem recriar o esquema `public`, que o banco novo já tem.
4. **Conferência obrigatória:** a impressão digital da estrutura (`tests/structure_fingerprint.sql`: colunas, restrições, índices, regras, funções, gatilhos e permissões) tem de ser igual à do banco de origem. Só depois disso o banco novo é usado.

## Achado do ensaio
A cópia só diz o que cada objeto tem; não retira o que o banco novo concede por padrão a `anon`, `authenticated` e `service_role`. Sem o passo 2, a restauração termina sem erro e deixa funções com acesso a mais (227 permissões de função contra 85). Por isso o preparo e a conferência são obrigatórios, e há teste que prova a diferença.

## O que o ensaio prova
- Banco restaurado igual ao original (estrutura, conteúdo de cada tabela por soma de controle, sequências, permissões de esquema).
- O banco restaurado funciona como o original (regras de acesso e isolamento entre empresas).
- A cópia é uma fotografia do momento: o que muda depois não entra.
- Cópia cortada, arquivo vazio ou estranho: nada é restaurado.
- Restaurar sobre banco que já tem o modelo: falha e não altera nada. Conflito no meio: tudo ou nada.
- A cópia não leva contas da plataforma.
- Sabotagens da receita (sem preparo, recriar o esquema, aceitar erro, restauração parcial, levar `auth`) são detectadas.

## Limites e pendências do responsável
- O banco do projeto não pode ser copiado daqui (rede restrita e sem credencial de banco): o ensaio é local e na CI, não sobre o banco do projeto.
- Contas e senhas dependem do plano do Supabase.
- Sem prazo de retenção das cópias definido: decisão do responsável.
- Plano com cópia diária e recuperação a qualquer instante: só no mercado real.
- Antes de dado real: repetir a restauração a partir de uma cópia real do plano.
