# Etapa 7, parte 1 — Worker da outbox e observabilidade

- **Data:** 2026-12-01
- **Pronto quando:** falha e repetição testadas.
- **Situação:** concluída em 2026-12-01: CI aprovada, merge (PR #22) e migração `20261201000007` conferida no banco do projeto, onde o agendador roda sozinho. Temas e idiomas, a outra parte da etapa, têm [registro próprio](06-temas-e-idiomas.md).
- **Autoridade:** Blueprint §33.8 (entrega confiável) e §33.9 (observabilidade); [ADR-0004](../onda-1/adr/ADR-0004-eventos-e-idempotencia.md).

## Definição

| Pergunta | Resposta |
|---|---|
| Como | o worker é uma função do próprio banco (`app.run_outbox`), chamada pelo agendador do Postgres (`pg_cron`). Sem servidor, sem senha e sem chave a guardar |
| Onde | no banco; a situação aparece em `/plataforma/fila`, no painel da Bortys |
| Quando | uma rodada por minuto, com até 200 eventos ou 20 segundos |
| Quem | ninguém chama o worker pela API; a equipe da Bortys, com segundo fator, consulta a fila; proprietário e operador reprocessam, com motivo |

**Por que dentro do banco.** Todo consumidor de hoje produz efeito no próprio banco, então efeito e entrega cabem na mesma transação. Um worker externo pediria hospedagem, credencial e vigilância sem ganho. Quando surgir o primeiro efeito externo (e-mail, mensagem, integração), um consumidor no banco registra o envio pendente e um processo externo usa o papel `bortys_worker`, que continua pronto e testado.

## Regras do worker

1. Reserva um evento por vez; a ordem por registro é preservada e duas rodadas ao mesmo tempo não repetem nem ultrapassam.
2. Cada consumidor registrado (`app.event_handlers`, gravado só por migração) recebe o evento no máximo uma vez com sucesso (inbox).
3. Falha desfaz o efeito **daquele evento** e só dele, e agenda nova tentativa com espera crescente. Na oitava, o evento para, segura os seguintes do mesmo registro e espera reprocessamento.
4. Do erro ficam só o código, o consumidor e a regra violada. A mensagem não é guardada, porque pode trazer dado de cliente.
5. Linha travada por outro é esperada por 2 segundos; regra adiada é cobrada dentro do evento; tempo esgotado ou cancelamento é registrado e encerra a rodada.
6. Evento sem consumidor é concluído e continua guardado. Hoje não há consumidor de negócio: o primeiro entra com o módulo que precisar dele.
7. Cada rodada grava um sinal de vida (`app.worker_heartbeat`).

## Saúde da fila

`/plataforma/fila` mostra a situação (em dia, atrasada há mais de 5 minutos, com eventos parados, worker parado há mais de 5 minutos ou agendamento inativo), as contagens, a maior espera e a lista dos eventos parados ou em nova tentativa. O conteúdo do evento nunca sai do banco. Texto de erro escrito por um worker externo só aparece se tiver o formato que não carrega dado.

## Observabilidade da aplicação

| O quê | Como |
|---|---|
| Identificador do pedido | o proxy sorteia um por pedido, por cima do que o navegador mandar; o servidor o envia à API de dados, e o banco o grava no evento e na auditoria |
| Continuidade | o worker repassa o identificador ao que o consumidor gravar |
| Registro do servidor | uma linha JSON por recusa, falha de leitura, falha de entrada ou erro não tratado, só com campos de forma conhecida |
| O que nunca entra | mensagem de erro, parâmetros do endereço, e-mail, senha, motivo, conteúdo de evento |
| Suporte | a tela de erro mostra um código que leva ao registro do pedido |

## Ataques e falhas cobertos por teste

| Situação | Resultado |
|---|---|
| Consumidor falha, viola regra, falha numa afirmação ou numa regra adiada | efeito desfeito; nova tentativa; os outros eventos seguem |
| Um de dois consumidores falha | os dois são desfeitos e depois aplicados uma vez cada |
| Oito falhas | evento parado, seguintes retidos, reprocessamento autorizado libera na ordem |
| Tempo esgotado; linha travada; conexão perdida no meio da rodada | nada fica pela metade; a fila continua |
| Quatro rodadas ao mesmo tempo | nenhum efeito repetido, ordem mantida |
| 20 mil eventos na fila | leitura da saúde e entrega dentro do tempo limite do teste |
| Cliente, anônimo, `service_role` ou `bortys_worker` chamar o worker ou ler o registro de consumidores | recusado |
| Registrar como consumidor um texto que não seja nome simples de função | recusado |
| Empresa, equipe sem segundo fator ou ex-membro consultar a fila | recusado no banco e na tela |
| Suporte reprocessar; envio guardado repetido por outra pessoa, outro caminho ou outro site | nada muda |
| Reprocessar evento que outra pessoa já resolveu | recusado com aviso |
| Navegador escolher o identificador do pedido | ignorado |
| Cabeçalho de correlação com formato estranho direto na API | ignorado |

## Limites conhecidos

- Uma rodada é uma transação: se o processo do banco cair no meio, a rodada inteira é desfeita e repetida. Um evento que derrubasse o processo se repetiria; o sinal é o worker aparecer parado.
- Não há aviso fora do painel (e-mail ou mensagem). Depende do provedor de envio, a decidir.
- Não há como descartar um evento parado; só reprocessar.
- Um consumidor novo não recebe sozinho os eventos já concluídos; a entrega retroativa é feita na migração que o criar.
- O identificador do pedido é uma pista: quem fala direto com a API pode informar o seu. Quem agiu vem da sessão, nunca dele.
- Eventos, inbox e chaves de idempotência **não são apagados**. O prazo de retenção é decisão do responsável. Ao implementá-lo, o último evento de cada registro precisa ficar: a numeração por registro parte dele.
- O registro do servidor fica onde a hospedagem o guarda, pelo prazo do plano; não há ferramenta externa de registros.
- A única limpeza automática é a do histórico de execuções dos agendamentos da própria Bortys, com mais de 7 dias.

## Provas

| Onde | Resultado |
|---|---|
| Banco local (PostgreSQL 16) e CI (PostgreSQL 17) | testes do worker, da fila, da correlação e do painel da fila na suíte completa; cada proteção retirada reprova ao menos um teste |
| Navegador | painel da fila: acesso por papel, lista, continuação, reprocessamento repetido ou já resolvido, falha de leitura |
| Banco do projeto, estrutura | idêntica à local nos 11 grupos conferidos |
| Banco do projeto, agendador | `pg_cron` 1.6.4; dois agendamentos ativos; todas as execuções com sucesso (a pior em 53 ms); sinal de vida atualizado a cada minuto; nenhum papel de cliente alcança o esquema `cron` |
| Banco do projeto, ataques numa transação desfeita | 44 verificações, 0 falhas (consumidor que falha até parar e depois entrega; ordem mantida; erro sem a mensagem; correlação; fila e eventos recusados a quem não é da equipe com segundo fator; suporte não reprocessa; worker e registros fechados) |
| Banco do projeto, depois dos ataques | nada gravado: 0 empresas, equipe, eventos e consumidores; só os 11 eventos de auditoria da carga de referência |
| Avisos do Supabase | segurança: só os intencionais (tabelas internas sem política; funções privilegiadas só para usuário autenticado). Desempenho: índices ainda sem uso |

Registro completo em [conferência do banco](../onda-1/09-validacao-supabase.md).
