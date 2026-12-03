# Integração do parecer jurídico ao canal (2026-12-03)

O parecer fixa o «o quê»; o «como» é do produto. Decisão de arquitetura de cada ponto:

| Ponto do parecer | Decisão no Bortys | Estado |
|---|---|---|
| Lembrete, retorno e check-in são execução de contrato/tutela da saúde, não consentimento | Saem da lista de consentimentos; só marketing e pesquisa opcional dependem de consentimento | feito (C2) |
| Relato do paciente é dado sensível | Acesso só ao responsável pela carteira e à equipe necessária; sem uso em marketing nem em IA externa; texto curto sem anexo | feito (C1/C2); regra de não uso por IA externa vale para a assistente (Onda 4, etapa 2) |
| Separar operacional de marketing e texto mínimo | Finalidades separadas; texto de finalidade na tela do canal | feito (C2) |
| Menores/pets: responsável é o titular da conta | Vínculo sempre do responsável/tutor; cadastro do menor ligado a ele | a construir com o módulo de dependentes |
| Retenção: 5 anos administrativo e logs; 20 anos clínico; marketing até revogar | Registro de acessos e auditoria já imutáveis; política de retenção por classe de dado a implementar | a construir |
| Exclusão: apagar marketing e acessórios, bloquear histórico com aviso | Fluxo de pedido de exclusão com bloqueio e aviso | a construir |
| Compartilhamentos ativos visíveis ao titular | Seção «Compartilhamentos ativos» no canal | feito (C2) |
| Histórico de acessos visível ao titular | Seção «Quem consultou minha ficha» | feito (C2) |
| Bortys é operadora; contrato com DPA | Termos/DPA: responsabilidade do responsável pelo produto | pendência dele |
| Fim do contrato: exportação em formato legível por 30–60 dias, depois exclusão | Exportação completa por empresa e exclusão programada | a construir |
| Aviso de não servir para urgência; Bortys não presta serviço médico | Aviso fixo no canal; texto nos Termos | feito no canal; Termos pendentes |
| Módulo clínico depois do canal; prontuário oficial pode ficar no sistema da clínica | Canal primeiro; módulo clínico como camada de jornada ligada ao prontuário existente; ICP-Brasil e regras da Anvisa só se houver prescrição | decisão registrada |
