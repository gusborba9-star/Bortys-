# BORTYS — Paridade competitiva (diretriz permanente, matriz e registro de lacunas)

**Versão:** 1.0 · **Data:** 2026-12-08 · **Autoridade:** princípio permanente do produto (vincula Blueprint, Roadmap, ROADMAP_ONDAS, painel e critérios de aceitação).
**Natureza:** avaliação crítica. Este documento **não** afirma superioridade; afirma o que as evidências sustentam e lista o que falta.

## 1. Diretriz (vinculante)

1. **Paridade é requisito mínimo.** O Bortys não chega ao mercado, em um segmento, com operação inferior à das alternativas consolidadas nas atividades essenciais desse segmento.
2. **Profundidade, não nome de módulo.** «Tem agenda» não é paridade. Compara-se o fluxo completo (regras, exceções, automações, relatórios, permissões, resultado operacional).
3. **Um só Core adaptativo.** A especialização vertical entra como configuração/pacote sobre o Core (entidades, estados, modelos, regras), nunca como produto ou banco paralelo.
4. **Superioridade se demonstra** (menos sistemas, menos redigitação, menos processo manual, melhor integração, mais controle e rastreabilidade, IA que executa operação autorizada, menor custo total quando comprovável). Hoje **nenhuma superioridade está comprovada contra concorrente em fluxo completo** (ver §4).
5. **Lacuna gera ação.** Toda lacuna recebe classe (implementar, integrar, melhorar, futura, exclusão justificada) no registro do §7. Ausência que impede a operação fundamental de um segmento que se pretende atender é **bloqueador** de entrada nesse segmento.
6. **Critério de aceitação.** Um segmento só é «comercialmente competitivo» quando seus fluxos essenciais (§5) estiverem **implementados, testados e integrados** com profundidade equivalente ou superior, com evidência. Estados usados: *implementado e testado · implementado parcialmente · especificado, não implementado · planejado · ausente*. Paridade/superioridade nunca é marcada a partir de documentação ou plano.
7. **Sem desvio da sequência técnica.** Esta diretriz reordena prioridades dentro das ondas; não força redesenho arquitetural nem aumenta indiscriminadamente as seis ondas.

## 1A. Superioridade, otimização e diferenciação (diretriz permanente, 2026-12-09)

Complementa o §1: paridade é o piso; o Bortys deve oferecer **vantagem operacional perceptível, mensurável e relevante**, não só funcionalidade correta e comum. Identificar as oportunidades é responsabilidade de quem constrói, sem esperar o proprietário.

1. **Antes de implementar cada capacidade:** investigar como os concorrentes resolvem; padrões indispensáveis; reclamações, limitações, retrabalho e processos manuais; como aperfeiçoar; oportunidades de automação, inteligência, integração e simplificação; projetar a melhor solução dentro da arquitetura e do custo justificável.
2. **Quatro dimensões por funcionalidade:** (1) paridade competitiva; (2) excelência operacional (menos etapas, cliques, erros, retrabalho, controles paralelos); (3) inteligência e automação (dados, regras, previsões, agentes que antecipam problemas e executam operações autorizadas); (4) integração e diferenciação pelo núcleo compartilhado.
3. **Diferencial funciona de verdade.** Não basta anunciar IA, automação ou integração. Direções de investigação (não lista obrigatória): CRM que aponta oportunidades e riscos; financeiro que antecipa caixa e inadimplência; estoque que antecipa reposição; agenda que considera recursos e regras; gestão com recomendações acionáveis; Assistant que executa operações autorizadas entre módulos; integrações sem lançamento duplicado; especialização vertical real; experiência adaptada a porte e função.
4. **Efeitos além do módulo.** Venda → estoque, financeiro, comissões, relacionamento, indicadores. Serviço → agenda, equipe, materiais, custos, ordem de serviço, recebíveis, histórico do cliente. Evitar duplicidade e redigitação.
5. **Adaptabilidade sem superficialidade.** Especialização = regras, fluxos, entidades, indicadores, automações, experiência e permissões contextuais, sobre um só núcleo horizontal.
6. **Experiência do usuário:** número de etapas, localização das funções, clareza, menos preenchimento repetido, ações em lote, atalhos contextuais, mobile, acessibilidade, desempenho, consistência.
7. **Justificativa e evidência.** Cada melhoria relevante registra: problema, vantagem ao cliente, comparação com alternativas, impacto esperado, custo e complexidade, reutilização entre segmentos e como será validada. Sem complexidade só para parecer inovador; prioridade para o que reduz trabalho, evita perda, melhora decisão ou gera resultado econômico.
8. **Completude primeiro.** Funcionalidade básica incompleta não fica competitiva com IA: entregar operação confiável e completa e incorporar, na mesma entrega, os diferenciais essenciais viáveis; não adiar diferencial essencial indefinidamente.
9. **Proatividade com limites.** Adotar a solução claramente superior quando respeita arquitetura, segurança, decisões fundamentais e autorizações; autonomia não é expansão indiscriminada de escopo.

