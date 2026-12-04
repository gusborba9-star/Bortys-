# Canal do cliente, fatia C4 — conversa em duas vias com histórico único (2026-12-03)

Continua a [fatia C3](04-qr-fixo-da-recepcao.md). Tudo segue **desligado por padrão** (módulo `channel`).

## Mercado
O portal do paciente recebe a mensagem e a clínica responde por fora (WhatsApp, telefone, e-mail). O histórico se parte em dois lugares, ninguém sabe se o paciente viu a resposta e cada mensagem nova abre mais uma pendência.

## O que o Bortys faz
- **A equipe responde dentro do canal**, na ficha do cliente. O paciente vê a conversa inteira, em ordem, com quem respondeu.
- **A resposta baixa sozinha a tarefa de retorno** que a mensagem gerou (com a opção de manter aberta, para quem vai resolver depois).
- **Uma conversa, uma tarefa.** Se o paciente escreve de novo enquanto a tarefa está aberta, a mensagem entra nela; a fila não duplica.
- **«Lida pelo cliente».** Quando o paciente abre a conversa, a equipe passa a ver a data da leitura; o paciente vê, na carteira, quantas respostas novas tem por empresa.
- **Aviso fixo na resposta**: texto operacional; nada de diagnóstico ou receita pelo canal (o profissional acessa o prontuário e prescreve fora, nunca por IA).

## Segurança
Responder exige acompanhamento e enxergar o cliente (em empresa por profissional, só quem atende); módulo desligado, vínculo encerrado e cadastro unido bloqueiam; texto de 1 a 1000 e teto de 30 respostas por dia por vínculo; cada paciente só lê a própria conversa e só marca como lidas as próprias respostas; tabela sem acesso direto; registro de auditoria da resposta.

## Testes
Banco: 12 testes (fluxo, uma tarefa por conversa, manter aberta, permissões, visibilidade por profissional, limites, vínculo encerrado/unido, isolamento entre pacientes, módulo desligado). App: unitários, navegador (responder, baixa da tarefa, leitura). 15 proteções novas na auditoria.
