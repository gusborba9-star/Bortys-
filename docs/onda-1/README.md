# Onda 1 — Definições

> **Status oficial:** [Painel de progresso](../PAINEL_DE_PROGRESSO.md). Este README registra o detalhe da trilha; porcentagens e estados de homologação são mantidos apenas no painel.

**Snapshot histórico em 2026-11-30:** 29 de 33 marcações do plano original concluídas; os quatro itens de descoberta/comercial foram reclassificados para os gates pré-piloto e piloto. As três decisões do ADR-0009 foram aprovadas e implementadas no modelo de referência.

**Atualização de vigência em 2026-12-06:** este README foi reconciliado com as entregas posteriores. A Onda 1 fechou seu gate de modelo/contratos; as ondas seguintes já implantaram migrações, aplicação, interfaces e fluxos operacionais. Datas antigas neste documento identificam snapshots históricos, não o estado atual. Ver [auditoria consolidada](12-auditoria-e-fechamento.md) e [estado atual do Supabase](09-validacao-supabase.md).

| Bloco | Concluídos | Evidência |
|---|---|---|
| Fase 0 | 6 de 10 | tabela abaixo |
| §18-A Reuso | 7 de 7 | [03](03-capacidades-compartilhadas.md), [ADR-0006](adr/ADR-0006-reuso-tysvora.md), testes |
| §22-A Regras estruturais | 7 de 7 | [04](04-regras-operacionais.md) (agenda e livro também testados) |
| §24-A Contexto e esquema | 6 de 6 | [05](05-contexto-schema-autorizacao.md), registro e verificador |
| §32.2 Contratos | 3 de 3 | [06](06-contratos-de-plataforma.md), modelo e testes |

Dois itens do §32.2 que exigem aplicação (runtime de integração e canal do cliente) passaram para as Ondas 2 e 3. Por isso a onda tem 33 itens, e não 35. Os quatro itens comerciais/de descoberta da Fase 0 também foram reclassificados para seus gates posteriores; permanecem rastreados, não são considerados entregas perdidas.

## Fechamento do gate técnico da Onda 1

