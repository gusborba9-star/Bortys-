# 4.1 — lembretes automáticos de agendamento

**Estado:** construída e testada (auditoria 29/29, suíte completa). O envio real depende do domínio e do provedor (ver [envio de e-mail](18-envio-de-email.md)).

## O que faz
Cada empresa liga, por conta própria, o lembrete do atendimento confirmado e escolhe a antecedência (1 a 24 horas). Uma rotina a cada 15 minutos (`bortys-booking-reminders`) enfileira **uma vez** o lembrete ao cliente, só se: a empresa ligou; o agendamento está confirmado e dentro da janela; o cliente tem e-mail e consentimento vigente para avisos de serviço por e-mail.

## Garantias
- Antes de sair, o lembrete é conferido de novo: agendamento cancelado, remarcado ou cliente que revogou o consentimento nunca é enviado.
- Excluir o cliente apaga o endereço da fila, enviado ou não; excluir o agendamento leva o lembrete junto.
- Ligar e desligar é restrito ao lado proprietário da empresa e fica registrado.
- Funções de rotina fechadas ao aplicativo; fila sem concessão a clientes.
- Os avisos de prazo aos proprietários passam a levar os endereços dos proprietários ativos, sem repetição (lista vazia se a conta não puder ser lida).
