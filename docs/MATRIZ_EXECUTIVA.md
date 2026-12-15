# Matriz executiva consolidada (2026-12-15)

Fotografia única do estado do Bortys, pedida na ordem de «encerramento das quatro ondas». Não substitui o [painel](PAINEL_DE_PROGRESSO.md) (estados 1–8 por capacidade), a [matriz de fechamento](MATRIZ_FECHAMENTO.md) (pendências e classes) nem o [controle de implantação](CONTROLE_DE_IMPLANTACAO.md) (código × banco × produção): resume-os e aponta onde estão as provas. Nada aqui reabre capacidade validada.

## 0. Nomenclatura (resolve a divergência «quatro ondas»)

As quatro ondas construídas são: **Onda 1** (definições), **Onda 2** (fundação), **Onda 3** (núcleo operacional) e a **trilha do canal do cliente (TCC)**, cujos PRs levam o rótulo histórico «Onda 4/4.1». A **Onda 4 do plano é a de pilotos externos e é a última a executar**; as Ondas 5 e 6 não foram iniciadas como ondas, embora o bloco A (financeiro, compras, cobrança simulada) e partes de campo e anexos já tenham sido antecipados (ver [painel §3](PAINEL_DE_PROGRESSO.md)). Nenhuma decisão de produto muda.

Escala usada: **implementada** (na `main`) · **testada** (CI verde) · **homologada** (fluxo exercido por quem opera, com registro) · **integrada** (na `main`) · **implantada** (no ar na Vercel e com banco compatível). Teste automatizado nunca vale como homologação.

## 1. Quatro ondas construídas: estado real

Medido em 2026-12-15: `main` = `c762217` (CI verde), produção Vercel ainda em `89dcb5f` (**implantada só até o bloco A5**), banco hospedado `bortys-teste` com 71 migrations (esquema idêntico ao da `main` na medição de 12-12).

| Onda | Implementada | Testada | Homologada | Integrada | Implantada | Pendência real indispensável |
|---|---|---|---|---|---|---|
| 1 Definições | sim (modelo, ADR-0008/0009, contratos, ACL de RPCs) | sim | não | sim | n/a (banco) | revisão independente de segurança/LGPD (F1-1); proteção contra senha vazada (plano Pro), política de MFA, limite de login por IP (F1-4a/b/d); O1-4 preço/ICP é decisão sua |
| 2 Fundação | sim (app, acessos, módulos, outbox, PT/EN, cópia/restauração) | sim | não | sim | parcial (até `89dcb5f`) | WAF O2-8 (autorização), backup real do plano, domínio e e-mail (T-5 desligado), alerta de incidente; **isolamento Preview×Produção: PR #114 pronto, depende do #112** |
| 3 Núcleo operacional | sim (carteira, clientes, agenda, OS, estoque, financeiro, bloco A1–A6, adaptativo I-1/I-2/I-3, carteira) | sim | não | sim | **não** (37+ commits à frente do ar) | homologação dos dois nichos por quem opera (F3-13); parecer jurídico (F3-12); lacunas B do F3 (xlsx, devolução ao fornecedor, extrato, lotes) |
| TCC (canal, jurídico, e-mail, suporte, exportação, anexos, campo) | sim | sim | não | sim | parcial | revisão jurídica externa; provedor de e-mail; armazenamento privado e varredura de malware antes de aceitar arquivo |

**Leitura:** construção e testes altos; **homologação 0 e revisão independente 0** (painel: 0 de 42). É esse o gargalo real, não código faltando nas quatro ondas. Defeito demonstrado nas quatro ondas: nenhum aberto.

## 2. Onda 5: escopo e critérios de aceitação

Escopo (ROADMAP fases 4, 5, 6, 21, 22–24, 34): site/portal completo, relacionamento e engajamento, atendimento omnicanal, pagamentos reais, assinaturas e pacotes, comissão e repasse, crescimento e inteligência, relatórios (DRE, margem), Bortys Assistant (IA com autorização, franquias), campo/offline, pacotes verticais (saúde, pet, lavanderia, oficina).

Ordem pela paridade (ROADMAP_ONDAS): (1) receber e faturar; (2) serviço comercial (comissão/repasse, pacotes, lista de espera, sinal, recorrência, avisos); (3) campo e evidência; (4) verticais; API e Assistant em paralelo.

Situação: bloco A feito em nível 2 com simulador; **comissão/repasse, Assistant, mobile/offline e relatórios gerenciais (DRE) estão em nível 0–1**.

