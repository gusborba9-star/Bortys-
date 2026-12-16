# Fechamento: da oportunidade à operação efetivada (Trilha 2)

Decisão de 2026-12-15 (21:03). **Fechamento** é o conceito transversal do Bortys: o processo que transforma uma oportunidade comercial em operação efetivada. "Pacto" e "Link de Pacto" não são mais nomenclatura. O link externo inicial é o **Link de Aceite**. Não é decisão de merge, de deploy nem de aplicação de migration no banco hospedado.

## 1. Conceitos separados (não lineares, sem entidade monolítica)

| Conceito | O que é | Onde mora (reuso primeiro) | O que é novo |
|---|---|---|---|
| Proposta | condições comerciais apresentadas | `quotes` + `quote_lines` (congeladas ao sair de rascunho) | `quote_proposals`: retrato imutável e com hash do que foi apresentado, ligado a um modelo de termos |
| Aceite | concordância do cliente | nada | `acceptances` (somente inclusão): quem, quando, qual versão (hash), evidência técnica; por link ou assistido |
| Formalização | registro dos termos e responsabilidades | nada | `closing_terms` (modelos versionados) e `formalizations` (registro do que foi acordado, com hash dos termos) |
| Pagamento | liquidação total ou parcial | `receivables` (`deposit`/`charge`), `receive_receivable` | nada: o Fechamento só lê. Como o sinal só pode ser cobrado depois que o orçamento é aprovado (regra dos recebíveis), a exigência de sinal condiciona a **abertura da ordem**, não a aprovação |
| Efetivação | confirmação da operação | `quotes` aprovado, `work_orders` | `effectuate_closing` e o aceite automático opcional (aprova o orçamento; não abre ordem sozinho) |
| Conclusão | encerra a execução e consolida o resultado | `work_orders` concluída, `work_order_costing` (receita, custo, margem, cobrado, recebido) | `closing_result`: leitura que reúne o que já existe |

Cada etapa é independente. Quais são **exigidas** antes da Efetivação é política da empresa (`closing_policies`): aceite, formalização, sinal pago. Ordem livre: o sinal pode vir antes do aceite, a formalização por papel antes do link, etc. O estado do Fechamento é **derivado** das tabelas de cada etapa (`closing_status`), não guardado: não há como divergir.

## 2. Entidades, estados e eventos

- `closing_terms` (empresa, versão, título, texto, hash; imutável, só desativa). `closing_policies` (uma por empresa).
- `quote_proposals`: `current` → `superseded` | `withdrawn`. Uma vigente por orçamento.
- `acceptance_links`: `active` → `revoked`; vence por data; guarda só o hash do código (o código aparece uma vez).
- `acceptances`: somente inclusão; uma por proposta.
- `formalizations`: somente inclusão; uma por proposta.
- `closing_events`: linha do tempo somente inclusão (proposta emitida, link criado/revogado/aberto, aceite, formalização, efetivação, ordem criada, retirada).

## 3. Permissões e entradas

| Ação | Quem | Regra |
|---|---|---|
| Modelo de termos, política | `quotes.approve` | auditado |
| Emitir/retirar proposta, criar/revogar link | `quotes.write` | só orçamento enviado e vigente |
| Aceite assistido, formalização assistida, efetivar | `quotes.approve` | com motivo quando passa por cima de exigência |
| Ordem de serviço a partir da efetivação | `workorders.write` | usa a regra já validada da ordem |
| Ver o link e aceitar | sem login | só com o código; resposta idêntica para código inexistente, vencido ou revogado; limite de tentativas; o aceite exige o hash do que o cliente viu |

## 4. Integrações e dependências

Módulo `sales` (e `crm`), recurso `sales.acceptance_link` (liga/desliga por empresa, vale em todas as modalidades do Solo e nos demais perfis). Recebíveis, ordem de serviço, estoque e custeio **não foram alterados**. Única mudança em código já validado: `app.enforce_state` aceita a transição `sent → approved` sem usuário somente quando uma função do Fechamento marcou a transação e criou a gravação nomeada daquele orçamento (mesmo mecanismo do A2); sem a marca, o comportamento é idêntico. Coberta pela suíte completa.

