# Fatia 1 — Carteira de clientes

Migração: `20261201000010_customer_portfolio.sql`. Testes: `tests/test_customer_portfolio.py` (12) e 23 proteções na auditoria (`carteira: …`).

## Regra
- Cada empresa tem um modo de visibilidade: `shared` (todos com permissão veem, como antes) ou `by_professional` (clínicas e similares).
- Em `by_professional`, o cliente só é visto pelos profissionais responsáveis por ele. Quem cadastra vira responsável. Um responsável inclui outro; o cliente nunca fica sem responsável.
- Tudo que pende do cliente (ativos, consentimentos, pedidos, orçamentos e linhas, agendamentos, ordens, conversas e mensagens) segue a mesma regra. Fatias futuras (financeiro, estoque…) devem seguir a carteira.
- Dona/gestor veem só indicadores (`carteira_overview`, permissão `customers.overview`): contagens, nunca o conteúdo.
- Só a equipe Bortys (dona da plataforma, aal2, com motivo) escolhe o modo, e só antes de existirem clientes.

## Continuidade (profissional que sai)
- Cliente sem responsável vigente (todos desligados ou expirados) fica sob guarda de quem tem `customers.custody`: vê o cliente e o histórico e o entrega a outro profissional com motivo, registrado na auditoria (`custody_handover`).
- Profissional suspenso não é desligado: o cliente continua dele.

## Limites conhecidos
- Em `by_professional` o cliente cria o cliente com id próprio e sem RETURNING (a política de leitura só enxerga a linha depois do gatilho). RETURNING dá 42501.
- Leitura não é auditada; só a entrega da guarda. Auditar quem viu um cliente segue em aberto.
- A proteção «alteração de clientes aberta» é equivalente (UPDATE exige leitura); a política fica como defesa em profundidade.

## Pendências do responsável / advogado
Base legal e política para guarda e transferência de prontuário quando o profissional sai; prazos de retenção.
