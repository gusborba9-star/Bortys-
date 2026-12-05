# Onda 4 — J1a/J1b: retenção por classe e pedidos dos titulares

Cumpre as decisões de [11](11-decisoes-juridicas-retencao-e-dependentes.md). Migrações `…030` (base legal e retenção) e `…031` (pedidos).

## O que existe
- **Tipo da empresa** (`saúde` ou `outra`) define a base legal. Em saúde o canal funciona sem consentimento para o cuidado; fora dela, o paciente autoriza o uso do canal na página de privacidade e pode retirar. Sem a base, mensagem e check-in são recusados e o paciente vê um aviso que leva à página.
- **Prazos de guarda** por classe (clínico 20 anos; atendimento, administrativo, trilha de acesso e fiscal 5 anos; acessório apagado a pedido; marketing até a revogação). Menor: o prazo clínico conta dos 18 anos. Tudo visível ao paciente e à empresa (`retention_rules`).
- **Fila de pedidos** (acesso, correção, cópia, exclusão): prazo de 15 dias corridos, alertas internos no dia 10 e no dia 14, resposta ou recusa com motivo codificado (recusa exige explicação). Pedido de balcão pode ser registrado pela equipe.
- **Estado neutro para o paciente**: «em análise»; depois do prazo, «em análise: o prazo estimado foi excedido», com o e-mail do encarregado e o botão de reiterar. O paciente nunca vê a palavra «atrasado» nem o alerta interno.
- **Exclusão**: só a empresa executa. Apaga o contato e os dados acessórios, encerra o acesso do canal e tranca o histórico até o fim do prazo legal (`retain_until`). Recusada enquanto a empresa ainda deve algo à pessoa (reserva, orçamento, ordem de serviço, tarefa aberta).
- **Cópia dos dados** em JSON, com permissão específica (`privacy.manage`) e registro de quem retirou.

## Telas
Paciente: `/canal/[vínculo]/privacidade`. Empresa: `/empresas/[conta]/privacidade` (tipo, encarregado, caixa de pedidos, prazos, avisos de incidente, maioridade chegando) e a seção «Menor, curatela e pedidos de dados» na ficha do cliente.

## O que não está feito (registrado)
- Limpeza física ou anonimização quando `retain_until` vence.
- Alertas por e-mail: hoje só dentro do app (precisa de domínio e provedor).
- Acesso do suporte com consentimento e exportação ao fim do contrato.
- A cópia dos dados ainda não inclui os responsáveis.