## 5. Diferença em relação ao mercado (sem preços)

HoneyBook/Dubsado/Bonsai juntam proposta, contrato e fatura num arquivo único; Jobber e Housecall Pro aprovam orçamento pelo portal; Conta Azul liga venda, cobrança e nota. O Bortys separa as etapas (ordem livre por segmento), prova **qual versão** o cliente aceitou (hash), guarda evidência técnica sem expor dado pessoal (só hashes), não enumera links, e continua até a ordem, a cobrança e a margem sem redigitar.

## 6. Fora desta entrega (registrado)

Assinatura eletrônica qualificada de terceiros e anexo de contrato em papel (dependem de provedor e do módulo de anexos, hoje por cliente); envio do link por e-mail/WhatsApp pelo próprio Bortys (canais externos desligados); cobrança de sinal pelo link (próxima trilha, sobre os recebíveis). As telas do cliente e da equipe entraram na trilha 3 (ver §9).

## 7. Entregue (2026-12-15) e riscos residuais

Implementado e testado em banco descartável: migration `20261215190000_closing`, 14 funções da equipe (termos, política, proposta, link, aceite e formalização assistidos, efetivação, painel, linha do tempo, resultado) e 2 funções sem login (`acceptance_view`, `acceptance_accept`, só para o papel anônimo). Nenhuma tela ainda; nada integrado nem aplicado ao banco hospedado.

- Segurança: código de 244 bits, só o hash guardado; resposta idêntica para código inexistente, vencido, revogado ou proposta retirada; limite por link e global; aceite exige o hash da versão vista; tabelas somente de inclusão; evidência só em hash (ver 8); ordem de trava única (orçamento, depois proposta) provada por teste de concorrência.
- Residual 1: o limite global de requisições sem login (`acceptance:all`) segue o padrão do perfil público; proteção de borda (firewall) é decisão externa.
- Residual 2: o aceite guarda o nome informado e hashes de rede como prova; a base legal e o prazo de retenção do registro de aceite entram na revisão do advogado (não foi alterado o fluxo de direitos do titular).
- Residual 3 (resolvido na trilha 3): quem está logado também abre o Link de Aceite pela chave pública; a página usa um cliente sem sessão e sem cookie (testado).
- Fora de escopo: envio do link por canal externo, sinal pago pelo link, assinatura qualificada, telas.

## 8. Auditoria de segurança do aceite público e do ciclo (2026-12-16)

Cada item abaixo tem teste em `tests/test_closing_security.py` ou `tests/test_closing.py` (banco descartável, PG16 local e PG17 no CI).

| Pergunta | Resposta e prova |
|---|---|
| Geração e entropia do token | Dois `gen_random_uuid()` concatenados: 64 hex, 244 bits aleatórios; formato e unicidade testados em 5 links por proposta. |
| Armazenamento | Só `sha256(token)`; o token não aparece em nenhuma linha das 7 tabelas nem na auditoria; aparece uma única vez, na resposta de `create_acceptance_link`. |
| Expiração e revogação | Vence com o orçamento ou em 1–30 dias (o menor); revogar, retirar ou substituir a proposta, efetivar ou encerrar a unidade fecham o link. Todas as respostas são `unavailable`, idênticas às de código inexistente. |
| Força bruta e enumeração | Espaço de 2^244; limite de 60/min para códigos desconhecidos, 120/min por link e 3000/min global; a trava dos desconhecidos não bloqueia um link verdadeiro (testado). Busca por índice do hash: sem comparação de texto que revele prefixo. |
| Isolamento entre empresas | O token resolve uma única proposta; todas as buscas seguem `tenant_id`; um aceite nunca aparece em outra empresa (teste com duas empresas). |
| Proposta alterada | Termos novos geram outra versão e retiram o link antigo; o aceite exige o hash da versão vista (`changed` se divergir). |
| Replay e concorrência | Chave de idempotência e unicidade por proposta: repetir devolve o aceite original, com outro nome ou outra chave também; 8 aceites simultâneos geram 1; aceite contra reemissão sem impasse; 6 efetivações simultâneas geram 1 OS. |
| Exposição pública mínima | A página devolve o instantâneo da proposta (itens, total, nome do cliente como primeiro nome e inicial) e os hashes; nenhum identificador interno, nenhuma evidência. |
| Privilégios das duas funções públicas | `SECURITY DEFINER`, `search_path` vazio, `EXECUTE` só para `anon`, nunca para `authenticated` nem `PUBLIC`; as 7 tabelas com RLS ligado e sem nenhum privilégio para `anon`, `authenticated` e `PUBLIC`. Teste de catálogo percorre toda função criada pela migration (lida do próprio arquivo). |
| Funções internas | As `app.closing_*` não são executáveis pela API; o fluxo público só consegue gravar pela exceção nomeada (marca da transação + gravação nomeada da linha), usada uma vez, apenas `sent → approved` em orçamentos. |

