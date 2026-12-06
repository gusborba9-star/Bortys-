# Validação do modelo num projeto Supabase

## Estado confirmado em 2026-12-06

Inspeção técnica e validação controlada do projeto `bortys-teste` (ADR-0012), PostgreSQL 17.12, em 2026-12-06. Foram executadas duas migrations de ACL, além de consultas de leitura; nenhum dado de negócio foi alterado.

| Verificação | Resultado |
|---|---|
| Projeto | ativo (`ACTIVE_HEALTHY`), região `sa-east-1` |
| Migrações registradas | **44**, da `20261201000001` à `20261206122636` |
| Tabelas observadas | **84**: 74 em `public` e 10 em `app` |
| RLS em `public` | habilitado nas 74 tabelas observadas |
| RLS em `app` | desabilitado em 6 tabelas internas: `block_registry`, `write_grants`, `quota_locks`, `state_transitions`, `state_initial`, `closing_transitions` |
| Acesso direto às 6 tabelas internas | consulta de privilégios confirmou que nem `anon` nem `authenticated` têm SELECT/INSERT/UPDATE/DELETE direto nessas tabelas; `anon` também não tem USAGE no schema `app`. O alerta do linter é de defesa em profundidade, não evidência de exposição direta |
| Funções em `public` | consulta direta: 212 no total; 205 `SECURITY DEFINER`; 0 executáveis por `anon`; 206 executáveis por `authenticated`; 0 `SECURITY DEFINER` sem `search_path` explicitamente vazio |
| Proteção contra senhas vazadas | desativada segundo o advisor; habilitar antes de qualquer usuário externo |
| Produção | não liberada; ambiente permanece para desenvolvimento/prévia com dados sintéticos |


Entre as **157 funções únicas declaradas como consumidoras no Schema Registry**, a consulta confirmou: todas existem; nenhuma é executável por `anon`; todas são executáveis por `authenticated`; 150 são `SECURITY DEFINER` e têm `search_path` vazio. A CI agora verifica esses limites no banco de teste.

A consulta também encontrou **55 funções públicas que não aparecem no inventário de consumidores**: 49 RPCs privilegiadas e 6 funções internas de worker. Todas as 55 são `SECURITY DEFINER`; todas as 205 funções `SECURITY DEFINER` de `public` têm `search_path` vazio. As 49 RPCs foram classificadas e revisadas estaticamente por finalidade: 23 de controle da plataforma (guardas Bortys + MFA AAL2), 15 de ciclo de vida do tenant (identidade, ownership/permissões), 6 financeiras pós-encerramento (guardas de módulo, unidade, motivo e idempotência), 3 de relatórios/privacidade e 2 operacionais. A suíte de integração usa parte dessas funções para provisionamento, convites e validação de MFA; por isso, a revogação indiscriminada não foi mantida. A allowlist v2 registra a exceção e exige consumidor web registrado e testes negativos antes de exposição comercial. O estado final mantém `EXECUTE` apenas para `authenticated`: 49/49; `anon`: 0/49.

**Importante:** a consulta direta encontrou 39 tabelas com RLS habilitado e sem políticas: 35 em `public` e 4 em `app`. Em todas as 39, `anon` e `authenticated` também não têm privilégios diretos de SELECT/INSERT/UPDATE/DELETE. Há ainda seis tabelas internas em `app` sem RLS e sem privilégios diretos de CRUD para `anon` ou `authenticated`. `authenticated` tem USAGE no schema `app` e EXECUTE em 25 helpers (20 `SECURITY DEFINER`), necessários aos helpers usados por políticas RLS e por funções públicas `SECURITY INVOKER`; `anon` não tem USAGE. A exposição de schemas do PostgREST é configuração externa ao repositório: a configuração atual do projeto deve ser conferida no painel antes de produção para garantir que `app` e `auth` não estejam em Exposed schemas. Não revogar USAGE indiscriminadamente, pois isso quebraria políticas e funções invoker.

