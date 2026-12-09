# ADR-0003 — Multiempresa e autorização

- **Data:** 2026-11-29
- **Estado:** aceito; implementado no modelo de referência (`supabase/migrations`)

## Decisão
1. Toda tabela de empresa tem `tenant_id`; toda chave estrangeira entre elas inclui `tenant_id`. O banco recusa ligação entre empresas mesmo sem RLS.
2. RLS em todas as tabelas. `anon` e `service_role` (que ignora RLS) não têm privilégio algum no modelo, e nada nasce concedido em `public`.
3. A identidade vem das claims validadas da sessão, nunca de parâmetro do cliente. O `tenant_id` informado só vale se houver vínculo ativo.
4. Permissão = vínculo ativo e vigente + empresa ativa + atribuição de papel (empresa inteira ou unidade).
5. Tabelas de controle (acessos, módulos, direitos, auditoria) não aceitam escrita direta: só funções que validam quem chama.
6. Quem administra acessos só alcança papéis e pessoas com poder menor ou igual ao seu; sempre resta um proprietário ativo; revogar remove os papéis; convite só vira acesso quando a própria pessoa aceita.
7. Equipe da plataforma não tem acesso implícito a dados de empresas. Operações de plataforma exigem papel interno e MFA (`aal2`).
8. Funções com privilégio elevado fixam `search_path` e, quando rodam antes da RLS, autorizam antes de consultar outras linhas.

## Escopo
Nesta decisão, “empresa” ou `tenant` é a **conta** contratante. Dentro dela há empresas legais e unidades ([ADR-0008](ADR-0008-hierarquia-e-limites.md)).

- **Por unidade:** solicitações, orçamentos, agenda, ordens de serviço, estoque, financeiro, conversas. Unidade encerrada não recebe gravação genérica ([ADR-0009](ADR-0009-ciclo-de-vida-da-unidade.md)).
- **Por empresa legal** (permissão na conta ou em unidade ativa dela): clientes, itens atendidos e consentimentos.
- **Comum à conta** (permissão em qualquer unidade ativa): catálogo.
- **Somente conta inteira:** vínculos externos e administração.

Filiais da mesma empresa legal compartilham clientes. Se uma empresa exigir carteiras separadas entre filiais, o modelo precisa de uma extensão antes de atendê-la.

## Consequências e limites
- A atualização de linha sem permissão afeta zero linhas, sem erro: a API deve tratar isso como recusa.
- Unicidades que valem para a conta inteira (origem de lançamento, identificador de pagamento externo) permitem a quem escreve em uma unidade descobrir que um identificador já existe em outra, inclusive de outra empresa legal.
- Campo, relação, finalidade e equipe estão especificados em [05](../05-contexto-schema-autorizacao.md) e, na data deste ADR, ainda não aplicados no banco (histórico; aplicados desde a fundação, ver painel).
- O custo das funções de permissão por linha não foi medido com volume.