Resultado esperado: cada capacidade completa, confiável, fácil de usar, integrada, adaptável, competitiva e otimizada. O registro de diferenciais vive em [DIFERENCIAIS.md](DIFERENCIAIS.md). Esta diretriz não declara superioridade: ela segue sujeita à regra do §1.4 (evidência).

## 2. Método e qualidade da evidência

- Pesquisa de 2026-12-08 sobre ~40 produtos (evidência bruta em [`pesquisa-competitiva/`](pesquisa-competitiva/)), somada à auditoria de 2026-11-28 ([COMPETITIVE_AUDIT.md](COMPETITIVE_AUDIT.md)) e à de agendamento (C2, `onda-4/26`).
- Marcadores: **FATO** (fonte oficial do fornecedor), **FATO-T** (terceiro/comparador, muitas vezes concorrente: viés), **RELATO** (usuário), **INFERÊNCIA**, **NÃO VERIFICADO**.
- **Limites que reduzem a confiança (não esconder):**
  - Reclame Aqui bloqueou todas as páginas: só títulos vistos; nenhuma nota ou índice de resolução. G2 e Reddit sem resultado utilizável; lojas de app quase não consultadas.
  - Sem acesso oficial: Doctoralia Pro, Feegow (preços), SimplesVet, Nuvem Vet, TOTVS, Odoo (preços), Auvo (site). Ninsaúde só institucional.
  - Amostras do Capterra minúsculas (0–22 avaliações; Omie 4, Tiny 5), exceto Bling (102), ServiceTitan (359), CleanCloud (217).
  - **Profundidade da agenda** (salas, lista de espera, sinal, retorno, recorrência) **não foi confirmada em fonte oficial** para nenhum concorrente de saúde/vet; exige trial/demo (pendência registrada, §8).
  - Lavanderia: pouco material público no Brasil; produtos citados em conversas anteriores (Lavasoft, Lavanderia Fácil, Smart Cleaners) **não foram confirmados como reais**.
  - Estoque errado e planilhas paralelas **não** puderam ser comprovados como padrão de reclamação.
- **Padrões recorrentes com evidência de mais de uma fonte** (única conclusão geral permitida): (a) custo cresce por fora do plano (add-ons, por usuário/profissional, certificado, implantação, armazenamento, suporte premium); (b) função essencial travada em plano acima (comissão/repasse, TISS, NFS-e, DRE, conciliação, multi-CNPJ, pátio); (c) suporte difícil de alcançar; (d) app móvel/offline e sincronização instáveis (Auvo, ServiceTitan, CleanCloud, iClinic); (e) integração entre sistemas exige vigilância (Bling↔marketplaces, Omie↔CRM, CleanCloud↔contabilidade); (f) migração/implantação demorada.

## 3. Estado real do Bortys (verificado no repositório em 2026-12-08)

Implementado **e testado em CI** (sem homologação, sem produto liberado): multiempresa/unidade/limites e ciclo de vida; RLS e auditoria de leituras sensíveis; equipe, papéis, convites e 2º fator; carteira de clientes, ficha única, linha do tempo, importação com prévia/desfazer, união de duplicados, compartilhamento, transferência; canal do cliente em duas vias com prazo/sentinela; catálogo, agenda com árbitro de banco contra dupla reserva, orçamento→ordem de serviço; estoque e financeiro **operacionais** (lançamentos, referência de pagamento); atendimento em campo (visita, check-in, desfecho, retorno); anexos (**só metadados**); acompanhamento pós-atendimento; perfil público + contato protegido + conversão em cliente/orçamento (C1) + reserva com disponibilidade real (C2); retenção/LGPD, pedidos de titulares, exportação ao fim do contrato, acesso do suporte.

**Ausente no esquema** (nenhuma tabela/função): fiscal (NFS-e/NF-e/NFC-e), cobrança Pix/boleto/cartão e conciliação bancária, comissões/repasse, pacotes/assinaturas/fidelidade/cupons, lista de espera, sinal/política de cancelamento, recorrência, compras/fornecedores, variações/grade/lote/validade de estoque, prontuário e documentos clínicos, convênios/TISS, ponto/folha/RH, API pública/webhooks, aplicativo móvel/offline, Bortys Assistant, marketplace. Onda 5 (314 itens) e Onda 6 (339 itens): **0 concluídos**.

## 4. Matriz de paridade horizontal (capacidades compartilhadas)

Classes: **PC** paridade comprovada · **SC** superioridade comprovada · **PE** parcialmente equivalente · **INF** inferior · **AUS** ausente · **NA** não aplicável · **NV** não verificado. «Estado» = estado do Bortys. Referência = concorrentes lidos (§2).

