# Fatia 13 — união de cadastros duplicados (2026-12-03)

Lacuna 6 do [comparativo de mercado](../COMPARATIVO_MERCADO_ONDAS_2_3.md).

## Mercado
O que se acha: o CRM junta dois contatos reescrevendo o histórico de um dentro do outro, sem volta. O que era de cada cadastro (consentimento, ordem, conversa) se mistura, e um erro de união é permanente. Em sistemas de saúde, unir prontuários por engano é um incidente.

## O que o Bortys faz
- **União por vínculo, não por reescrita.** O cadastro repetido fica guardado inteiro, com tudo o que gravou, e passa a apontar para o que permanece. No cadastro guardado nada é apagado nem reescrito (consentimentos e demais registros imutáveis seguem como foram gravados).
- **A ficha de quem permanece mostra o histórico dos dois** (linha do tempo única). Contato que faltava (telefone ou e-mail) é preenchido em quem permanece; o que já existia nunca é sobrescrito, e o cadastro guardado mantém o que tinha. Quem respondia pelo repetido passa a responder por quem permanece, e o acompanhamento (planos e tarefas) dos dois aparece na ficha de quem permanece, sem mudar de dono, por isso desfazer volta tudo como estava.
- **Desfazer a qualquer momento**, pela ficha do cadastro guardado.
- **Sugestão de pares:** mesmo e-mail, ou mesmo telefone com o mesmo nome (telefone igual com nome diferente não é par, para não unir parentes). A lista só mostra o que a pessoa enxerga.
- **Respeita a carteira e a empresa legal:** em clínica, só une quem enxerga os dois cadastros (e os dois como quem permanece ou quem fica guardado); cadastros de empresas legais diferentes não se unem. Permissão própria `customers.merge` e módulo de clientes ligado.
- **Protegido contra o aplicativo:** as colunas da união só mudam pelas funções de união; mesmo quem edita clientes não consegue unir, desunir nem criar cadastro já unido por fora.
- A importação por planilha não casa nem completa cadastro já unido. Cada união e desfazer vai para a auditoria (sem dado pessoal).

## Decisões
- O repetido continua existindo para a carteira e para a guarda da empresa; o vínculo evita decisões irreversíveis. Quem permanece não pode já ter sido unido a outro (sem cadeia ao contrário); uniões antigas apontam sozinhas para o novo.
- Compartilhamentos pontuais (fatia 11) continuam ligados ao cadastro em que foram criados.

## Testes
Banco: 12 testes (pares, vínculo sem perda, preenchimento sem sobrescrever, histórico unificado, desfazer, uniões inválidas e em cadeia, empresa legal, permissão e módulo, escrita direta barrada, clínica e responsáveis, acompanhamento que segue, importação) e 25 proteções na auditoria. App: 2 testes de navegador.

## Próximo
Fechamento da Onda 3.
