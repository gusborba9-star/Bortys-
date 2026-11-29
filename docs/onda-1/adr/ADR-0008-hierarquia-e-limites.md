# ADR-0008 — Empresa legal, unidades e limites contratados

- **Data:** 2026-11-29
- **Estado:** aprovado pelo responsável; implementado no modelo de referência (`db/reference`)

## Contexto
- O Blueprint (§31.8 e §31.11) trata a hierarquia organizacional como **P0 estrutural**; o Roadmap §24, Etapa F, a marca como **P1**. Antecipamos só a parte que muda a posse dos dados e seria cara de corrigir depois.
- Uma rede não pode contratar um acesso e distribuí-lo a todas as lojas.

## Hierarquia
`conta (tenant) → empresa legal → unidade`

| Regra | Como |
|---|---|
| Matriz e filiais são a mesma empresa legal | a raiz do CNPJ (8 posições, [inclusive alfanumérica](https://www.gov.br/receitafederal/pt-br/centrais-de-conteudo/publicacoes/perguntas-e-respostas/cnpj/cnpj-alfanumerico.pdf)) é única na conta |
| Cliente, item atendido e consentimento pertencem a uma empresa legal | filiais compartilham; outra empresa legal não vê |
| Registro de uma unidade nunca aponta para cliente de outra empresa legal | chaves estrangeiras incluem a empresa legal, que o banco deriva da unidade ou do cliente |
| Cliente e unidade não mudam de empresa legal | colunas imutáveis |
| CNPJ da unidade (opcional) começa pela raiz da empresa legal | preenchido uma única vez; nunca CPF |
| Catálogo é comum à conta | compartilhamento mantido |

Quem tem papel na **conta inteira** vê todas as empresas legais dela. Empresas sem relação entre si devem ter contas separadas.

## Limites contratados
| Limite | O que ocupa vaga |
|---|---|
| Unidades | unidade ativa |
| Acessos | vínculo não revogado, **inclusive** convite pendente, suspenso e vencido; o proprietário conta |
| Empresas legais | empresa legal ativa |

- Só a Bortys altera (`platform_set_limits`): equipe autorizada, com MFA, motivo e auditoria. A conta só consulta.
- Quantidades são informadas na criação da conta; não há padrão comercial embutido.
- A contagem é feita por gatilho, em qualquer caminho de gravação, e serializada: em disputa pela última vaga, só um vence.
- Conta sem registro de limite não cresce.
- Unidade desativada não recebe gravação; o histórico continua legível. Quem só atua nela perde o acesso a clientes e catálogo.
- Empresa legal só é desativada sem unidades ativas; depois disso não aceita cadastro nem novo consentimento, mas aceita revogação.
- `quota_events` guarda cada ocupação e liberação; `platform_usage` mostra contratado, em uso, ocupantes distintos e pico por período; `platform_shared_tax_roots` aponta a mesma raiz de CNPJ em contas diferentes.

## O que os limites não impedem
| Brecha | Controle possível | Quando |
|---|---|---|
| Várias lojas lançando tudo em **uma** unidade cadastrada | acessos contratados; medição de volume por unidade; cláusula contratual | acessos: pronto; medição: Onda 2 |
| Várias pessoas usando o mesmo login | controle de sessões e dispositivos, MFA | Onda 2 |
| Rodízio de unidades ou acessos dentro do limite | aparece no relatório de uso; carência para reativar | relatório pronto; carência é decisão comercial |
| Uma rede abrir várias contas pequenas | sinal pela raiz do CNPJ, **só quando informada** | sinal pronto; exigir CNPJ é decisão |
| Uso acima do contrato após redução | o excedente permanece: nada é apagado nem suspenso, convite pendente pode ser aceito e suspenso pode voltar | política a decidir |

## Consequências e pendências
- Unidade desativada bloqueia também cancelamento, estorno e confirmação de pagamento. Encerrar pendências antes de desativar; um fluxo de encerramento precisa de política.
- A mesma pessoa atendida por duas empresas legais tem dois cadastros.
- Ainda não há papel limitado a uma empresa legal inteira (atribui-se por unidade ou na conta), grupo econômico, equipe nem centro de responsabilidade (Etapa F).
- Não há tela: são funções no banco. O painel administrativo vem depois.
- **Decisões do responsável:** o que cobrar e quanto por plano; política de redução; carência de reativação; obrigatoriedade do CNPJ por unidade; contratação por franqueados.