**Hash de IP e navegador (decisão honesta; a origem do endereço foi refeita na trilha 3, ver §9.3).** O que é guardado serve para correlacionar: o mesmo aparelho e a mesma rede que abriram o link aceitaram. O hash é separado por empresa (não cruza empresas) e nunca é devolvido por função alguma. Ele **não é anonimização**: um IPv4 tem só 2^32 valores e quem lê o banco poderia testá-los todos, então o dado continua sendo tratado como dado pessoal (base legal e prazo de retenção na revisão do advogado). Foi mantido sem segredo no banco, porque um segredo guardado no mesmo banco não protegeria contra quem lê o banco. Correção desta rodada: o IP vem primeiro do cabeçalho da borda (`cf-connecting-ip`), e só depois de `x-forwarded-for`, que o cliente consegue preencher.

**Defeitos encontrados nesta validação e corrigidos:** (1) o teste de evidência passava sem provar nada (os cabeçalhos não chegavam à mesma transação, então os hashes saíam nulos); agora usa a mesma transação e exige os dois hashes. (2) o teste do sinal usava a data UTC do banco, mas a baixa vale no fuso da empresa; depois das 21h em São Paulo falhava. (3) o recurso novo não tinha tradução em inglês (falha no CI da web). (4) o aceite de conta bloqueada saía como erro técnico; agora responde `unavailable`. (5) a contagem de tabelas com guarda de conta mudou de 47 para 52 (as duas tabelas de configuração não levam a guarda).

**Ciclo de ponta a ponta testado:** proposta → aceite → formalização → sinal (com pagamento recusado e depois aceito) → efetivação → OS única → execução → conclusão, com o histórico do aceite idêntico antes e depois e as tabelas de registro sem `update`/`delete`.

## 9. Telas, Link de Aceite e segurança residual (trilha 3, 2026-12-16)

### 9.1 O que a equipe e o cliente passam a ter

- **Orçamento → seção Fechamento:** fases (Proposta, Aceite, Formalização, Pagamento, Efetivação, Conclusão) com "feito / agora / depois / não exigido"; emitir, reemitir (nova versão) e retirar a proposta; gerar o Link de Aceite; links da proposta com estado (ativo, vencido, revogado, usado, encerrado), aberturas, compartilhamento declarado e tentativas em link que já não vale; revogar com motivo; aceite assistido; formalização; efetivação (com motivo quando quem aprova passa por cima de uma exigência); histórico completo.
- **Quadro de Fechamentos** (por empresa e unidade): o que pede ação vem primeiro (pedido de ajuste, aceito aguardando efetivação, link vencido visitado, aberto e parado, validade acabando); regras da empresa e termos versionados na mesma tela.
- **Página do cliente `/aceite/<código>`** (sem login, uma coluna, `noindex`, sem `Referer`): proposta congelada, termos, aceite com nome e ciência, **pedido de ajuste** (recado curto, até 5 por proposta, sem alterar proposta nem aceite) e **comprovante** imprimível (nome, data, referência, versão). Tudo o que não vale (código malformado, inexistente, vencido, revogado, conta bloqueada, empresa suspensa) mostra a mesma página "indisponível".

### 9.2 Três coisas diferentes, nunca misturadas

