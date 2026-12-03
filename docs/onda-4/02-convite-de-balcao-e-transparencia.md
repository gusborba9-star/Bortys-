# Canal do cliente, fatia C2 — convite de balcão, carteira do paciente e transparência (2026-12-03)

Continuação da [fatia C1](01-canal-do-cliente.md), depois da resposta do parecer jurídico ([integração](03-parecer-juridico-integracao.md)). Tudo continua **desligado por padrão**.

## Mercado
Os sistemas de clínica e de pet shop vinculam o paciente por cadastro digitado na recepção ou por convite por e-mail: lento no balcão, sujeito a erro de digitação e sem o paciente participar. O portal do paciente costuma ser uma conta por clínica. O paciente não vê quem abriu a ficha dele nem com quem a clínica a compartilhou.

## O que o Bortys faz
- **Convite de balcão (QR Code ou link).** Com o paciente à frente, o profissional toca em «Gerar QR Code do atendimento» na ficha: o QR aparece na tela e vale **uma única vez**, por 15 min a 24 h. O paciente lê com a câmera, entra (ou cria a conta) e vê **«Você é Maria S.?»** com a empresa e o profissional; só depois de confirmar o vínculo nasce. O que aparece antes da confirmação é só o primeiro nome e a inicial do último. A empresa vê **com qual conta** o vínculo foi feito e o encerra na hora se for a conta errada.
- **O profissional que atendeu fica ligado ao vínculo** e recebe os retornos daquele paciente.
- **Uma conta, várias empresas.** O paciente usa o mesmo acesso com o cardiologista da clínica A e a nutricionista da clínica B; a carteira mostra um cartão por empresa, com o profissional, e cada vínculo se encerra sozinho sem afetar os outros. Quem lê um segundo convite do mesmo cliente continua com o vínculo que já tinha (o convite se encerra, nada duplica).
- **Convite por e-mail continua**, para quem não está presente.
- **Acompanhamento sem consentimento; extra com consentimento.** Lembrete, retorno e check-in são execução do atendimento e não podem travar se o paciente mudar de ideia; o consentimento fica só para novidades/ofertas e pesquisa de satisfação opcional, separados, com data.
- **Transparência.** O paciente vê **quem consultou a ficha dele** (nome de exibição e hora, sem dado pessoal do profissional) e **com quem a empresa a compartilhou** (e-mail parcialmente oculto, validade). Nada disso aparece para quem saiu do vínculo.
- **Aviso de urgência** fixo no topo e texto curto de finalidade na tela do paciente.

## Segurança
QR de uso único e vida curta; o banco guarda só o resumo do código; a prévia nunca mostra o nome completo; vínculo duplicado impedido; módulo desligado, empresa suspensa e cadastro unido bloqueiam; falhas respondem igual.

## Decisões
- Entrada de balcão sem e-mail prévio exige conta com e-mail na sessão (identifica quem vinculou).
- Cadastro público de pacientes depende de abrir o cadastro de contas no Supabase (pendência do responsável pelo produto).

## Testes
Banco: 24 testes no arquivo do canal (9 novos) e 31 proteções novas na auditoria. App: unitários, navegador (QR até o vínculo, uso único do QR, confirmação do nome).
