# Diferenciais do Bortys

Registro vivo, atualizado a cada fatia entregue. Serve de matéria-prima para a divulgação (home page, materiais), por isso **só conta como diferencial o que está entregue, testado e marcado «validado»**. Sem preços e sem estratégia comercial (repositório público); comparações finas com nomes de concorrentes ficam no arquivo privado. Fontes e mecânica dos concorrentes: [COMPARATIVO_MERCADO_ONDAS_2_3.md](COMPARATIVO_MERCADO_ONDAS_2_3.md) e [onda-3/05-importacao-de-clientes.md](onda-3/05-importacao-de-clientes.md).

Regra de trabalho: nenhuma fatia fecha sem acrescentar aqui as linhas dela (e sem atualizar o Roadmap).

Vale para qualquer negócio: o vínculo é entre o cliente e uma pessoa da equipe (vendedor, cuidador, técnico, médico, atendente).

| # | Dor do usuário | O que o mercado costuma entregar | O que o Bortys faz | Fatia | Validado |
|---|---|---|---|---|---|
| 1 | Cada profissional deve ver só a sua carteira, mas a empresa não pode perder clientes | Dono do registro fixo; abre-se por regra | Empresa escolhe: carteira compartilhada ou por profissional (travada depois que há clientes, para ninguém perder acesso sem perceber) | 1 | sim |
| 2 | Quando alguém sai, os clientes dele ficam órfãos | Reatribuir **antes** de desativar a pessoa; quem esquece fica com registros de usuário inativo | O cliente de quem saiu passa sozinho para a guarda da empresa, com entrega registrada e motivo | 1, 3 | sim |
| 3 | Reatribuir um a um é lento | Troca em massa | Entrega em lote de quem saiu, com um registro de auditoria e sem tocar em cliente que já tem outro responsável | 3 | sim |
| 4 | Saber quem consultou os dados de um cliente | Só sistemas de saúde registram; em CRM costuma ser opcional ou genérico | Registro de leitura que ninguém altera nem apaga (nem administrador do banco); se não consegue registrar, a ficha não abre | 3 | sim |
| 5 | Histórico mostra «usuário removido» | Nome some quando a pessoa sai | Nome de exibição fica no histórico, marcado «saiu» | 4 | sim |
| 6 | Cliente atendido por mais de uma pessoa | Campo de dono único ou equipes complexas | Mais de um responsável na ficha; o último não pode ser retirado | 4 | sim |
| 7 | Consentimento (LGPD) vira campo solto | Campo genérico | Consentimento por canal e finalidade, com histórico que não se apaga | 2 | sim |
| 8 | Migrar a base de outro sistema exige modelo próprio da ferramenta | Modelo fixo; limites de linhas; confere só parte das linhas | Aceita a planilha como vem, sugere o mapeamento, confere **todas** as linhas antes de gravar e exporta as ignoradas | 5 | sim |
| 9 | Importar errado e não ter como voltar | Nenhuma ferramenta pesquisada desfaz uma importação inteira | Desfaz a importação inteira; mantém o que já tem movimento | 5 | sim |
| 10 | Importar de novo cria duplicados | Muitos criam de novo ou nunca atualizam | Não repete cliente já existente (e-mail, telefone, nome) nem repetido no mesmo arquivo | 5 | sim |
| 11 | Atualizar a base importando de novo apaga o que a equipe corrigiu | Atualizar por cima, ou nunca atualizar | Completa só os campos vazios (telefone, e-mail), nunca troca o que está preenchido, e o desfazer respeita o que a equipe mexeu depois | 6 | sim |
| 12 | O sistema fala «usuário» ou «profissional» para todo negócio | Vocabulário único, ou renomeação campo a campo pelo administrador | A proprietária escolhe como a equipe é chamada (profissional, vendedor, cuidador, técnico, atendente) e as telas passam a falar assim; só rótulo, sem mudar permissão, e cada troca fica registrada | 7 | sim |
| 13 | Gerente precisa ver a carteira da equipe, mas o dono não deve ver tudo por ser dono, e ninguém sabe quem olhou | Hierarquia por cargo, dono vê tudo, sem rastro de quem consultou | Supervisão como permissão por unidade (ou empresa), a proprietária não herda, só enxerga (não edita) e cada consulta fica no registro de leitura | 8 | sim |
| 14 | Para entender um cliente é preciso abrir várias telas, e o histórico some quando o acesso é parcial | Timeline só do que o CRM guarda, ou histórico de atendimento sem conversas e orçamentos | Uma linha do tempo única (cadastro, responsáveis, consentimentos, pedidos, orçamentos, agendamentos, ordens, conversas) que mostra só o que o acesso de quem olha permite, paginada e rápida | 9 | sim |
| 15 | O contador atende várias empresas e precisa de acesso que não seja o do dono | Licença por escritório ou perfil de uma empresa por vez; papel do contador costuma ver mais do que precisa | Convite de contador em um passo, com papel só de leitura do financeiro (sem clientes, conversas nem auditoria) | 10 | sim |
| 16 | Acesso dado a contador ou consultor fica aberto para sempre | Sem prazo; alguém precisa lembrar de tirar | Acesso com prazo que vence sozinho (e que a empresa estende, encurta ou tira, com registro); vale para qualquer pessoa da equipe | 10 | sim |
| 17 | Quem atende várias empresas abre uma de cada vez | Troca de empresa a cada consulta | «Minhas empresas»: financeiro das empresas atendidas lado a lado, por moeda e período, mostrando só o que o acesso de cada uma permite | 10 | sim |
| 18 | Mostrar um cliente a alguém de fora vira link público ou PDF por e-mail, sem prazo e sem rastro | Link que qualquer um com o endereço abre; sem vencimento; sem saber quem abriu | Compartilhamento com uma pessoa (pelo e-mail da conta), só as seções escolhidas, nunca contato nem conversas, vence em até 30 dias, revogável na hora, com registro de cada abertura | 11 | sim |
| 19 | Dar acesso a quem compartilha mais do que ele próprio pode ver | Compartilhamento herda o que a ferramenta mostrar | Quem compartilha só entrega o que ele mesmo lê na empresa inteira (e, em clínica, só clientes da própria carteira) | 11 | sim |
| 20 | O retorno do cliente depende de alguém lembrar; o lembrete solto não tem dono nem prazo | Lembrete avulso na agenda, sem ligação com o atendimento | Modelos de acompanhamento que viram tarefas com responsável e prazo na ficha do cliente, e fila de trabalho do dia por pessoa | 12 | sim |
| 21 | Ninguém sabe se o acompanhamento funciona | Sem medir; ou métricas genéricas de marketing | Indicadores de continuidade com definição à vista (no prazo, atrasadas, dispensadas, retornos), por modelo, sem identificar pessoa | 12 | sim |
| 22 | Em clínica, a fila de um profissional não pode mostrar paciente de outro | Fila única da empresa | A fila e a passagem de tarefa respeitam a carteira: só quem enxerga o cliente vê e recebe a tarefa | 12 | sim |
| 23 | Alerta de acompanhamento vira diagnóstico sem querer | Alertas «inteligentes» sem limite claro | Alertas só como fato de agenda (vencido, sem resposta) e desfecho de lista fechada; nada clínico | 12 | sim |

