# 4.1 — Trilha de direitos por empresa (T-10)

Trilha do canal do cliente (rótulo histórico «Onda 4.1»; ver [painel, seção 3](../PAINEL_DE_PROGRESSO.md)). Estado: **implementada e testada** (estado 4); sem homologação.

## O que o mercado entrega e o que o Bortys entrega
- **Mercado:** funções avulsas são liberadas por plano ou por conversa com o suporte, e o bloqueio costuma ficar só na tela: quem chama a API continua usando; quando se retira o direito, o dado some ou fica ilegível.
- **Bortys:** o direito é conferido **no banco** (gatilho), por empresa, com exceção para ligar ou desligar, validade opcional, motivo obrigatório e auditoria. Retirar o direito **só impede registro novo**: o que já existe continua guardado, legível e exportável.

## Como funciona
- Catálogo `features` (chave `modulo.recurso`, módulo, nome, descrição, padrão ligado/desligado) e exceções `tenant_features` (empresa, recurso, ligado/desligado, validade, motivo). Hoje: `channel.checkin`, `channel.sentinel`, `scheduling.reminders`.
- Regra `app.feature_effective(empresa, recurso)`: o módulo do recurso precisa estar valendo **e** vale a exceção vigente da empresa (vencida volta ao padrão) ou, sem exceção, o padrão do recurso.
- Bloqueio (só inserção nova): `channel_checkins` e `sentinel_decisions` recusam com `0A000`; `email_queue` simplesmente **não gera** o lembrete de agendamento (o lote nunca cai). Leitura, resposta a check-in já enviado e sinais da Sentinela seguem funcionando.
- Fora do degrau (nunca bloqueados): direitos do titular (pedido, exportação, revogação), aviso de urgência e prazo básico da fila; teste prova que os três gatilhos são os únicos.
- Empresa: `tenant_features_status` (qualquer pessoa ativa vê o que está incluído, de onde vem — módulo, empresa ou padrão — e até quando). Tela «Módulos» ganhou a seção «Recursos»; ações recusadas mostram «Este recurso não está incluído para a sua empresa».
- Bortys: `platform_tenant_features` (suporte lê), `platform_set_tenant_feature` (proprietária e operadora, motivo, 2.º fator, validade futura de até 5 anos; vazio remove a exceção), `platform_features` e `platform_set_feature_default` (só a proprietária). Telas: «Recursos avulsos» na conta da empresa e no catálogo de módulos. Tradução em inglês.
- A cópia da empresa leva as exceções (`tenant_features`); o catálogo não tem dono por empresa.

## Banco e arquivos
Migration `20261206170000_company_features.sql`; registro de esquemas (versão 7: entidades `feature`, `tenant_feature`, três relações, três consumidores); `db/down.sql`; stub do e2e; listas de RPC e de exportação dos testes de guarda.

## Evidências
- Banco: `tests/test_company_features.py` (13 testes). Mutações: 27 novas (YM35) mais 3 de exportação reapontadas; verificação de sabotagens vivas: 1324/1324.
- App: `web/tests/modules.test.ts` (leitura da exceção e do padrão), e2e em `web/e2e/test_team_panels.py` (3 casos).

## Limites
- Só três recursos no catálogo; novos entram com migration (recurso + gatilho) e teste.
- Preço, plano e política comercial por recurso ficam fora deste repositório (decisão comercial).
- Sem homologação por quem opera.
