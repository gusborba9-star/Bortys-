# 4.1 — Transferência entre profissionais (T-9)

Trilha do canal do cliente (rótulo histórico «Onda 4.1»; ver [painel, seção 3](../PAINEL_DE_PROGRESSO.md)). Estado: **implementada e testada** (estado 4); sem homologação.

## O que o mercado entrega e o que o Bortys entrega
- **Mercado:** quando a pessoa sai de férias ou da empresa, a carteira é refeita ficha a ficha ou entregue em bloco, sem motivo registrado; as tarefas de acompanhamento ficam com quem saiu.
- **Bortys:** a ficha é passada de um profissional a outro **em uma etapa**, com **motivo da lista**, observação curta, **tarefas abertas junto** e **histórico imutável**. O cliente nunca fica sem responsável.

## Como funciona
- `transfer_customer(tenant, cliente, de, para, motivo, observação)`; só em empresa de carteira por profissional (`by_professional`).
- Quem pode: a própria pessoa que passa (é responsável pela ficha) ou quem tem a guarda (`customers.custody`).
- Regras: cliente não unido; «de» precisa ser responsável; «para» ativo, dentro da validade e com acesso a clientes; pessoas diferentes; motivo em `absence, specialty, workload, request, leaving, other`; observação até 300 caracteres.
- Efeito: entra o destino, sai quem passou (que deixa de ver a ficha, salvo guarda), as tarefas abertas **dessa pessoa** passam ao destino (fechadas e de outros não mudam), grava `customer_transfers` e a auditoria `customer_transferred`. Devolve quantas tarefas foram.
- Histórico: tabela só de acréscimo (sem alterar, apagar ou truncar; a única exceção é a observação livre, zerada quando o titular é apagado), trancada para cliente apagado, visível a quem enxerga o cliente; a cópia da empresa a leva (seção `customer_transfers`).
- Ficha: formulário «Transferir o cliente» e lista «Transferências anteriores» na seção de responsáveis; tradução em inglês.

## Banco e arquivos
Migration `20261206160000_customer_transfer.sql` (tabela, função, nova versão de `app.export_sections()`); registro de esquemas (versão 6) com a entidade `customer_transfer`, três relações e o consumidor da ficha; `db/down.sql`; stub do e2e; lista de RPCs do teste de isolamento.

## Evidências
- Banco: `tests/test_customer_transfer.py` (12 testes). Mutações: 26 novas detectadas (YM34); 3 de exportação reapontadas para a migration nova. Verificação de sabotagens vivas: 1297/1297.
- App: `web/tests/customers.test.ts` (leitura da transferência), `web/e2e/test_customers.py::test_a_customer_is_transferred_between_professionals_with_history`; 3 sabotagens novas do app, todas detectadas.

## Limites
- Uma ficha por vez; não há transferência em lote (a entrega em lote da guarda continua pela tela de guarda).
- Só empresas de carteira por profissional; nas que compartilham clientes não há responsável por ficha.
- Sem homologação por quem opera.