A consulta de privilégios confirmou que as funções internas de worker (`worker_claim_events`, `worker_complete_event`, `worker_fail_event`, `worker_consume_once`, `worker_claim_emails` e `worker_finish_email`) não são executáveis por `anon` nem por `authenticated`. O scan das 150 RPCs `SECURITY DEFINER` vinculadas a consumidores encontrou guardas diretas/delegadas em todas: 148 chamam helpers reconhecidos de identidade/permissão/escopo; duas delegam a `app.open_entry` (código ativo, usuário autenticado, tenant/unidade/módulo ativos) e `app.is_responsible` (membership ativo e relação com o cliente). Nas 49 exceções, 45 chamam guardas diretamente e quatro delegam a helpers de liberação da plataforma que exigem AAL2. Um teste de regressão verifica helper de identidade/permissão ou delegação reconhecida em todas as 199 funções `SECURITY DEFINER` executáveis por `authenticated`; é uma barreira estática contra regressão, não prova semântica. As leituras sensíveis de `customer_guardians_list`, `customer_reports`, `data_requests_list` e `incident_notices_list` agora geram eventos de auditoria com contagem de linhas/escopo, sem copiar CPF, contatos, textos de relatório ou resumos de incidente para a trilha. Os testes verificam que o evento existe e não contém PII. Os cinco usos de SQL dinâmico em funções privilegiadas também foram inspecionados: parâmetros são vinculados, identificadores são fixos/quotados ou vêm da tabela interna `app.event_handlers`, sem grants de escrita para sessões comuns. Isso é revisão estática, não substitui testes negativos e pentest.


## Primeira aplicação definitiva (2026-12-01)

Projeto `bortys-teste` (ADR-0012), PostgreSQL 17, migrações `20261201000001` e `20261201000002` aplicadas pela integração com o GitHub.

| Verificação | Resultado |
|---|---|
| Estrutura (colunas, restrições, índices, funções, gatilhos, políticas, concessões, dados de referência) contra a instalação local | idêntica; única diferença: o Supabase concede `usage` em `public` também por nome a `service_role` (o acesso já existe para todos os papéis e não alcança objeto algum). O banco local passou a reproduzir isso |
| Ataques numa transação desfeita | 191 verificações, 0 falhas |
| Nada gravado pelos testes | 0 usuários, 0 empresas; auditoria só com a carga de referência |
| API com a chave pública, sem login | leitura, escrita e funções recusadas (401); schemas `app` e `auth` fora da API |
| Login anônimo | desligado |
| Avisos de segurança | nenhum erro; RLS sem política (7 tabelas internas) e funções privilegiadas para usuário autenticado (49) são intencionais |
| Avisos de desempenho | 1 chave sem índice (corrigida na migração seguinte); índices sem uso, esperado em banco vazio |

**Ponto aberto:** o cadastro público por e-mail está ligado. Sem empresa vinculada, a conta criada não alcança dados; recomenda-se desligar até existir a aplicação.

## Segunda migração de continuidade (2026-12-01)

`20261201000003` (raiz de CNPJ compartilhada), aplicada pela integração com o GitHub: três migrações registradas; estrutura idêntica à instalação local nos 11 grupos conferidos; 191 ataques numa transação desfeita, 0 falhas; nada gravado (0 usuários, empresas, vínculos, lançamentos e exceções; só os 11 eventos de auditoria da carga de referência). `block_exceptions` sem acesso direto. Avisos de segurança: apenas os intencionais (RLS sem política em 8 tabelas internas; 50 funções privilegiadas para usuário autenticado). Desempenho: só índices ainda sem uso.

## Quarta migração: convites (2026-12-01)

`20261201000004` (convite por e-mail), aplicada pela integração com o GitHub no merge do PR #17 (`1da3898`).

| Verificação | Resultado |
|---|---|
| Migrações registradas | quatro |
| Estrutura contra a instalação local | idêntica nos 11 grupos: 53 tabelas, 391 colunas, 270 restrições, 138 índices, 171 funções, 156 gatilhos, 66 políticas, concessões e dados de referência |
| Ataques aos convites numa transação desfeita, no PostgreSQL 17.12 do projeto | 31 verificações, 0 falhas |
| Nada gravado | 0 usuários, empresas, vínculos, convites e equipe da plataforma; só os 11 eventos de auditoria da carga de referência |
| Avisos de segurança | nenhum erro; intencionais: RLS sem política em 9 tabelas internas e 54 funções privilegiadas para usuário autenticado |
| Avisos de desempenho | só índices ainda sem uso |

O bloco anterior de 191 ataques foi ampliado para 222 e aprovado na instalação local; no projeto, desta vez, rodou só a parte dos convites. Os convites usam e-mail simulado em `request.jwt.claims`: o login real com convite é exercitado na CI, contra um Supabase descartável.

