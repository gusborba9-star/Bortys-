# Inteligência de mercado baseada em evidências públicas

**Estado:** frente contínua de descoberta; não é gate para iniciar construção.  
**Primeira coleta:** 2026-11-30.  
**Autoridade:** complementa o `COMPETITIVE_AUDIT.md`; não altera o Blueprint nem aprova escopo por si só.

## 1. Objetivo

Identificar falhas recorrentes de operação, integração e adaptação em sistemas já adotados por empresas. A finalidade não é produzir uma lista de reclamações contra concorrentes. É reconstruir:

- qual tarefa a empresa tentava concluir;
- em qual exceção o fluxo padrão falhou;
- qual trabalho manual, planilha, retrabalho ou sistema paralelo foi necessário;
- qual impacto operacional foi relatado;
- se o fornecedor respondeu, corrigiu ou explicou a ocorrência;
- qual capacidade da Bortys poderia resolver o problema nativamente ou complementar o sistema existente.

A auditoria competitiva já valida a existência da categoria e de soluções adotadas. Esta frente aprofunda a compreensão das lacunas concretas, sem exigir entrevistas genéricas antes de desenvolver.

## 2. Fontes e método de coleta

### 2.1 Avaliações de software

- **G2 e Capterra:** priorizar avaliações de 2 e 3 estrelas, ler o texto integral disponível e registrar tamanho da amostra, setor, porte, função do avaliador, data e se a avaliação foi verificada. Ler também avaliações positivas para entender o que já funciona e não deve ser inferiorizado.
- **Reclame Aqui:** usar relatos com descrição operacional concreta, especialmente os que citam planilha, retrabalho, integração, estoque, importação, suporte ou divergência. A nota do Reclame Aqui é em escala própria de 0 a 10; não converter automaticamente para estrelas.
- **Google Play e App Store:** registrar versão do aplicativo, data, dispositivo quando disponível e distinguir limitação do app móvel de limitação do ERP completo.
- **Páginas oficiais e documentação de API:** confrontar a reclamação com os recursos, endpoints, limites, webhooks e políticas de integração declarados pelo fornecedor.

### 2.2 Comunidades e conteúdo técnico

- Fóruns públicos, Reddit, comunidades abertas e discussões técnicas podem revelar exceções que não aparecem em páginas comerciais.
- Comentários de tutoriais no YouTube são úteis para encontrar perguntas operacionais específicas, como devolução parcial, baixa incorreta, divergência de estoque ou reprocessamento.
- Grupos fechados não devem ser raspados nem acessados por automação sem autorização. Usar somente conteúdo público ou acesso legítimo, respeitando termos e regras da comunidade.

### 2.3 Vagas e descrições de funções

Vagas de assistente administrativo, backoffice, estoque, faturamento, financeiro e operações podem revelar trabalho recorrente que ainda depende de pessoas: conciliação, identificação de divergências, atualização de planilhas, conferência e reprocessamento.

**Limite de inferência:** uma vaga que exige Excel ou conciliação não prova que o ERP falhou. Pode refletir controle interno, segregação de funções, auditoria ou exigência regulatória. Tratar como sinal indireto e procurar confirmação em reclamações, avaliações, documentação ou outros relatos independentes.

## 3. Registro estruturado de evidências

Cada evidência deve ter, no mínimo:

| Campo | Conteúdo |
|---|---|
| ID | Identificador estável, por exemplo MI-001 |
| Concorrente / produto | Nome e módulo, quando conhecido |
| Fonte | Reclame Aqui, G2, Capterra, loja de apps, fórum, vaga etc. |
| URL e data | Link público e data de publicação/coleta |
| Nota / versão | Nota original na escala da fonte ou versão do app |
| Segmento e porte | Somente quando informados; não inferir |
| Jornada | Estoque, OS, agenda, financeiro, integração, atendimento etc. |
| Exceção | O que aconteceu, em termos operacionais |
| Contorno manual | Planilha, ligação, digitação dupla, correção item a item etc. |
| Impacto | Atraso, perda, retrabalho, risco, bloqueio ou custo relatado |
| Resposta do fornecedor | Resposta, causa identificada, correção e desfecho |
| Confiança | Alta, média ou baixa, com justificativa |
| Cluster | Problema operacional ao qual a evidência pertence |
| Oportunidade Bortys | Capacidade candidata, sem assumir que já foi aprovada |

