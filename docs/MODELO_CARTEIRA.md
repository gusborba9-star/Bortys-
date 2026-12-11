# Carteira do cliente

Capacidade transversal sobre o financeiro: o cliente guarda crédito, vale, sinal ou pacote pré-pago, e cada
uso fica no livro de movimentações. Estado: **implementada e testada em banco descartável (PostgreSQL 16 local)**;
não aplicada no banco hospedado, não implantada, não homologada com usuário real.

## O que existe

| Instrumento | Medida | Nasce de | Consome |
|---|---|---|---|
| Crédito | dinheiro | compra paga, cortesia ou estorno em crédito | paga qualquer conta do mesmo cliente na unidade |
| Vale | dinheiro | cortesia ou compra | só a parte de serviço ou de produto do orçamento da conta |
| Sinal | dinheiro | recebível de sinal ligado a orçamento ou ordem | só a operação para a qual foi recebido; não é crédito livre |
| Pacote | unidades de um serviço | compra paga ou cortesia | reserva por agendamento, uso na conclusão, liberação ao cancelar |

## Regras (no banco, não na tela)

- O saldo **nunca é gravado**: sai do livro `wallet_entries` (entrada, retirada, reserva, liberação, uso, estorno, vencimento), somente de acréscimo.
- Cada movimento trava a linha do instrumento: não há saldo negativo, uso em duplicidade nem reserva acima do saldo, nem em acesso simultâneo.
- Compra: o instrumento fica pendente até o recebível ligado estar pago; estornar o pagamento retira o saldo se ninguém usou, e recusa se já houve uso (desfaz-se o uso antes).
- Uso em dinheiro vira baixa do recebível com meio «carteira», sem lançamento de caixa novo (o caixa entrou na compra). O relatório de caixa separa o que foi pago com a carteira; adiantamento não vira receita realizada por conta própria.
- Cortesia e estorno em crédito exigem motivo e a permissão de estorno do financeiro; compra e uso pedem a permissão de escrita.
- Chave de repetição em toda operação: repetir devolve o mesmo resultado, trocar o conteúdo com a mesma chave é recusado.
- Validade: instrumento vencido não se usa; a rotina de vencimento retira só o saldo livre e honra reservas já feitas.
- Cliente unido a outro (união de cadastros) mantém a carteira do grupo. Cada empresa e cada unidade veem só o seu: nada de saldo entre empresas independentes.
- Tabelas fechadas ao aplicativo, acesso só por funções com porta de permissão, módulo financeiro obrigatório, tudo na trilha de auditoria e na cópia da empresa.

## Telas

`Financeiro → Carteira do cliente` (e atalho na ficha do cliente): sinais da unidade (vencendo, saldo baixo, parado há mais de 90 dias), saldos, lançar cortesia, pagar conta com o saldo, usar unidade do pacote, desfazer uso, histórico.

## Ainda não ligado

- Gancho na agenda: reservar a unidade do pacote ao agendar (a função e a conclusão/cancelamento automáticos existem e são testados; falta o botão na tela da agenda).
- Venda do pacote e do crédito pela tela de cobrança (hoje a compra se liga ao recebível pela função; a tela lança cortesias).
- Rotina agendada de vencimento (função pronta) e avisos automáticos de saldo baixo ou vencendo (hoje só os sinais na tela).
- Uso entre unidades de uma mesma empresa (matriz/filial): decisão pendente.
- Política de no-show para pacotes: hoje libera a unidade; decisão comercial pendente.
- Reembolso em dinheiro de saldo da carteira: decisão comercial pendente.

## Verificação

Teste de banco `tests/test_wallet.py` (21 casos: compra, uso parcial e total, concorrência, repetição, reserva e liberação por agendamento, estorno, validade, vale restrito, pacote, sinal, isolamento, permissões, caixa, auditoria, imutabilidade), 21 sabotagens em `tools/audit/mutations.py` e teste de leitura dos formulários em `web/tests/wallet.test.ts`.