## Quinta migração: papel na equipe (2026-12-01)

`20261201000005` (`my_platform_role`, a pessoa lê o próprio papel na equipe), aplicada pela integração com o GitHub no merge do PR #19 (`0711345`).

| Verificação | Resultado |
|---|---|
| Migrações registradas | cinco |
| Estrutura contra a instalação local | idêntica nos 11 grupos: 53 tabelas, 391 colunas, 270 restrições, 138 índices, 172 funções, 156 gatilhos, 66 políticas, concessões e dados de referência |
| Ataques à função nova numa transação desfeita | 8 verificações, 0 falhas: operação da plataforma recusada sem segundo fator, sem login recusado, cadastro da equipe ilegível |
| Nada gravado | 0 pessoas na equipe da plataforma e 0 empresas |
| Avisos de segurança | nenhum erro; intencionais: RLS sem política em 9 tabelas internas e 55 funções privilegiadas para usuário autenticado |

## Sexta migração: painéis de módulos (2026-12-01)

`20261201000006` (painel da empresa e da Bortys), aplicada pela integração com o GitHub no merge do PR #20 (`db3aa7b`).

| Verificação | Resultado |
|---|---|
| Migrações registradas | seis |
| Estrutura contra a instalação local | idêntica nos 11 grupos: 53 tabelas, 391 colunas, 270 restrições, 138 índices, 182 funções, 156 gatilhos, 66 políticas, concessões e dados de referência |
| Ataques aos painéis numa transação desfeita | 61 verificações, 0 falhas: sem login, `service_role`, dono de empresa e equipe sem segundo fator nas funções da Bortys; suporte e operador acima do papel; outra empresa e estranho; módulo não oferecido; dependência; suspensão; direito encerrado; escrita direta nas tabelas |
| Nada gravado | 0 usuários, empresas, equipe da plataforma, direitos e módulos de conferência; nenhum módulo liberado; só os 11 eventos de auditoria da carga de referência |
| Avisos de segurança | nenhum erro; intencionais: RLS sem política em 9 tabelas internas e 61 funções privilegiadas para usuário autenticado |
| Avisos de desempenho | só índices ainda sem uso |

## Sétima migração: worker da outbox (2026-12-01)

`20261201000007`, aplicada pela integração com o GitHub no merge do PR #22 (`03b9a11`).

| Verificação | Resultado |
|---|---|
| Migrações registradas | sete |
| Estrutura contra a instalação local | idêntica nos 11 grupos: 55 tabelas, 400 colunas, 275 restrições, 142 índices, 186 funções, 156 gatilhos, 66 políticas, concessões e dados de referência |
| Agendador | extensão `pg_cron` 1.6.4; dois agendamentos ativos (worker da fila, a cada minuto; limpeza do histórico dos agendamentos), sem uso do esquema `cron` por `anon`, `authenticated`, `service_role` nem `bortys_worker`; execuções com sucesso, a pior em 53 ms; sinal de vida atualizado a cada rodada |
| Ataques numa transação desfeita | 44 verificações, 0 falhas: identificador do pedido (válido, curto, com espaço, com marcação, longo demais); entrega com efeito, falha, repetição até a oitava tentativa, evento seguinte retido e liberado depois da correção; erro guardado sem a mensagem; fila e lista de eventos recusadas a anônimo, `service_role`, dono de empresa e equipe sem segundo fator; suporte e operador no que lhes cabe; worker, registro de consumidores, sinal de vida e agendador fechados a todo papel de cliente. Cinco comparações do roteiro dependem do `pg_cron` e só valem no banco do projeto: lá, todas deram o resultado esperado |
| Nada gravado | 0 empresas, equipe, eventos e consumidores de conferência; só os 11 eventos de auditoria da carga de referência |
| Avisos de segurança | nenhum erro; intencionais: RLS sem política em 11 tabelas internas e funções privilegiadas para usuário autenticado |
| Avisos de desempenho | só índices ainda sem uso |

## Oitava migração: idioma e tema (2026-12-01)

`20261201000008`, aplicada pela integração com o GitHub no merge do PR #23 (`68aa23e`).