| Capacidade | Estado do Bortys | Classe | Evidência e o que falta |
|---|---|---|---|
| CRM 360° | Implementado e testado (ficha, linha do tempo, carteira, origem, canal, compartilhamento) | **PE** | Sem funil/etapas de venda configuráveis, sem automação de marketing, sem relatórios de CRM; HubSpot/Zoho/RD cobrem. Forte em governança de carteira (ver NV abaixo) |
| Vendas e funil | Parcial: pedido→solicitação→orçamento rascunho (C1b) | **INF** | Falta funil visual, previsão, metas. Concorrentes CRM e Jobber/Housecall têm |
| Orçamentos e contratos | Orçamento→OS testado; sem opcionais, assinatura, contrato recorrente | **PE** | Jobber (opcionais, aprovação), Ultracar (aprovação por WhatsApp/assinatura) |
| Agenda e execução | Implementado e testado; árbitro de banco com concorrência testada; reserva pública (C2); visita em campo | **PE** | Falta lista de espera, sinal, recorrência, pacotes, multi-serviço, roteirização, app offline. Superioridade do árbitro **não** é comprovada: concorrentes não documentam como evitam reserva dupla (NV) |
| Ordens de serviço | Estados e vínculo com orçamento/agenda; anexos só metadados | **PE** | Sem checklist estruturado com foto/assinatura, sem peças/mão de obra com custeio, sem PMOC/laudo |
| Financeiro | Lançamentos e referência de pagamento | **INF** | Sem contas a pagar/receber completas, boleto/Pix/cartão, conciliação, DRE, fluxo de caixa. Conta Azul/Omie/Bling entregam |
| Fiscal brasileiro | — | **AUS** | NFS-e/NF-e/NFC-e: concorrentes (Conta Azul, Bling, Omie, Ultracar, SimplesVet) entregam; é o item mais cobrado como «pedágio» |
| Compras | — | **AUS** | Sem pedido de compra, fornecedor, XML de entrada |
| Estoque | Itens e movimentos, sem concorrência de saldo comprovada além do testado | **PE** | Sem variações/grade, lote/validade, mínimo/sugestão de compra, consumo por serviço, multi-local |
| Produtos e serviços | Catálogo com serviços e itens | **PE** | Sem preço por porte/raça/duração variável, kits, tabela de preços |
| Equipes e RH | Equipe, papéis, supervisão, termo | **INF** | Sem comissões, ponto, folha, escala |
| Ativos e patrimônio | `customer_asset` genérico | **PE** | Sem manutenção preventiva, veículo/placa, equipamento com histórico e múltiplos endereços |
| Indicadores e analytics | Indicadores do canal | **INF** | Sem painel gerencial/DRE/BI |
| Automações | Outbox/worker, acompanhamentos, modelos de cuidado | **PE** | Sem construtor governado; e-mail/WhatsApp com envio desligado (sem provedor) |
| IA e agentes | — | **AUS** | Assistant não implementado. iClinic (scribe), Avec (recepcionista), Jobber/Mindbody já vendem IA |
| Integrações e APIs | — | **AUS** | Sem API pública/webhooks/conectores. Omie, Bling, Housecall, Produttivo têm |
| Multiempresa e multiunidade | Implementado e testado (tenant→entidade→unidade) | **NV** | Sem visão consolidada por unidade; concorrentes limitam por plano (Bling, Conta Azul, vhsys). Candidato a superioridade, **não provado** |
| Permissões e governança | Implementado e testado (RLS, auditoria de leitura inalterável, LGPD, exportação, acesso do suporte) | **NV** | Concorrentes só documentam «acesso por perfil/trilha». Candidato a superioridade, **sem comparação de fluxo verificada** |
| Portal B2C e canais próprios | Perfil público, contato protegido, reserva, canal do cliente | **PE** | Sem pagamento, app do cliente, marketplace, avaliações; Fresha/Booksy/Trinks têm |
| Mobile e offline | — | **AUS** | Concorrentes têm app; offline instável é queixa recorrente (oportunidade) |

**Resultado honesto:** nenhuma capacidade horizontal está em paridade comprovada ou superioridade comprovada; 10 são parcialmente equivalentes, 4 inferiores, 5 ausentes, 2 não verificadas.

## 5. Profundidade vertical: indispensável × estado do Bortys

Indispensável = o que todos os concorrentes entregam e sem o qual o cliente não troca de sistema (inferência a partir dos módulos/tiers, §2). Bloqueador = ausência que impede a operação fundamental.

