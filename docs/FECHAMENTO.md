# Fechamento: da oportunidade à operação efetivada (Trilha 2)

Decisão de 2026-12-15 (21:03). **Fechamento** é o conceito transversal do Bortys: o processo que transforma uma oportunidade comercial em operação efetivada. "Pacto" e "Link de Pacto" não são mais nomenclatura. O link externo inicial é o **Link de Aceite**. Não é decisão de merge, de deploy nem de aplicação de migration no banco hospedado.

## 1. Conceitos separados (não lineares, sem entidade monolítica)

| Conceito | O que é | Onde mora (reuso primeiro) | O que é novo |
|---|---|---|---|
| Proposta | condições comerciais apresentadas | `quotes` + `quote_lines` (congeladas ao sair de rascunho) | `quote_proposals`: retrato imutável e com hash do que foi apresentado, ligado a um modelo de termos |
| Aceite | concordância do cliente | nada | `acceptances` (somente inclusão): quem, quando, qual versão (hash), evidência técnica; por link ou assistido |
| Formalização | registro dos termos e responsabilidades | nada | `closing_terms` (modelos versionados) e `formalizations` (registro do que foi acordado, com hash dos termos) |
| Pagamento | liquidação total ou parcial | `receivables` (`deposit`/`charge`), `receive_receivable` | nada: o Fechamento só lê |
| Efetivação | confirmação da operação | `quotes` aprovado, `work_orders` | `effectuate_closing` e o aceite automático opcional (aprova o orçamento; não abre ordem sozinho) |
| Conclusão | encerra a execução e consolida o resultado | `work_orders` concluída, `work_order_costing` (receita, custo, margem, cobrado, recebido) | `closing_result`: leitura que reúne o que já existe |

Cada etapa é independente. Quais são **exigidas** antes da Efetivação é política da empresa (`closing_policies`): aceite, formalização, sinal pago. Ordem livre: o sinal pode vir antes do aceite, a formalização por papel antes do link, etc. O estado do Fechamento é **derivado** das tabelas de cada etapa (`closing_status`), não guardado: não há como divergir.

## 2. Entidades, estados e eventos

- `closing_terms` (empresa, versão, título, texto, hash; imutável, só desativa). `closing_policies` (uma por empresa).
- `quote_proposals`: `current` → `superseded` | `withdrawn`. Uma vigente por orçamento.
- `acceptance_links`: `active` → `revoked`; vence por data; guarda só o hash do código (o código aparece uma vez).
- `acceptances`: somente inclusão; uma por proposta.
- `formalizations`: somente inclusão; uma por proposta.
- `closing_events`: linha do tempo somente inclusão (proposta emitida, link criado/revogado/aberto, aceite, formalização, efetivação, ordem criada, retirada).

## 3. Permissões e entradas

| Ação | Quem | Regra |
|---|---|---|
| Modelo de termos, política | `quotes.approve` | auditado |
| Emitir/retirar proposta, criar/revogar link | `quotes.write` | só orçamento enviado e vigente |
| Aceite assistido, formalização assistida, efetivar | `quotes.approve` | com motivo quando passa por cima de exigência |
| Ordem de serviço a partir da efetivação | `workorders.write` | usa a regra já validada da ordem |
| Ver o link e aceitar | sem login | só com o código; resposta idêntica para código inexistente, vencido ou revogado; limite de tentativas; o aceite exige o hash do que o cliente viu |

## 4. Integrações e dependências

Módulo `sales` (e `crm`), recurso `sales.acceptance_link` (liga/desliga por empresa, vale em todas as modalidades do Solo e nos demais perfis). Recebíveis, ordem de serviço, estoque e custeio **não foram alterados**. Única mudança em código já validado: a transição `sent → approved` aceita a autorização interna de um aceite registrado (mesmo mecanismo de autorização que já existe para cancelar orçamento aprovado), coberta por teste de regressão.

## 5. Diferença em relação ao mercado (sem preços)

HoneyBook/Dubsado/Bonsai juntam proposta, contrato e fatura num arquivo único; Jobber e Housecall Pro aprovam orçamento pelo portal; Conta Azul liga venda, cobrança e nota. O Bortys separa as etapas (ordem livre por segmento), prova **qual versão** o cliente aceitou (hash), guarda evidência técnica sem expor dado pessoal (só hashes), não enumera links, e continua até a ordem, a cobrança e a margem sem redigitar.

## 6. Fora desta entrega (registrado)

Assinatura eletrônica qualificada de terceiros e anexo de contrato em papel (dependem de provedor e do módulo de anexos, hoje por cliente); envio do link por e-mail/WhatsApp (canais externos desligados); cobrança de sinal pelo link (provedor de pagamento externo); tela do cliente e do painel.