| Verificação | Resultado |
|---|---|
| Migrações registradas | oito |
| Estrutura contra a instalação local | idêntica nos 11 grupos: 56 tabelas, 404 colunas, 279 restrições, 143 índices, 188 funções, 156 gatilhos, 66 políticas, 85 concessões de função, concessões e dados de referência |
| Ataques numa transação desfeita | 28 verificações, 0 falhas: anônimo, `service_role` e sessão sem identidade recusados; cada pessoa lê e grava só a própria escolha; equipe da Bortys e outra pessoa não a veem; idioma e tema desconhecidos, maiúsculas, texto de ataque e valor ausente recusados; tabela fechada ao cliente e ao servidor; gravação e alteração diretas recusadas; sete formas de imitar o nome do dono (caixa, espaço, acento, caractere invisível, letra de outra largura, acento separado, renomeação) recusadas; nome que só menciona o dono aceito; dono mantém o nome |
| Nada gravado | 0 empresas, equipe, papéis, escolhas e eventos de conferência; só os 11 eventos de auditoria da carga de referência |
| Avisos de segurança | nenhum erro; intencionais: RLS sem política em 12 tabelas internas e 65 funções privilegiadas para usuário autenticado, nenhuma para anônimo |
| Avisos de desempenho | só índices ainda sem uso (43) |

## Validação anterior (2026-11-29)

**Data:** 2026-11-29. **Ambiente:** projeto de teste separado (`bortys-teste`, região de São Paulo, PostgreSQL 17), sem usuários nem dados reais. Não é homologação de produção.

> **Vale para a versão com 404 testes.** As mudanças posteriores (alcance do bloqueio forçado e cancelamento no prazo vencido) foram testadas só em PostgreSQL 16 local. Os números abaixo são daquela versão; falta repetir a validação no Supabase.

## Resultado
| Verificação | Resultado |
|---|---|
| Instalação, reversão e reinstalação no banco `postgres` do projeto | aprovado |
| Privilégios e superfície de funções no banco `postgres` (9 testes, modo `reset`) | 9 de 9 |
| Suíte completa no servidor do projeto (modo `clone`) | 404 de 404 |
| Reversão ao final | nenhum objeto em `public` nem schema `app` |
| Avisos de segurança do Supabase | nenhum erro |

Privilégios efetivos com o modelo instalado (41 tabelas, todas com RLS; nenhuma função privilegiada sem `search_path`):

| Papel | Tabelas alcançadas | Sequências | Funções em `public` |
|---|---|---|---|
| `anon` | 0 | 0 | 0 |
| `service_role` | 0 | 0 | 0 |
| `bortys_worker` | 0 | 0 | 4 |
| `authenticated` | 36 (sob RLS) | 0 | 46 |

## Falha encontrada e corrigida
O Supabase concede, por padrão, acesso a tudo que se cria em `public`. Com isso, `service_role` (que ignora RLS) alcançava todas as tabelas do modelo, `anon` e `authenticated` alcançavam sequências internas, e objetos criados depois nasciam concedidos. O modelo agora revoga esses padrões; a reversão os devolve. O banco local de testes reproduz os padrões do Supabase, para a falha não voltar sem ser notada.

## Avisos que permanecem, e por quê
- **Funções privilegiadas executáveis por usuário autenticado (46):** são a interface do modelo. Cada uma autoriza antes de agir, e um teste fixa a lista exata.
- **RLS sem política (5 tabelas internas):** intencional; ninguém acessa essas tabelas diretamente.
- **Desempenho:** 39 relacionamentos sem índice de cobertura (informativo; contagem repetida por consulta ao catálogo) e índices ainda sem uso num banco vazio. Fica no Roadmap para a Onda 2. **Atualização (Onda 2):** o modelo de referência passou a criar índice para cada chave estrangeira (41 faltavam na versão atual) e um teste reprova chave nova sem índice; ainda não conferido no Supabase.

## Diferenças em relação a produção
- A instalação foi feita por um papel de teste sem superusuário (`createrole`, `bypassrls`), que passou a ser dono dos objetos; não por `postgres`, cuja senha não se define por SQL. Os privilégios padrão desse papel foram igualados aos de `postgres`.
- A suíte completa roda em bancos temporários criados no mesmo servidor, com os privilégios padrão reproduzidos; só a verificação do modo `reset` usa o banco `postgres`.
- A identidade é simulada em `request.jwt.claims`; o login real e a API não foram exercitados.
- As disputas de agenda, estoque e estorno rodam em levas de até 10 chamadas simultâneas, pelo limite de conexões do plano gratuito (no banco local, todas de uma vez).

