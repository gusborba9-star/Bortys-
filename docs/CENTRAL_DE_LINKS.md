# Central de Links e Documentos

Auditoria do que existe e decisão de arquitetura. Estado (2026-12-16): **infraestrutura comum construída e testada em banco descartável, na web e no navegador; não integrada, não homologada, não implantada.** O Link de Aceite continua na tabela dele; os tipos novos nascem direto no contrato comum (§4).

## 1. O que existe hoje (auditado no código)

| Mecanismo | Para quê | Credencial | Poder | Vence | Revoga | Rastreia |
|---|---|---|---|---|---|---|
| Link de Aceite (`acceptance_links`) | Cliente vê e aceita proposta; vê e paga o sinal | Código aleatório de 64 hex; o banco guarda só o resumo | Ver a proposta, aceitar uma vez, pedir ajuste, pedir o pagamento do sinal | Sim (dias da política) | Sim, com motivo | Aberturas, tentativas em link morto, compartilhamentos declarados |
| Compartilhamento de cliente (`customer_shares`) | Contador ou assessor lê seções da ficha | Conta da pessoa (e-mail), não um código solto | Só leitura, só seções escolhidas | Sim (até 30 dias) | Sim | Aberturas |
| Vínculo do canal (`customer_links`, entradas do canal) | Cliente liga a conta dele à empresa | Uso único, preso ao e-mail | Enviar e ver o que ele mesmo enviou | Sim | Sim | Sim |
| Convite de pessoa (`invitations`) | Entrar numa empresa | Uso único, preso ao e-mail, resumo guardado | Aceitar o papel oferecido | Sim | Sim | Sim |
| Perfil e agenda públicos (`public_profile`, `public_booking_*`) | Página pública da empresa e pedido de horário | Nome público (não é segredo) | Ler o perfil; pedir horário, sem efeito sem decisão da empresa | Não se aplica | Despublicar | Pedidos |
| `external_links` | **Não é link de compartilhamento**: é o vínculo com um identificador de sistema externo | – | – | – | – | – |

Conclusão da auditoria: cada mecanismo tem o **seu** vocabulário e a **sua** tela. Os mais novos (aceite, compartilhamento, convite) já seguem o mesmo padrão de segurança (resumo do código, vencimento, revogação, contagem, resposta uniforme), mas não há um lugar único em que a equipe veja, acompanhe e revogue tudo.

## 2. Decisão

1. **Não** unificar tabelas já validadas (isso quebraria o que está provado). A infraestrutura comum é um **contrato** e uma **leitura** única, não uma tabela nova que substitua as existentes.
2. **Contrato de link** (a que todo link novo obedece): (a) código aleatório de 256 bits, só o resumo guardado, mostrado uma vez; (b) uma **classe de poder** declarada, nunca implícita; (c) vencimento obrigatório; (d) revogação com motivo; (e) resposta idêntica para qualquer link que não valha; (f) limites por link, por código desconhecido e global; (g) evidência só como indício, nunca autorização; (h) estados distintos "gerado", "compartilhado (declarado)" e "mensagem enviada".
3. **Classes de poder** (não se confundem): **ver** (proposta, OS, documento) não permite alterar; **aceitar** não é confirmar pagamento; **pagar** não é prova de pagamento (só o provedor prova); **ver uma OS** não dá acesso ao ambiente interno.
4. **Central** = uma função de leitura por empresa (`links_overview`) que reúne, só leitura, os links ativos de cada tipo com estado, vencimento, aberturas e a ação de revogar chamando a função do dono de cada tipo. Cada tipo continua dono do seu ciclo.
5. **Extensões previstas, em ordem de dependência:** Link de Aceite (feito) → pagamento do sinal (feito, §10 do Fechamento) → link de pagamento de cobrança avulsa (recebível) → acompanhamento da OS pelo cliente (somente leitura) → agendamento/confirmação.

## 3. O que foi construído (implementado e testado; nada implantado)

- **Tabelas:** `document_links` (links) e `document_link_events` (histórico imutável), com RLS fechada, sem exclusão nem reescrita (só as colunas de contagem e revogação mudam) e sem acesso direto de nenhum papel: tudo passa por função.
- **Tipos:** `charge_payment` (poder `pay`, assunto: um recebível) e `order_tracking` (poder `view`, assunto: uma ordem de serviço). O banco impede combinação de tipo, poder e assunto diferente da declarada.
- **Equipe:** `create_document_link`, `document_links_list`, `document_link_timeline`, `mark_document_link_shared`, `revoke_document_link` e `links_overview`, que reúne, só leitura, o Link de Aceite e os links novos, cada linha só para quem pode ler o tipo.
- **Cliente (sem login):** `link_view`, `link_pay` e `link_message`, todos com limite global, por código desconhecido e por link, e a mesma resposta para tudo que não vale.
- **Cobrança:** o link cria uma tentativa de pagamento do núcleo A2 (a mesma do sinal, pelo ajudante comum `app.link_payment_attempt`), com valor = saldo ou o valor parcial fixado pela empresa, nunca acima do saldo. O navegador nunca prova pagamento: só o evento assinado do provedor baixa a cobrança. Não há segundo motor financeiro.
- **Acompanhamento da ordem:** leitura limitada (situação, contratação, serviços contratados, agendamento, resumo financeiro) e recado curto do cliente; nunca custo, margem, equipe, notas internas nem outro cliente.
- **Telas:** `/empresas/[conta]/links` (a Central: lista, histórico do link, revogação com motivo), geração e compartilhamento a partir de Contas a receber e de Ordens de serviço, e `/link/[codigo]` para o cliente, pensada para celular.
- **Compartilhar** é anotação declarada da equipe (copiar, aparelho, WhatsApp, e-mail, SMS, QR), nunca "mensagem enviada". Nenhum canal de envio está ligado e nada é simulado.

## 4. Decisão sobre o Link de Aceite

Mantido na tabela própria (`acceptance_links`), já validada. A Central o **lê** e a revogação continua pela função dele. Migrá-lo para `document_links` é possível, mas muda uma tabela validada sem ganho funcional hoje; fica como decisão registrada, a retomar se um segundo tipo precisar compartilhar o mesmo histórico.

## 5. Pendências

- Agendamento e confirmação por link, e pedidos/documentos operacionais, são os próximos tipos; **não existem**.
- Evidências e documentos compartilháveis no acompanhamento da ordem: o desenho exige permissão por arquivo marcada como "visível ao cliente"; **ainda não construído**.
- Pedido de informação e aprovação do cliente dentro do acompanhamento: **não construído** (hoje só há o recado).
- Envio ativo (WhatsApp, e-mail, SMS) depende de canal externo desligado.
- Provedor de pagamento real: credenciais, taxas e contrato (decisão e ação externas); hoje só simulador e sandbox.
- Vercel: regra de limite de taxa para `/aceite/*` e `/link/*` recomendada, **não aplicada** (exige autorização).
