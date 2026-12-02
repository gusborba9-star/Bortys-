# Fatia 5 — importação de clientes por planilha (2026-12-02)

Lacuna 1 do [comparativo de mercado](../COMPARATIVO_MERCADO_ONDAS_2_3.md): «sem isso a empresa não migra».

## O que o mercado faz (pesquisa de 2026-12-02) e onde falha
- **Modelo fixo:** Omie, Asaas e Nuvemshop só aceitam a planilha-modelo deles; a pessoa copia os dados para o modelo. Checkmob não importa se a conta tem campo personalizado.
- **Limites baixos:** Aegro, 500 clientes e 5 MB por arquivo; Salesforce (assistente), 50.000 por vez e só alguns objetos.
- **Conferência parcial:** HubSpot só confere as 1.000 primeiras linhas antes de importar.
- **Só cadastra ou só atualiza:** Aegro nunca altera quem já existe; a linha repetida é recusada, sem juntar.
- **Erro depois:** Omie manda o erro por e-mail depois de importar; zeros do CPF/telefone se perdem quando a célula vira número.
- **Desfazer:** nenhum dos pesquisados desfaz uma importação inteira.

## O que o Bortys entrega
- Aceita a planilha **como ela vem** (CSV com vírgula, ponto e vírgula ou tabulação, com ou sem título, texto colado do Excel). Adivinha as colunas pelo título (nome, razão social, celular, whatsapp, e-mail…) ou pelo conteúdo; a pessoa corrige se quiser.
- **Confere todas as linhas** (até 20.000 por arquivo de 5 MB) antes de gravar, com as mesmas regras do cadastro, e mostra o que vai acontecer: novos, já existem, repetidos na planilha, com problema, mesmo telefone de outro cliente.
- **Não repete cadastro:** e-mail igual, ou telefone igual com o mesmo nome, ou só nome igual quando nenhum dos dois tem contato (a mesma planilha de novo). **Só o telefone igual** não bloqueia (família, número compartilhado): avisa e importa.
- **Pega o que o Excel estraga:** telefone em notação científica é recusado com a explicação.
- **Arquivo das linhas que ficaram de fora, com o motivo**, pronto para corrigir (células que parecem fórmula são neutralizadas).
- **Desfaz a importação inteira:** apaga o que ninguém tocou; cliente que já tem item, consentimento, conversa, orçamento ou consulta registrada fica e é contado. Auditado.
- **Respeita a carteira:** roda com o papel de quem importa. Em empresa por profissional, quem importa vira o responsável pelo que cadastrou e **nunca descobre cliente da carteira de outro** (a conferência só enxerga o que a pessoa já enxerga).
- Permissão própria (`customers.import`): a dona tem; cada pessoa só vê e desfaz as próprias importações, e quem audita vê todas.
- O arquivo só sai do computador da pessoa quando ela confirma; a conferência manda só nome, telefone e e-mail.

## Decisões que tomei (e por quê)
- **CSV e texto colado, sem .xlsx:** ler .xlsx exigiria biblioteca de terceiros com histórico de vulnerabilidades; «salvar como CSV» ou copiar e colar cobre o caso sem esse risco. Se o uso mostrar que faz falta, decide-se com dependência auditada.
- **Atualizar quem já existe, sem sobrescrever (fatia 6):** ver a seção abaixo. União de cadastros duplicados já existentes segue como próxima etapa.
- **Fora da fatia:** itens atendidos (animais, equipamentos) e consentimento na planilha, responsável por linha e agendamento. Consentimento nunca é presumido na importação.

## Testes
Banco: 8 testes, 29 proteções na auditoria (todas detectadas). App: 13 unitários do leitor, 2 de navegador (importar, conferir, repetir, desfazer; quem não pode importar), 6 sabotagens.

## Fatia 6 — completar cadastros que já existem (2026-12-02)
Mercado: ou só cadastra e recusa quem já existe (Aegro), ou atualiza por cima do que a equipe digitou. Nenhum dos dois protege o que alguém corrigiu à mão.
- **Opção «Completar telefone e e-mail vazios de quem já existe»**, desligada por padrão. Quando a linha é a mesma pessoa (mesmo e-mail, ou mesmo telefone com o mesmo nome), o banco preenche **só o campo vazio**. Nunca troca valor preenchido, nunca muda o nome.
- Exige também `customers.write` e só alcança quem o importador enxerga (em empresa por profissional, cliente da carteira de outro não é tocado nem descoberto).
- **Desfazer devolve ao vazio** o que a importação completou, mas só se o valor continua o mesmo: se a equipe corrigiu depois, o valor da equipe fica. A importação desfeita registra na auditoria quantos campos foram devolvidos (`restored`).
- Cada campo completado guarda a importação e o valor em `customers.import_fills`; a marca sai quando a importação é desfeita.
- Testes: 4 novos do banco, 9 proteções novas na auditoria, 1 de navegador, 2 sabotagens do app.
- Fica para depois: união de cadastros duplicados já existentes (revisão lado a lado) e atualização de outros campos.
