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
| Pagamento | Recebíveis, parcelas, carteira; **sinal pelo link** (trilha 4); núcleo A2 com provedor simulado | Provedor real (decisão comercial); **cobrança do saldo final pelo link** | Sinal feito; saldo final é o próximo passo |
| Efetivação e execução | Efetivar orçamento, abrir ordem de serviço, visitas de campo, materiais | **O cliente não acompanha a ordem de serviço** (nenhuma função pública de ordem existe; auditado: só 10 funções abertas ao público, nenhuma de ordem) | Lacuna |
| Custos e estoque | Receitas de serviço, materiais por ordem, custeio, estoque, compras e contas a pagar | – | Existe |
| Recebimentos | Baixa, estorno, conciliação, caixa | – | Existe |
| Despesas e resultado | Contas a pagar, caixa, margem por ordem | **Resultado por orçamento nas telas** | Feito (trilha 5) |
| Relacionamento posterior | Planos de cuidado, retornos, indicadores do canal | Lembretes ativos dependem de canal | Existe; envio externo |

## 2. Etapas manuais desnecessárias encontradas (e o que foi feito)

1. Cobrar o sinal exigia ir ao financeiro, abrir o recebível e dar o código ao cliente por fora → agora o orçamento efetivado tem "Cobrar sinal" e o cliente paga pelo mesmo link da proposta.
2. Ver quanto o orçamento rendeu exigia somar telas diferentes → o orçamento efetivado mostra recebido, em aberto, custo e margem num bloco só.
3. Saber se o cliente tentou abrir um link morto → o quadro de Fechamentos destaca.

## 3. Próximos avanços independentes de decisão comercial (em ordem)

1. **Cobrança do saldo final pelo link** (mesmo desenho do sinal, sobre o recebível de cobrança da ordem). Pede uma decisão técnica reversível: por quanto tempo o link de uma proposta efetivada continua valendo para pagamento.
2. **Acompanhamento da ordem de serviço pelo cliente**, somente leitura, no mesmo contrato de link ([Central de Links](CENTRAL_DE_LINKS.md)).
3. **Central de Links** (leitura única de todos os links ativos, com revogação pela função do dono de cada tipo).

## 4. O que depende de fora (isolado, não bloqueia o resto)

Provedor de pagamento real, credenciais e taxas; canais de envio (WhatsApp, e-mail); assinatura qualificada; provedor de IA; revisão jurídica de retenção; valores, franquias e condições comerciais.
