# Fatia 12 — acompanhamento depois do atendimento (2026-12-03)

Blueprint §23 e Roadmap §15 (P1). Adiantada na frente da união de duplicados porque é diferencial forte, em especial na saúde.

## Mercado
O que se acha: lembrete de retorno solto na agenda, sem ligação com o atendimento, sem dono, sem fila e sem medir se a pessoa voltou. Quem quer mais compra uma ferramenta de relacionamento à parte e refaz o cadastro. Sistemas de saúde costumam tratar o pós-atendimento como mensagem automática, sem responsável nem desfecho registrado.

## O que o Bortys faz
- **Modelos de acompanhamento** (ex.: pós-consulta, pós-venda, retorno de rotina): até 12 passos, cada um com texto, tipo (contato, verificação ou retorno) e prazo em dias depois do início. A empresa cria, edita, ativa e desativa.
- **Plano na ficha do cliente:** um clique transforma o modelo em tarefas com data e responsável (quem iniciou). Também há lembrete avulso. Tetos: 5 planos ativos e 100 tarefas abertas por cliente.
- **Fila de trabalho:** «só as minhas» ou «todas que eu enxergo», com estado derivado (atrasada, para hoje, em breve). Respeita a carteira: em clínica, ninguém vê nem recebe tarefa de cliente que não é da sua carteira.
- **Passar a tarefa** para outra pessoa: o banco confere que ela está ativa, trabalha com acompanhamento e enxerga aquele cliente.
- **Desfecho como fato operacional**, de lista fechada (falei com a pessoa, sem resposta, a pessoa voltou, recusou, remarcado, outro), com observação curta. O plano se encerra sozinho quando não resta tarefa aberta; cancelar um plano dispensa as abertas.
- **Indicadores de continuidade** (só para quem tem a permissão de gestão): previstas, no prazo, atrasadas, dispensadas, abertas e vencidas e retornos, por modelo, nos últimos 90 dias. A definição de cada número aparece na tela. Tarefas canceladas não contam; nenhum número identifica pessoa.
- **Nada clínico:** os alertas são fatos de agenda (vencido, sem resposta), nunca inferência sobre a saúde da pessoa.
- Permissões novas: `followups.work` (trabalhar) e `followups.manage` (modelos e indicadores). Escrever exige o módulo de clientes ligado; ler o histórico continua possível com ele desligado.
- Tabelas sem acesso direto: tudo passa por funções que conferem permissão e carteira. Cada mudança vai para a auditoria da empresa, sem nome nem observação.

## Decisões
- Primeiro o lado da equipe. Check-in respondido pelo próprio paciente e lembrete automático para ele dependem do canal do cliente (fatia futura); a fila e o desfecho já servem para a equipe ligar e anotar.
- O desfecho é lista fechada para o indicador ser comparável; a observação de 500 caracteres não substitui prontuário.
- Base legal para contato pós-atendimento e separação de comunicação operacional e de marketing seguem como pendência do jurídico.

## Testes
Banco: 18 testes (plano vira tarefas, desfecho obrigatório, tabelas fechadas, permissões, validação e ataques ao modelo, teto de planos e de tarefas, atraso, fila e passagem, carteira em clínica, cancelamento, indicadores, módulo desligado, auditoria) e 41 proteções na auditoria. App: unitários, 2 testes de navegador (modelo, plano, fila e desfecho; quem não tem permissão) e sabotagens.

## Próximo
União de cadastros duplicados. Depois, o fechamento da onda.
