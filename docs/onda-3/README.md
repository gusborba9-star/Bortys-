# Onda 3 — Clientes e operação

> **Status oficial:** [Painel de progresso](../PAINEL_DE_PROGRESSO.md). Este README registra o detalhe da trilha; porcentagens e estados de homologação são mantidos apenas no painel.

Estado atual (2026-12-12): o núcleo adaptativo está integrado à `main` (PR #102, 2026-12-11), com as migrations aplicadas no hospedado e a aplicação não implantada ([controle](../CONTROLE_DE_IMPLANTACAO.md) §6). Estado histórico (2026-12-10): **trilha de clientes fechada**; núcleo operacional e compras seguem no estado do [painel](../PAINEL_DE_PROGRESSO.md). O núcleo adaptativo I-1/I-2/I-3 está implementado na branch `etapa-3-adaptativo`, PR #102 Draft, com CI/integração pendentes; ver [diagnóstico e fechamento da Etapa 3](20-nucleo-adaptativo-diagnostico-e-evolucao.md).

| Fatia | O quê | Estado |
|---|---|---|
| 1 | Carteira por profissional, guarda da empresa, indicadores | banco pronto e testado; telas pendentes |
| 2 | Telas de Clientes, ativos, consentimento por canal | feita |
| 3 | Registro de quem consultou, entrega em lote, tela da guarda e indicadores | feita |
| 4 | Nome de exibição de quem sai; incluir/retirar responsável pela tela | feita |
| 5 | Importação de clientes por planilha | feita; [documento](05-importacao-de-clientes.md) |
| 6 | Importação completa campos vazios de quem já existe; documento de [diferenciais](../DIFERENCIAIS.md) | feita |
| 9 | Ficha única: linha do tempo do cliente | feita; [documento](09-ficha-unica.md) |
| 10 | Perfil de contador e consultor externo (convite, prazo de acesso, visão de várias empresas) | feita; [documento](10-perfil-de-contador.md) |
| 11 | Compartilhamento pontual da ficha com alguém de fora (só leitura, com prazo) | feita; [documento](11-compartilhamento-pontual.md) |
| 12 | Acompanhamento depois do atendimento (modelos, tarefas com prazo, fila por pessoa, desfecho, indicadores) | feita; [documento](12-acompanhamento.md) |
| 13 | União de cadastros duplicados (por vínculo, reversível, respeitando a carteira) | feita; [documento](13-unir-duplicados.md) |
| 14 | Fechamento da Onda 3: registro de funcionalidades, revisão contra concorrentes e pendências | feito; [documento](14-fechamento.md) |
| 15 | Catálogo e agenda (telas): serviços, recursos, agendamento com conflito no banco, folgas e reserva provisória | feito; [documento](15-catalogo-e-agenda.md) |
| 16 | Solicitação → orçamento → ordem de serviço (telas): linhas do catálogo, envio com validade, aprovação com permissão própria, ordem única por orçamento | feito; [documento](16-solicitacao-orcamento-ordem.md) |
| 17 | Estoque e financeiro operacional (telas): saldo por unidade, movimentos sem duplicar, lançamentos, estorno e recebimento de ordem | feito; [documento](17-estoque-e-financeiro.md) |
| 18 | Menu por papel (`my_menu`): a casca mostra só o que a pessoa pode abrir | feito; [documento](18-menu-por-papel.md) |
| 19 | Materiais por ordem de serviço, custo e margem | feito; [documento](19-materiais-custo-e-margem.md) |
| 20 | Núcleo adaptativo: campos, presets versionados e automações por evento | integrado à `main` (PR #102, 2026-12-11; em 2026-12-10 estava na branch, Draft); não homologado; [documento](20-nucleo-adaptativo-diagnostico-e-evolucao.md) |
| 8 | Gerente enxerga a carteira da equipe da própria unidade (permissão de supervisão) | feita; [documento](08-supervisao-por-unidade.md) |
| 7 | A empresa escolhe como chama a equipe (profissional, vendedor, cuidador, técnico, atendente) | feita; [documento](07-rotulo-da-equipe.md) |

Documento da fatia: [01-carteira-de-clientes.md](01-carteira-de-clientes.md).

## Fatia 2 — telas de Clientes (2026-12-02)
Lista com busca (nome, e-mail, telefone), cadastro, ficha com edição, inativar/reativar, itens atendidos e consentimento por canal e finalidade (cada registro novo, histórico preservado). pt-BR e en, celular e desktop. O cadastro nunca pede a linha de volta (empresas por profissional). Cliente de outra empresa, fora da carteira e id inexistente respondem 404 igual. Testes: 5 de navegador (inclui ataques e modo clínica), unitários, 3 sabotagens do app. Ainda sem: guarda/entrega de clientes sem responsável e indicadores na tela, inclusão de segundo profissional, escolha da empresa legal na edição.

## Fatia 3 — registro de leitura e guarda em lote (2026-12-02)
Resposta às lacunas 2, 3 e 9 (parcial) do [comparativo de mercado](../COMPARATIVO_MERCADO_ONDAS_2_3.md).
- **Quem consultou:** abrir a ficha grava quem, quando e se foi pela guarda (cliente fora da carteira da pessoa). Uma consulta por pessoa e ficha a cada 10 minutos. A tabela só aceita inserção em nome de quem está logado, de cliente que ele enxerga; ninguém altera, apaga ou esvazia (nem administrador do banco). Quem tem `customers.audit` lê, sem o conteúdo do cliente. Se o registro falha, a ficha **não abre** (falha fechada).
- **Entrega em lote:** quando um profissional sai, quem tem a guarda entrega de uma vez todos os clientes dele que ficaram sem responsável, com motivo e **um** registro de auditoria com a contagem. Só vale para quem já saiu, para quem está ativo e atende clientes, e nunca toca cliente que já tem outro responsável.
- **Tela de guarda** (`/empresas/[conta]/clientes/guarda`): carteira por profissional, clientes sem profissional, entrega em lote e individual. Para quem não tem a guarda a página responde 404.
- Testes: 8 do banco (mais a suíte inteira, 2 partes), 16 proteções na auditoria, 3 de navegador, 4 sabotagens do app, unitários.
- Ainda não: nome de exibição de quem saiu (lacuna 7; hoje aparece e-mail ou código curto), inclusão de segundo profissional pela tela, filtro por período do registro.

## Fatia 4 — nomes de exibição e segundo responsável (2026-12-02)
Vale para qualquer negócio: o vínculo é entre o cliente e uma pessoa da equipe (vendedor, cuidador, técnico, médico), sem tipo de profissão.
- **Nome de exibição** no vínculo da pessoa com a empresa: cada um define o seu; quem administra acessos define o de outros (auditado). Quem sai **continua com o nome** nas carteiras, nos registros de consulta e na guarda, marcado como «saiu». Sem nome, o app mostra o e-mail ou um código curto.
- **Quem pode receber clientes:** lista só de ids (`customer_workers`) para as listas de escolha, sem expor e-mail nem permissões; antes a pessoa comum não via colegas para incluir.
- **Ficha:** seção «Profissionais responsáveis» (incluir outro, retirar, sair da ficha). O último responsável não tem botão e o banco recusa se forçado. Lista de clientes: «Seu nome na equipe».
- Testes: 6 do banco, 10 proteções na auditoria (todas detectadas), 1 de navegador, 3 sabotagens, unitários.
- Pendente (próximas fatias): rótulo da pessoa por segmento (vendedor, cuidador, técnico) nas telas, importação, duplicados, modo por equipe, compartilhamento com prazo, perfil de contador.