| 24 | Unir dois cadastros apaga ou mistura o histórico, sem volta | O CRM reescreve o histórico no cadastro que fica e não desfaz | União por vínculo: o repetido fica guardado inteiro, a ficha de quem permanece mostra o histórico dos dois e dá para desfazer a qualquer momento | 13 | sim |
| 25 | Unir pacientes por engano é um incidente | Qualquer pessoa com acesso edita e une | Só une quem enxerga os dois cadastros (carteira), na mesma empresa legal e com permissão própria; as colunas da união só mudam pelas funções de união | 13 | sim |
| 26 | A planilha traz de volta o cliente já unido | Importação cria de novo | A importação ignora cadastros unidos e nunca completa nem recria o repetido | 13 | sim |

| 27 | O cliente fala com a empresa por um canal que não sabe quem é ele | Portal com conta nova por empresa, ou formulário que cai numa caixa de e-mail | Convite de uso único preso ao e-mail validado do cliente; a mesma conta vale para todas as empresas que o convidarem; link inválido responde sempre igual |
| 28 | A mensagem do cliente se perde numa caixa sem dono | E-mail ou chat sem responsável, prazo nem ligação com a ficha | Cada mensagem vira tarefa de retorno ligada à ficha, com responsável e prazo, na fila do acompanhamento e respeitando a carteira |
| 29 | O cliente não sabe se foi lido nem o que a empresa guardou | Sem retorno ao cliente | O cliente vê o que enviou, se foi recebida ou atendida, o histórico do vínculo e nunca vê anotação interna |
| 30 | Consentimento escondido num termo único e difícil de retirar | Aceite geral no cadastro | O acompanhamento do atendimento nunca depende de consentimento; só o extra (novidades e pesquisa opcional) é permissão separada, com data, que o próprio cliente liga e desliga quando quiser |
| 31 | Sair da empresa exige pedir a ela | Pedido por e-mail ou atendente | O cliente encerra o vínculo sozinho, na tela, e a empresa também pode; os dois lados ficam registrados |
| 32 | Canal de paciente vira prontuário ou diagnóstico sem querer | Chat livre com anexos e triagem automática | Texto curto operacional, sem anexo nem classificação; aviso de urgência na tela; tudo desligado até haver parecer jurídico |
| 33 | Vincular o paciente no balcão é digitar cadastro e e-mail | Recepção cadastra; convite chega por e-mail depois | O profissional gera um QR Code de uso único com o paciente à frente; ele lê, confirma «Você é Maria S.?» e fica vinculado àquela empresa e àquele profissional, sem digitar nada |
| 34 | Cada clínica pede uma conta nova do paciente | Portal por clínica | Uma conta só: o mesmo acesso vale com cada profissional de cada empresa; cartão por empresa, vínculos independentes |
| 35 | O paciente não sabe quem abriu a ficha dele | Sem retorno ao titular | Tela «Quem consultou minha ficha» com nome de exibição e hora, sem dado pessoal do profissional |
| 36 | O paciente não sabe com quem a empresa compartilhou o histórico | Compartilhamento invisível | «Compartilhamentos ativos» com e-mail parcialmente oculto e validade |
| 37 | Lembrete de retorno trava quando o paciente retira o consentimento | Consentimento geral para tudo | Acompanhamento do atendimento fica fora do consentimento; só novidades e pesquisa opcional dependem dele |
| 38 | QR de convite vazado entra na ficha errada | Link permanente ou código fixo | Uso único, vida curta, confirmação de identidade antes do vínculo e a empresa vê a conta que entrou e a encerra na hora |