| Segmento | Indispensável (resumo) | Presente | Ausente / bloqueadores | Veredito |
|---|---|---|---|---|
| **Clínicas/saúde** | prontuário/evolução com assinatura ICP, documentos, convênio/TISS, repasse, NFS-e, confirmação WhatsApp, agenda por profissional | agenda, consentimento, retenção/LGPD, canal | prontuário, documentos clínicos, TISS, repasse, NFS-e, assinatura, envio WhatsApp | **Bloqueado** |
| **Veterinária/pet** | tutor+paciente, prontuário, carteira de vacinação com lembrete, agenda com duração/preço por porte/raça, PDV+estoque+fiscal, internação, comissão | cliente/ativo genérico, acompanhamento pós-atendimento, agenda, estoque básico | prontuário animal, vacinação, preço por porte, PDV, fiscal, comissão, internação | **Bloqueado** (pet shop sem internação: bloqueado por fiscal/PDV/vacinação) |
| **Beleza/estética** | agenda multiprofissional, comissão, comanda/caixa, sinal, pacotes/assinaturas, estoque com consumo, NFS-e | agenda e reserva pública, catálogo, estoque básico | comissão, comanda/pagamento, sinal, lista de espera, pacotes, consumo, NFS-e | **Bloqueado** (distância menor: Core de agenda já existe) |
| **Serviços externos/campo** | agenda/despacho, orçamento→OS→fatura, app com checklist/foto/assinatura/GPS, cobrança online, histórico do equipamento | agenda, orçamento→OS, visita com check-in/desfecho/retorno, anexos (metadados) | app/offline, evidência real (armazenamento), cobrança online, fatura/fiscal, roteirização | **Parcial: o mais próximo da paridade** |
| **Oficinas** | OS por placa, orçamento aprovado por WhatsApp, checklist com foto, estoque com XML, NF-e/NFS-e, histórico do veículo, comissão | OS, orçamento, estoque básico | placa/veículo, checklist+foto, peças/mão de obra, XML, fiscal, WhatsApp, comissão | **Bloqueado** |
| **Lavanderias** | comanda por peça individualizada, etapas, prazo, aviso por etapa, PDV, coleta/entrega, fiscal | OS e prazos genéricos | peça individual/etiqueta, etapas/lotes/perdas, PDV, fiscal, rota | **Bloqueado** (mercado BR pouco documentado: validar com operadores) |
| **Varejo** | grade/variação, estoque multicanal, NF-e/NFC-e, PDV, marketplaces, compras/XML, financeiro | estoque básico | quase tudo | **Fora de alcance agora** (justificado, §7) |

Os dois nichos de piloto previstos (pet shop e assistência técnica/manutenção) ficam, respectivamente, **bloqueado** (fiscal, PDV, vacinação, comissão) e **parcial** (próximo de campo/oficina).

## 6. Quantificação da substituição (cenários, sem estimativa arbitrária)

Sistemas combinados hoje por PME típica (**inferência** a partir das listas dos concorrentes; nenhuma fonte quantifica): saúde 3–5; vet/pet 3–5; beleza 3–4; campo 2–4; oficina 2–3; lavanderia 2–3; varejo 3–5; ERP/CRM horizontais 2–5.

| Cenário | Hoje o Bortys substitui | Substituiria parcialmente | Continua necessário | Integrações necessárias |
|---|---|---|---|---|
| Prestador de campo (assistência técnica) | cadastro/CRM, agenda, orçamento, OS, visita em campo, página pública, canal do cliente | financeiro (sem cobrança/fatura) | emissor fiscal, cobrança Pix/boleto, WhatsApp, app de campo/offline | fiscal, pagamento, mensageria |
| Salão/clínica de estética | CRM, agenda e reserva pública, catálogo, página pública | estoque | comanda/caixa, comissão, pacotes, sinal, NFS-e, WhatsApp | pagamento, fiscal, mensageria |
| Pet shop/clínica vet | CRM, agenda, página pública, acompanhamento | estoque | prontuário, vacinação, PDV, fiscal, comissão, maquininha | fiscal, pagamento/TEF, mensageria |
| Clínica médica | CRM, agenda | — | prontuário, TISS, assinatura, repasse, NFS-e | TISS, ICP-Brasil, fiscal |

Em todos os cenários o Bortys reduz hoje **no máximo 1–2 dos 3–5 sistemas**; a consolidação real depende de fiscal, pagamentos, comissões/pacotes e dos pacotes verticais.

## 7. Registro de lacunas (impacto, gravidade, dependência, esforço, decisão)

Gravidade: **B** bloqueador de segmento · **A** alta · **M** média. Esforço: P (≤1 entrega), M (2–3), G (>3). Decisão: **Impl** implementar no Core · **Integ** integrar com provedor · **Melh** melhorar o existente · **Fut** evolução futura · **Excl** exclusão justificada.

