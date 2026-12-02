# Onda 3 — Clientes e operação

Estado (2026-12-02): fatias 1 (carteira), 2 (telas de Clientes) e 3 (registro de leitura, entrega em lote, tela da guarda) construídas e testadas.

| Fatia | O quê | Estado |
|---|---|---|
| 1 | Carteira por profissional, guarda da empresa, indicadores | banco pronto e testado; telas pendentes |
| 2 | Telas de Clientes, ativos, consentimento por canal | feita |
| 3 | Registro de quem consultou, entrega em lote, tela da guarda e indicadores | feita; ver abaixo |

Documento da fatia: [01-carteira-de-clientes.md](01-carteira-de-clientes.md).

## Fatia 2 — telas de Clientes (2026-12-02)
Lista com busca (nome, e-mail, telefone), cadastro, ficha com edição, inativar/reativar, itens atendidos e consentimento por canal e finalidade (cada registro novo, histórico preservado). pt-BR e en, celular e desktop. O cadastro nunca pede a linha de volta (empresas por profissional). Cliente de outra empresa, fora da carteira e id inexistente respondem 404 igual. Testes: 5 de navegador (inclui ataques e modo clínica), unitários, 3 sabotagens do app. Ainda sem: guarda/entrega de clientes sem responsável e indicadores na tela, inclusão de segundo profissional, escolha da empresa legal na edição.

## Fatia 3 — registro de leitura e guarda em lote (2026-12-02)
Resposta às lacunas 2, 3 e 9 (parcial) do [comparativo de mercado](../COMPARATIVO_MERCADO_ONDAS_2_3.md).
- **Quem consultou:** abrir a ficha grava quem, quando e se foi pela guarda (cliente fora da carteira da pessoa). Uma consulta por pessoa e ficha a cada 10 minutos. A tabela só aceita inserção em nome de quem está logado, de cliente que ele enxerga; ninguém altera, apaga ou esvazia (nem administrador do banco). Quem tem `customers.audit` lê, sem o conteúdo do cliente. Se o registro falha, a ficha **não abre** (falha fechada).
- **Entrega em lote:** quando um profissional sai, quem tem a guarda entrega de uma vez todos os clientes dele que ficaram sem responsável, com motivo e **um** registro de auditoria com a contagem. Só vale para quem já saiu, para quem está ativo e atende clientes, e nunca toca cliente que já tem outro responsável.
- **Tela de guarda** (`/empresas/[conta]/clientes/guarda`): carteira por profissional, clientes sem profissional, entrega em lote e individual. Para quem não tem a guarda a página responde 404.
- Testes: 8 do banco (mais a suíte inteira, 2 partes), 16 proteções na auditoria, 3 de navegador, 4 sabotagens do app, unitários.
- Ainda não: nome de exibição de quem saiu (lacuna 7; hoje aparece e-mail ou código curto), inclusão de segundo profissional pela tela, filtro por período do registro.