| Item | Estado confirmado | Evidência / destino |
|---|---|---|
| ADR-0009: CNPJ compartilhado, consumo de liberação e bloqueio de unidade encerrada | concluído | Política aprovada; SQL de referência, contratos, testes e sabotagens alinhados antes do merge |
| Alinhar SQL, contratos, testes e sabotagens às três decisões | concluído em 2026-11-30 | CI PostgreSQL 17: 596/596 testes e 290/290 sabotagens no run [46541133521](https://github.com/gusborba9-star/Bortys-/actions/runs/46541133521) |
| Migrar o modelo para o Supabase, autenticação e aplicação | transferido para Onda 2; execução inicial concluída em 2026-12-01 | Ver [validação Supabase](09-validacao-supabase.md) e [README da Onda 2](../onda-2/README.md). A evolução posterior do banco não reabre o gate de referência da Onda 1 |

A pendência da segunda linha foi mantida por engano em versões posteriores deste README. Ela não está aberta: a própria seção de fechamento, a ADR-0009 e o roteiro de revisão registram sua conclusão. A homologação da aplicação e dos fluxos reais pertence às ondas seguintes.

## Complementos
- [Fluxos de referência do núcleo operacional e marco de prontidão dos pilotos](07-escopo-mvp.md)
- [Antecipações no modelo para ondas futuras](08-antecipacoes-do-modelo.md)
- [Validação do modelo num projeto Supabase](09-validacao-supabase.md)
- [Roteiro para a revisão independente](10-roteiro-de-revisao.md)
- [Banco único provisório e entrega das migrações](adr/ADR-0012-banco-unico-provisorio-e-migracoes.md)
- [Ajustes pendentes](11-ajustes-pendentes.md)
- [Empresa legal, unidades e limites contratados](adr/ADR-0008-hierarquia-e-limites.md)
- [Ciclo de vida da unidade, redução de limites, CNPJ e operações após o encerramento](adr/ADR-0009-ciclo-de-vida-da-unidade.md)

## Fase 0
| Item | Situação |
|---|---|
| Perfis operacionais de referência | ✅ pet shop e assistência técnica como hipóteses iniciais; não limitam o mercado ([ADR-0001](adr/ADR-0001-ondas-e-decisoes.md)) |
| Auditoria de mercado e concorrentes | ✅ evidências em `COMPETITIVE_AUDIT.md`; valida a categoria e orienta o baseline competitivo |
| Entrevistas pré-construção | ↪ não são gate; usar apenas para lacunas específicas durante homologação/pilotos |
| Jornadas reais e exceções | ↪ validar por testes representativos, telemetria e operação assistida nas ondas 2–4 |
| ICP e comprador | ↪ definir antes da seleção dos pilotos, com evidência competitiva, dados de produto e economia unitária |
| Selecionar o fluxo principal | ✅ [fluxo e escopo](07-escopo-mvp.md) |
| Stack, ambientes e deploy | ✅ [ADR-0002](adr/ADR-0002-stack-ambientes-deploy.md) |
| Modelo de dados inicial | ✅ `supabase/migrations` |
| LGPD e classificação | ✅ requisitos em [02](02-dados-e-lgpd.md); falta revisão jurídica |
| Hipótese de preço e disposição a pagar | ↪ consolidar nas Ondas 3/5 e medir nos pilotos da Onda 4 |
| ADRs | ✅ [adr/](adr/) |

**Gate da Fase 0:** fluxo técnico de referência, arquitetura, stack, auditoria competitiva e escopo completo/dependências definidos. A validação externa ocorre na Onda 4, após as demais ondas. ICP/comprador, preço e observação de jornadas têm gates próprios antes/durante os pilotos; não bloqueiam a construção.

## Testes
```
pip install -r tools/requirements-test.txt
tools/test_db.sh -c tests/pytest.ini
```
Requer PostgreSQL 16 instalado (`PG_BIN` aponta para outra versão). Cria um banco descartável e o remove ao final.

Cobrem isolamento entre contas e entre empresas legais, limites contratados, redução de limites, estados da unidade, prazo e encerramento forçado, operações financeiras após o encerramento, CNPJ, privilégios, elevação de acesso, ativação de módulos, estados, concorrência (agenda, estoque, estorno, proprietários, eventos, idempotência), falha e repetição, auditoria, registro de esquemas e reversão do modelo.

A suíte de referência evoluiu desde a execução local inicial. A validação final na CI `auditoria` (run [46541133521](https://github.com/gusborba9-star/Bortys-/actions/runs/46541133521), commit de código `adbed03`) executou **596/596 testes em PostgreSQL 17**, em dois shards (298 + 298), todos aprovados. A versão anterior, com 404 testes, também rodou num [projeto Supabase de teste](09-validacao-supabase.md); a versão atual ainda não foi executada nesse projeto.

A auditoria automatizada da PR #2 contém **290 sabotagens efetivas**. No run 46541133521, os quatro shards detectaram 73 + 73 + 72 + 72 sabotagens, totalizando **290/290**, sem falhas. Uma mutação sem efeito transacional independente foi removida após revisão do fluxo completo; o catálogo não conta verificações redundantes como proteções separadas. A automação roda por PR e executa auditoria completa nos eventos e condições definidos em `tools/audit/README.md`.

## Falhas encontradas no próprio modelo e corrigidas

**2026-11-30 — bloqueio sobre unidade já encerrada sem memória.** A decisão não guardava data nem proprietários: um autônomo com a conta passada a outra pessoa recebia conta nova, um mesmo CNPJ liberado antes não era alcançado e proprietários de um ciclo já terminado voltavam a ser bloqueados. Reproduzido por sete casos de teste, corrigido com o registro `closed_unit_blocks` e coberto por dez sabotagens.
1. Convite podia virar acesso sem aceite, passando por “suspenso”.
2. Gatilhos privilegiados podiam revelar a situação de registros de outra empresa.
3. Total do orçamento em rascunho podia ser sobrescrito pelo cliente.
4. Quem atuava em uma unidade podia sondar a agenda e o estoque de outra.
5. Estado dos módulos de uma empresa era consultável por quem não era dela.
6. Data de criação podia ser forjada.
7. Orçamento podia ser enviado com validade infinita.
8. Ordem concluída podia ser alterada.
9. Quem não era da empresa podia segurar a trava de administração dela.
10. Não havia empresa legal: clientes eram compartilhados por toda a conta (Blueprint §31.8 não considerado no primeiro congelamento).
11. Não havia limite contratado: a conta criava unidades e acessos sem teto.
12. Na primeira versão do bloqueio de unidade desativada, uma função privilegiada sem vínculo do usuário (como um futuro link externo) gravaria mesmo assim.
13. Registro de encerramento, com valores, era visível a quem só gere unidades, e os valores eram copiados para a auditoria.
14. Em encerramento, um orçamento aprovado aceitava segunda ordem de serviço depois de a primeira ser cancelada.
15. Em isolamento diferente de `read committed`, o encerramento podia não enxergar pendências recém-gravadas.
16. A correção do tipo de uma empresa não exigia confirmação para usar raiz de CNPJ de outra conta.
17. A trava de administração da conta podia entrar em impasse com gravações simultâneas.
18. A consulta de pendências de uma unidade inexistente respondia zero em vez de erro.
19. Quem lançava no financeiro podia reapontar ou soltar o lançamento de uma referência de pagamento, e trocar sua identificação no provedor.
20. Com os privilégios padrão do Supabase, `service_role` alcançava todas as tabelas, `anon` e `authenticated` alcançavam sequências internas e objetos novos nasciam concedidos.
21. Autônomo com unidade encerrada à força podia voltar a operar reabrindo outra unidade, encerrada antes pelo caminho normal.
22. Uma ordem de serviço podia ser desligada do orçamento que a originou, ou apontada para outro, e o orçamento passava a parecer nunca executado.
23. Correção cadastral permitia ao operador, ou à própria conta, desfazer ou estender um bloqueio: trocar ou apagar CNPJ, mudar o tipo da empresa, trocar o dono do autônomo, gravar CNPJ em unidade bloqueada.
24. Poupar um CNPJ compartilhado isentava cadastros novos e, depois, raízes que a conta poupada nunca tinha usado.
25. Novo encerramento forçado, ou o bloqueio ampliado sobre ele, esquecia os donos anteriores; proprietário suspenso não era alcançado; integrante da Bortys que fosse cliente escapava do bloqueio da própria conta.
26. Duas unidades bloqueadas com o mesmo CNPJ ficavam presas mesmo liberadas, e a liberada podia travar de novo no ciclo seguinte.
27. Operações que só resolviam pendências gastavam a liberação.
28. Cadastros em sequência podiam adiar a decisão da Bortys indefinidamente, e uma correção podia se cruzar com ela.
29. Uma gravação em várias unidades podia empatar com uma decisão, e o banco abortava um dos lados.

Os itens 23 a 29 surgiram na lógica de bloqueio desta etapa e foram corrigidos antes do merge, parte na verificação própria e parte em três rodadas de revisão feitas por outro agente de IA. Essa revisão não substitui a revisão independente.

## Limites conhecidos
- A versão atual foi validada em CI com PostgreSQL 17 (596/596 testes e 290/290 sabotagens); na data desta nota ainda não havia sido aplicada ao projeto Supabase conectado (histórico; em 2026-12-09 as 62 migrations do repositório estão aplicadas, ver painel). A validação remota de 404 testes pertence a uma versão anterior e tem [diferenças em relação à produção](09-validacao-supabase.md).
- Não houve revisão nem teste de invasão por terceiro independente ([roteiro](10-roteiro-de-revisao.md)).
- Sem desempenho medido com volume.
- Os limites contratados não impedem várias lojas usando uma unidade cadastrada nem login compartilhado ([ADR-0008](adr/ADR-0008-hierarquia-e-limites.md)).
- Limitações do ciclo de vida da unidade e das operações financeiras: [ADR-0009](adr/ADR-0009-ciclo-de-vida-da-unidade.md).
- Ainda não existem: limite de requisições, links seguros, cofre de segredos, arquivos, MFA para administradores de empresa, aprovação dupla, acesso de suporte controlado, retenção e eliminação de dados.
- Ver também os limites do [ADR-0003](adr/ADR-0003-multiempresa-e-autorizacao.md).


## Limite de implementação na data do fechamento original (2026-11-30)

**Registro histórico, não estado atual.** Naquela branch de consolidação, o repositório continha o modelo SQL, contratos JSON, testes e documentação; ainda não continha aplicação executável nem banco de domínio implantado. Essa descrição foi superada pelas entregas da Onda 2 em diante.

## Status de fechamento da Onda 1 — 2026-11-30 (registro histórico)

Este é o registro do fechamento original, anterior às entregas das Ondas 2, 3 e 4.1. A alocação de tarefas abaixo descreve o que ainda faltava naquela data; o estado vigente está no snapshot de 2026-12-06 ao final deste arquivo.

### Concluído e validado
- Três decisões do ADR-0009 aprovadas e implementadas no SQL de referência e nos contratos.
- Testes de regressão para CNPJ compartilhado, consumo da liberação e bloqueio pós-encerramento.
- CI PostgreSQL 17: **596/596 testes aprovados**.
- Auditoria adversarial: **290/290 sabotagens detectadas**; quatro shards (73, 73, 72 e 72) e agregador aprovado.
- PRs #1 (modelo e testes), #2 (CI e auditoria) e #4 (documentação consolidada) integradas à `main`, nesta ordem, com autorização do responsável.

### Registro da integração
- A correção final (bloqueio sobre unidade já encerrada) passou por testes, corridas e sabotagens, sem revisor separado; a revisão independente de segurança segue exigida antes de dados reais.

### Alocado às etapas seguintes — não é falha da referência
- **Onda 2:** migrations versionadas, aplicação, autenticação real, APIs, Control Center, runtime inicial, integração com o Supabase atual e homologação dos fluxos com dados sintéticos.
- **Antes de dados pessoais reais e dos pilotos:** revisão jurídica/operacional LGPD; controles de privacidade e segurança implantados; revisão independente de segurança e testes de carga com critérios de aceite.
- **Ondas 3 e 5:** fechar o ciclo financeiro e a reconciliação antes de habilitar operações financeiras reais.
- **Ondas 5 e 6:** runtime completo de eventos, conectores e integrações externas; credenciais, contratos e autorizações de terceiros são gates próprios.
- **Antes da Onda 4:** ICP/comprador, seleção de empresas-piloto, hipótese de preço e critérios de disposição a pagar.

Entrevistas não são gate obrigatório de construção. Usar somente quando avaliações, reclamações, fóruns, comentários técnicos, vagas, telemetria e testes representativos deixarem uma pergunta relevante sem resposta.

**Limite do snapshot de 2026-11-30:** não existia aplicação executável nem migrações de domínio implantadas. Essa frase não descreve o estado atual.


## Estado consolidado em 2026-12-06

- **Repositório:** `main` no commit `7b0e3cd1ba4ffaa9f8a05da784236b7764a691f3`. Os fluxos de CI `app` e `auditoria` desse commit terminaram com sucesso ([app](https://github.com/gusborba9-star/Bortys-/actions/runs/47591079066), [auditoria](https://github.com/gusborba9-star/Bortys-/actions/runs/47591079426)).
- **Aplicação:** existe aplicação Next.js executável em `web/`, com autenticação, sessões, painéis, módulos e fluxos operacionais construídos nas ondas seguintes. Isso não equivale a liberação de produção.
- **Banco:** projeto `bortys-teste`, PostgreSQL 17.12, ativo, com 39 migrações registradas e 84 tabelas observadas (74 em `public`, 10 em `app`). A prévia permanece restrita e o banco é destinado a dados sintéticos.
- **RLS:** todas as 74 tabelas de `public` estão com RLS habilitado. Seis tabelas internas de `app` estão sem RLS; na inspeção de 2026-12-06, `anon` não tinha USAGE no schema e nem `anon` nem `authenticated` tinham privilégios diretos de SELECT/INSERT nessas tabelas. O advisor ainda sinaliza o risco; não aplicar RLS sem revisar as funções internas que dependem delas.
- **Funções privilegiadas:** o advisor sinaliza 199 funções `SECURITY DEFINER` de `public` executáveis por `authenticated`; nenhuma função analisada estava executável por `anon`. Isso não prova vulnerabilidade por si só: as RPCs devem ter autorização interna explícita e testes adversariais. A revisão independente completa continua pendente.
- **Configuração de autenticação:** a proteção contra senhas vazadas aparece desativada no advisor do Supabase. Habilitar e verificar antes de permitir cadastro ou acesso de usuários externos.
- **Produção e dados reais:** não liberados. Revisão independente de segurança, revisão jurídica/operacional LGPD, controles externos e critérios de carga continuam gates antes de dados pessoais reais e pilotos.

O status atual do banco e seus avisos são detalhados em [09-validacao-supabase.md](09-validacao-supabase.md). A rastreabilidade e as lacunas estruturais estão em [12-auditoria-e-fechamento.md](12-auditoria-e-fechamento.md).
