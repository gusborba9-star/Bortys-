# Confronto com o mercado — Ondas 2 e 3 (2026-12-02)

Etapa fixa antes de construir: conferir se o Blueprint entrega menos que os grandes (Salesforce, HubSpot, Conta Azul e similares, sistemas de clínica) em como a empresa recebe o sistema, direciona filiais, entrega acessos e faz a gestão. Não é copiar: é entregar o que funciona e fazer melhor. Complementa `COMPETITIVE_AUDIT.md`, que mapeia capacidades; este documento olha a **mecânica** do que já construímos. Conhecimento externo vem de documentação pública, listada ao fim; não é visão de dentro dessas empresas.

## 1. O que já está no nível do mercado ou acima
- Isolamento entre empresas, papéis e permissões por unidade, convites com validade, suspensão e revogação com trilha, MFA da equipe, auditoria.
- Carteira por responsável: é o modelo de «dono do registro» do Salesforce e do HubSpot (padrão fechado, abre-se por regra).
- **Acima:** guarda automática. HubSpot e Salesforce mandam reatribuir os registros *antes* de desativar a pessoa; quem esquece fica com registros de usuário inativo. Aqui o cliente de quem saiu passa sozinho para a guarda da empresa, com entrega registrada e motivo.
- **Acima:** consentimento por canal e finalidade, com histórico que não se apaga, nativo (nos grandes costuma ser campo genérico).

## 2. Onde entregamos menos (lacunas)
| # | Lacuna | O que o mercado faz | Estado aqui |
|---|---|---|---|
| 1 | Importação de clientes por planilha/sistema anterior | Todos permitem migrar a base com mapeamento e prévia | **Feito (fatia 5):** aceita a planilha como vem, confere todas as linhas, não repete, desfaz inteira ([detalhe](onda-3/05-importacao-de-clientes.md)) |
| 2 | Reatribuição em lote | Salesforce e HubSpot: troca de dono em massa e por regra | **Feito (fatia 3):** entrega em lote de quem saiu, com motivo e auditoria |
| 3 | Registro de quem **leu** o cliente | Sistemas de saúde registram o acesso ao prontuário; o CFM exige que até o acesso por ordem judicial fique registrado | **Feito (fatia 3):** registro de leitura inalterável, falha fechada, tela para quem audita |
| 4 | Só dois modos de visibilidade (compartilhado / por profissional) | Salesforce: hierarquia (chefe vê o time) e equipes; HubSpot: equipes e equipes aninhadas | **Feito (fatia 8):** supervisão por unidade como permissão, sem terceiro modo; a proprietária não herda; só leitura; com registro ([detalhe](onda-3/08-supervisao-por-unidade.md)) |
| 5 | Compartilhamento pontual | Salesforce: compartilhamento manual; clínica: encaminhamento/interconsulta | Só inclui outro responsável pleno, sem prazo nem somente-leitura. **Feita na fatia 11** ([documento](onda-3/11-compartilhamento-pontual.md)) |
| 6 | Duplicados e unir cadastros | Padrão em CRM, mas reescrevendo o histórico e sem volta | **Feito (fatias 6 e 13):** a importação não cria duplicado; a união é por vínculo (o repetido fica guardado), respeita carteira e empresa legal e desfaz ([detalhe](onda-3/13-unir-duplicados.md)) |
| 7 | Nome da pessoa que saiu nos históricos | HubSpot mostra «usuário removido» nos registros que ela tinha | **Feito (fatia 4):** nome de exibição no vínculo; quem saiu fica marcado «saiu» no histórico |
| 8 | Acesso de suporte com consentimento | «Login como» com autorização e prazo | Ausente; a equipe Bortys só vê agregados |
| 9 | Ficha única (linha do tempo do cliente) | CRM e sistemas de clínica | **Feito (fatia 9):** linha do tempo única que respeita carteira, permissão e unidade ([detalhe](onda-3/09-ficha-unica.md)) |
| 10 | Acompanhamento depois do atendimento | CRM: tarefas e sequências genéricas; clínica: lembrete de retorno solto | **Feito (fatia 12):** modelos que viram tarefas com dono e prazo, fila por pessoa respeitando a carteira, desfecho de lista fechada e indicadores de continuidade ([detalhe](onda-3/12-acompanhamento.md)); falta o lado do paciente (check-in respondido por ele), que depende do canal do cliente |

