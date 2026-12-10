# Núcleo adaptativo: diagnóstico e evolução mínima (Etapa 3)

Estado (2026-12-10): **diagnóstico verificado no código; evolução proposta, não implementada** (exceto o que está marcado como entregue). Referência de princípio: BLUEPRINT §17 (camadas e teste de universalidade §17.6).

## 1. O que existe hoje (verificado)

| Camada (BLUEPRINT §17.3) | Existe? | Evidência |
|---|---|---|
| 1. Núcleo compartilhado | Sim | tenants, unidades, entidades legais, papéis por unidade, auditoria, clientes, catálogo |
| 2. Capacidades | Sim | agenda, orçamento→ordem, estoque, compras, recebíveis/pagáveis, canal do cliente |
| 3. Modelos de processo configuráveis (estados, formulários, campos, regras, automações, SLAs) | **Quase não** | Estados são fixos em código/SQL por entidade; regras configuráveis só pontuais: alçada de compra por unidade (`purchase_settings`), mínimo/máximo por item (`stock_rules`), prazo da fila; sem campo configurável, sem automação configurável |
| 4. Presets por atividade | **Não** | O onboarding não carrega modelo de segmento |
| 5. Extensões de domínio | Parte | tipos de ativo e anexos tipados; `customer_assets.attributes` é JSON livre (sem definição, validação ou versão) |
| 6. Identidade/experiência | Parte | rótulo da equipe por empresa, módulos e direitos por empresa (`tenant_modules`, `tenant_features`), menu por papel, idioma/tema |

Diagnóstico em uma frase: o núcleo e as capacidades são sólidos e isolados; **a adaptação por empresa está só em «o que liga/desliga» e «como se chama»**, não em «que dados e que regras» — a camada 3 e a 4 são a lacuna estrutural.

## 2. Teste de universalidade (§17.6) — resultado desta etapa

Medido, não declarado. Com a receita de serviço (entregue) quatro segmentos diferentes (pet shop, oficina, clínica, lavanderia) e um sem material (consultoria) percorrem **o mesmo** caminho de banco — receita → baixa → custo → margem — sem versão separada, sem entidade duplicada e sem exceção por cliente (`test_the_same_recipe_and_costing_serve_different_businesses`, 4 casos + 1). Isso prova **configuração do que se consome**; **não** prova campos, regras de estado nem automações por segmento (ainda não existem). A palavra «adaptativo» só se aplica ao que foi medido.

## 3. Evolução mínima proposta (sem construtor visual, sem produto por nicho)

Três incrementos independentes, cada um pequeno, testável e reversível; **nenhum é construtor visual**: a configuração é dado validado pelo banco, editado por formulário simples.

### I-1 Definições de campo validadas (camada 3 → dados)
- Tabela `field_definitions (tenant_id, entity, kind, key, label, type, required, options, version, active)`; `entity` ∈ {`customer_asset`, `work_order`}; `type` ∈ {texto, número, data, escolha}; limites de tamanho e de quantidade por empresa.
- Gatilho valida `customer_assets.attributes` e o novo `work_orders.attributes` contra as definições vigentes; chave desconhecida é recusada (não grava lixo); definição **nunca é apagada**, só inativada (histórico preservado); mudar tipo exige nova `key` (compatibilidade: dado antigo continua legível).
- Versionamento: cada definição guarda `version`; o registro guarda as definições com que foi validado; mudança incompatível = nova chave + migração explícita (regra do `schema_check`).
- Permissão: `catalog.write` define; quem opera apenas preenche. Isolamento por RLS/funções como as demais.
- Efeito para segmentos: oficina (placa, km), pet (porte, vacinas), lavanderia (peso, tipo de tecido) com o **mesmo** código.

### I-2 Presets de atividade, versionados e aditivos (camada 4)
- `activity_presets (key, version, payload jsonb)` mantidos no repositório e carregados por migration; `apply_activity_preset(tenant, key)` cria **só o que não existe** (serviços exemplo, receitas, definições de campo, mínimos de estoque, rótulo da equipe) e registra `applied_presets (tenant, key, version, applied_at)`.
- Nunca sobrescreve o que a empresa editou; reaplicar é seguro (idempotente); nova versão do preset só acrescenta, e oferece o que mudou sem impor.
- Custa uma tela de escolha no onboarding e é o que reduz o tempo de implantação por segmento.

### I-3 Automação por evento, só com ações de uma lista fixa (camada 3)
- O outbox já entrega eventos confiáveis (ordem por agregado, lease, fila morta). Uma regra liga `event_type` + condição simples a **uma ação permitida** (enviar aviso, criar tarefa de acompanhamento); sem código livre, sem chamada externa arbitrária.
- Cada execução é idempotente por (regra, evento) e auditada; limite de regras e de execuções por empresa.

### Por que esta ordem e não um construtor
I-1 resolve a maior dor (cada segmento precisa de campos próprios) com o menor risco; I-2 só vale depois de I-1 (o preset precisa ter o que carregar); I-3 depende de I-2 para ter casos reais. Um construtor visual de fluxos fica **fora**: sem demanda medida, ele multiplica estados possíveis que o banco precisaria validar (BLUEPRINT §17.4).

## 4. Critério de aceitação da evolução (quando for construída)
Dois segmentos configuram campos, preset e uma automação **sem alteração de código**; teste negativo de cada recusa (chave desconhecida, tipo inválido, empresa alheia, limite); migração de definição com dado antigo preservado; documentação separando especificado, implementado, testado, integrado, implantado e homologado.

## 5. Classificação
I-1, I-2, I-3: **B** (evolução do núcleo; não bloqueia o fechamento do ciclo venda/compra, mas é condição para chamar o núcleo de «adaptativo» além do consumo de material). Decisão de ordem e momento: Onda 3→4, sem antecipar Onda 5/6.
