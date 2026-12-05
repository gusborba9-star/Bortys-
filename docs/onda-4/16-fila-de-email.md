# J3 — fila de avisos de prazo por e-mail

**Estado:** construída, testada (auditoria 15/15, suíte completa), mesclada (#57) e conferida no banco hospedado (2026-12-05). **Envio real desligado** até haver domínio e provedor (Onda 4.1).

## O que faz
A rotina horária `bortys-privacy-alerts` (minuto 25) olha os pedidos dos titulares abertos e enfileira, **uma vez por etapa**, o aviso à empresa: dia 10, vencido e urgente (14 dias). O destinatário é o encarregado indicado pela empresa; sem ele, os proprietários. Pedido já respondido não gera aviso.

## Fila
Tabela `email_queue` sem nenhuma concessão ao aplicativo (RLS ligada). O trabalhador externo reserva avisos com uma concessão de tempo (`claim_emails`), conclui com a concessão que recebeu (`finish_email`), tenta até 6 vezes com espera crescente (1, 2, 4… minutos, teto de 6 h) e o aviso que fica preso no envio é retomado. A chave única impede repetir a etapa.

## O que falta para ligar
Domínio próprio, e-mail do encarregado, chave dedicada do provedor e o trabalhador de envio na web (Onda 4.1).
