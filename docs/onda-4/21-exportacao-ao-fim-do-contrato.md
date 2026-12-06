# Cópia completa da empresa ao fim do contrato

**Data:** 2026-12-06 · **Onda 4.1** · Estado: **construída e testada** (banco, aplicativo, navegador); consistência por **detecção de mudança**, não por retrato congelado (ver abaixo). Não homologada: ainda não rodou com dado real nem em empresa grande. Migrações: `20261206130000_company_export.sql` e `20261206140000_company_export_consistency.sql`.

## O que é
Portabilidade e plano de saída do fornecedor (Blueprint: exportação, portabilidade e encerramento contratual). A proprietária baixa, quando quiser, tudo o que a empresa tem na Bortys, em um arquivo de texto que qualquer sistema lê.

## Como funciona
- **Quem:** somente a proprietária (papel `is_owner`, sem unidade). Gestores, equipe, suporte e plataforma recebem a mesma recusa que uma empresa inexistente (sem pista de existência).
- **O quê:** 54 seções (clientes, agenda, orçamentos, ordens, estoque, financeiro, canal, equipe e papéis, consentimentos, pedidos de dados, auditoria e demais tabelas da empresa).
- **Fora, de propósito:** credenciais (código do convite de balcão, hash de token), CPF e IP declarados de responsáveis legais, filas técnicas (e-mail, eventos, idempotência) e controles internos da plataforma.
- **Formato:** uma linha JSON por registro. Primeira linha: manifesto com o plano (empresa, linhas e impressão digital por seção). Cada seção fecha com a contagem esperada (`matches`) e a conferência da impressão (`consistent`). A última linha traz `complete` e `snapshot_consistent`. Falha no meio termina com linha de erro, `complete: false` e `snapshot_consistent: false`, nunca com um arquivo que finge estar inteiro.
- **Páginas:** o banco aceita de 1 a 1000 linhas por chamada; o aplicativo pede sempre 500 (`EXPORT_PAGE_SIZE`). Seções com chave uuid ou numérica percorrem pela chave; as sem chave (tabelas de ligação) pela própria linha.
- **Auditoria e teto:** cada plano e cada seção iniciada gravam auditoria (sem dado). Tetos por pessoa e por minuto: 6 planos e 600 páginas ou conferências; excedido, o banco recusa com 53400 (a tela responde 429).
- **Trava contra esquecimento:** teste do banco reprova a CI se existir (a) tabela com `tenant_id` que não esteja na cópia nem na lista de exclusões justificada, ou (b) tabela **sem** `tenant_id` (em `public` ou `app`) sem decisão: ou é catálogo/controle global (`NO_TENANT`, com motivo) ou se liga a uma tabela de empresa por chave estrangeira, direta ou em cadeia (`INDIRECT`, com decisão explícita). Hoje só `inbox_events` (marca técnica de eventos, aponta para `outbox_events`) é indireta; `tenants` sai no cabeçalho.

## Consistência: o que `complete` e `snapshot_consistent` garantem
- `complete`: o arquivo trouxe todas as seções e páginas do plano, sem erro. **Não** diz que os dados ficaram parados.
- Contagem igual também não prova nada (duas linhas trocadas, ou um valor editado, mantêm o total). Por isso cada seção tem uma **impressão digital**: soma, por linha da empresa, de um hash de (posição física, identificador da transação que gravou a linha), mais a quantidade. Qualquer inserção, edição ou exclusão confirmada muda a soma, mesmo que o valor volte ao que era. A impressão é tirada no plano e de novo logo depois de lida a seção.
- `snapshot_consistent: true` significa que nenhuma seção mudou entre o plano e a sua conferência, e portanto o arquivo é o estado da empresa no momento do plano. Uma transação que tocasse duas seções também seria pega, porque tocaria ao menos uma já impressa. Se for `false`, `changed_sections` diz quais mudaram e a cópia deve ser refeita.
- A auditoria (que só cresce, e a própria cópia grava nela) é cortada no maior identificador existente no plano.
- **Limites desta versão:** é detecção, não retrato congelado. Em empresa com escrita constante a cópia pode nunca fechar consistente; manutenção física do banco (congelamento de linhas) pode gerar alarme falso, que apenas pede nova cópia. Um retrato garantido sem repetição exige cópia assíncrona sobre uma transação de leitura única ou instantâneo guardado: decisão futura, depende de armazenamento e custo.

## Onde
- Banco: `supabase/migrations/20261206130000_company_export.sql` (`company_export_plan`, `company_export_page`; internas `app.export_sections`, `app.export_guard`).
- Aplicativo: `/empresas/[conta]/exportar` (explicação e botão; atalho «Cópia dos dados» só para a proprietária) e `/empresas/[conta]/exportar/baixar` (fluxo do arquivo); montagem do arquivo em `web/src/lib/export.ts`.

## Testes
- Banco: 14 testes (só a proprietária; contagens do plano; percurso sem repetir nem perder linha, nos três tipos de chave; sem vazar outra empresa; credenciais fora; entradas inválidas; auditoria sem dado; tetos de uso; impressão estável; edição, troca com a mesma contagem, volta ao valor original, inserção e exclusão detectadas; corte da auditoria; nenhuma tabela esquecida, direta ou indireta; colunas omitidas existem).
- Aplicativo: 9 testes de unidade (fluxo, diferença de contagem, seção alterada com a mesma contagem, falha na conferência, corte da auditoria repassado, falha no meio, cursor parado, recusa, nome do arquivo) e 4 de navegador (baixa o arquivo completo e confere contagem e consistência; estranhos e membros sem acesso recebem 404; exige sessão).
- Sabotagens automáticas: 22 no banco e 8 no aplicativo, todas detectadas.

## Limitações reais
- Consistência por detecção de mudança, não por retrato congelado (seção acima).
- O arquivo sai em uma só resposta de até 60 s; empresas muito grandes exigirão cópia em segundo plano com arquivo guardado (decisão futura, depende de armazenamento e custo).
- Anexos binários ainda não existem no produto; quando existirem, entram com o plano de anexos tipados.
- Para as pessoas, a portabilidade individual continua pelo pedido do titular ([retenção e pedidos](12-retencao-e-pedidos-dos-titulares.md)).

## Comparação com o mercado
Sistemas consolidados oferecem exportações avulsas (relatórios, planilhas) e deixam a saída completa para pedido ao suporte, sem prova de integridade. No Bortys a saída completa é autoatendimento da proprietária, com contagem por seção, auditoria e garantia automática de que tabela nova não fica de fora.
