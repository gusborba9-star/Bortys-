# ADR-0010 — Rebaseline de sequência de entrega (registro histórico)

- **Data:** 2026-11-30
- **Estado:** parcialmente supersedido em 2026-11-30 pela ADR-0011; mantido como registro histórico de decisões ainda válidas
- **Responsável pela decisão:** fundador do produto
- **Referência atual:** [Matriz de capacidades, dependências e execução](../../EXECUTION_REDUCTION_MATRIX.md)

> **AVISO DE VIGÊNCIA:** a decisão de adiar capacidades do escopo aprovado para depois dos pilotos foi supersedida pela ADR-0011. Preservam-se as decisões compatíveis sobre uma plataforma/Core compartilhado, experiências Solo/Business, invariantes de segurança, monólito modular, Assistant governada, Connect com fonte de verdade explícita e ativação por ciclo de vida. Este ADR não é mais instrução operacional vigente.

## Contexto

O Blueprint estabelece uma plataforma horizontal, adaptativa, modular e multiempresa. O Roadmap e o Plano de Ondas anteriores distribuíam 1.074 itens em seis ondas, mas a decisão D7 orientava construir todo o escopo antes de ampliar os pilotos. Essa sequência maximiza o tempo até a primeira validação comercial e mantém funcionalidades de expansão competindo com o fluxo operacional inicial.

A documentação também mantinha uma divergência: o Blueprint descrevia presença pública básica no MVP; o plano de ondas postergava a presença completa; o escopo de pilotos incluía estoque e compras em profundidade maior que a necessária para empresas que não dependem desses recursos; Assistant e capacidades de inteligência ficavam distantes da primeira entrega, apesar de serem parte da diferenciação pretendida.

O repositório não contém aplicação funcional. O modelo SQL de referência e seus testes não equivalem a software disponível.

## Decisão

1. **Uma plataforma e um Core compartilhado**, com duas experiências comerciais:
   - Bortys Solo para autônomos e microoperações;
   - Bortys Business para empresas com equipe, unidades, papéis e operações mais complexas.
   Não são produtos, bancos ou aplicações separados.

2. **Substituir a estratégia de “construir todo o escopo antes dos pilotos” por entrega incremental orientada a fluxo e evidência.** A D7 do Plano de Ondas fica supersedida por esta decisão.

3. O primeiro fluxo comercial será captação → cliente/solicitação → orçamento → aceite → agenda/ordem → execução → recebimento/custos diretos → visão de margem estimada e pós-serviço.

4. O primeiro produto incluirá:
   - fundação segura multi-tenant;
   - CRM e catálogo básicos;
   - captação pública por link/perfil simples;
   - orçamento e aceite rastreável;
   - agenda e ordem de serviço;
   - equipe/permissões básicas;
   - recebimentos e custos diretos vinculados à operação;
   - indicadores essenciais;
   - Bortys Assistant V1 contextual e assistivo;
   - onboarding guiado e importação/exportação básica.

5. **Assistant V1 não será um chatbot de FAQ nem um agente irrestrito.** Deve interpretar entradas, consultar dados autorizados e preparar ações úteis; mutações críticas exigem validação determinística, autorização e confirmação humana. Operações críticas devem continuar funcionando sem IA.

6. **Business Web começa pelo mínimo conectado à operação:** perfil/página pública, catálogo publicado e formulário/link de captação. Site builder completo e portal autenticado avançado ficam para evolução.

7. Estoque básico será ativado por preset/segmento quando necessário, não será pré-requisito universal. Compras, lotes, validade e depósitos avançados ficam fora da primeira composição.

8. Financeiro inicial será operacional/gerencial. A primeira interface pode exibir receita recebida, custos diretos e margem estimada; não declarará lucro líquido nem substituirá escrituração, fiscal ou contabilidade.

9. Bortys Connect começa com importação/exportação, API e webhooks essenciais, com mapeamento, validação, proveniência, idempotência e fonte de verdade explícita. Agente local, CDC e Unified APIs extensas ficam para expansão por demanda.

10. Marketplace, rede social aberta, marketplace de extensões, low-code visual irrestrito, microserviços prematuros e IA preditiva sem dados suficientes não fazem parte da entrada comercial.

11. Preservar invariantes: isolamento multi-tenant, autorização no servidor, integridade transacional/financeira, concorrência, idempotência, auditoria, privacidade, contratos versionados e arquitetura adaptativa. Redução de escopo não autoriza enfraquecer a fundação.

12. Manter o backlog completo como visão de longo prazo, mas não usar a contagem de itens como meta de entrega. Repriorizar em P0/P1/P2 e liberar cada módulo por critérios próprios.

## Consequências

### Positivas
- reduz o tempo até um fluxo utilizável e demonstrável;
- conecta a primeira venda à operação e aos custos;
- permite vender a autônomos sem limitar o produto das empresas estruturadas;
- mantém caminho de expansão sem bifurcar arquitetura;
- valida o Core em operações distintas antes de ampliar a profundidade;
- evita que marketplace, integrações complexas e ferramentas avançadas atrasem receita.

### Custos e trade-offs
- a primeira versão não atenderá todos os processos especializados;
- algumas empresas precisarão manter ferramentas externas temporariamente;
- estoque avançado, financeiro completo, site completo e agentes especializados serão entregues depois;
- a configuração adaptativa precisará de limites claros para não virar um construtor genérico de complexidade excessiva.

### Restrições técnicas
- começar como monólito modular;
- IA acessa domínios por serviços/contratos, nunca por gravação direta em tabelas;
- integrações definem propriedade e direção dos dados;
- nenhum recurso é liberado comercialmente apenas por estar especificado ou ativado por flag;
- cada fatia inclui UI, serviço, persistência, autorização, testes e observabilidade.

## Plano de consequência documental

1. Matriz de capacidades, profundidade e prioridade em `docs/EXECUTION_REDUCTION_MATRIX.md`.
2. Atualizar Plano de Ondas e referências ao MVP para que D7 não seja mais usada como diretriz ativa.
3. Reconciliar o Roadmap detalhado com P0/P1/P2, preservando itens de longo prazo.
4. Revisar o modelo de referência para identificar estruturas antecipadas sem consumidor na primeira composição; não remover entidades sem análise de dependência.
5. Manter PR #1 e PR #2 sem merge automático; executar revisão independente e avaliar a sequência nova antes de integrar.

## Critérios de revisão desta decisão

Reavaliar a profundidade de cada módulo após pilotos, com dados de ativação, recorrência, conversão, custo de implantação, suporte, margem e demanda comprovada. A direção horizontal e o Core compartilhado não serão reconsiderados por uma necessidade pontual de um único piloto; extensões de domínio devem permanecer delimitadas.
