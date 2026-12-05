# Onda 3 — fatia 16: estoque e financeiro operacional (telas)

**Estado:** construída e testada (2026-12-05). Sem SQL novo: saldo, origem única e estorno espelhado já eram regras do banco.

## O que a pessoa faz
- **Estoque (por unidade):** escolhe um produto do catálogo para controlar; registra entrada, devolução, saída por consumo ou venda e ajuste para mais ou para menos; vê o saldo e os últimos movimentos.
- **Financeiro (por unidade):** lança entrada ou saída, estorna um lançamento e registra o recebimento de uma ordem de serviço concluída. O saldo da unidade aparece no topo.

## Decisões
- **O sinal sai do tipo do movimento**, nunca do número digitado. Quantidade negativa ou zero é recusada na leitura.
- **Saldo nunca fica negativo**: aviso claro antes de tentar e restrição do banco como garantia (a concorrência não fura).
- **Duplo envio não duplica.** Cada formulário carrega uma chave única, usada como origem do movimento/lançamento; reenviar o mesmo formulário recebe «já foi registrado» e o saldo não muda. Isso protege contra duplo clique, atualização da página e rede ruim.
- **Estorno é o espelho**: sentido oposto, mesmo valor, ligado ao original; não se estorna um estorno nem duas vezes (o banco confere). Entradas já estornadas aparecem marcadas.
- **Recebimento de ordem**: só ordem concluída, com orçamento aprovado; o valor é o do orçamento, lido no servidor (o banco ainda confere valor e situação). Cada ordem recebe uma vez só.
- Serviço não tem saldo: só produto ativo entra no estoque.

## Comparação com o mercado
| | Conta Azul | Salesforce | TOTVS | Bortys |
|---|---|---|---|---|
| Saldo de estoque por unidade | sim | por produto (extensão) | sim | sim, por unidade |
| Saldo só muda por movimento registrado | parcial | — | sim | **garantido no banco**, sem edição direta |
| Duplo envio protegido | — | — | — | **chave por formulário** |
| Estorno | edição/cancelamento | — | estorno contábil | **espelho imutável**, histórico preservado |
| Recebimento amarrado à ordem e ao orçamento | manual | manual | por parametrização | **valor do orçamento aprovado, uma vez por ordem** |

## Fica para depois
Referência de pagamento em provedor externo (Onda 5, depende das decisões comerciais), baixa automática de estoque ao concluir a ordem, relatórios e exportação financeira.

## Verificação
Vitest (`web/tests/stock-finance.test.ts`), e2e (`web/e2e/test_stock_finance.py`: saldo, saída maior que o saldo, quantidade inválida, duplo envio, lançamento, valor zero/negativo, estorno, recebimento de ordem, outra empresa → 404).
