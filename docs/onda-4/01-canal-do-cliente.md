# Canal do cliente, fatia C1 — vínculo, mensagem que vira tarefa e consentimento (2026-12-03)

Fundação da Onda 4 (Blueprint §27, Roadmap §19 etapa 1) e primeira peça do lado do paciente (Roadmap §15-A). Tudo **desligado por padrão**: o módulo `channel` só existe para uma empresa se a plataforma conceder o direito e a empresa ligar, e depende do módulo de clientes. Nada aqui é conteúdo clínico: a mensagem é texto curto operacional.

## Mercado
O que se acha: portal que cria uma conta nova por empresa; formulário que cai numa caixa de e-mail sem dono nem contexto; consentimento escondido num termo único; e o cliente sem como ver o que enviou nem encerrar o vínculo. Em saúde, o relato do paciente chega sem ligação com a ficha e ninguém sabe quem deve responder.

## O que o Bortys faz
- **Convite preso ao e-mail do cliente.** A equipe gera um link de uso único (vale de 1 a 30 dias, o banco guarda só o resumo do código). Só entra quem tem a conta com **aquele e-mail validado**; link vencido, usado, revogado, de outra pessoa ou de módulo desligado respondem tudo igual (nada de pista). A mesma conta do cliente serve para todas as empresas que o convidarem.
- **Cada mensagem vira uma tarefa de retorno.** Tipos: pergunta, relato e pedido (texto de 1 a 1000 caracteres, no máximo 10 por dia por vínculo). O relato chega ligado à ficha, com **responsável** (quem convidou, se ainda atua; senão a pessoa mais antiga que trabalha com acompanhamento, e o proprietário conta) e **prazo hoje**, na mesma fila do acompanhamento da fatia 12, respeitando a carteira. Se ninguém puder responder, o relato é guardado sem tarefa, nunca perdido.
- **O cliente vê só o que enviou.** Mensagens dele, o estado («recebida» ou «atendida pela empresa»), o histórico do vínculo e as permissões. Nunca vê anotação interna, ficha, tarefa, responsável nem outros clientes.
- **Consentimento por finalidade, revogável a qualquer hora, pelo próprio cliente:** avisos sobre o atendimento e novidades/ofertas são permissões separadas, cada uma registrada com data (consentimento imutável, canal «portal»). Comunicação operacional e marketing nunca se misturam.
- **O cliente encerra o vínculo quando quiser**, e a empresa também pode encerrar; os dois lados ficam no histórico. A empresa mantém só o histórico operacional.
- **Blindado:** tabelas sem acesso direto (só funções); cada função confere sessão, módulo, permissão e carteira; limites de convites por cliente; conta dupla do mesmo vínculo impedida; cadastro unido não recebe vínculo.

## Decisões
- O código do convite vai no endereço depois do `#` (nunca enviado a servidor) e é guardado só na aba até o aceite.
- Nenhum diagnóstico, prontuário ou anexo no canal. A tela do cliente lembra que urgência não se resolve ali.
- Dependências do parecer jurídico (base legal do contato pós-atendimento, relato como dado sensível, menores, retenção e controlador/operador) continuam com o responsável pelo produto; nada é ligado para empresa real antes disso.

## Testes
Banco: 15 testes (fluxo completo, uso único preso ao e-mail e falha uniforme, vencido e revogado, vínculo de outra pessoa, limites e validação, consentimento por finalidade, encerramento e histórico, permissão e módulo desligado, tetos de convite, cadastro unido, isolamento entre empresas, sem acesso direto às tabelas, auditoria, dono que recebe a tarefa, relato sem ninguém para responder) e 26 proteções na auditoria. App: 4 testes unitários, 3 de navegador (fluxo de ponta a ponta, convite de outra pessoa, quem não tem permissão) e 5 sabotagens.

## Achado no caminho
O teste de ponta a ponta mostrou que quem convidava como **proprietário** não recebia a tarefa (o papel de proprietário não lista permissões). Corrigido antes do merge, com teste próprio e proteção na auditoria.

## Próximo
Lembretes ao cliente (com consentimento) e check-in respondido pelo próprio paciente; entrada por QR Code e site público; indicadores de resposta e abandono.