| 39 | Paciente que chega sem convite vira cadastro duplicado ou cai numa caixa sem dono | Formulário público ou digitação na recepção | QR fixo da recepção, da unidade ou do profissional; o pedido cai numa lista com dono e a equipe aprova antes de qualquer acesso |
| 40 | Cadastro duplicado ao receber paciente novo | Cada canal cria um registro novo | Na aprovação o banco sugere quem já se parece (e-mail, telefone, nome), só entre os cadastros que quem aprova pode ver |
| 41 | QR impresso que continua valendo para sempre | Link público sem controle | Encerrar o QR corta na hora; unidade encerrada, módulo desligado ou empresa suspensa também fecham; tetos contra abuso |

| 42 | Conversa partida: o portal recebe e a clínica responde por fora | Mensagem no portal, resposta por WhatsApp/telefone | A equipe responde dentro do canal e o paciente vê a conversa inteira, em ordem, com o nome de quem respondeu |
| 43 | Pendência que continua aberta depois de respondida | Tarefa baixada à mão | A resposta baixa sozinha a tarefa de retorno (ou a mantém aberta, por escolha) |
| 44 | Fila duplicada: cada mensagem do paciente abre uma pendência | Um chamado por mensagem | Uma conversa, uma tarefa: mensagem nova entra na tarefa aberta |
| 45 | Ninguém sabe se o paciente viu a resposta | Sem confirmação de leitura | «Lida pelo cliente» na ficha e contador de respostas novas na carteira do paciente |
| 46 | O paciente nunca sabe em quanto tempo será respondido | Portal sem prazo; resposta quando dá | A empresa fixa o prazo da primeira resposta; o paciente vê o prazo, o horário e o aviso de urgência da empresa, e vê quando passou |
| 47 | Caixa de mensagens sem ordem nem atraso visível | Lista por data | Fila pelo prazo: no prazo, vence em breve, atrasada, muito atrasada; calculada na leitura, sem rotina que possa parar |
| 48 | «Adiar» esconde o atraso | Tarefa adiada sem motivo | Pausa com motivo codificado, teto de 7 dias, vence sozinha e termina ao responder; o paciente vê «em acompanhamento», nunca o motivo interno |
| 49 | Silenciar a conversa esconde o que está atrasado | Silenciar e esquecer | Silenciar cala só o aviso de quem silenciou; atrasada volta a avisar |
| 50 | Conversa presa a quem saiu ou está sobrecarregado | Reatribuição sem registro | Transferência com motivo codificado, só para quem pode receber pela carteira, pelo responsável ou pela gestão, com registro |
| 51 | Orientação sem prova de que foi entendida | Mensagem «lida» | A orientação pede confirmação do paciente; a equipe vê entendimento confirmado ou aguardando |
| 52 | Tudo é «mensagem» | Um único tipo | Resposta, orientação e confirmação separadas, sempre operacionais, nunca diagnóstico ou receita |
| 53 | O paciente some e ninguém percebe | Agenda mostra só o que está marcado | Sentinela de continuidade: avisa o que deixou de acontecer (sem retorno, contato sem resposta, plano concluído sem revisão, check-in parado), calculada na leitura |
| 54 | Alerta sem explicação | «Paciente inativo» | Cada sinal traz a regra que o gerou e há quanto tempo está parado; a empresa define os limites |
| 55 | Alerta ignorado ou apagado | Dispensar e esquecer | Decisão registrada que só adia por prazo fixo (7, 30 ou 90 dias); se nada mudar, o sinal volta; ninguém silencia por antecipação |
| 56 | Pergunta ao paciente sem retorno | Mensagem solta | Check-in curto com resposta por escolha; baixa a tarefa de origem e, se o paciente pede ajuda, entra na fila do canal com prazo |
| 57 | Visita sem confirmação | Ligação no dia | Gancho de confirmação de presença (estarei lá / não poderei) que fecha ou reagenda a tarefa; base da fatia de campo |
| 58 | Atraso é sensação | Relatório de produtividade por atendente | Indicadores do canal sobre a carteira que cada pessoa enxerga (prazo cumprido, tempo mediano, atrasadas, check-ins, sinais) em janelas de 7, 30 e 90 dias, sem ranking de pessoas |
| 59 | Carga de trabalho vira cobrança | Placar de atendentes | Carga por pessoa só para a gestão, como distribuição de tarefas abertas e atrasadas; nenhum colega vê o número do outro |
| 60 | Acompanhamento termina em silêncio | Acesso apagado ou conversa abandonada | Encerramento com aviso: motivo, data e como continuar o cuidado ficam visíveis ao paciente; decisão da empresa exige 30 dias e plano de continuidade, e só conclui depois da data |
| 61 | Pedido de exclusão que ninguém sabe se foi atendido | Formulário que vira e-mail | Fila com prazo de 15 dias, alertas internos no dia 10 e 14, motivo codificado e resposta registrada; o paciente acompanha o estado |
| 62 | Atraso aparece como acusação ao paciente | Contador «vencido» | O paciente vê um estado neutro, o contato do encarregado e um botão de reiterar depois do prazo |
| 63 | Exclusão que apaga o que a lei manda guardar | Apagar tudo ou nada | Apaga o contato e o acessório, tranca o histórico pelo prazo legal por classe e recusa enquanto a empresa deve algo à pessoa |
| 64 | Menor atendido sem prova de quem autorizou | Caixa «li e aceito» | Declaração do responsável com CPF validado, data, hora e IP; aos 18 anos o acesso dele termina, com aviso de 30 dias |
| 65 | Adulto com deficiência tratado como incapaz (ou como capaz sem apoio) | Tudo ou nada | Adulto sem curatela é o titular e pode compartilhar com a família; sob curatela, o curador assina e a clínica confere o termo |
| 66 | Incidente com prazo que ninguém conta | Planilha | Registro com relógio de 24 h a partir da ciência, aviso preliminar e atualizações por empresa, confirmação de recebimento |
| 67 | Exclusão que nunca termina (dado «apagado» que continua no banco) | Marcar como inativo | Ao fim da guarda legal o conteúdo é apagado de fato por rotina diária; fica só a prova mínima por 5 anos, que também expira |
| 68 | Prazo de pedido do titular que depende de alguém lembrar | Agenda pessoal | Fila de avisos por etapa (dia 10, vencido, urgente) ao encarregado ou aos proprietários, sem repetição e com nova tentativa automática (envio liga com o domínio) |
| 69 | Lembrete de consulta que sai para quem não deu consentimento | Disparo em massa | Só sai lembrete de agendamento confirmado, dentro da janela da empresa, para quem consentiu no canal e-mail; conferido de novo na hora do envio e apagado junto com a exclusão do cliente |
| 70 | Envio de e-mail que depende de serviço de terceiros ligado sem controle | Agendador externo sempre ativo | Envio desligado por padrão, chamado pelo próprio banco só quando há aviso na fila, com segredo no cofre e sem dado pessoal nos registros |
| 71 | Cada pessoa vê só o menu que o papel dela permite (e a página atual fica marcada) | Menu igual para todos, com telas que dão erro | Menu da empresa montado no servidor pelos módulos e permissões do usuário; login com marca, ver senha e início da empresa com atalhos e unidades |
| 72 | Dois atendentes marcando o mesmo horário no mesmo recurso | Aviso de conflito só na tela; dá para furar em paralelo | Conflito decidido no banco com fila por recurso: um entra, o outro recebe aviso claro |
| 73 | Folga entre atendimentos esquecida (banho que atrasa o próximo) | Intervalo manual ou fixo para a agenda toda | Folga antes e depois por serviço, aplicada pelo banco na hora de ocupar o horário |
| 74 | Agenda que mostra horário no fuso de quem olha | Fuso por usuário | Horário sempre no fuso da empresa, inclusive na digitação (recusa horário inexistente) |
| 75 | Orçamento adulterado depois de enviado, ou total que não bate com as linhas | Total calculado no navegador; edição liberada | Total sempre somado pelo banco; depois de enviado o orçamento congela; preço da linha do catálogo lido no servidor |
| 76 | Quem aprova não precisa poder editar (e vice-versa) | Mesmo perfil para as duas coisas | Permissão própria de aprovar, com quem aprovou e quando gravados pelo banco |
| 77 | Duas ordens de serviço para o mesmo orçamento (cobrança dupla) | Controle por conferência manual | Uma ordem ativa por orçamento, garantida por índice único |
| 78 | Clique duplo ou atualização de página que lança duas vezes (saldo errado, cobrança dobrada) | Sem proteção; confere-se depois | Cada formulário leva uma chave única: o mesmo envio repetido é reconhecido e nada duplica |
| 79 | Estoque que fica negativo ou é editado direto | Edição livre do saldo | Saldo só muda por movimento registrado e nunca fica negativo, mesmo com dois usuários ao mesmo tempo |
| 80 | Correção de lançamento que apaga o histórico | Edição ou exclusão do lançamento | Estorno espelhado e imutável: o original permanece e o saldo se acerta |
| 81 | Suporte com acesso amplo e sem prazo ao dado da empresa | Acesso por impersonação, sem prazo nem registro visível ao cliente | Suporte parte de zero: a proprietária libera por 1 a 72 h, vê cada consulta, revoga na hora; o suporte só vê diagnóstico, nunca dado de cliente ([doc](onda-4/20-acesso-do-suporte.md)) |

## A preencher (próximas ondas)
Canal do cliente (resta: lembretes automáticos, site público, vínculo com transferência entre profissionais, depois, atendimento em campo — ver [plano](onda-4/06-plano-ampliado-saude-e-campo.md)), e módulo clínico, conforme o [fechamento da Onda 3](onda-3/14-fechamento.md) e a [fatia C1](onda-4/01-canal-do-cliente.md).
