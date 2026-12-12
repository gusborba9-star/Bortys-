# Carteira do cliente

Capacidade transversal sobre o financeiro: o cliente guarda crédito, vale, sinal ou pacote pré-pago, e cada
uso fica no livro de movimentações. Estado: **implementada e testada em banco descartável (PostgreSQL 16 local e PostgreSQL 17 na integração contínua)**;
migrations aplicadas no banco hospedado (2026-12-12, cerca de 36 s após o merge das PRs #106 e #107; origem e autoria não identificadas, ver [CONTROLE_DE_IMPLANTACAO](CONTROLE_DE_IMPLANTACAO.md) §6), aplicação não implantada, não homologada com usuário real, não liberada para uso real.

## O que existe

| Instrumento | Medida | Nasce de | Consome |
|---|---|---|---|
| Crédito | dinheiro | compra paga, cortesia ou estorno em crédito | paga qualquer conta do mesmo cliente na unidade |
| Vale | dinheiro | cortesia ou compra | só a parte de serviço ou de produto do orçamento da conta |
| Sinal | dinheiro | recebível de sinal ligado a orçamento ou ordem | só a operação para a qual foi recebido; não é crédito livre |
| Pacote | unidades de um serviço | compra paga ou cortesia | reserva por agendamento, uso na conclusão, liberação ou consumo ao cancelar ou faltar, conforme a política |

## Regras (no banco, não na tela)

- O saldo **nunca é gravado**: sai do livro `wallet_entries` (entrada, retirada, reserva, liberação, uso, estorno, vencimento), somente de acréscimo.
- Cada movimento trava a linha do instrumento: não há saldo negativo, uso em duplicidade nem reserva acima do saldo, nem em acesso simultâneo.
- Compra: o instrumento fica pendente até o recebível ligado estar pago; estornar o pagamento retira o saldo se ninguém usou, e recusa se já houve uso (desfaz-se o uso antes).
- Uso em dinheiro vira baixa do recebível com meio «carteira», sem lançamento de caixa novo (o caixa entrou na compra). O relatório de caixa separa o que foi pago com a carteira; adiantamento não vira receita realizada por conta própria.
- Cortesia e estorno em crédito exigem motivo e a permissão de estorno do financeiro; compra e uso pedem a permissão de escrita.
- Chave de repetição em toda operação: repetir devolve o mesmo resultado, trocar o conteúdo com a mesma chave é recusado.
- Validade: instrumento vencido não se usa; a rotina de vencimento retira só o saldo livre e honra reservas já feitas.
- Cliente unido a outro (união de cadastros) mantém a carteira do grupo. Empresas independentes nunca veem nem usam o saldo uma da outra.
- Tabelas fechadas ao aplicativo, acesso só por funções com porta de permissão, módulo financeiro obrigatório, tudo na trilha de auditoria e na cópia da empresa.

## Decisões comerciais implementadas

**Falta e cancelamento (pacote).** Cancelar dentro do prazo libera a unidade; cancelar fora do prazo e faltar sem cancelar consomem a unidade
por padrão. A empresa define, por padrão e por serviço, o aviso mínimo (0 a 720 horas) e, para cancelamento tardio e para falta, se a unidade
é consumida ou devolvida ao saldo. Agendamento expirado sempre libera. O livro grava o motivo, a hora e quem operou; uma reserva se encerra
uma única vez (índice único), então não há consumo em duplicidade. A política mora em `wallet_policies` (função `set_wallet_policy`, permissão de estorno).

**Unidades da mesma empresa.** Por padrão o saldo vale em todas as unidades da mesma empresa legal (matriz e filiais); a empresa pode
restringir (linha padrão da política) ou prender um instrumento à unidade de origem (`unit_only`). Empresas independentes nunca compartilham saldo.
O livro guarda a unidade de origem do instrumento e, à parte, a unidade onde a operação ocorreu; a baixa da conta fica na unidade que a recebeu.
Compensação gerencial (fechamento da carteira, implementada na branch `carteira-fechamento`, ainda não integrada): cada consumo grava `settle_cents`, o valor que
ele representa para a unidade que vendeu (preço pago da compra rateado pelas unidades; a última unidade leva o resto, então o total consumido fecha exatamente
no preço; o estorno repete o valor do consumo). `wallet_settlement` (permissão de leitura do financeiro) mostra, por unidade e período, o que a unidade tem a
receber (vendeu, outra consumiu), a pagar (consumiu o que outra vendeu), o saldo por unidade da outra ponta, os movimentos com vínculo ao agendamento ou à conta e o
valor do que ela vendeu e ainda resta (consumido, devolvido ao cliente e disponível, separados: o disponível é o preço pago menos o consumido e menos o reembolso efetivo, já descontados os reembolsos estornados). O consumo nunca passa do que sobra do preço: o rateio considera as unidades devolvidas, e a última unidade fecha no que resta. O dinheiro devolvido no período aparece como total informativo (`refunded_cents`), fora da compensação. É só leitura: não grava caixa nem receita, então nada se duplica; o acerto em dinheiro entre as unidades continua
sendo decisão da empresa. Não entram: cortesia e crédito sem compra (valor zero), uso na própria unidade e reembolso (fica no caixa da unidade que devolveu).

**Reembolso.** Nunca automático e nunca por conversão de crédito em dinheiro. É uma operação própria (`refund_wallet_instrument`): permissão de
estorno, motivo, apontando a baixa de dinheiro da compra e dentro do que ela pagou (em pacote, proporcional às unidades devolvidas). Tira o saldo
do livro e grava a saída de caixa própria na unidade que recebeu; o estorno do reembolso devolve o saldo e grava a entrada espelho. O estorno da
baixa da compra continua recusado depois que o saldo foi mexido, então não há devolução dupla.

**Vencimento.** Saldo vencido nunca é usado (conferido na hora). A rotina `app.expire_wallet_all` retira o saldo livre vencido de todas as empresas
(agendada às 05:25 UTC pelo agendador do banco, job `bortys-wallet-expiry` ativo no hospedado; no banco descartável roda por chamada) e a tela mostra quantos ainda estão no livro.

## Telas

`Financeiro → Carteira do cliente` (e atalho na ficha do cliente): sinais da unidade (vencendo, saldo baixo, parado há mais de 90 dias), saldos,
venda de crédito ou pacote pela cobrança (abre a cobrança e o instrumento numa só transação; o pagamento ativa), lançar cortesia, pagar conta com o
saldo, usar unidade do pacote, devolução em dinheiro e seu estorno, desfazer uso, política de falta e cancelamento, histórico.
`Agenda`: ao lado de cada agendamento aberto, quem lê o financeiro reserva uma unidade do pacote do cliente; concluir consome e cancelar segue a política.

## Ainda não ligado

- Avisos automáticos ao cliente (saldo baixo, vencendo): hoje só os sinais para a equipe na tela.
- Aplicação das migrações no banco hospedado, implantação e homologação com usuário real: dependem de autorização específica.
- Serviço no agendamento (branch `carteira-fechamento`): `booking_service_events` guarda o histórico (adiciona/retira) de um ou mais serviços por agendamento;
  a agenda registra o serviço ao agendar, o pedido público grava o serviço escolhido e `set_booking_services` troca o conjunto enquanto o agendamento está aberto.
  A reserva do pacote exige que o serviço do pacote esteja no agendamento e o serviço do pacote não pode sair enquanto há reserva. Agendamentos antigos continuam
  sem serviço (nada é presumido): a agenda pede para registrar o serviço antes de reservar.
- Concorrência: ordem de travas única nas operações que juntam carteira e recebível e repetição do impasse (40P01) implementada no banco (até 4 tentativas, espera crescente) e no servidor web;
  a repetição usa a mesma chave de idempotência, então não duplica. **Cobertura comprovada da repetição (limitada):** no banco, só o reembolso tem teste de repetição (o mesmo molde existe nas outras três operações, sem teste próprio); no servidor, só o teste unitário genérico da `withRetry`, sem teste da repetição em nenhuma operação da carteira. Não há declaração de cobertura geral.

## Verificação

Teste de banco `tests/test_wallet.py` (34 casos: compra, uso parcial e total, concorrência, repetição, reserva e liberação por agendamento, estorno, validade, vale restrito, pacote, sinal, isolamento, permissões, caixa, auditoria, imutabilidade), as sabotagens em `tools/audit/mutations.py` e teste de leitura dos formulários em `web/tests/wallet.test.ts`.
