# Limite de envios por pessoa, dentro do banco

Migração `20261204000029_rate_guard.sql`. Independe da hospedagem: o limite não depende de plano nem de configuração externa.

## Por quê
Já existiam tetos por recurso (cinco vínculos ativos por cliente, cinco check-ins por dia, vinte compartilhamentos ativos, planos e tarefas abertas), mas nenhum teto por tempo: uma conta autenticada podia criar e cancelar sem parar. O login é limitado pelo serviço de autenticação (o sistema trata a resposta 429), e todas as demais telas exigem pessoa autenticada.

## Como funciona
- Contador por pessoa (identidade autenticada, não IP), por tabela, em janelas fixas de um minuto, na tabela `app.rate_hits`, sem acesso do cliente.
- Gatilho depois da inserção (um gatilho antes rodaria também para a linha descartada por `on conflict`), nas tabelas: mensagens do paciente (30/min), respostas da empresa (60), compartilhamentos (30), vínculos (60), check-ins (30), pedidos de vínculo (20) e encerramentos (20).
- Excesso recusa a operação inteira com o código dos demais tetos (53400), sem deixar resíduo.
- Escritas sem pessoa autenticada (administração, rotinas do servidor) não contam. Janelas com mais de uma hora da própria pessoa são apagadas na escrita seguinte.
- Os números são tetos de abuso, não de uso normal; ajustar é trocar o argumento do gatilho.

## Fora do alcance
Limite por IP para tráfego não autenticado (por exemplo, inundação de páginas) é função da camada de borda da hospedagem; no plano atual da Vercel fica como regra de registro (Log) até haver plano que permita limitar.

## Teste
Teste de banco do limite (21ª criação recusada, outra pessoa não afetada, janela seguinte aceita, limpeza, tabela fechada ao cliente, escrita administrativa não conta) e auditoria com 6 mutações (YM20).