Registrar paráfrases concisas. Não copiar grandes trechos de avaliações nem coletar dados pessoais desnecessários. Quando a fonte exibir nome, foto ou identificador pessoal, não reproduzir no repositório; identificar o caso pelo ID da evidência e pela URL pública.

## 4. Classificação dos problemas

Usar taxonomia comum entre fornecedores:

1. Integração, API, OAuth, webhook e sincronização.
2. Divergência de estoque, reserva, baixa, lote, validade e inventário.
3. Pedido, devolução parcial, cancelamento, troca e reprocessamento.
4. Orçamento, ordem de serviço, etapas, materiais e mão de obra.
5. Agenda, recorrência, retorno, faltas e pacotes/créditos.
6. Conciliação financeira, recebíveis, estornos e rateios.
7. Importação, exportação, migração e portabilidade.
8. Personalização, regras, campos, permissões e exceções de segmento.
9. Aplicativo móvel, operação offline e sincronização.
10. Suporte, incidentes, rastreabilidade e recuperação operacional.
11. Relatórios, fechamento, auditoria e controles paralelos.
12. Implantação, treinamento e complexidade de uso.

## 5. Priorização sem confundir volume com importância

Pontuar cada cluster de 1 a 5:

- **Recorrência:** número de evidências independentes e repetição ao longo do tempo.
- **Impacto:** consequência operacional ou financeira relatada.
- **Contorno manual:** intensidade do retrabalho ou dependência de planilhas e pessoas.
- **Abrangência:** quantidade de segmentos e perfis afetados.
- **Confiança:** qualidade, detalhe e triangulação das fontes.

Índice inicial sugerido:

`Prioridade = 0,25 × Recorrência + 0,25 × Impacto + 0,20 × Contorno + 0,15 × Abrangência + 0,15 × Confiança`

O índice organiza investigação; não aprova automaticamente uma funcionalidade. Para entrar no escopo, a oportunidade ainda precisa passar por aderência ao Core, segurança, viabilidade técnica, custo de servir e governança do Blueprint/ADR.

**Regra de evidência:** preferir três ou mais relatos independentes distribuídos por pelo menos duas famílias de fontes. Um caso isolado de alto impacto pode antecipar uma investigação, mas deve ser marcado como hipótese até haver confirmação. Deduplicar relatos copiados e não contar respostas do fornecedor como relatos independentes.

## 6. Primeira coleta — evidências observadas em 2026-11-30

Esta é uma amostra exploratória de fontes públicas, não um levantamento estatístico completo. Os números de avaliações são pequenos em alguns catálogos; reclamações individuais não representam todos os clientes do fornecedor.

