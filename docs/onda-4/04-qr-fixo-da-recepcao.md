# Canal do cliente, fatia C3 — QR fixo da recepção com aprovação da equipe (2026-12-03)

Continua a [fatia C2](02-convite-de-balcao-e-transparencia.md). Tudo segue **desligado por padrão** (módulo `channel`, liberação «nenhuma»).

## Mercado
Quem chega sem convite é cadastrado à mão na recepção, ou a clínica pendura um link de formulário que cai numa caixa sem dono, sem conferir quem é e sem ligar ao cadastro que já existe (nasce paciente duplicado). O QR de convite de balcão (C2) exige que um profissional esteja com o paciente à frente.

## O que o Bortys faz
- **QR fixo para imprimir**, da empresa, de uma unidade ou de um profissional (até 20 ativos). Quem lê entra com a própria conta, vê para qual empresa vai e pede o vínculo com nome e telefone.
- **Nada é liberado sozinho.** O pedido cai numa lista; a equipe aprova ou recusa. Antes da aprovação a pessoa não enxerga nada.
- **Sem duplicar paciente.** Na aprovação o banco sugere cadastros parecidos (e-mail, telefone ou nome), só entre os que quem aprova pode ver; a equipe vincula ao existente ou cria um novo.
- **O profissional do QR responde pelo retorno**; sem ele, quem aprovou.
- **Encerrar o QR** corta na hora; unidade encerrada, módulo desligado ou empresa suspensa também fecham o QR.
- O paciente vê seus pedidos em análise e pode **cancelar**; pedido esquecido por 14 dias se encerra sozinho.

## Segurança
Código de 32 letras/números sem relação com dados; viaja depois do `#` e não vai a servidor de acesso; código inválido, encerrado, módulo desligado e unidade inativa respondem igual; tetos (10 pedidos por pessoa, 200 por empresa, 20 QRs ativos); campos com limite; tabelas sem acesso direto; permissão `channel.manage`; auditoria de aprovação e recusa. 18 proteções novas na auditoria.

## Testes
Banco: 13 testes (fluxo, vínculo a cadastro existente, visibilidade em empresas por profissional, falhas uniformes, tetos, expiração, unidade encerrada, permissões). App: unitários dos leitores, navegador (criar QR, pedir, aprovar; código desconhecido).
