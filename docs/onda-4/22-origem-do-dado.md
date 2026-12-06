# 4.1 — Origem do dado na importação (T-8)

Trilha do canal do cliente (rótulo histórico «Onda 4.1»; ver [painel, seção 3](../PAINEL_DE_PROGRESSO.md)). Estado: **implementada e testada** (estado 4); sem homologação.

## O que o mercado entrega e o que o Bortys entrega
- **Mercado:** a planilha vira cadastro e a pista de onde veio some; reimportar a mesma exportação cria duplicados, ou obriga a casar por nome e telefone, que mudam.
- **Bortys:** cada importação declara o **sistema de origem**; o **código** que o cliente tinha lá fica no cadastro; a reimportação reconhece pelo código mesmo que nome, telefone e e-mail tenham mudado; a ficha mostra a origem; a cópia da empresa (exportação) a leva junto.

## Como funciona
- Importação: campo «Sistema de onde vêm os clientes» (até 80 caracteres). A coluna de código é reconhecida pelo título (Código, ID, Matrícula…) ou escolhida na lista; **se a planilha tem código, o sistema é obrigatório**, na tela e no banco.
- Reconhecimento (`customer_match`, `matched_by = 'code'`): mesmo sistema e mesmo código, sem diferenciar caixa nem espaços. Tem prioridade sobre e-mail e telefone. O mesmo código em **outro sistema** é outro cliente. Cadastro já unido a outro não é alvo.
- A prévia (já existente) passa a mostrar a contagem «Reconhecidos pelo código do sistema anterior (ficam de fora)». Com «completar», o reconhecido pelo código recebe só telefone/e-mail vazios, e o desfazer devolve ao vazio.
- Código repetido na própria planilha: vale a primeira linha, na tela e no banco.
- Imutável: depois de gravados, `source_system` e `source_code` não mudam nem se apagam (gatilho `a_origin`, erro 23514), para a origem valer como prova.
- Desfazer a importação remove os cadastros criados, como antes.

## Banco e arquivos
Migration `20261206150000_customer_origin.sql`: colunas em `customer_imports` e `customers`, índice parcial, `start_customer_import(..., p_source_system)`, `customer_match(..., p_source)`, `import_customers` (lê o sistema da importação), gatilho de imutabilidade. A exportação da empresa já leva as novas colunas (a seção `customers` exporta a linha inteira). Registro de esquemas na versão 5.

## Evidências
- Banco: `tests/test_customer_origin.py` (10 testes). Mutações do banco: 8 novas (YM33), todas detectadas, e 15 antigas de importação/união reapontadas para a função recriada, todas detectadas. Total após o PR: **1271 de 1271** sabotagens vivas (`dead_check`). O número 1272 citado durante o desenvolvimento era anterior à remoção de uma mutação duplicada da regra «cadastro unido», já coberta por uma existente.
- App: `web/tests/import.test.ts` (leitura do código, limite, repetido), `web/e2e/test_customers.py::test_import_origin_needs_system_and_recognizes_by_code` (sistema obrigatório, ficha com origem, reimportação reconhecida). Sabotagens do app: 3 novas.

## Limites
- Só há CSV/colar; leitura de `.xlsx` não foi feita.
- Um sistema de origem por importação; uma planilha com vários sistemas deve ser dividida.
- Não há tela de busca por código; o código aparece na ficha e na cópia da empresa.
- Sem homologação por quem opera.
