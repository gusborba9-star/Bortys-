# Onda 4 — decisões jurídicas: retenção, exclusão, dependentes e incidentes

Origem: respostas do advogado do dono (2026-12-04). Este documento registra o que o sistema deve cumprir. O texto contratual (DPA, Termos, Política) fica fora do repositório.

## Papéis e base legal
- Empresa cliente = controladora; Bortys = operadora, só por instrução documentada da empresa.
- Cadastro da empresa terá o tipo: **área da saúde** ou **outra**.
  - Saúde: base de tutela da saúde; o canal não pede consentimento para o cuidado em si.
  - Outra: consentimento específico e destacado no aceite.
- Consentimento por finalidade continua só para o que vai além do cuidado (já feito em C2).

## Retenção por classe de dado
| Classe | Prazo | Contagem |
|---|---|---|
| Conteúdo clínico (empresa de saúde) | 20 anos | último registro (margem opcional: 18 anos do paciente menor) |
| Administrativo (tarefas, agendamentos, mensagens sem teor clínico) | 5 anos | fim da relação |
| Trilha de acesso e auditoria | 5 anos | mantida, trancada, mesmo após pedido de exclusão e após o fim do contrato |
| Cadastro acessório (preferências, marcadores) | apagar | no pedido de exclusão |
| Marketing e novidades | até revogação ou exclusão | — |
| Fiscal e financeiro | 5 anos | obrigação tributária |

## Pedido de exclusão
Apaga o que não tem obrigação de guarda, bloqueia o acesso ativo, retém de forma restrita o que a lei manda guardar e avisa o titular de que o histórico fica retido. O pedido chega à empresa em até 2 dias úteis.

## Dependentes e responsáveis
Cadastro do responsável (nome, CPF, contato), declaração de responsável legal sob as penas da lei e registro de data, hora, IP e conta autenticada. O texto da declaração foi sugerido e validado pelo advogado.

## Incidentes
- Aviso da Bortys à empresa em até 24 h da **ciência** (indícios concretos), preliminar e depois complementado.
- O prazo perante a ANPD é da empresa (3 dias úteis; 6 só para pequeno porte sem alto risco).
- O sistema guarda o registro interno do incidente por 5 anos.

## Compromissos do contrato que o sistema precisa cumprir
1. Todo acesso da equipe Bortys a dados de empresa com motivo e registro.
2. Caixa de pedidos de titulares (acesso, correção, exportação, exclusão) com prazo.
3. Exportação integral por 30 dias após o fim do contrato; depois, eliminação, preservada só a trilha.
4. E-mails de lembrete só genéricos, sem dado de saúde.
5. Nenhum dado de cliente usado para treinar modelos; confirmar nos termos do provedor de IA antes de ligar.
6. Lista pública de suboperadores fiel ao que usamos, com a região do banco conferida.
7. Pacote de evidências para auditoria da empresa, sem estratégia comercial.

## Pendências do dono
Domínio e e-mail do responsável LGPD; página pública de suboperadores; contrato final com o advogado.
