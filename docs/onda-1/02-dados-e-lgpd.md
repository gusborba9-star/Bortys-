# Classificação de dados e requisitos de LGPD

Requisitos técnicos para a construção. **Não é parecer jurídico**: papéis, bases legais, prazos de retenção e textos precisam de validação por advogado.

## Classes
| Classe | Exemplos | Regra |
|---|---|---|
| pública | descrição de permissões | pode ser exposta |
| interna | configuração, estados | só membros autorizados |
| confidencial | financeiro, orçamento, estoque | permissão específica |
| pessoal | nome, telefone, e-mail, mensagens, descrição de solicitação | finalidade, mínimo necessário, fora de logs |
| sensível (art. 5º, II) | saúde, biometria e outras do artigo | **não coletar** no primeiro ciclo |

A classe de cada campo está em [`schema-registry.json`](../../contracts/schema-registry.json). Campos de texto livre podem receber dado sensível por engano: a tela deve avisar e a empresa deve poder apagar.

## Papéis propostos (a validar)
- Dados dos clientes de cada empresa: a empresa é controladora; a Bortys, operadora.
- Dados de conta, cobrança e segurança da plataforma: a Bortys é controladora.
- Conta com mais de uma empresa legal: clientes ficam separados por empresa legal; quem tem papel na conta inteira vê todas. Papéis e eventual compartilhamento entre elas precisam de validação jurídica.
- Razão social e CNPJ de empresário individual ou MEI podem identificar uma pessoa: nome, raiz e CNPJ são classificados como dado pessoal.
- A aprovação e o cancelamento de orçamento guardam o identificador de quem decidiu; o motivo do cancelamento é texto livre. Os dois são classificados como dado pessoal.
- A correção de CNPJ guarda o valor anterior e o novo na auditoria. Para MEI, isso é dado pessoal e entra na regra de retenção (L5 e L7).
- O registro de encerramento de unidade guarda identificadores e valores das pendências, sem nome de cliente; o acesso exige leitura financeira. No encerramento forçado guarda também os identificadores dos proprietários daquele momento.
- O bloqueio de empresa legal ou de conta (`operation_blocks`) guarda raízes de CNPJ, identificadores dos proprietários e o motivo em texto livre. É dado pessoal, só a Bortys o lê e a auditoria registra apenas os nomes dos campos. Esses dados ficam depois do bloqueio liberado: definir retenção e base legal (L5 e L7), inclusive para barrar novo cadastro.
- O bloqueio decidido sobre unidade já encerrada (`closed_unit_blocks`) guarda os identificadores dos proprietários, de quem decidiu e o motivo em texto livre. Segue o mesmo acesso, auditoria e retenção.
- A unidade que voltou por liberação guarda o CNPJ daquela volta (`released_tax_id`). Para MEI e autônomo regularizado, é dado pessoal e segue a mesma retenção.

## Requisitos
| # | Requisito | Situação |
|---|---|---|
| L1 | Finalidade e base legal registradas por tratamento | especificar com advogado (Onda 2) |
| L2 | Consentimento por finalidade e canal, com versão, origem e revogação, sem sobrescrever histórico | modelo pronto |
| L3 | Atender direitos do titular (art. 18): acesso, correção, exportação, eliminação | Onda 2/3 |
| L4 | Eliminação por anonimização do cadastro, preservando registros que a lei mandar guardar; mensagens e consentimentos hoje são somente de inclusão e precisam de procedimento próprio | **a projetar antes de dado real** |
| L5 | Retenção e descarte por classe | prazos a decidir |
| L6 | Auditoria e eventos sem valores pessoais de clientes | modelo pronto e testado |
| L7 | Auditoria das tabelas de acesso guarda identificadores de usuários: definir retenção | pendente |
| L8 | Resposta a incidente e registro de todos os incidentes | Onda 2 |
| L9 | Lista de suboperadores (hospedagem, banco, mensageria, IA) e transferência internacional | antes do piloto |
| L10 | Arquivos separados por empresa, com acesso por política | Onda 2 |
| L11 | Cópia de segurança com restauração testada | Onda 2 |

## Incidentes
Segundo [análise da Resolução CD/ANPD nº 15/2024](https://www.mattosfilho.com.br/unico/regulamento-incidente-seguranca/), o controlador tem três dias úteis para comunicar incidente com risco ou dano relevante, com prazo em dobro para agentes de pequeno porte, e deve manter o registro dos incidentes por pelo menos cinco anos. Como operadora, a Bortys deve avisar a empresa afetada sem demora, em prazo contratual menor que esse.