## 3. O que o Blueprint não previu (e pode ser problema ou diferencial)
1. **Contador e consultor externo.** Conta Azul tem programa e licenças para escritórios contábeis que acessam várias empresas; Aegro, Cora e QuickBooks têm «perfil contador». O Blueprint não cita contador. Nosso modelo (uma identidade, vários vínculos) já permite; falta o perfil restrito e uma visão do escritório com suas empresas clientes. No Brasil o contador decide a ferramenta de muita micro e pequena empresa: **diferencial de distribuição**.
2. **Tipos de assento.** Há sistema de clínica que cobra por profissional de saúde e libera a secretária sem custo. Vale separar assento clínico de assento administrativo/somente-leitura. Preço e política são decisão do responsável comercial.
3. **Prontuário tem lei própria.** A Lei 13.787/2018 fixa guarda mínima de 20 anos desde o último registro, com sistema especializado para o digitalizado; o CFM exige, para dispensar o papel, sistema certificado (SBIS-CFM, NGS2) e certificado digital ICP-Brasil para o médico. O Blueprint não trata dessa certificação. Decisão: ou o Bortys se posiciona como gestão e atendimento *sem* se vender como prontuário certificado, ou planeja a certificação. Ainda: dado com guarda legal não pode ser apagado a pedido; precisa de política de «anonimizar o que a lei permite e reter o resto».
4. **Direito do titular.** Mostrar ao cliente final quem acessou seus dados (LGPD, direito de informação) é viável assim que existir o registro de leitura (lacuna 3) e é diferencial raro.

## 4. Decisões que mudam a arquitetura (para o responsável)
- **A.** Criar o terceiro modo de visibilidade, por equipe/unidade (lacuna 4).
- **B.** Compartilhamento pontual com prazo e somente-leitura (lacuna 5).
- **C.** Perfil de escritório contábil / consultor externo (§3.1) — **feita na fatia 10** ([documento](onda-3/10-perfil-de-contador.md)).
- **D.** Posicionamento sobre prontuário certificado (§3.3), com o advogado.
- **E.** Tipos de assento (§3.2): decisão comercial.

## 5. O que executo sem depender de decisão
Registro de leitura (3), reatribuição em lote e tela da guarda (2), nome de exibição no vínculo (7), importação por planilha com prévia (1), duplicados (6), ficha única (9). Ordem proposta: 3, 2 e 7 (fecham a Onda 3 fatia 3); depois 1 e 6; depois 9.

## Fontes
- Salesforce, modelo de compartilhamento: https://developer.salesforce.com/docs/atlas.en-us.apexcode.meta/apexref/apex_bulk_sharing_understanding.htm e https://architect.salesforce.com/fundamentals/platform-sharing-architecture
- HubSpot, remover usuários e reatribuir: https://knowledge.hubspot.com/user-management/remove-hubspot-users e equipes: https://knowledge.hubspot.com/user-management/create-and-manage-teams
- Conta Azul, parceiros contadores: https://contaazul.com/contadores/parceria/ e https://contaazul.com/termos/parceiros-v8/
- Perfil contador (Aegro): https://aegro.com.br/suporte/equipe-permissoes/perfil-contador/
- Lei 13.787/2018: https://planalto.gov.br/ccivil_03/_ato2015-2018/2018/lei/l13787.htm
- CFM, descarte após 20 anos: https://portal.cfm.org.br/noticias/cfm-esclarece-regras-para-descarte-de-prontuarios-medicos-apos-20-anos
- CFM, acesso ao prontuário e registro: https://portal.cfm.org.br/noticias/guarda-do-prontuario-medico-e-debatida-por-medicos-e-advogados/
- Certificação SBIS-CFM: https://certforum.iti.gov.br/2019/wp-content/uploads/2019/09/RENATO-SABBATINI-Certificação-dos-Registros-Eletrônicos-de-Saúde-e-o-Uso-do-Certificado-Digital-na-Documentação-Clínica.pdf
- iClinic, privacidade (compartilhamento entre profissionais depende das regras da clínica): https://intercom.help/iclinic-bc30384852a6/pt-BR/articles/5201556-politica-de-privacidade-da-iclinic
