# Solo: auditoria do ciclo completo de quem atende sozinho

Auditoria funcional de 2026-12-16, feita **no código** (módulos, funções e telas existentes), aplicando a [superioridade funcional](SUPERIORIDADE_FUNCIONAL.md). Vale para Individual, Essencial e Operacional; o que muda entre elas é qual módulo está concedido (ver [Solo e modalidades](SOLO_MODALIDADES.md)). Nenhum preço, franquia ou limite comercial foi definido aqui.

## 1. O ciclo e o que cobre cada etapa

| Etapa do ciclo | O que existe hoje | Lacuna real (verificada) | Situação |
|---|---|---|---|
| Entrada de clientes | Cadastro, importação, canal do cliente, perfil público e pedido de horário/contato público | Envio ativo por WhatsApp/e-mail depende de canal externo desligado | Externo |
| Atendimento | Solicitações, triagem, conversas, agenda e reservas | – | Existe |
| Proposta | Orçamento com linhas e validade; proposta congelada com termos versionados | – | Existe (trilha 2) |
| Aceite | Link de Aceite sem login, aceite assistido, pedido de ajuste, comprovante | Envio do link pelo próprio Bortys depende de canal | Existe; envio externo |
| Formalização | Registro por papel, termos com hash | Assinatura qualificada de terceiros depende de provedor | Externo |
| Pagamento | Recebíveis, parcelas, carteira; **sinal pelo link** (trilha 4); núcleo A2 com provedor simulado | Provedor real (decisão comercial) | Sinal e **cobrança do saldo/parcial pelo link** feitos |
| Efetivação e execução | Efetivar orçamento, abrir ordem de serviço, visitas de campo, materiais | Acompanhamento da ordem pelo cliente construído (somente leitura + recado); falta anexar evidências e pedir aprovação pelo link | Parcial |
| Custos e estoque | Receitas de serviço, materiais por ordem, custeio, estoque, compras e contas a pagar | – | Existe |
| Recebimentos | Baixa, estorno, conciliação, caixa | – | Existe |
| Despesas e resultado | Contas a pagar, caixa, margem por ordem | **Resultado por orçamento nas telas** | Feito (trilha 5) |
| Relacionamento posterior | Planos de cuidado, retornos, indicadores do canal | Lembretes ativos dependem de canal | Existe; envio externo |

## 2. Etapas manuais desnecessárias encontradas (e o que foi feito)

1. Cobrar o sinal exigia ir ao financeiro, abrir o recebível e dar o código ao cliente por fora → agora o orçamento efetivado tem "Cobrar sinal" e o cliente paga pelo mesmo link da proposta.
2. Ver quanto o orçamento rendeu exigia somar telas diferentes → o orçamento efetivado mostra recebido, em aberto, custo e margem num bloco só.
3. Saber se o cliente tentou abrir um link morto → o quadro de Fechamentos destaca.

## 3. Avanços feitos e o que sobra (independente de decisão comercial)

1. **Feito:** cobrança de qualquer recebível por link (saldo ou valor parcial fixado), inclusive o saldo final, no contrato comum da [Central de Links](CENTRAL_DE_LINKS.md).
2. **Feito:** acompanhamento da ordem pelo cliente, somente leitura, com recado.
3. **Feito:** Central de Links (leitura única, revogação com motivo, histórico).
4. **Sobra:** anexos visíveis ao cliente e aprovação de orçamento adicional pelo link; agendamento por link; conciliação visível ao cliente. Nenhum destes depende de decisão comercial.

## 4. O que depende de fora (isolado, não bloqueia o resto)

Provedor de pagamento real, credenciais e taxas; canais de envio (WhatsApp, e-mail); assinatura qualificada; provedor de IA; revisão jurídica de retenção; valores, franquias e condições comerciais.
