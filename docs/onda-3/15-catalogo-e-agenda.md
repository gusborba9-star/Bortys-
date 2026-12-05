# Onda 3 — fatia 14: catálogo e agenda (telas)

**Estado:** construída e testada (2026-12-05). O banco já existia (Onda 3, contratos de operação); esta fatia põe as telas em cima dele, sem mexer em SQL.

## O que a pessoa faz
- **Catálogo:** cadastra serviço (com duração e folga antes/depois) ou produto, desativa e reativa. Preço em reais, até duas casas, sem negativo.
- **Agenda:** vê o dia por unidade e por recurso (sala, cadeira, profissional), cadastra recurso, agenda um serviço para um cliente, reserva por 15 minutos sem confirmar, e leva o agendamento pelos passos permitidos (confirmar → iniciar → concluir; cancelar; cliente não veio).

## Decisões
- **Horário no fuso da empresa.** O que a pessoa digita é horário de parede da empresa; o servidor converte para UTC (recusando horário que não existe na virada do horário de verão). A lista mostra o mesmo fuso.
- **Duração e folgas vêm do catálogo, no servidor**, nunca do formulário: ninguém consegue agendar 5 minutos de um serviço de 2 horas, nem pular a folga.
- **Conflito é do banco.** A restrição de exclusão (recurso × faixa ocupada, com folgas) e a fila por recurso decidem; a tela só traduz o erro («Esse horário já está ocupado neste recurso»). Duas pessoas no mesmo horário: uma entra, a outra recebe o aviso (teste de disputa em `tests/test_operations.py`).
- **Reserva provisória** de 15 minutos: segura o horário, vence sozinha e libera.
- **Passos de situação** mostrados são só os que a máquina de estados do banco aceita; quem não tem `schedule.write` recebe «Seu acesso não permite», mesmo forçando o formulário.
- Tela e dado seguem o módulo: sem o módulo ligado, o banco responde vazio/recusa.

## Comparação com o mercado
| | Conta Azul | Salesforce Scheduler | TOTVS | Bortys |
|---|---|---|---|---|
| Catálogo com serviço e produto | sim | sim (produtos) | sim | sim, com duração e folga no próprio item |
| Agenda por recurso | não nativa | sim | por módulo | sim, por unidade e recurso |
| Conflito de horário garantido | — | na aplicação | na aplicação | **no banco, sob concorrência** |
| Folga entre atendimentos | — | por configuração | por configuração | **por serviço, antes e depois** |
| Reserva provisória que vence sozinha | — | parcial | — | sim |
| Fuso da empresa em tudo | — | por usuário | — | sim, da empresa |

## O que fica para a fatia seguinte (3.2)
Horário de funcionamento e disponibilidade por recurso, qualificação recurso × serviço, agendamento recorrente e visão de semana. Não bloqueiam as demais telas da Onda 3.

## Verificação
Vitest (`web/tests/operations.test.ts`: dinheiro, fuso, virada de horário de verão, limites do catálogo, avisos), e2e (`web/e2e/test_operations.py`: validações do catálogo, conflito e folgas, reserva, passos, cancelar libera, outra empresa → 404) e o teste de disputa do banco. O simulador do e2e passou a aceitar `catalog_items`, `resources`, `bookings` e filtros `gte/lt`.
