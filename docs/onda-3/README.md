# Onda 3 — Clientes e operação

Estado (2026-12-02): fatia 1 (carteira, banco) e fatia 2 (telas de Clientes) construídas e testadas; falta a tela da guarda e dos indicadores.

| Fatia | O quê | Estado |
|---|---|---|
| 1 | Carteira por profissional, guarda da empresa, indicadores | banco pronto e testado; telas pendentes |
| 2+ | Telas de Clientes, ativos, consentimento por canal | a fazer |

Documento da fatia: [01-carteira-de-clientes.md](01-carteira-de-clientes.md).

## Fatia 2 — telas de Clientes (2026-12-02)
Lista com busca (nome, e-mail, telefone), cadastro, ficha com edição, inativar/reativar, itens atendidos e consentimento por canal e finalidade (cada registro novo, histórico preservado). pt-BR e en, celular e desktop. O cadastro nunca pede a linha de volta (empresas por profissional). Cliente de outra empresa, fora da carteira e id inexistente respondem 404 igual. Testes: 5 de navegador (inclui ataques e modo clínica), unitários, 3 sabotagens do app. Ainda sem: guarda/entrega de clientes sem responsável e indicadores na tela, inclusão de segundo profissional, escolha da empresa legal na edição.