## Como repetir
Ver o cabeçalho de [`tests/remote.py`](../../tests/remote.py). Os testes se recusam a rodar num banco sem a marca de descartável ou com usuários cadastrados. O papel de teste fica sem login e sem senha entre as execuções.


## Snapshot histórico anterior à primeira migração (2026-11-30; supersedido)

A inspeção de 2026-11-30 encontrou zero migrações registradas e nenhuma tabela de domínio instalada. O projeto continha apenas `bortys_disposable.marker`, usado como marcador de banco descartável. Esse resultado antecede a decisão ADR-0012 e a primeira aplicação definitiva de 2026-12-01; não descreve o estado atual.

O advisor daquela data sinalizou RLS desativado em `bortys_disposable.marker`. A sugestão abaixo foi registrada, mas não executada:

```sql
ALTER TABLE "bortys_disposable"."marker" ENABLE ROW LEVEL SECURITY;
```

A decisão sobre esse marcador dependia de confirmar se o schema estava exposto e se o harness de testes dependia de sua leitura. Esse alerta histórico não deve ser confundido com o estado atual das tabelas de domínio.

## Runtime, autenticação e notificações — verificação em 2026-12-06

- **Agendamentos:** sete jobs `bortys-*` ativos em `cron.job` (outbox a cada minuto, lembretes a cada 15 min, e-mail a cada 5 min, alertas de privacidade por hora, maioridade diária, purge diário e limpeza do log). O histórico consultado registrava 0 execuções falhas e execuções recentes bem-sucedidas. Isso comprova execução do scheduler, não entrega de e-mail.
- **E-mail transacional:** a função `app.dispatch_email_worker` depende dos secrets `email_worker_url` e `email_worker_secret` no Vault; ambos não existem no projeto consultado. Não há Edge Functions implantadas no projeto Supabase. O conector Vercel atual não retornou projeto Bortys associado ao repositório/nome; isso não invalida a prévia restrita histórica documentada em `docs/onda-2/02-hospedagem.md`, mas significa que o deployment e suas variáveis não puderam ser revalidados nesta sessão. A fila `email_queue` está vazia e aceita apenas `privacy_due` e `booking_reminder`; não há tipo de incidente. A rota `web/src/app/api/worker/email/route.ts` existe no código, mas não foi possível homologar sua implantação/segredos. Portanto, entrega real de e-mails e alertas de incidente permanece **não homologada**.
- **Incidentes:** `platform_send_incident_notice` grava aviso para consulta autenticada no portal; não há trigger de `incident_notices` para inserir e-mail/outbox. A notificação proativa ao controlador não está comprovada. A ANPD esclarece que o operador deve informar o controlador sem demora injustificada e fornecer os elementos necessários; o controlador deve comunicar a ANPD e os titulares em até três dias úteis quando o incidente puder gerar risco ou dano relevante. Aviso apenas dentro do portal, sem entrega proativa comprovada, não demonstra cumprimento tempestivo do dever do operador. [Orientação oficial da ANPD](https://www.gov.br/anpd/pt-br/canais_atendimento/agente-de-tratamento/comunicado-de-incidente-de-seguranca). [Orientação oficial da ANPD](https://www.gov.br/anpd/pt-br/canais_atendimento/agente-de-tratamento/comunicado-de-incidente-de-seguranca).
- **Autenticação:** proteção contra senhas vazadas continua desativada. O conector Supabase disponível permite inspeção e SQL, mas não altera essa configuração Auth; é necessário habilitá-la em Authentication → Settings → Password Security no painel. A documentação Supabase informa que a proteção usa Pwned Passwords e está disponível no plano Pro ou superior. [Supabase — Password security](https://supabase.com/docs/guides/auth/password-security).
- **LGPD:** a suíte cobre pedidos de acesso, exportação, exclusão, bloqueio de novas gravações, retenção, trilha de acesso ao histórico retido, guardiões e incidentes. A regra de 20 anos para prontuários de saúde tem referência na Lei 13.787/2018, art. 6º; demais prazos e bases legais precisam ser validados por segmento, controlador e tipo documental. A LGPD permite conservação apenas nas hipóteses do art. 16, e isso não elimina a obrigação de restringir finalidade e acesso. [Lei 13.787/2018](https://www.planalto.gov.br/ccivil_03/_ato2015-2018/2018/lei/l13787.htm) · [LGPD — texto compilado](https://planalto.gov.br/ccivil_03/_ato2015-2018/2018/lei/l13709compilado.htm).
