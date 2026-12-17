# Matriz única de fechamento (Programa de Consolidação, Etapa 0)

**Criada em 2026-12-09.** Fonte de verdade para o que falta fechar nas Ondas 1 a 3. Não substitui o [painel](PAINEL_DE_PROGRESSO.md) (estados 1 a 8) nem o [Roadmap](ROADMAP_ONDAS.md) (ordem e gates); aponta para eles e classifica cada pendência uma única vez.

> **Estado atual (2026-12-16):** o estado de `main`, produção, banco hospedado, migrations pendentes e a cadeia de PRs está em [CONTROLE_DE_IMPLANTACAO §0](CONTROLE_DE_IMPLANTACAO.md) (`main` = `c762217`; produção em `89dcb5f`, 51 commits atrás; banco hospedado com 71 migrations, seis posteriores só em branches). Os números e snapshots abaixo são históricos e **não** descrevem o estado atual.

> **Estado atual medido em 2026-12-12:** `main` = `02ec2c4f81e15af38578d000abfdcb93988d11c8` (PR #107; a PR #102, da Etapa 3 adaptativa, foi mergeada em 2026-12-11 às 19:22 UTC, e a PR #106, da carteira, em 2026-12-12 às 03:45 UTC); Supabase hospedado com 71 migrations, última `20261212000000`, esquema idêntico ao da `main` nas 8 categorias da impressão digital; produção (Vercel) ainda em `89dcb5ff827c3fa8032a382f01fc3820492dfa18`, 37 commits atrás da `main`; PR #108 (somente documentação) aberta. Medições e limites em [CONTROLE_DE_IMPLANTACAO](CONTROLE_DE_IMPLANTACAO.md) §6. As linhas do §1 abaixo são o **snapshot histórico de 2026-12-10** e não descrevem o estado de hoje onde divergem desta faixa.

## 1. Estado verificado (snapshot histórico de 2026-12-10)

| Item | Valor | Como foi verificado |
|---|---|---|
| `main` | `26e959888d59828a4cd05be6a688880e5a5f2ee5` (PR #101 integrado); PR #102 Draft na branch `etapa-3-adaptativo` (**em 2026-12-12: PR #102 mergeada em 2026-12-11; `main` em `02ec2c4`**) | API do GitHub; PR #102 ainda sem aprovação/merge; CI final pendente (estado de 2026-12-10) |
| Produção (Vercel `bortys`) | `dpl_3b7qbx4Ydt4FCz7i4ock2bbt27Yp`, READY, SHA `89dcb5ff827c3fa8032a382f01fc3820492dfa18`; produção está atrás da `main` e do PR #101 | API da Vercel; 0 erros de runtime registrados; `/entrar` 200 |
| Supabase hospedado | 66 migrations; última `20261210124417`. As três migrations do PR #101 estão aplicadas. As migrations adaptativas `20261210150000`, `20261210160000` e `20261210170000` não foram aplicadas (**estado de 2026-12-10; em 2026-12-12 estão aplicadas, 71 migrations**, ver [CONTROLE_DE_IMPLANTACAO](CONTROLE_DE_IMPLANTACAO.md) §6) | `list_migrations`; conferência dos três identificadores ausentes |
| Segurança do banco (advisors) | RLS sem policy (INFO, desenho do projeto: acesso só por função); funções `SECURITY DEFINER` executáveis por `authenticated` (WARN, cada uma checa permissão); 1 WARN de `anon` não examinado em detalhe; senha vazada desativada (Auth) | `get_advisors` (segurança); a revisão fina por função está nos testes de ACL e isolamento |
| Performance do banco (advisors) | só índices sem uso (INFO), esperado sem tráfego real | `get_advisors` (performance) |
| Estado máximo de qualquer capacidade | 4 (testada). Nenhuma passou de revisão independente (5), homologação (6) ou liberação (7) | Painel §1 e §2 |

**Contradições de documentação encontradas e corrigidas nesta etapa:** (1) cabeçalho e §2 do painel diziam produção em `78ce76b`, 54 migrations e «fora de produção» para blocos já implantados; (2) blocos A1 a A5 e `MODELO_COMPRAS` diziam «sem deploy de produção» e «migration não aplicada»; (3) `ROADMAP_ONDAS` chamava de A4/A5/A6 itens que viraram outras entregas (A4 = financeiro na ficha e caixa; A5 = compras e contas a pagar); (4) linha O3-11 marcava C1a/C1b/C2 como fora de produção. Pendentes de reconciliação nas etapas seguintes: contagens e tabela de «Progresso documental» do plano (histórico, já rotulado), matriz de 35 capacidades do painel (não inclui A1 a A5) e `MATRIZ_CAPACIDADES`.

## 2. Classes

- **BLOQ** bloqueador de segurança ou operação · **LACUNA** lacuna funcional · **COMP** melhoria competitiva relevante · **OTIM** otimização · **EXT** dependência externa · **POST** legitimamente posterior (Onda 5 ou 6, ou pós-piloto).
- «Interno» = a engenharia pode concluir sem terceiros.

## 3. Pendências por onda

### Onda 1 (fechamento: Etapa 1)

| ID | Pendência | Classe | Interno? | Critério de desbloqueio |
|---|---|---|---|---|
| F1-1 | Revisão independente de segurança/LGPD de O1-1 a O1-3 | EXT | Não | Relatório externo e achados tratados |
| F1-2 | O1-4 ICP/comprador e hipótese de preço | EXT | Não (decisão do responsável com dados) | Documento aprovado; reclassificado como gate pré-piloto |
| F1-3 | Regressão e ciclo de vida (suspensão, encerramento, revogação, ocupação, permissões, isolamento) | **FECHADA (2026-12-09)**: verificação mostrou os 141 testes citados no ADR-0009 existentes; a matriz de transições da unidade já era coberta (`test_unit_functions_follow_the_declared_lifecycle`, contrato×banco); a lacuna real era a matriz de **acesso de pessoas** e de **estado da empresa**, agora coberta por `tests/test_access_lifecycle.py` (25 casos: 12 transições de acesso origem×destino, efeito de cada estado, ocupação de vaga por estado, empresa suspensa/encerrada/em provisionamento e retorno, estado inválido, convite pendente com empresa inativa). Nenhum defeito encontrado; nada reimplementado | LACUNA → fechada | Sim | Evidência: arquivo de teste e suíte de ciclo de vida verde |
| F1-4a | **Proteção contra senha vazada (HaveIBeenPwned): DESATIVADA** no projeto hospedado (advisor `auth_leaked_password_protection`, WARN). Recurso exclusivo do plano Pro; a organização está no plano Free. **Não é item concluído.** Risco: contas aceitam senhas já expostas em vazamentos (credential stuffing). A aplicação só valida tamanho (≤72 bytes) e nunca define nem troca senha (login e convite), então não há ponto interno para controle compensatório; a mitigação parcial é o limite de tentativas do Auth. Não pode ser corrigido internamente | EXT (pago: exige upgrade de plano) | Não | Upgrade autorizado expressamente + ativação no painel; **prova de conclusão:** advisor deixa de reportar `auth_leaked_password_protection` |
| F1-4b | Política de segundo fator para proprietárias/gestoras | EXT (decisão do responsável) | Parte: aplicação e teste da regra após a decisão | Decisão registrada; teste de aplicação |
| F1-4c | Cadastro público do Auth (o endpoint de cadastro do Supabase existe independentemente da interface; a aplicação não tem tela de cadastro). Estado hospedado **não verificado por leitura** nesta sessão (sem ferramenta de leitura da configuração de Auth; testar o cadastro mutaria o banco compartilhado, proibido). Risco limitado: usuário sem vínculo de empresa não lê dado (RLS e funções checam vínculo; `test_isolation`) | EXT (configuração no painel) | Parte: teste de que usuário sem vínculo não acessa nada | Responsável confirma/desativa no painel; conferência por captura ou leitura autorizada |
| F1-4d | Limite de login por IP compartilhado (clínicas/lojas atrás do mesmo IP) | EXT (configuração) + decisão | Não | Valor definido pelo responsável e conferido no painel |
| F1-5 | Alerta proativo de incidentes e credenciais/worker de e-mail | EXT | Parte: contrato e simulação | Canal e credenciais do responsável |

### Onda 2 (fechamento: Etapa 2)

| ID | Pendência | Classe | Interno? | Critério |
|---|---|---|---|---|
| F2-1 | O2-8 regra WAF de limite de requisições: proposta testada, **não aplicada** | EXT (autorização) | Não | Autorização expressa e verificação em produção |
| F2-2 | Isolamento do Preview × Produção (mesmo Supabase) | EXT (decisão/pago) | Não | Decisão do responsável; hoje mitigado por Preview desligado (`vercel.json`) |
| F2-3 | Backup real do plano contratado (hoje só ensaio em banco descartável) | EXT (plano pago) | Não | Plano com backup e restauração demonstrada |
| F2-4 | Domínio e provedor de e-mail (T-5 desligado) | EXT | Parte | Domínio e credenciais |
| F2-5 | Estado real das configurações de segurança dos serviços | **FECHADA como inventário (2026-12-10)** em [INVENTARIO_SEGURANCA_SERVICOS](onda-2/INVENTARIO_SEGURANCA_SERVICOS.md): 18 itens classificados 1–5. Itens de Auth do GoTrue (cadastro público, confirmação, limites de login, política de senha, sessão) ficam **classe 5**: o host do Supabase não é alcançável desta sessão e não há ferramenta de leitura de Auth | BLOQ → inventário feito; verificação de 5 itens pendente | Sim, em leitura | Responsável libera o host `*.supabase.co` para leitura pública de `/auth/v1/settings` ou envia captura do painel; então reclassificar F1-4c e itens 4–7, 9 |
| F2-6 | Observabilidade e processamento assíncrono sob falha | **FECHADA (2026-12-10)** conforme [DIAGNOSTICO_FILAS](onda-2/DIAGNOSTICO_FILAS.md): o mecanismo já cobria transação, lease, concorrência, morte, reprocesso, ordem e saúde; lacunas reais corrigidas: jitter no backoff do outbox (migration `20261210001226`, aplicada e conferida) e **duplicidade de e-mail** por falta de chave de idempotência (corrigida, 3 testes). Pagamentos: contrato de `reference` documentado e testado. Alerta ativo continua EXT (F1-5) | LACUNA → fechada | Sim | Evidência: testes novos verdes (pytest outbox 100 casos, vitest 525) |

### Onda 3 (fechamento: Etapa 3)

| ID | Pendência | Classe | Interno? | Critério |
|---|---|---|---|---|
| F3-1 | Importação `.xlsx` (O3-4/T-8) | LACUNA | Sim | Leitura segura de `.xlsx` com limites, prévia e testes |
| F3-2 | Conciliação de pagamentos × extrato bancário (O3-9) | COMP | Parte (arquivo OFX/CSV sim; integração bancária EXT) | Importar extrato, casar com recebíveis e pagáveis, tratar divergências |
| F3-3 | Histórico do cliente: vendas, serviços, estoque e financeiro em uma linha do tempo coerente | LACUNA (a confirmar) | Sim | Ficha mostra todos os eventos sem duplicidade |
| F3-4 | Ligação venda/serviço → baixa de estoque → custo (consumo por ordem de serviço e venda) | **IMPLEMENTADA, TESTADA E APLICADA AO SUPABASE (2026-12-10, Etapa 3); app não implantado nem homologado** | Sim | Receita de serviço, materiais por ordem, custo congelado, margem parcial, devolução; 37 testes de banco (`test_work_order_materials`: concorrência, idempotência vinculada ao payload, permissão por etapa, isolamento, 4 segmentos), 31 de tela (`materials.test.ts`) e e2e `test_zz_materials`; m:20261210122536; ver [19](onda-3/19-materiais-custo-e-margem.md). Fica B: mão de obra na margem, baixa automática opcional, venda de balcão sem ordem |
| F3-5 | Necessidade de compra a partir de agenda e receitas (demanda prevista) | COMP | Sim | `purchase_needs` considera reservas futuras |
| F3-6 | Compras: lotes e validade, fornecedores no nível da empresa, contas recorrentes, evento por pagável | COMP | Sim | Itens do §3 do `MODELO_COMPRAS` |
| F3-7 | NF-e de entrada (importar XML) e envio do pedido ao fornecedor (e-mail/WhatsApp) | COMP / EXT (envio) | XML sim; envio EXT | Importação de XML com conferência; envio depende de provedor |
| F3-8 | A3: provedor de pagamento e emissor fiscal reais, lembretes de cobrança, link de pagamento ao cliente | EXT | Parte: lembretes e link com simulador | Credenciais, certificado e contrato |
| F3-9 | Fluxo de ponta a ponta único em navegador: necessidade → compra → recebimento → estoque → pagável → caixa | **JÁ COBERTA (verificada em 2026-12-10)**: `web/e2e/test_zz_purchasing.py` percorre necessidade, cotação, adjudicação, recebimento parcial e total (com recusa acima do saldo), estoque, conta a pagar, pagamento parcial e caixa em uma só execução. Exceções de banco em `test_purchasing_exceptions` (recebimento divergente, falha no meio, repetição simultânea, fornecedor substituto, pagamento parcial/estorno, cobrança concorrente, permissão por etapa) | Sim | Nenhuma além de F3-14 |
| F3-10 | O3-11 evolução comercial do perfil público (Turnstile, confirmação, lista de espera, multi-serviço, avaliações, domínio próprio) | COMP / EXT parcial | Parte | Fila em `onda-4/26`; itens com provedor dependem de terceiros |
| F3-11 | Capacidades antecipadas de ondas posteriores: canal do cliente (T-1 a T-7), anexos, campo | POST (já construídas; registrar a situação) | n/a | Mantidas no estado 4; homologação pendente |
| F3-12 | Parecer jurídico: compartilhamento pontual, contato pós-atendimento, exportação | EXT | Não | Parecer do advogado |
| F3-13 | Homologação dos fluxos dos dois nichos por quem opera | EXT | Não | Rodada registrada com dados sintéticos |
| F3-14 | **Devolução ao fornecedor** (estoque sai, crédito/abatimento na conta a pagar) | **LACUNA B (aberta, 2026-12-10)** | Sim | Hoje o erro de recebimento se corrige com ajuste de estoque e cancelamento/estorno da conta; **não há** registro de devolução com crédito. Escopo proposto: devolução por item do recebimento (limite = recebido − devolvido), saída de estoque, abatimento das contas abertas mais distantes e saldo de crédito quando já pagas; teste de concorrência e integridade |
| F3-15 | Núcleo adaptativo além do consumo de material (campos, presets, automação por evento) | **ATUAL (2026-12-12): INTEGRADO NA `main`** pela PR #102, mergeada em 2026-12-11 às 19:22 UTC; migrations aplicadas no hospedado (ver F3-16); aplicação não implantada na Vercel; não homologado | Sim | I-1, I-2 e I-3 em [20](onda-3/20-nucleo-adaptativo-diagnostico-e-evolucao.md). **Histórico (2026-12-10, superado):** estava na branch `etapa-3-adaptativo`, PR #102 Draft, CI/merge pendentes (B), e só passaria ao estado 3 no painel após o merge. Critério: dois segmentos sem alterar código; F3: registro declarativo implementado (`catalog_item` como terceira entidade), especializações de segmento NÃO construídas — ver [21](onda-3/21-universalidade-e-segmentos-novos.md) e [22](onda-3/22-matriz-competitiva-f3.md) |
| F3-16 | Aplicação ao banco hospedado das migrations da Etapa 3 | **ATUAL (2026-12-12): APLICADAS.** As seis migrations da Etapa 3 (`20261210122523`, `20261210122536`, `20261210124417`, `20261210150000`, `20261210160000`, `20261210170000`) constam no banco hospedado, que tem 71 migrations; origem e autoria da aplicação das três últimas não identificadas | Não | Medido em 2026-12-12 ([controle](CONTROLE_DE_IMPLANTACAO.md) §6): registro das três últimas sem `created_by` e com versão igual à do arquivo. **Histórico (2026-12-10, superado):** estado PARCIAL; apenas as três migrations da PR #101 estavam no banco, e `150000`, `160000` e `170000` estavam ausentes; a regra então vigente era não aplicá-las antes de CI verde e homologação em banco descartável |

## 4. Itens legitimamente posteriores (não tocados neste programa)

Ondas 5 e 6 inteiras (portal e site completos, assinaturas, comissões e repasse, crescimento, Assistant e agentes, integrações, marketplace, escala) e a Onda 4 (pilotos). Relatórios gerenciais/DRE e mobile/offline entram quando a dependência do núcleo da Onda 3 exigir.

## 5. Ordem de execução

1. **Etapa 1 (Onda 1):** F1-3 e F1-4 (parte interna), registro de F1-1, F1-2, F1-5.
2. **Etapa 2 (Onda 2):** F2-5 e F2-6 primeiro (verificação e testes), registro de F2-1 a F2-4.
3. **Etapa 3 (Onda 3):** F3-9 e F3-4 (integração real), depois fechar I-1 → I-2 → I-3 (núcleo adaptativo), e seguir F3-1, F3-3, F3-2, F3-5/F3-6 e F3-7 (XML), por impacto e dependência.

Cada item só muda de classe com evidência; a coluna «a confirmar» significa que a lacuna foi inferida e será verificada no código e nos testes antes de qualquer implementação.

## 6. Registro único: capacidade ↔ entrega ↔ pendência ↔ critério de encerramento

**Dono de cada número (nenhum outro documento repete o valor, só aponta):** estado 1–8, evidências e contagens → [PAINEL_DE_PROGRESSO](PAINEL_DE_PROGRESSO.md) §4 (41 capacidades; máximo atingido: estado 4); notas de maturidade % → [MATRIZ_CAPACIDADES](MATRIZ_CAPACIDADES.md); pendências, classes e critérios → este documento; ordem e gates → [ROADMAP_ONDAS](ROADMAP_ONDAS.md); escopo e direção → [BLUEPRINT](BLUEPRINT.md) e [ROADMAP](ROADMAP.md) (os banners de progresso desses dois são **históricos**).

| Onda | Capacidades (IDs do painel) | Estado real | Pendências abertas | Encerra quando |
|---|---|---|---|---|
| 1 | O1-1, O1-2, O1-3 | 4 testada, em produção (sem uso externo) | F1-3 (interna), F1-1 (EXT) | F1-3 coberta ou lacuna registrada; F1-1 é externa e não bloqueia o fechamento técnico |
| 1 | O1-4 | 1 (gate pré-piloto) | F1-2 (EXT) | Fora do fechamento técnico |
| 1/2 | Auth: O2-1, O2-3 | 4 | F1-4a (desativada, Pro), F1-4b, F1-4c, F1-4d | Cada item com a própria prova; **F1-4a não está concluída** |
| 2 | O2-2, O2-5, O2-7 | 4 | F2-2, F2-3, F2-5, F2-6 | F2-5/F2-6 internos fechados; demais registrados como EXT |
| 2 | O2-8 | 2 (não aplicada) | F2-1 | Autorização + verificação em produção |
| 2 | O2-4, O2-6 | 4 | F2-4 (parcial) | Homologação (EXT) |
| 3 | O3-1 a O3-3, O3-5 a O3-7, O3-10 | 4 | F3-3, F3-12, F3-13 | F3-3 interno; demais EXT |
| 3 | O3-4 | 4 | F3-1 | Leitura `.xlsx` |
| 3 | O3-8, O3-9 | 4 | F3-4, F3-9, F3-2, F3-5 | Ciclo ponta a ponta e consumo→estoque→custo |
| 3 | O3-11 | 4 (base) | F3-10 | Fila de `onda-4/26` |
| 3 | A1, A1b, A2, A3, A4 | 4 (simulador, sem integração real) | F3-8 (EXT), F3-2 | Integração real é externa |
| 3 | A5 | 4 | F3-4, F3-5, F3-6, F3-7, F3-9 | Itens internos fechados |
| (antecipadas) | T-1 a T-12 | 3–4 (T-5 desligado) | F3-11, F2-4, F3-12 | Mantidas; homologação EXT |

## 7. Diferenciação competitiva (controle permanente)

O registro objetivo, com a separação fato / declarado / relato / inferência / hipótese e as cinco dimensões, está em [DIFERENCIACAO_COMPETITIVA](DIFERENCIACAO_COMPETITIVA.md). Hoje: **nenhuma superioridade está comprovada** (nenhum concorrente testado em uso); o Assistant não foi iniciado; integração e interoperabilidade são mínimas. Item de fechamento: **F-DIF-1** (classe COMP, interna, contínua): cada etapa atualiza o registro com a evidência nova; critério: nenhuma afirmação de superioridade sem comparação equivalente.