| Estado | O que significa | Quem afirma |
|---|---|---|
| Link gerado | O código existe e foi mostrado uma única vez à equipe | O banco |
| Link compartilhado | A equipe diz que copiou ou abriu o aplicativo dela (cópia, aparelho, WhatsApp, e-mail, mensagens, QR, outro). Fica no histórico como **declarado**. | A equipe |
| Mensagem enviada pelo Bortys | **Não existe hoje.** Nenhum canal de envio está ligado e nada é simulado; a tela diz isso. | Ninguém (indisponível) |

Copiar e compartilhar **não dependem de provedor externo**: é a área de transferência, o menu do aparelho e links `wa.me`, `mailto:` e `sms:` com um texto sem valor nem dado do cliente. Quando houver canal ligado, o envio entra como um quarto estado, com entrega verificável.

### 9.3 Pendência B1: origem e confiança do endereço de rede

- **Fato da arquitetura:** o navegador do cliente nunca fala com o banco; toda chamada sai do servidor do app (Vercel). O banco, por si, só vê o endereço da Vercel; qualquer cabeçalho de rede que a chamada traga é, para ele, informação de quem chamou.
- **Fato da hospedagem:** a Vercel sobrescreve `x-forwarded-for` e `x-vercel-forwarded-for` na borda; o cliente não consegue forjá-los. Fora da Vercel (desenvolvimento, teste, outra hospedagem), esses cabeçalhos são do cliente.
- **Decisão:** o banco **deixou de ler** `x-forwarded-for`, `cf-connecting-ip` e `user-agent`. O app declara dois cabeçalhos próprios (`x-bortys-client-ip`, `x-bortys-client-ua`), e **só** quando roda na Vercel (`VERCEL=1`) usa o endereço da borda; qualquer `x-bortys-*` que chegue de fora é ignorado. O banco guarda só os resumos, com `source = declared_by_app`.
- **Provas:** teste de banco com `x-forwarded-for`, `cf-connecting-ip` e `user-agent` forjados (ignorados); teste de unidade do app (sem `VERCEL`, nenhum endereço; formato inválido descartado; `x-bortys-*` de fora ignorado); e teste de navegador contra o app compilado, com os quatro cabeçalhos forjados na requisição do cliente: o resumo de endereço fica vazio.
- **Limite honesto:** é indício para correlação e auditoria, **não prova de identidade nem base de autorização**. Quem tem a chave pública do banco e chama a função direto pode declarar os cabeçalhos que quiser, mas só altera o **próprio** registro de aceite. Assinar a declaração do app exigiria um segredo configurado no ambiente (decisão externa, não aplicada).

### 9.4 Pendência B2: proteção global contra abuso e firewall de borda

- Já existe, no banco: limite por link (120/min), por códigos desconhecidos (60/min) e global (3000/min) na leitura; no aceite e no pedido de ajuste, limites equivalentes e menores por link; respostas idênticas; busca por índice do resumo.
- **Risco residual:** o limite global é compartilhado; um atacante que o esgote derruba a leitura para todos os links durante o minuto. Mitigação correta é **por endereço, na borda** (regra de limite no firewall da Vercel para `/aceite/*`). **Não foi aplicada** e fica à espera de autorização específica. O banco não consegue limitar por endereço (só vê a Vercel).

### 9.5 Pendências B3 e B4: dado pessoal e retenção

- **Resumos de endereço e de navegador são potencialmente dado pessoal.** O espaço de IPv4 é pequeno: o resumo **não é anonimização**. Por isso a classificação de `acceptances.evidence` no registro de esquema passou de "confidencial" para "pessoal", o resumo é separado por empresa, nunca é devolvido por função alguma e a página do cliente informa o que é registrado.
- **Revisão jurídica da retenção** (base legal e prazo dos registros de aceite e dos resumos): **pendência externa, que não bloqueia as telas.** Nenhum prazo foi inventado.

### 9.6 Estado

Implementado e testado em banco descartável, na web (unidade) e no navegador contra o app compilado. **Não integrado, não homologado, não implantado.** Migration `20261216100000_closing_screens` ainda não aplicada ao banco hospedado.

## 10. Sinal pelo Link de Aceite (trilha 4)

