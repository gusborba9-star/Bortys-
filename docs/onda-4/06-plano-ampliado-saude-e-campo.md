# Onda 4 — plano ampliado: continuidade, vínculo e atendimento em campo

Registro de decisão técnica (2026-12-03). Origem: leitura do planejamento público do projeto Tysvora (só documentação, nada implementado lá) e pesquisa de sistemas de home care. Nada deste documento contém valores comerciais. Tudo nasce desligado por módulo.

## O que foi decidido trazer (10 itens)

| # | Item | Onde entra |
|---|---|---|
| 1 | Central de pendências com SLA, escalonamento, transferência e pausa justificada; prazo visível ao paciente | Onda 4, fatia C5 |
| 2 | Tipos de mensagem (mensagem, relato, orientação, confirmação); silenciar e limitar sem esconder o crítico; aviso de urgência | Onda 4, C5 |
| 3 | Sentinela de continuidade (sem retorno, plano sem revisão, contato sem resposta), com regra explicada e desfecho | Onda 4, C6 (junto do check-in respondido) |
| 4 | Indicadores de resposta, abandono e capacidade | Onda 4, C7 |
| 5 | Vínculo em camadas (clínica↔paciente, profissional↔paciente, programa, permissão de comunicação); transferência e encerramento com motivo | Onda 4, C7 |
| 6 | Origem de cada dado na ficha (profissional, autorrelatado, importado) | onda seguinte |
| 7 | Importação com prévia, quarentena e relatório | onda seguinte |
| 8 | Anexos como documento tipado (varredura, URL temporária, trilha) | metadados, varredura e trilha construídos e testados (T-11, [25](25-anexos-e-atendimento-em-campo.md)); URL temporária depende do bucket privado (externo) |
| 9 | Atendimento em campo (visita domiciliar, home care, UBS) | onda própria |
| 10 | Programas versionados e clonáveis; conteúdo clínico só após parecer jurídico | depois |

Fora por decisão: escala e jornada de equipe, integração universal e agente local, áudio, tradução, loja e planos, documento com validade legal antes do parecer.

## Atendimento em campo: o que o mercado deixa em aberto

Sistemas de home care olham a operação da agência (agenda, EVV, faturamento, folha). Pouco olham a relação com o paciente e a família. Propostas para a onda de campo:
- confirmação antes da visita pelo canal («estou em casa» / «não estarei»);
- prova de presença com localização apenas no check-in e no check-out, com consentimento, sem rastro contínuo;
- resultado padronizado da visita (realizada, ausente, recusou, endereço não localizado, remarcada) que gera pendência com prazo;
- responsável legal ou tutor com acesso limitado a próximas visitas e orientações;
- clínica e casa no mesmo histórico, com a origem de cada registro;
- orientação pós-visita com confirmação.
Offline é requisito de base do mercado, não diferencial; entra com modelo de ameaça e testes de ataque.

## Trilha de direitos por empresa

Funções avulsas (ex.: Sentinela, campo) dependem de uma camada de direitos checada no banco, não só na tela. Regras de arquitetura: desligar nunca apaga nem esconde dado já registrado (só deixa de gerar novo); aviso de urgência, direitos do paciente (ver, exportar, revogar) e prazo básico da fila não ficam atrás de degrau. Política e condições comerciais ficam fora deste repositório.

## Riscos e travas

- Nada clínico antes do parecer jurídico; Sentinela não é diagnóstico (sinal de continuidade e operação, nunca assistencial automático).
- Localização e endereço são dados sensíveis: finalidade única, acesso mínimo, retenção definida.
- Cada fatia: testes de banco, mutação, sabotagem na web e e2e.
