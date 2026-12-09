# Matriz única de fechamento (Programa de Consolidação, Etapa 0)

**Criada em 2026-12-09.** Fonte de verdade para o que falta fechar nas Ondas 1 a 3. Não substitui o [painel](PAINEL_DE_PROGRESSO.md) (estados 1 a 8) nem o [Roadmap](ROADMAP_ONDAS.md) (ordem e gates); aponta para eles e classifica cada pendência uma única vez.

## 1. Estado verificado (2026-12-09)

| Item | Valor | Como foi verificado |
|---|---|---|
| `main` | `89dcb5ff827c3fa8032a382f01fc3820492dfa18` (PR #98) | `git rev-parse origin/main`; CI do commit com 34 checks, nenhum com falha |
| Produção (Vercel `bortys`) | `dpl_3b7qbx4Ydt4FCz7i4ock2bbt27Yp`, READY, SHA igual à `main` | API da Vercel (`list_deployments`); 0 erros de runtime; `/entrar` 200 |
| Supabase hospedado | 62 migrations; versão e nome iguais aos 62 arquivos do repositório | `list_migrations` × `supabase/migrations`; só leitura |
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
| F1-3 | Regressão e ciclo de vida: suspensão, encerramento, revogação, limites de ocupação (verificar cobertura real nos testes) | LACUNA (a confirmar) | Sim | Teste que cobre cada transição ou lacuna registrada |
| F1-4 | Auth: proteção contra senha vazada, política MFA de proprietárias/gestoras, confirmação de cadastro público, limite de login por IP compartilhado | EXT (configuração no painel Supabase e decisão) | Parte: política e testes de aplicação | Configuração aplicada e conferida em leitura |
| F1-5 | Alerta proativo de incidentes e credenciais/worker de e-mail | EXT | Parte: contrato e simulação | Canal e credenciais do responsável |

### Onda 2 (fechamento: Etapa 2)

| ID | Pendência | Classe | Interno? | Critério |
|---|---|---|---|---|
| F2-1 | O2-8 regra WAF de limite de requisições: proposta testada, **não aplicada** | EXT (autorização) | Não | Autorização expressa e verificação em produção |
| F2-2 | Isolamento do Preview × Produção (mesmo Supabase) | EXT (decisão/pago) | Não | Decisão do responsável; hoje mitigado por Preview desligado (`vercel.json`) |
| F2-3 | Backup real do plano contratado (hoje só ensaio em banco descartável) | EXT (plano pago) | Não | Plano com backup e restauração demonstrada |
| F2-4 | Domínio e provedor de e-mail (T-5 desligado) | EXT | Parte | Domínio e credenciais |
| F2-5 | Verificar estado real das configurações de segurança dos serviços (Vercel, Supabase Auth) com evidência | BLOQ (verificar) | Sim, em leitura | Registro da leitura em doc |
| F2-6 | Observabilidade e processamento assíncrono sob falha (retomada de outbox, filas travadas) | LACUNA (a confirmar) | Sim | Testes de retomada e alerta |

### Onda 3 (fechamento: Etapa 3)

| ID | Pendência | Classe | Interno? | Critério |
|---|---|---|---|---|
| F3-1 | Importação `.xlsx` (O3-4/T-8) | LACUNA | Sim | Leitura segura de `.xlsx` com limites, prévia e testes |
| F3-2 | Conciliação de pagamentos × extrato bancário (O3-9) | COMP | Parte (arquivo OFX/CSV sim; integração bancária EXT) | Importar extrato, casar com recebíveis e pagáveis, tratar divergências |
| F3-3 | Histórico do cliente: vendas, serviços, estoque e financeiro em uma linha do tempo coerente | LACUNA (a confirmar) | Sim | Ficha mostra todos os eventos sem duplicidade |
| F3-4 | Ligação venda/serviço → baixa de estoque → custo (consumo por ordem de serviço e venda) | LACUNA | Sim | Ordem concluída baixa estoque e alimenta custo; teste de ponta a ponta |
| F3-5 | Necessidade de compra a partir de agenda e receitas (demanda prevista) | COMP | Sim | `purchase_needs` considera reservas futuras |
| F3-6 | Compras: lotes e validade, fornecedores no nível da empresa, contas recorrentes, evento por pagável | COMP | Sim | Itens do §3 do `MODELO_COMPRAS` |
| F3-7 | NF-e de entrada (importar XML) e envio do pedido ao fornecedor (e-mail/WhatsApp) | COMP / EXT (envio) | XML sim; envio EXT | Importação de XML com conferência; envio depende de provedor |
| F3-8 | A3: provedor de pagamento e emissor fiscal reais, lembretes de cobrança, link de pagamento ao cliente | EXT | Parte: lembretes e link com simulador | Credenciais, certificado e contrato |
| F3-9 | Fluxo de ponta a ponta único em navegador: necessidade → compra → recebimento → estoque → pagável → caixa (hoje coberto por partes) | LACUNA (verificar) | Sim | Teste e2e único percorre o ciclo inteiro |
| F3-10 | O3-11 evolução comercial do perfil público (Turnstile, confirmação, lista de espera, multi-serviço, avaliações, domínio próprio) | COMP / EXT parcial | Parte | Fila em `onda-4/26`; itens com provedor dependem de terceiros |
| F3-11 | Capacidades antecipadas de ondas posteriores: canal do cliente (T-1 a T-7), anexos, campo | POST (já construídas; registrar a situação) | n/a | Mantidas no estado 4; homologação pendente |
| F3-12 | Parecer jurídico: compartilhamento pontual, contato pós-atendimento, exportação | EXT | Não | Parecer do advogado |
| F3-13 | Homologação dos fluxos dos dois nichos por quem opera | EXT | Não | Rodada registrada com dados sintéticos |

## 4. Itens legitimamente posteriores (não tocados neste programa)

Ondas 5 e 6 inteiras (portal e site completos, assinaturas, comissões e repasse, crescimento, Assistant e agentes, integrações, marketplace, escala) e a Onda 4 (pilotos). Relatórios gerenciais/DRE e mobile/offline entram quando a dependência do núcleo da Onda 3 exigir.

## 5. Ordem de execução

1. **Etapa 1 (Onda 1):** F1-3 e F1-4 (parte interna), registro de F1-1, F1-2, F1-5.
2. **Etapa 2 (Onda 2):** F2-5 e F2-6 primeiro (verificação e testes), registro de F2-1 a F2-4.
3. **Etapa 3 (Onda 3):** F3-9 e F3-4 (integração real), depois F3-1, F3-3, F3-2, F3-5/F3-6 e F3-7 (XML), por impacto e dependência.

Cada item só muda de classe com evidência; a coluna «a confirmar» significa que a lacuna foi inferida e será verificada no código e nos testes antes de qualquer implementação.