Critérios de aceitação (iguais para toda capacidade): fluxo ponta a ponta em navegador por perfil autorizado; permissões e isolamento por empresa testados contra ataque; histórico auditável; estados de erro; PT/EN e tema; migration compatível com a versão no ar; sabotagem cobrindo a regra; documentação sincronizada. Depende de externos: provedor de pagamento e emissor fiscal (credenciais, certificado), provedor de WhatsApp/e-mail, provedor de IA e custo (franquia 100/500/1.700/3.400 já decidida).

## 3. Onda 6: escopo e critérios de aceitação

Escopo (ROADMAP fases 7–9, §11, 25–29, 33, 37): Bortys Connect (conectores, API pública, webhooks de saída), agente local e CDC, low-code governado, marketplace de consumidor, escala Enterprise (isolamento adaptável, células, SLO/FinOps), interoperabilidade com setor público.

Situação: API pública 0, marketplace 0, agente local 0; só webhooks de pagamento de entrada.

Critérios: contratos de eventos e autorização estáveis (hoje existem, Onda 2); conectores com sandbox homologados; dependências de terceiros (certificações, contratos, autorização pública) **registradas à parte e nunca simuladas como concluídas**; observabilidade e SLO por tenant. Tem paralelismo seguro: API pública, agente local/CDC e marketplace não compartilham tabelas.

## 4. Infraestrutura: pendências e autorizações externas

| Item | Estado | Quem / o que falta |
|---|---|---|
| Ruleset da `main` | exige só `resultado`; esperado inclui `resultado-auditoria` e `resultado-etapa-c` | **você** edita no GitHub (o proxy nega a escrita) |
| PR #112 (nivelamento) | CI verde | **sua autorização de merge**, depois da linha acima |
| PR #114 (prévia sem banco) | CI verde (`507a91a`), base `infra-nivelamento` | eu: religar à `main`, CI com os 3 agregadores, deploy de Preview e homologação lá |
| Variáveis do Preview (`SUPABASE_*`) | mantidas | remoção só com autorização específica, após as 5 condições |
| Deploy de produção (`89dcb5f` → `main`) | não feito | autorização por SHA; antes, homologação |
| Etapa C 3A/3B | não executadas | autorização específica |
| WAF 10 req/IP/300 s | desenhado, não aplicado | autorização |
| Integração Supabase↔GitHub aplicando migrations sozinha | origem não comprovada | você desativa/confirma |
| Dependabot, permissões padrão do `GITHUB_TOKEN` | não aplicados | você (proxy nega) |
| Pagos/externos | senha vazada (Pro), backup real, domínio/e-mail, provedores de pagamento/fiscal/IA | decisão e contrato seus |

## 5. Riscos reais que podem comprometer o resultado

1. **Homologação zero:** nada foi exercido por quem opera; o ar está 37+ commits atrás da `main`. Risco de descobrir defeitos de uso só no piloto.
2. **Banco único compartilhado** entre produção e testes externos: toda migration vale na produção; mitigado por compatibilidade expandir→contrair e pela prévia sem banco (#114, ainda não no ar).
3. **Migrations aplicadas por mecanismo não identificado** (hipótese da integração Supabase↔GitHub): pode aplicar algo sem a sua autorização.
4. **Dependência de terceiros** (pagamento, fiscal, WhatsApp, IA, revisão jurídica e de segurança) fora do meu alcance: bloqueia Ondas 5/6 e a Onda 4 independentemente do código.
5. **Concentração de governança** em um ruleset ainda desalinhado: até você ajustá-lo, a `main` não exige as auditorias.
6. **Escopo de 653 itens (314 + 339) sem matriz de aceitação por item:** o risco é recomeçar por entregas pequenas; a mitigação é fechar o plano de execução por trilhas antes de construir (próximo passo, abaixo).

## 6. Execução a partir daqui

Sem esperar autorização: (a) preparar o plano por trilhas das Ondas 5 e 6 com dependências, contratos compartilhados e critérios por capacidade; (b) construir as trilhas independentes de provedor (comissão/repasse, relatórios/DRE, lista de espera/sinal/recorrência, Assistant sobre funções existentes, API pública), em branches separados, em paralelo, sem tocar contratos validados; (c) o #114 segue congelado até o #112. Operações em Production, dados reais, migrations hospedadas e deploys seguem as autorizações vigentes.
