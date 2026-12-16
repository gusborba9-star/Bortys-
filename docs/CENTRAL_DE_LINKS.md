# Central de Links e Documentos

Auditoria do que existe e decisão de arquitetura. Estado: **auditoria feita e desenho decidido; a infraestrutura comum ainda não está construída** (só o Link de Aceite, que é a primeira extensão, existe).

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

## 3. Pendências

- Construir `links_overview` e a tela da Central (próximo passo desta frente).
- Canal de envio (e-mail/WhatsApp) segue desligado; copiar e compartilhar não dependem dele.