| # | Lacuna | Impacto operacional | Grav. | Segmentos | Dependências | Esforço | Prior. | Decisão |
|---|---|---|---|---|---|---|---|---|
| G1 | Fiscal BR (NFS-e, NF-e, NFC-e) | sem nota o cliente mantém outro sistema | **B** | todos | provedor/emissor, certificado, regra fiscal; decisão do responsável | G | 1 | **Integ** (conector de emissor; Core guarda documento e estado) |
| G2 | Cobrança e pagamentos (Pix, boleto, cartão, sinal), conciliação | sem receber no sistema não há financeiro | **B** | todos | gateway, política comercial (do responsável) | G | 1 | **Integ** + Core (`payment_reference` já existe) |
| G3 | Comissão/repasse por profissional, serviço e produto | travado em plano alto nos concorrentes; essencial em beleza, saúde, oficina | **B** | beleza, saúde, vet, oficina | financeiro (G2) | M | 2 | **Impl** |
| G4 | Pacotes, assinaturas, fidelidade, cupons | receita recorrente do segmento | **A** | beleza, vet, lavanderia | financeiro (G2) | M | 3 | **Impl** |
| G5 | Lista de espera, sinal/política de cancelamento, recorrência, multi-serviço | profundidade de agenda esperada | **A** | beleza, saúde, vet | agenda (C2), G2 | M | 2 | **Impl** (reaproveita retenções e pedidos) |
| G6 | Aviso ao cliente (WhatsApp/e-mail) por etapa | confirmação reduz falta; queixa de «pedágio» | **A** | todos | provedor, domínio, consentimento | M | 2 | **Integ** (fila e consentimento já testados) |
| G7 | Prontuário e documentos clínicos com assinatura | núcleo de saúde e vet | **B** | saúde, vet | anexos com armazenamento, retenção, ICP-Brasil, parecer jurídico | G | 3 | **Impl** como pacote vertical sobre `attachment`/`care_plan` + **Integ** assinatura |
| G8 | Convênios/TISS | saúde com plano | **B** (saúde conveniada) | saúde | G7, G1, G3 | G | 5 | **Integ**/**Fut**; entrar em saúde só particular antes |
| G9 | Vet/pet: paciente animal, vacinação com lembrete, preço/duração por porte e raça, internação | núcleo do segmento | **B** | vet, pet | G7, ativo tipado | G | 3 | **Impl** (ativo tipado + protocolos de acompanhamento) |
| G10 | Compras, fornecedores, XML; variação/grade/lote/validade | estoque confiável | **A** | varejo, oficina, vet, beleza | estoque, G1 | G | 4 | **Impl** (compras/lote); grade só para varejo |
| G11 | App móvel e offline com sincronização confiável (foto, assinatura, check-in) | campo e oficina dependem; queixa recorrente nos concorrentes | **A** | campo, oficina, lavanderia | armazenamento privado e varredura (externos) | G | 3 | **Impl** (diferencial potencial) |
| G12 | Evidência de OS: checklist, foto, assinatura, custeio de peças/mão de obra | OS de oficina/campo | **A** | campo, oficina | G11, armazenamento | M | 3 | **Melh** |
| G13 | Placa/veículo/quilometragem/histórico | oficina | **B** (oficina) | oficina | ativo tipado | M | 4 | **Impl** (tipo de ativo, não tabela nova) |
| G14 | Lavanderia: peça individual, etiqueta, etapas, lotes, perdas | núcleo do segmento | **B** (lavanderia) | lavanderia | itens de OS e modelos de etapa; validar com operadores | M | 5 | **Impl** sobre OS + modelos de etapa; validar antes |
| G15 | Funil de vendas, metas, relatórios e DRE/painel gerencial | gestão | **M–A** | todos | G2, G1 | M | 4 | **Melh** |
| G16 | API pública, webhooks, conectores (Omie/Conta Azul/Bling, marketplaces) | integrar em vez de substituir | **A** | todos | contratos, eventos (Onda 6) | G | 4 | **Integ** |
| G17 | Bortys Assistant (agendamento conversacional, execução autorizada) | diferencial e redução de trabalho | **A** (diferencial) | todos | G5, G16, políticas de IA | G | 5 | **Impl** (usa as mesmas funções da reserva; sem 2º motor) |
| G18 | Multiunidade com visão consolidada | redes e franquias | **M** | todos | analytics | M | 5 | **Melh** |
| G19 | Varejo (ERP completo, marketplaces, grade) | concorrentes maduros e baratos | **B** (varejo) | varejo | G1, G10, G16 | G | — | **Excl** por ora: integrar com Bling/Tiny via G16; não é piloto |
| G20 | Agenda: profundidade dos concorrentes não confirmada | risco de falsa paridade | **A** | saúde, vet, beleza | trial/demo | P | 1 | **Pesquisa pendente** (§8) |

**Hipótese de diferencial (a provar, não declarada):** custo previsível sem «pedágio» de fiscal/WhatsApp/comissão/IA; app e offline confiáveis; governança e rastreabilidade (RLS, auditoria, LGPD, exportação) como padrão; um Core para campo+agenda+CRM+canal. Só entra em DIFERENCIAIS quando houver fluxo implementado, testado e comparado.

## 8. Reconciliação com Blueprint e as seis ondas (sem inflar escopo)

- **Já previsto** (Roadmap Ondas 5/6): pagamentos, assinaturas, comissões, Assistant, agentes, integrações, API, marketplace, low-code. As lacunas G2–G6, G11, G16, G17 já têm item previsto; **nada precisa ser acrescentado como nova onda**.
- **O que muda é a sequência dentro das Ondas 5/6**, para que a paridade dos segmentos-alvo venha antes de capacidades de ecossistema:
  1. **Trilha «Receber e faturar»** (G2, G1 via conector, conciliação mínima): destrava todos os segmentos.
  2. **Trilha «Serviço comercial»** (G3 comissão, G4 pacotes/assinaturas, G5 lista de espera/sinal/recorrência, G6 aviso): fecha **beleza** e profundiza agenda para saúde/vet.
  3. **Trilha «Campo e evidência»** (G11, G12, G13): fecha **campo** e **oficina**.
  4. **Pacotes verticais sobre o Core** (G7/G9 saúde-vet, G14 lavanderia) só depois de 1–2 e de armazenamento privado.
  5. G16 (API/conectores) e G17 (Assistant) em paralelo quando os contratos de eventos estiverem estáveis.
- **Duplicado/resolvido pelo Core:** pacotes/assinaturas/fidelidade, comissões e repasse são um único mecanismo de «direito a serviço + regra de repasse» reutilizado por beleza, saúde, vet e oficina; vacinação, retorno e manutenção preventiva são o mesmo mecanismo de acompanhamento (`care_plan`/`care_task`) com modelos por segmento; veículo, animal e equipamento são **tipos de ativo** (`customer_asset`), não tabelas por vertical.
- **Exige especialização vertical:** TISS, prontuário com assinatura ICP-Brasil, internação, preço por porte/raça, funilaria, etapas de lavanderia: pacotes sobre o Core.
- **Pode esperar:** varejo completo, TISS, multiunidade consolidada, RFID, marketplace B2C.
- **Pilotos (Onda 4):** a regra existente (só com escopo completo homologado) permanece. Esta diretriz acrescenta que **o segmento do piloto só é escolhido se estiver sem bloqueador no §5**; hoje apenas campo/assistência técnica está próximo.

## 9. Pendências que dependem do responsável (decisão de negócio ou conta externa)

1. Emissor fiscal: escolha do provedor, contratação e certificado digital (G1).
2. Gateway de pagamento e política comercial (taxas, sinal, cancelamento, reembolso) (G2, G5).
3. Provedor/domínio de e-mail e WhatsApp Business (G6).
4. Armazenamento privado e varredura de malware (G11, G12).
5. Parecer jurídico para prontuário/assinatura/retenção clínica e para o texto `reserva-v1` (G7).
6. Segmentos do piloto: confirmar a regra do §8 (apenas segmentos sem bloqueador).
7. Trials/demos de concorrentes para confirmar a profundidade da agenda (G20) e acesso manual ao Reclame Aqui (bloqueado a robôs).

## 10. Próximas ações (autônomas)

1. Concluir a verificação de CI e painel (feito) e abrir este PR de documentação.
2. Iniciar a trilha «Serviço comercial» (G5 lista de espera e sinal sem gateway real; G3 comissão; G4 pacotes), por não depender de contas externas, começando pelo que reutiliza a reserva (lista de espera).
3. Preparar o contrato do conector fiscal e de pagamento (interfaces, estados, simulador de sandbox) sem simular conclusão: marcado «especificado, não integrado».
4. Atualizar esta matriz a cada capacidade entregue, com o fluxo testado como evidência.

---

## 11. Consolidação para execução (2026-12-08, segunda diretriz)

Reaproveita as evidências das seções 2–8 (sem nova pesquisa genérica). Vocabulário de cobertura pedido: **IT** implementada e testada ponta a ponta · **IP** implementada parcialmente · **EE** estruturalmente existente, sem fluxo completo · **AUS** ausente · **DEP** dependente de integração externa · **NA** não aplicável · **NV** não verificada.

### 11.1 Requisitos competitivos com evidência (amostra dos que decidem a sequência)

Formato: concorrente · funcionalidade · fonte (data de coleta 2026-12-08) · fluxo identificado · correspondência no Bortys · diferenças · confiança. Confiança: **alta** = fonte oficial; **média** = fornecedor + terceiro coerentes; **baixa** = só terceiro/relato/inferência.

| Requisito | Concorrente e fonte | Fluxo identificado | Correspondência no Bortys | Diferença principal | Conf. |
|---|---|---|---|---|---|
| Recebimento parcial/sinal e conciliação | Jobber (preços oficiais: cobrança automática, pagamento online), Housecall Pro (oficial), Gendo/Belasis (terceiro: sinal por Pix/cartão) | orçamento aprovado → cobrança total ou parcial → baixa → conciliação | **EE**: `ledger_entries` e `payment_references` existem; a regra do banco só aceita **um** recebimento integral de OS concluída («sinal ou parcela usam outra origem») | sem contas a receber, sem parcelas, sem baixa parcial, sem estorno de baixa por fluxo | alta (Jobber/Housecall), baixa (sinal em beleza) |
| Fiscal BR em todos os planos | Conta Azul (oficial: NF ilimitada), Bling (oficial: NF ilimitada, certificado à parte), Omie (oficial), Ultracar (oficial) | venda/OS → emissão → estado → cancelamento | **AUS** + **DEP** | nenhum documento fiscal, nenhum adaptador | alta |
| Comissão por profissional/serviço/produto | iClinic (oficial: repasse no plano Pro), Housecall Pro (oficial: comissões no Essentials), Belasis/Gendo (terceiro: só em tier) | regra → apuração por atendimento/venda → fechamento | **AUS** (`membership` e equipe existem, sem regra de comissão) | regras por pacote, descontos, taxas, adiantamento, estorno e rateio **não verificados** nos concorrentes (exigem demo) | alta (existência), baixa (profundidade) |
| Pacotes/assinaturas com saldo | Fresha (oficial: memberships, vales), Booksy/Belasis (terceiro: pacotes), Trinks (terceiro: clube) | venda → saldo → consumo por atendimento → validade → renovação/estorno | **AUS** | sem saldo/consumo/validade | média |
| Lista de espera e recuperação de horário | Fresha (documentação de lista de espera), Vagaro (suporte oficial), Trinks (terceiro: fila de espera) | cancelamento → oferta a quem espera → aceite em prazo | **EE**: retenções públicas com validade e árbitro de banco (C2); sem fila nem prioridade | sem fila, notificação e oferta | alta (Fresha/Vagaro), média |
| Aviso por WhatsApp/e-mail | iClinic (oficial: add-on), Avec (oficial parcial: IA recepcionista), Codental (terceiro: tarifa por mensagem) | evento → mensagem → confirmação/resposta | **DEP**: fila e consentimento testados, envio desligado (sem provedor) | sem canal ativo | alta |
| App com checklist/foto/assinatura e offline | Housecall Pro (oficial: offline, relatório de foto), Produttivo (oficial: offline, assinatura), Auvo (relato: sincronização de foto/assinatura falha) | OS no app → checklist → foto → assinatura → sync | **EE**: `field_visits` (check-in, desfecho, retorno) e `attachments` (só metadados); sem app/offline/armazenamento | sem evidência real e sem offline | alta / relato |
| Prontuário e documentos clínicos | iClinic (oficial), Feegow (oficial), SimplesVet (ajuda oficial: Atendimento Clínico, vacinas) | atendimento → evolução → prescrição/atestado → assinatura | **AUS** | nenhum registro clínico | alta |
| Placa/veículo, checklist e peças | Ultracar (oficial: busca por placa, checklist com foto, NF-e), Oficina Integrada (terceiro) | placa → OS → orçamento → aprovação por WhatsApp → entrega | **EE**: `customer_asset` genérico + OS; sem placa/quilometragem/peças | sem tipos de ativo nem peças/mão de obra | alta / média |
| Peça individual e etapas na lavanderia | CleanCloud (oficial: etiqueta por peça, etapas), Presence Laundry (release de lançamento, marketing) | recebimento → etiqueta → etapas → pronto → entrega | **AUS** | nenhum | média (global), baixa (BR) |

### 11.2 Matriz consolidada cruzada com G1–G20 (cobertura real na `main`, prioridade, sequência)

Prioridade: **P0** segurança, integridade e dependência bloqueadora · **P1** essencial nos segmentos prioritários · **P2** importante · **P3** diferencial/futuro. Letra = bloco da sequência de referência (A ciclo comercial e financeiro · B comissões e repasses · C pacotes, créditos e assinaturas · D agenda comercial · E operação externa e evidências · F especializações verticais · T transversal).

| G | Capacidade | Cobertura real hoje | Prior. | Bloco | Dependências técnicas | Dependência externa |
|---|---|---|---|---|---|---|
| G2 | Contas a receber, parcelas, sinal, baixa, estorno, conciliação manual | **EE** (ledger imutável + `payment_references`; só recebimento integral de OS) | **P0** (integridade financeira: base de B, C, D e fiscal) | A | guarda do ledger, estados de orçamento/OS | gateway só para baixa automática (**DEP**) |
| G1 | Fiscal BR | **AUS** | P1 | A (adaptador) | A1 (documento ligado ao recebível/OS) | emissor fiscal, certificado (**DEP**) |
| G3 | Comissão e repasse | **AUS** | P1 | B | A1 (base apurável: baixas) | — |
| G4 | Pacotes, créditos, assinaturas | **AUS** | P1 | C | A1, G3 | — (cobrança automática: **DEP**) |
| G5 | Lista de espera, sinal na reserva, recorrência, multi-serviço | **EE** (C2 retenções) | P1 | D | A1 (sinal), G6 | — |
| G6 | Avisos por canal | **DEP** | P1 | D/T | provedor, domínio | provedor (**DEP**) |
| G11 | App operacional, offline, sync | **AUS** | P1 | E | armazenamento privado | armazenamento/varredura (**DEP**) |
| G12 | Evidência de OS (checklist, foto, assinatura, custeio) | **IP** (visita e metadados) | P1 | E | G11 | armazenamento (**DEP**) |
| G13 | Ativo tipado: veículo/equipamento/animal | **EE** (`customer_asset`) | P1 | E/F | — | — |
| G7 | Prontuário e documentos clínicos | **AUS** | P1 (saúde, vet) | F | G13, anexos com armazenamento, retenção | assinatura ICP-Brasil, parecer jurídico (**DEP**) |
| G9 | Vet/pet: paciente, vacinação, preço por porte | **AUS** (acompanhamentos existem) | P1 (pet shop) | F | G13, G7, A | — |
| G10 | Compras, lote, validade, variações | **AUS** (estoque básico **IP**) | P2 | A/F | — | XML de compra (**DEP** parcial) |
| G15 | Funil, metas, DRE e painel | **IP** (indicadores do canal) | P2 | T | A | — |
| G16 | API pública, webhooks, conectores | **AUS** | P2 | T | contratos de evento | contas de terceiros (**DEP**) |
| G17 | Bortys Assistant executando operações | **AUS** | P2 (diferencial) | T | G5, A, políticas de IA | — |
| G8 | Convênios/TISS | **AUS** | P3 | F | G7, G1, G3 | operadoras (**DEP**) |
| G14 | Lavanderia: peça, etiqueta, etapas, lotes | **AUS** | P2 (depende de validação) | F | G13, OS e modelos de etapa | validação com operadores |
| G18 | Multiunidade consolidada | **IP** | P3 | T | G15 | — |
| G19 | Varejo completo | **AUS** | P3 | — (integrar via G16) | — | — |
| G20 | Profundidade da agenda dos concorrentes | **NV** | P2 (pesquisa) | D | trial/demo | trials (**DEP**) |

**Duplicidades eliminadas:** comissão, pacote e repasse compartilham o mesmo mecanismo de «direito a serviço + regra de repasse» sobre baixas (A1); vacina, retorno e manutenção preventiva são o mesmo mecanismo de acompanhamento já existente; veículo, equipamento e animal são **tipos de ativo** com atributos próprios e regras específicas (não cadastro genérico, não tabela por vertical): G13 entrega o mecanismo e G7/G9/G14 as regras.

### 11.3 Sequência definitiva (e justificativa da mudança)

A → B → C → D (paralelo: G6 e G20) → E → F; T em paralelo quando contratos de evento estiverem estáveis. **Mudança em relação à sequência de referência:** o item «Sinais e pagamentos parciais / contas a receber / baixas / estornos» é antecipado como **A1 (P0)** porque a guarda do ledger hoje só aceita um recebimento integral de OS concluída; comissões, pacotes, sinal de agenda e fiscal dependem de um recebível com baixas parciais e estorno. «Orçamento e proposta» e «aprovação» já existem (estado `approved` com carimbo imutável e orçamento expirado recusado) e entram só como ligação ao recebível; aprovação digital pelo cliente fica em A3.

Blocos de A: **A1** contas a receber, baixa parcial, sinal e estorno (sem gateway) · **A2** adaptador de recebimento e fiscal (contratos e estados, sem provedor) · **A3** aprovação digital e conversão automática · **A4** relatórios financeiros (carteira a receber, atraso).

### 11.4 Próximo bloco executável: A1

Conteúdo: tabela `receivables` (origem orçamento aprovado, OS ou avulso; total, vencimento, estado aberto/parcial/pago/cancelado derivado das baixas) e `receivable_payments` (baixas parciais com meio, chave de idempotência, vínculo ao lançamento do ledger e estorno espelhado); nova origem `receivable_payment` aceita pela guarda do ledger; tela de contas a receber e baixa; testes de concorrência (duas baixas simultâneas não excedem o total), idempotência, estorno, isolamento por empresa/unidade, permissões, unidade encerrada, exportação e esquema. Sem gateway real: a baixa é registrada pela equipe; `payment_references` continua sendo o ponto de ligação futuro (A2).