**O que já existia e foi reaproveitado (nada duplicado):** o sinal é o recebível `kind = deposit` do orçamento (A1); a cobrança é uma tentativa de pagamento (A2, método `link`) numa conta de provedor da unidade; a confirmação, a baixa, a taxa, o reembolso, a conciliação e a idempotência de eventos são do núcleo A2 (caixa de eventos, assinatura conferida pelo adaptador, valor e conta conferidos). O Fechamento só **lê** o pagamento.

**O que a trilha acrescenta:**

| Peça | O que faz |
|---|---|
| `acceptance_deposit(código)` (sem login, leitura) | Mostra ao cliente o saldo do sinal, o estado (`open`, `partial`, `paid`), se há provedor, e o endereço de pagamento **só** quando o provedor já criou a cobrança. Nenhum identificador interno. |
| `acceptance_request_payment(código, chave)` (sem login) | O cliente pede para pagar. O **valor é o saldo do recebível**, nunca um número vindo do cliente. Uma tentativa viva por vez; repetição, duplo clique e outra aba não criam segunda. Limites por link, por código desconhecido e global; resposta uniforme para link que não vale. A chave do cliente não vira a chave da tentativa. |
| `worker_payments_checkout` (só o trabalhador) | Grava o endereço de pagamento (https) com a concessão viva da tentativa. |
| Tela do cliente | Mostra "Pagar o sinal" só com provedor ativo; sem provedor diz que o pagamento online não existe. Diz que voltar do provedor não confirma nada. |
| Tela da equipe | "Cobrar sinal" no orçamento efetivado, pelo `open_receivable` existente (permissão financeira do banco). |

**Regras que não mudam:** o navegador ou o redirecionamento **nunca** é prova de pagamento; só o evento do provedor, processado pelo núcleo A2, baixa o recebível. Valor, moeda, empresa, proposta e recebível são conferidos no banco. O modo `live` continua recusado. **Nenhum provedor, credencial ou taxa foi inventado:** a conta de teste é o simulador (domínio `.invalid`, que não resolve).

**Estados que a tela distingue:** sinal cobrado (recebível aberto) → pedido do cliente (tentativa criada) → cobrança criada no provedor (endereço disponível) → confirmado pelo provedor (recebível pago). Cada um é um fato do banco, não da página.

**Provas:** 14 testes de banco (feliz, parcial, valor errado, falsificação de evento, concorrência de 8, link revogado/vencido, sinal cancelado, vazamento de identificadores, endereço não-https, superfície de funções, isolamento entre empresas, limite por link), teste do trabalhador e da leitura no app, teste no navegador (cobrar sinal, pedir, endereço, recarregar não paga, evento sem assinatura recusado, evento assinado quita) e 11 sabotagens detectadas.

**Pendências externas:** escolha e contratação do provedor real; credenciais; taxas e política de reembolso (decisão comercial); migration `20261216150000_closing_deposit_link` ainda **não aplicada** ao banco hospedado. Estado: **implementado e testado**; não integrado, não homologado, não implantado.

## 11. Resultado do Fechamento nas telas (trilha 5)

A função `closing_result` já existia e esperava uma tela. Agora o orçamento efetivado mostra, para quem tem permissão financeira, o **resultado**: valor do orçamento, cobrado, recebido (com a porcentagem do cobrado), em aberto e, quando o estoque está ligado e há permissão, custo de materiais e margem. Quem não tem a permissão (ou o financeiro desligado) simplesmente não vê o bloco.

- **Verdade do número:** tudo vem do banco (recebíveis do orçamento e da ordem, custeio da ordem); a tela não calcula margem.
- **Parcial é parcial:** com a ordem de serviço em andamento a tela diz "resultado parcial" (o custo pode mudar); só a ordem concluída chama o número de resultado do orçamento.
- **Ciclo fechado:** o sinal pago pelo link (§10) aparece em "recebido" assim que o provedor confirma.
- **Provas:** testes de unidade da leitura e do parcial/concluído, teste no navegador (sinal pago pelo evento do provedor → resultado mostra o recebido e "parcial"), função já coberta por testes de banco de permissão e isolamento. Estado: **implementado e testado**; não integrado, não homologado, não implantado.