| ID | Fonte / produto | Sinal operacional | Leitura para Bortys | Confiança |
|---|---|---|---|---|
| MI-001 | [Capterra — Tiny ERP](https://www.capterra.com.br/software/191365/tiny-erp), avaliação 2/5, 02/08/2023 | Usuário relata que a integração via API não funcionou porque os endpoints necessários não estariam disponíveis após a implantação | Contratos de integração, descoberta de capacidades, limites e validação prévia de conectores são diferenciais; nunca prometer integração sem endpoint/autorização | Média — avaliação individual, mas específica |
| MI-002 | [Capterra — Omie](https://www.capterra.com.br/software/191350/omie-erp), avaliação 3/5, 14/07/2023 | Usuário relata baixa capacidade de alterar o sistema e restrição de customização | Configuração adaptativa, campos/regras extensíveis e presets por operação podem reduzir a necessidade de trocar de ERP | Média — avaliação individual |
| MI-003 | [Capterra — Omie](https://www.capterra.com.br/software/191350/omie-erp), avaliação 5/5, 17/08/2023 | Mesmo em avaliação positiva, o usuário aponta que módulos de serviços/vendas carecem de campos personalizáveis para ordens de serviço de assistência técnica | Exceções específicas de segmento podem existir mesmo quando a satisfação geral é positiva; não usar apenas avaliações negativas | Média |
| MI-004 | [G2 — Conta Azul](https://www.g2.com/pt/products/contaazul/reviews), avaliação 2/5, 20/03/2023, atualizada em 20/02/2024 | Usuário relata dificuldade de personalizar o sistema e adaptá-lo ao modo de trabalho da empresa | Reforça a hipótese de flexibilidade operacional como lacuna; amostra G2 exibida é de apenas uma avaliação | Baixa a média — amostra muito pequena |
| MI-005 | [Reclame Aqui — Bling](https://www.reclameaqui.com.br/bling/falha-na-integracao-que-nao-foi-resolvida-automaticamente_JQIO_RfZJeO6f45u/), 25/11/2026 | Usuário relata divergência de estoque entre Bling e marketplace e correção manual anúncio por anúncio | Monitoramento de sincronização, detecção de divergência, fila de reconciliação e trilha de correção são hipóteses de alto valor | Alta para existência do relato; não prova prevalência |
| MI-006 | [Reclame Aqui — Bling](https://www.reclameaqui.com.br/bling/problema-cronico-com-sincronizacao-de-estoque-com-mercado-livre-e-indisponibilidade-do-sistema/), 15/06/2026 | Relato de falha recorrente de sincronização, pedidos não integrados automaticamente e ações manuais | Camada complementar deve detectar eventos não recebidos, atrasos, divergências e reprocessamento autorizado | Média — relato individual |
| MI-007 | [Reclame Aqui — Bling](https://www.reclameaqui.com.br/bling/falha-na-importacao-de-produtos-e-sincronizacao-com-loja-integrada-no-bling_8k4jWQ1GXUYuYyGZ/), 22/12/2025 | Falha de importação/sincronização; a reclamação relata recomendação de uso de planilhas pelo suporte | Importação, mapeamento, validação de dados e reconciliação não podem terminar em controle paralelo sem rastreabilidade | Média |
| MI-008 | [Reclame Aqui — Omie](https://www.reclameaqui.com.br/omiexperience/sistema-omie-com-erros-lentidao-e-suporte-ineficiente-desde_RhpNtqZ4zbnVNnox/), 02/03/2026 | Relato de erros em movimentações de estoque, importação de planilhas, lentidão e dificuldade de contato com suporte; Omie respondeu em 10/03/2026 dizendo que o atendimento foi concluído e o caso resolvido | Observabilidade, histórico de operações, fila de falhas e recuperação assistida são hipóteses; registrar também o desfecho positivo do suporte | Média |
| MI-009 | [Reclame Aqui — vhsys](https://www.reclameaqui.com.br/vhsys-informacoes/sistema-erp-vhsys-com-problemas-de-acesso-sincronizacao-configuracao-e-instabilidade_Ih7S7CjEvj4zTQbL/), 18/11/2025 | Relato de falta de sincronização no app, limitações de configuração e inconsistência na entrada de estoque; a empresa atribuiu a indisponibilidade do dia a uma falha global da Cloudflare | Separar falha funcional de dependência externa; operação multi-dispositivo, configuração por processo e validação de importação merecem análise | Média |
| MI-010 | [Reddit — controle financeiro](https://www.reddit.com/r/empreendedorismo/comments/1t4bm7j/como_voc%C3%AAs_fazem_o_controle_financeiro_do_seu/) , 05/05/2026 | Participantes relatam usar ERP e manter Excel/Google Sheets para fechamento e controles paralelos | Sinal de fragmentação entre sistemas e rotinas internas; requer triangulação e não prova falha de um ERP específico | Baixa a média |
| MI-011 | [Gupy — Assistente Administrativo](https://unidas.gupy.io/job/eyJqb2JJZCI6MTI3NzgzNDIsInNvdXJjZSI6Imd1cHlfcG9ydGFsIn0%3D?jobBoardSource=gupy_portal) | Atribuições incluem conciliação diária, identificação de créditos, baixa no ERP e tratamento de divergências | Evidência indireta de trabalho operacional de conciliação; não classificar como falha do ERP sem confirmação adicional | Baixa |
| MI-012 | [Capterra — Bling](https://www.capterra.com.br/software/191410/bling), 30/10/2025 | Página exibia 4,7/5 em 102 avaliações e 97% de sentimento positivo; avaliações destacam estoque centralizado e integrações, enquanto uma avaliação aponta ausência de alterações em massa e outra menciona instabilidades já reduzidas | Evidência de valor já entregue e adoção; a oportunidade não é substituir o que funciona, mas melhorar operações em lote, reconciliação e recuperação de exceções | Média — agregado de catálogo, não amostra representativa de todo o mercado |
| MI-013 | [Reclame Aqui — Feegow](https://www.reclameaqui.com.br/feegow/meu-sistema-de-agendamento-nao-puxa-consultas-de-pacientes-com-plano-ativo_fZx_59krd2JbqKR2/), 24/11/2026, Porto Alegre/RS | Clínica relata que consultas disponíveis em planos ativos não eram puxadas no agendamento; saldo do plano, liberação do paciente e acesso do profissional ao prontuário ficavam comprometidos | Evidência forte de falha transversal entre convênio/plano, agenda, autorização operacional e prontuário; oportunidade de monitorar exceções e continuidade sem tomar decisões clínicas | Alta para existência e detalhe do relato; prevalência ainda desconhecida |
| MI-014 | [Reclame Aqui — Feegow](https://www.reclameaqui.com.br/feegow/venda-do-sistema-com-um-produto-sem-atualizacoes-e-obrigatoriedade-de-utilizar-um-sistema-a-parte_uQAv6GeWz3FHtSsG/), 24/11/2026 | Cliente questiona mudança do fluxo de prescrição para terceiro (MEVO), divergências de sincronização cadastral e falta de clareza sobre contrato, responsabilidades e compartilhamento de dados | Integração precisa de consentimento/autoridade, contrato, escopo de dados, responsabilidades, proveniência e opção de continuidade; conexão técnica sozinha não basta | Alta para existência do relato; reclamação ainda não respondida |
| MI-015 | [Reclame Aqui — Feegow](https://www.reclameaqui.com.br/feegow/solicitei-backup-e-recebi-e-mail-de-conclusao-mas-o-backup-nao-foi-enviado_NhP1Nz1z3_VtGcmr/), 24/11/2026 | Cliente relata receber confirmação de conclusão de solicitação de backup sem receber o arquivo | Portabilidade, exportação verificável, confirmação por checksum e evidência de entrega são capacidades de confiança e saída; não basta marcar tarefa como concluída | Média — relato individual, sem resposta no momento da coleta |
| MI-016 | [Central de suporte iClinic — sincronização com Google Agenda](https://suporte.iclinic.com.br/pt-br/sincronizar-agenda-com-google-agenda), documentação oficial consultada em 30/11/2026 | A integração permite consultar a agenda no Google Calendar, mas novos agendamentos, reagendamentos e cancelamentos devem ocorrer exclusivamente no iClinic | Exemplo explícito de fonte de verdade externa e integração somente leitura; Bortys precisa negociar capacidades por conector e nunca presumir escrita autorizada | Alta — documentação oficial |
| MI-017 | [Reclame Aqui — Amplimed](https://www.reclameaqui.com.br/amplimed/nao-consigo-acessar-o-sistema-da-clinica-e-o-suporte-nao-resolve_xkwRPPiewX2b96kS/), 05/10/2026 | Clínica relata indisponibilidade que impedia acesso a agenda, prontuário e financeiro, sem previsão de restabelecimento informada no relato | Continuidade operacional, status de dependências e procedimentos de contingência são relevantes; registrar resposta e desfecho antes de classificar como recorrente | Média — reclamação individual; a empresa tinha reputação geral elevada na página consultada |
| MI-018 | [Reclame Aqui — Feegow/Doctoralia](https://www.reclameaqui.com.br/feegow/falhas-recorrentes-na-integracao-entre-feegow-e-doctoralia-causando-prejuizos-operacionais_6srnLZmFVwIL636Y/), 03/08/2026 | Médico relata desconfiguração recorrente da integração de agenda entre prontuário e Doctoralia, com impacto operacional | Integração deve monitorar configuração, eventos, divergências e reprocessamento, com trilha de auditoria e clareza sobre qual sistema é fonte de verdade | Média — relato individual |
| MI-019 | [Reclame Aqui — Feegow/NFS-e](https://www.reclameaqui.com.br/feegow/nao-consigo-emitir-notas-fiscais-pelo-feegow-apos-mudanca-da-prefeitura_yFRLDIj3akZgfU-j/), 05/10/2026 | Clínica relata rejeição de notas fiscais após mudança do padrão municipal para o padrão nacional de NFS-e | Integrações regulatórias e fiscais exigem versionamento, monitoramento de mudanças externas e reconciliação; não tratar dependência pública como API estável | Média — relato individual, dependente de contexto municipal |
| MI-020 | [Capterra — iClinic](https://www.capterra.com.br/software/191984/iclinic) e [Google Play — iClinic](https://play.google.com/store/apps/details?hl=pt_BR&id=br.com.iclinic), consultados em 30/11/2026 | iClinic aparece com 4,8/5 em 22 avaliações no Capterra e o app com mais de 50 mil downloads; recursos declarados incluem agenda, pacientes, alertas, prontuário, finanças e métricas | Evidência de maturidade e valor entregue em clínicas; Bortys deve integrar e complementar sistemas especializados, não competir por mera paridade de funcionalidades | Média — dados públicos de catálogo/loja, não participação de mercado |

### Sinais agregados de reputação — contexto, não diagnóstico funcional

No período de 01/05/2026 a 31/10/2026, páginas públicas do Reclame Aqui exibiam, entre outros indicadores:

- Conta Azul: 464 reclamações recebidas, 90,9% resolvidas e nota média do consumidor 7,69/10.
- Omie: 124 reclamações recebidas, 93,8% resolvidas e nota média do consumidor 8,63/10.
- TOTVS: 186 reclamações recebidas, 74,7% resolvidas e nota média do consumidor 5,92/10.
- vhsys: 79 reclamações recebidas, 91,3% resolvidas e nota média do consumidor 7,37/10.

Esses números medem a experiência de atendimento/reclamação no período, não a qualidade de cada módulo, a participação de mercado nem a taxa real de defeitos. As páginas consultadas exibiam reputação geral elevada para [Conta Azul](https://www.reclameaqui.com.br/empresa/contaazul/) (8,5/10), [Omie](https://www.reclameaqui.com.br/empresa/omiexperience/) (9,1/10) e [vhsys](https://www.reclameaqui.com.br/empresa/vhsys-informacoes/) (8,4/10); a [TOTVS](https://www.reclameaqui.com.br/empresa/totvs/) aparecia com 7,0/10. Isso reforça que casos negativos isolados não representam a experiência média. Devem ser atualizados e comparados na mesma janela temporal antes de qualquer conclusão.

## 7. Implicações iniciais para a Bortys

As evidências ainda não autorizam afirmar que um concorrente é incapaz de realizar determinada tarefa. Elas sustentam hipóteses de produto que devem ser mapeadas contra o Blueprint:

1. **Bortys como camada complementar:** conectar sistemas existentes e acrescentar continuidade, governança, automação e visão operacional sem exigir substituição imediata.
2. **Integração verificável:** registrar fonte de verdade, escopos autorizados, endpoints disponíveis, limites, checkpoints, falhas, reconciliação e proveniência. Não declarar integração pronta sem autorização e teste real.
3. **Tratamento de exceções:** não limitar fluxos a caminho feliz; contemplar devolução parcial, divergência, reprocessamento, cancelamento, correção e operações compensatórias.
4. **Configuração adaptativa:** permitir que campos, regras e jornadas variem por operação sem criar forks ou contaminar o Core horizontal.
5. **Operação sem planilha paralela:** quando houver controle manual, trazer o processo para fluxo rastreável com responsável, prazo, evidência e histórico; não simplesmente importar a planilha e encerrar a análise.
6. **Observabilidade e recuperação:** detectar eventos ausentes, sincronização atrasada, inconsistências e falhas de integração, com ação autorizada e auditada.

## 8. Segmentos e concorrência vertical

A primeira coleta não permite concluir qual será o maior segmento comprador, mas já torna clínicas uma hipótese de alto interesse: há relatos concretos de falhas que atravessam plano/convênio, agenda, autorização operacional, prontuário, integração de terceiros, backup e faturamento fiscal. O impacto potencial é elevado e o ambiente regulatório mais exigente. Isso justifica comparar clínicas humanas e veterinárias com pet shops e assistência técnica na seleção dos pilotos, sem declarar antecipadamente que clínicas serão o maior cliente.

A pesquisa de sistemas veterinários especializados mostra que esse mercado já oferece agenda, prontuário, estoque, PDV, financeiro, banho e tosa, pacotes e comunicação em produtos verticais. Isso reforça que a Bortys não deve competir apenas por quantidade de módulos. A hipótese diferenciadora é operar como Core adaptativo e camada de integração/continuidade, inclusive sobre sistemas especializados já adotados.

Para saúde humana e veterinária, dados sensíveis, bases legais, papéis de tratamento, contratos com terceiros, segregação de prontuário e integrações exigem validação jurídica e técnica específica antes de qualquer uso de dados reais. A Bortys deve priorizar camada operacional e de continuidade autorizada; não substituir o prontuário nem emitir orientação clínica por inferência própria.

## 9. Etapas e gates

| Etapa | Trabalho de inteligência de mercado |
|---|---|
| Onda 1 | Método, taxonomia e primeira amostra pública; concluídos como estrutura inicial |
| Onda 2 | Manter registro de fontes, classificação, deduplicação e mapeamento de evidências para requisitos; não bloquear fundação |
| Onda 3 | Confrontar clusters com jornadas, contratos, testes e telemetria do núcleo operacional |
| Ondas 5 e 6 | Priorizar conectores, adaptadores e capacidades horizontais/verticais com evidências recorrentes |
| Antes da Onda 4 | Usar dados de mercado, economia unitária e maturidade regulatória para escolher ICP, comprador e empresas-piloto |
| Onda 4 | Validar em empresas reais uso, resultado, retenção, disposição a pagar e custo de servir |

Entrevistas não são etapa obrigatória nem gate de construção. Podem ser usadas pontualmente se uma questão relevante não puder ser resolvida por fontes públicas, telemetria, testes ou observação de operação real. Pilotos externos, por sua vez, exigem empresas reais para homologar fluxos e resultados.

## 10. Próxima rodada de coleta

Priorizar:

- avaliações 2 e 3 estrelas em Capterra/G2 para Bling, Tiny, Omie, Conta Azul, TOTVS e vhsys, com amostra e setor identificados;
- Reclame Aqui com foco em integrações, estoque, financeiro, implantação e suporte, registrando também a resposta e o desfecho do fornecedor;
- reviews recentes de Google Play/App Store, sempre separando app móvel de produto completo;
- sistemas verticais de clínicas humanas, veterinárias, pet shops e assistência técnica, incluindo documentação de integração e reclamações; aprofundar Feegow, iClinic, Amplimed, Doctoralia e outros concorrentes com amostras comparáveis;
- vagas de backoffice, estoque e financeiro com tarefas de conciliação/planilhas, sempre como sinal indireto;
- discussões públicas e comentários de tutoriais com exceções operacionais concretas.

**Critério de encerramento de cada rodada:** clusters deduplicados, evidências rastreáveis, hipóteses priorizadas, contraprovas registradas e decisões de produto encaminhadas ao Blueprint/Roadmap/ADR quando necessário.
