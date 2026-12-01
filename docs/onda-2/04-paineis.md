# Etapa 6 — Painéis e ativação de módulos

- **Data:** 2026-12-01
- **Pronto quando:** um módulo de exemplo ativa e desativa sem vazamento nem perda.
- **Situação:** concluída em 2026-12-01: CI aprovada, merge (PR #20) e migração `20261201000006` conferida no banco do projeto. Nenhum módulo liberado a empresa alguma e nenhuma publicação com usuário real.
- **Autoridade:** Blueprint §44 (dois painéis, dois domínios de autorização).

## Definição

| Pergunta | Resposta |
|---|---|
| Como | as regras ficam no banco, em funções que autorizam antes de agir; as telas só leem o resultado e enviam o pedido. Nenhuma regra é refeita no app |
| Onde | painel da empresa em `/empresas/<conta>/modulos`; painel da Bortys em `/plataforma` |
| Quando | antes de existir o primeiro módulo de negócio: todo módulo futuro nasce com a ativação pronta |
| Quem | na empresa, quem tem `modules.manage`; na Bortys, proprietário, operador e suporte, sempre com segundo fator |

## Telas

| Endereço | Quem | O que faz |
|---|---|---|
| `/empresas/<conta>/modulos` | quem administra os módulos da conta | vê o que a Bortys oferece àquela conta, a situação de cada um, liga e desliga (desligar pede um segundo toque) |
| `/plataforma` | equipe da Bortys | busca e lista contas (nome, identificador, situação, contagem de pessoas e unidades; sem CNPJ e sem pessoas) |
| `/plataforma/modulos` | equipe consulta; só o proprietário muda | etapa do módulo (uma por vez), oferta (ninguém, pilotos, quem tem direito) e suspensão de emergência |
| `/plataforma/empresas/<conta>` | suporte consulta; proprietário e operador mudam | direito de uso, inclusão no piloto e ativação pela empresa |

## Regras

1. **Uma só regra diz se o módulo está valendo** (`app.module_effective`): oferecido, sem suspensão, com direito vigente e ligado pela empresa, e o mesmo para tudo de que ele depende.
2. **Situação mostrada, nesta ordem:** não oferecido, suspenso, sem direito, desligado, parado por dependência, ativo.
3. **A empresa só vê o que lhe é oferecido** (ou que ainda está ligado). Um módulo não oferecido responde como um que não existe, e nomes de dependências só aparecem se o próprio módulo aparece (Blueprint: não anunciar capacidade indisponível).
4. **Dois domínios separados:** o painel da empresa usa `tenant_module_status` e `set_tenant_module`; o da Bortys usa funções `platform_*`. Ser da equipe não dá acesso ao painel de uma empresa, e o contrário também não.
5. **Toda ação da Bortys exige papel, segundo fator e motivo**, que fica na trilha de auditoria.
6. **Tela antiga não manda:** mudar etapa ou oferta informa o que a pessoa estava vendo; se mudou, nada acontece.
7. **Liberação não pula etapa** e a suspensão não é desfeita por mudar a oferta.
8. **Nada se apaga:** desligar, suspender ou encerrar o direito para novas inclusões; registros e escolhas ficam guardados.
9. O motivo é escrito por pessoa e vai para a auditoria: não deve conter dado pessoal além do necessário.

## Mudança no banco

Migração `20261201000006`: quatro funções da plataforma foram recriadas para exigir motivo e o estado visto; novas funções de leitura e de ativação pela equipe. Nenhum dado é alterado. A equipe da Bortys passa a ver o catálogo inteiro só depois do segundo fator.

## Ataques cobertos por teste

| Tentativa | Resultado |
|---|---|
| Empresa ligar módulo não liberado, não oferecido, sem direito, suspenso ou sem a dependência | recusado |
| Empresa descobrir módulo escondido pelo nome, pela dependência ou pela mensagem de erro | não descobre |
| Mexer nos módulos de outra empresa, inclusive repetindo o envio guardado | nada muda |
| Membro sem poder, suspenso ou de fora | não vê o painel nem altera |
| Quem não é da equipe abrir `/plataforma` | a página não existe |
| Equipe sem segundo fator | é levada à confirmação; o banco recusa a chamada direta |
| Quem saiu da equipe com a sessão ainda aberta | perde o painel no pedido seguinte |
| Suporte alterar; operador mudar o catálogo | recusado na tela e no banco |
| Repetir envio da equipe sem sessão, como dono de empresa, sem segundo fator, com papel menor, por outro caminho ou de outro site | nada muda |
| Ação sem motivo ou com motivo curto | recusada |
| Formulário aberto antes de outra pessoa mudar o módulo | recusado |
| Nome de módulo com marcação | aparece como texto |
| Mudanças ao mesmo tempo (desligar a base e ligar o dependente; empresa e equipe; duas pessoas na mesma tela) | uma de cada vez; nunca fica dependente ligado sem a base, e a segunda tela antiga é recusada |

## Falha encontrada no ambiente de teste

O servidor do app, nos testes de navegador, escrevia a saída num cano que ninguém lia; com mais ataques registrados, o cano enchia e o servidor parava. A saída passou a ir para um arquivo.

## Limites conhecidos

- **Nenhum módulo de negócio existe ainda.** O catálogo do projeto tem todos como "desenhado": nenhuma empresa vê módulo algum. A prova usa módulos sintéticos criados pelos testes.
- A trilha das mudanças no catálogo é gravada, mas ainda não há tela nem função para a equipe consultá-la.
- A etapa e a oferta registram quem mudou e por quê; **não há aprovação em dupla** (Blueprint §44.6) enquanto houver uma só pessoa na equipe.
- O painel não cria nem suspende conta, não muda limites e não trata bloqueios: seguem pelas funções do banco.
- O segundo fator vale pela sessão inteira; não há prazo máximo para reconfirmar.
- O último dia de um direito é contado no horário de Brasília.
- A regra de firewall prevista para o login deve cobrir também `/seguranca` e `/plataforma`.

## Provas

Local, em 2026-12-01 (PostgreSQL 16; servidor de autenticação substituto):

| Verificação | Resultado |
|---|---|
| Banco | 867 testes aprovados |
| Proteções novas do banco retiradas | 58 de 58 detectadas |
| App | tipos, lint, compilação e 143 testes unitários |
| Navegador contra o app compilado | 133 aprovados e 4 pulados (só valem no Supabase real) |
| Proteções do app retiradas | 83 de 83 detectadas |
| Contratos e migrações | travas sem problema |

CI do PR #20 (commit `48ad58a`; execuções [`auditoria`](https://github.com/gusborba9-star/Bortys-/actions/runs/46710578581) e [`app`](https://github.com/gusborba9-star/Bortys-/actions/runs/46710578525)):

| Verificação | Resultado |
|---|---|
| Banco no PostgreSQL 17 | 867 testes aprovados |
| Auditoria completa das proteções do banco | 518 de 518 detectadas |
| App | tipos, lint, 143 testes, compilação, assinaturas e vulnerabilidades dos pacotes |
| Navegador | 133 aprovados e 4 pulados; 83 de 83 proteções do app detectadas |
| Supabase descartável real, com login e segundo fator de verdade | 129 aprovados e 8 pulados |
| Gitleaks no histórico | sem vazamento |

As duas automações voltaram a passar na `main` depois do merge (commit `db3aa7b`; [`auditoria`](https://github.com/gusborba9-star/Bortys-/actions/runs/46714643020) e [`app`](https://github.com/gusborba9-star/Bortys-/actions/runs/46714643295)).

No banco do projeto: [conferência da sexta migração](../onda-1/09-validacao-supabase.md).
