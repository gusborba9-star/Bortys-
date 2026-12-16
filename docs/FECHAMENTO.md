# Fechamento: da oportunidade à operação efetivada (Trilha 2)

Decisão de 2026-12-15 (21:03). **Fechamento** é o conceito transversal do Bortys: o processo que transforma uma oportunidade comercial em operação efetivada. "Pacto" e "Link de Pacto" não são mais nomenclatura. O link externo inicial é o **Link de Aceite**. Não é decisão de merge, de deploy nem de aplicação de migration no banco hospedado.

## 1. Conceitos separados (não lineares, sem entidade monolítica)

| Conceito | O que é | Onde mora (reuso primeiro) | O que é novo |
|---|---|---|---|
| Proposta | condições comerciais apresentadas | `quotes` + `quote_lines` (congeladas ao sair de rascunho) | `quote_proposals`: retrato imutável e com hash do que foi apresentado, ligado a um modelo de termos |
| Aceite | concordância do cliente | nada | `acceptances` (somente inclusão): quem, quando, qual versão (hash), evidência técnica; por link ou assistido |
| Formalização | registro dos termos e responsabilidades | nada | `closing_terms` (modelos versionados) e `formalizations` (registro do que foi acordado, com hash dos termos) |
| Pagamento | liquidação total ou parcial | `receivables` (`deposit`/`charge`), `receive_receivable` | nada: o Fechamento só lê. Como o sinal só pode ser cobrado depois que o orçamento é aprovado (regra dos recebíveis), a exigência de sinal condiciona a **abertura da ordem**, não a aprovação |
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

Módulo `sales` (e `crm`), recurso `sales.acceptance_link` (liga/desliga por empresa, vale em todas as modalidades do Solo e nos demais perfis). Recebíveis, ordem de serviço, estoque e custeio **não foram alterados**. Única mudança em código já validado: `app.enforce_state` aceita a transição `sent → approved` sem usuário somente quando uma função do Fechamento marcou a transação e criou a gravação nomeada daquele orçamento (mesmo mecanismo do A2); sem a marca, o comportamento é idêntico. Coberta pela suíte completa.

## 5. Diferença em relação ao mercado (sem preços)

HoneyBook/Dubsado/Bonsai juntam proposta, contrato e fatura num arquivo único; Jobber e Housecall Pro aprovam orçamento pelo portal; Conta Azul liga venda, cobrança e nota. O Bortys separa as etapas (ordem livre por segmento), prova **qual versão** o cliente aceitou (hash), guarda evidência técnica sem expor dado pessoal (só hashes), não enumera links, e continua até a ordem, a cobrança e a margem sem redigitar.

## 6. Fora desta entrega (registrado)

Assinatura eletrônica qualificada de terceiros e anexo de contrato em papel (dependem de provedor e do módulo de anexos, hoje por cliente); envio do link por e-mail/WhatsApp (canais externos desligados); cobrança de sinal pelo link (provedor de pagamento externo); tela do cliente e do painel.

## 7. Entregue (2026-12-15) e riscos residuais

Implementado e testado em banco descartável: migration `20261215190000_closing`, 14 funções da equipe (termos, política, proposta, link, aceite e formalização assistidos, efetivação, painel, linha do tempo, resultado) e 2 funções sem login (`acceptance_view`, `acceptance_accept`, só para o papel anônimo). Nenhuma tela ainda; nada integrado nem aplicado ao banco hospedado.

- Segurança: código de 244 bits, só o hash guardado; resposta idêntica para código inexistente, vencido, revogado ou proposta retirada; limite por link e global; aceite exige o hash da versão vista; tabelas somente de inclusão; evidência só em hash; ordem de trava única (orçamento, depois proposta) provada por teste de concorrência.
- Residual 1: o limite global de requisições sem login (`acceptance:all`) segue o padrão do perfil público; proteção de borda (firewall) é decisão externa.
- Residual 2: o aceite guarda o nome informado e hashes de rede como prova; a base legal e o prazo de retenção do registro de aceite entram na revisão do advogado (não foi alterado o fluxo de direitos do titular).
- Residual 3: quem está logado também precisa abrir o Link de Aceite pela chave pública (a tela deve chamar sem sessão).
- Fora de escopo: envio do link por canal externo, sinal pago pelo link, assinatura qualificada, telas.
