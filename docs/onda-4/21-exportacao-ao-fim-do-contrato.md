# Cópia completa da empresa ao fim do contrato

**Data:** 2026-12-06 · **Onda 4.1** · Estado: **construída e testada** (banco, aplicativo, navegador). Não homologada: ainda não rodou com dado real nem em empresa grande.

## O que é
Portabilidade e plano de saída do fornecedor (Blueprint: exportação, portabilidade e encerramento contratual). A proprietária baixa, quando quiser, tudo o que a empresa tem na Bortys, em um arquivo de texto que qualquer sistema lê.

## Como funciona
- **Quem:** somente a proprietária (papel `is_owner`, sem unidade). Gestores, equipe, suporte e plataforma recebem a mesma recusa que uma empresa inexistente (sem pista de existência).
- **O quê:** 54 seções (clientes, agenda, orçamentos, ordens, estoque, financeiro, canal, equipe e papéis, consentimentos, pedidos de dados, auditoria e demais tabelas da empresa).
- **Fora, de propósito:** credenciais (código do convite de balcão, hash de token), CPF e IP declarados de responsáveis legais, filas técnicas (e-mail, eventos, idempotência) e controles internos da plataforma.
- **Formato:** uma linha JSON por registro. Primeira linha: manifesto com o plano (empresa e linhas por seção). Cada seção fecha com a contagem esperada e se bateu; a última linha diz se a cópia veio completa. Falha no meio termina com linha de erro e `complete: false`, nunca com um arquivo que finge estar inteiro. Se alguém alterar dados durante a cópia, a diferença é informada, não escondida.
- **Páginas:** até 1000 linhas por chamada (a tela usa 500), com cursor; seções com chave única percorrem pela chave, as demais pela própria linha.
- **Auditoria e teto:** cada plano e cada seção iniciada gravam auditoria (sem dado); mais de 240 chamadas por minuto por pessoa recusam com 53400 (a tela responde 429).
- **Trava contra esquecimento:** teste do banco reprova a CI se existir tabela com `tenant_id` que não esteja na cópia nem na lista de exclusões justificada.

## Onde
- Banco: `supabase/migrations/20261206130000_company_export.sql` (`company_export_plan`, `company_export_page`; internas `app.export_sections`, `app.export_guard`).
- Aplicativo: `/empresas/[conta]/exportar` (explicação e botão; atalho «Cópia dos dados» só para a proprietária) e `/empresas/[conta]/exportar/baixar` (fluxo do arquivo); montagem do arquivo em `web/src/lib/export.ts`.

## Testes
- Banco: 10 testes (só a proprietária; contagens do plano; percurso sem repetir nem perder linha, nos três tipos de chave; sem vazar outra empresa; credenciais fora; entradas inválidas; auditoria sem dado; teto de uso; nenhuma tabela esquecida; colunas omitidas existem).
- Aplicativo: 6 testes de unidade (fluxo, diferença de contagem, falha no meio, cursor parado, recusa, nome do arquivo) e 3 de navegador (baixa o arquivo completo e confere; estranhos e membros sem acesso recebem 404; exige sessão).
- Sabotagens automáticas: 16 no banco e 5 no aplicativo, todas detectadas.

## Limitações reais
- A cópia não é um retrato num instante único: a empresa pode escrever durante o download (informado por contagem por seção).
- O arquivo sai em uma só resposta de até 60 s; empresas muito grandes exigirão cópia em segundo plano com arquivo guardado (decisão futura, depende de armazenamento e custo).
- Anexos binários ainda não existem no produto; quando existirem, entram com o plano de anexos tipados.
- Para as pessoas, a portabilidade individual continua pelo pedido do titular ([retenção e pedidos](12-retencao-e-pedidos-dos-titulares.md)).

## Comparação com o mercado
Sistemas consolidados oferecem exportações avulsas (relatórios, planilhas) e deixam a saída completa para pedido ao suporte, sem prova de integridade. No Bortys a saída completa é autoatendimento da proprietária, com contagem por seção, auditoria e garantia automática de que tabela nova não fica de fora.
