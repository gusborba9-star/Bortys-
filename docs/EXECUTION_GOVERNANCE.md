# Governança de execução da Bortys

**Versão:** 1.0

**Status:** vigente a partir de 2026-11-30  
**Autoridade:** ADR-0011  
**Fontes de produto:** Blueprint e Roadmap  
**Sequência:** Plano de Ondas  
**Monetização:** Blueprint §§11, 25, 29 e 44

## 1. Regra de autoridade

1. **Blueprint:** define produto, capacidades, arquitetura, princípios e limites.
2. **Roadmap:** define backlog completo, dependências, ordem, prioridades e critérios de saída.
3. **ADRs aceitos e vigentes:** registram decisões específicas. Um ADR posterior pode superseder parte de outro; a especificação operacional deve apontar a decisão vigente.
4. **Plano de Ondas:** converte o Roadmap em sequência de execução.
5. **Matriz de execução:** organiza módulos, dependências e fatias; não pode reduzir o escopo aprovado.
6. **Auditoria competitiva:** evidência de validação da categoria, adoção, capacidades consolidadas e lacunas de mercado. Orienta decisões de produto e cobertura competitiva; mudanças de arquitetura ou escopo continuam sujeitas a ADR e à autoridade do Blueprint/Roadmap.
7. **README e índices:** navegação e status; nunca contradizem as fontes acima.

O Blueprint §§11 (modelo comercial), 25 (acessos), 29 (Assistant e créditos) e 44 (Control Center e governança comercial) descreve a arquitetura e os mecanismos de monetização. Os valores, franquias e condições comerciais permanecem na fonte privada `bortys-valores-comerciais-privado.md`, fora do GitHub; não devem ser copiados, resumidos ou reconstruídos neste repositório. Hipóteses comerciais do Blueprint não constituem oferta validada.

## 2. Escopo de construção e pilotos

O escopo a construir é o conjunto aprovado no Blueprint e no Roadmap, incluindo capacidades universais, módulos, motores compartilhados, experiências Solo/Business, conectividade, inteligência, presença digital, relacionamento, marketplace e capacidades Enterprise/ecossistema previstas.

**Todo esse escopo deve estar implementado, integrado, testado, revisado em segurança e homologado antes dos pilotos externos.** A ativação por tenant é progressiva e controlada por ciclo de vida, dependências, entitlements, permissões, rollout e Control Center. Desativar para um tenant não equivale a excluir do escopo.

Os pilotos externos ocorrerão com 1 a 2 empresas de pelo menos dois perfis operacionais distintos. Os segmentos inicialmente citados são hipóteses de cobertura, não limites de mercado nem decisão irrevogável de ICP. A seleção deve considerar diversidade de jornadas, potencial econômico, custo de servir, risco regulatório e prontidão de implantação. Clínicas e outros segmentos podem entrar quando os controles e requisitos aplicáveis estiverem homologados. Homologações internas, testes de contrato, ambientes de demonstração e testes de módulo podem ocorrer ao longo da construção; não são os pilotos externos da Onda 4.

**Política de evidência de mercado:** a auditoria competitiva e os sinais públicos de adoção validam a existência da categoria e orientam o baseline competitivo. Não é necessário entrevistar um número fixo de empresas antes de iniciar a construção. Entrevistas são uma técnica complementar, acionada somente quando uma hipótese relevante não puder ser respondida por documentação, dados públicos, telemetria, testes ou observação da operação. Não podem ser usadas como gate genérico nem como justificativa para reabrir decisões já documentadas.

ICP/comprador e hipótese de preço são refinados antes dos pilotos, usando evidência competitiva, dados de produto, custo de infraestrutura/implantação/suporte e potencial econômico. Disposição a pagar, retenção e custo de servir são medidos nos pilotos. Jornadas e exceções são verificadas progressivamente por testes representativos, homologação e operação assistida; entrevistas específicas só complementam lacunas.

Credenciais, contratos e certificações de terceiros são dependências explícitas. Não declarar conectores certificados ou integrações de produção sem evidência, e não simular autorização inexistente.

## 3. Como iniciar cada fatia

Antes de codificar, o agente deve localizar e citar internamente:
- seção do Blueprint que descreve a capacidade;
- item/gate correspondente do Roadmap;
- ADRs vigentes;
- dores relacionadas na [inteligência de mercado](MARKET_INTELLIGENCE.md), ligando as relevantes a requisitos e testes;
- contratos, tabelas, funções e testes existentes;
- dependências e consumidores.

A fatia só começa quando os seguintes pontos estiverem claros:

- resultado observável e cenário de uso;
- entidades, estados e transições;
- API/contratos/eventos;
- permissões, tenant scope e entitlements;
- validações, erros e idempotência;
- logs, auditoria e métricas;
- testes positivos, negativos, concorrência e falha;
- migração, compatibilidade e reversão;
- critérios objetivos de aceite.

Se a especificação já contém esses elementos, não abrir nova rodada de descoberta. Se houver lacuna real, registrar apenas a lacuna e a decisão necessária, sem reauditar o restante do projeto.

## 4. Execução e paralelização

- Preferir fatias verticais completas: persistência + domínio + API + interface + autorização + testes + observabilidade.
- Paralelizar módulos independentes somente depois de congelar contratos, ownership de arquivos, migrações e dependências.
- Não permitir que dois agentes alterem simultaneamente o mesmo contrato, migração ou arquivo central.
- Manter um integrador responsável por compor branches e executar a validação consolidada.
- Não criar microserviços, abstrações ou ferramentas adicionais sem requisito rastreável no Blueprint/Roadmap ou ADR.

## 5. Política de testes e auditoria

- Mudança localizada: testes afetados e dependências diretas.
- Mudança em módulo compartilhado: consumidores dependentes e sabotagens associadas.
- Identidade, tenant context, RLS, RBAC/ABAC, billing/entitlements, eventos, ledger, integração privilegiada ou isolamento: suíte ampliada e auditoria adversarial correspondente.
- Mudança estrutural, alteração do motor de auditoria, release ou fechamento de onda: suíte completa e auditoria de segurança completa.
- CI seletiva reduz custo de execução; não remove testes nem transforma falhas em avisos.
- Uma revisão independente consolidada por etapa. Repetir apenas se houver alteração de código, falha, risco material ou evidência nova.

## 6. Fechamento e rastreabilidade

Cada fatia concluída registra:
- itens do Roadmap atendidos;
- arquivos/contratos/migrações alterados;
- testes executados e resultado;
- revisão de segurança aplicável;
- limitações e dependências externas;
- commit e evidência de homologação;
- próxima fatia desbloqueada.

Rastreabilidade obrigatória:

Blueprint → Roadmap → ADR/contrato → implementação → testes → revisão → homologação → estado do módulo.

**Todo item deve ter um estado inequívoco e uma etapa de destino.** Usar os estados: `decidido`, `especificado`, `implementado`, `testado`, `revisado`, `homologado`, `liberado`, `ativado` e `operacional`. Quando ainda não for o momento, registrar `planejado para Onda/Fase N`, com dependência e critério de entrada; não deixar itens apenas como “pendentes” sem destino. Uma decisão aprovada não equivale a implementação; uma implementação sem teste não equivale a conclusão; homologação externa não pode ser simulada.

Não marcar como implementado com base em documentação, SQL de referência, feature flag ou tela sem backend. Não marcar como homologado sem evidência do ambiente e versão correspondentes.

## 7. Regras para agentes de implementação

O agente deve:
1. usar os documentos vigentes, sem pedir ao usuário para redecidir o que já está decidido;
2. executar a capacidade descrita, sem reduzir escopo por preferência ou conveniência;
3. não propor nova arquitetura quando a existente atende ao requisito;
4. registrar impedimentos concretos com arquivo, trecho, impacto e decisão necessária;
5. não reabrir auditorias concluídas sem mudança ou evidência;
6. não alterar banco compartilhado, fazer merge ou liberar funcionalidade sem autorização e gate correspondente;
7. entregar resumo final com mudanças, testes, riscos reais e próximo item do Roadmap.

**Regra central:** não gastar tempo rediscutindo o que já está especificado. Transformar a especificação aprovada em código correto, validado e integrado.


## 8. Registro de autoridade e status documental

| Documento | Status | Autoridade/função |
|---|---|---|
| `BLUEPRINT.md` | Vigente | Fonte autoritativa de produto, arquitetura, capacidades e limites |
| `ROADMAP.md` | Vigente | Backlog completo, prioridades, dependências e gates |
| `ROADMAP_ONDAS.md` | Vigente | Ordem efetiva de execução; pilotos na última onda |
| `EXECUTION_GOVERNANCE.md` | Vigente | Regras obrigatórias para agentes e integradores |
| `EXECUTION_REDUCTION_MATRIX.md` | Vigente, nome histórico | Matriz de capacidades e dependências; não autoriza redução do escopo |
| `adr/ADR-0001-ondas-e-decisoes.md` | Vigente para D1–D6; D7 corrigida por ADR-0011 | Registra nichos, premissas e decisões originais; a sequência de execução atual é a da ADR-0011 |
| `adr/ADR-0011-escopo-completo-e-eficiencia-de-execucao.md` | Vigente | Decisão atual sobre escopo pré-piloto e eficiência |
| `adr/ADR-0010-reducao-sequencia-entrega.md` | Histórico, parcialmente supersedido | Preserva decisões compatíveis; não é instrução operacional vigente |
| `onda-1/01` a `06` | Vigentes como especificações da Onda 1 | Definições, dados, capacidades, regras e contratos |
| `onda-1/07-escopo-mvp.md` | Vigente como referência técnica | Fluxos do núcleo; não limita o escopo completo |
| `onda-1/08-antecipacoes-do-modelo.md` | Vigente como análise de referência | Classificação do modelo para ondas futuras; não autoriza excluir capacidades |
| `onda-1/adr/ADR-0012-banco-unico-provisorio-e-migracoes.md` | Vigente | Banco único provisório e entrega das migrações |
| `onda-2/README.md` | Vigente | Plano de execução da fundação |
| `onda-1/09-validacao-supabase.md` | Evidência versionada | Registra ambientes, versões e resultados; não generalizar validação antiga |
| `onda-1/10-roteiro-de-revisao.md` | Revisão integral dos fluxos de referência concluída em 2026-11-30 | Resultado, evidências, limites e pendências reais registrados; não equivale à homologação da aplicação, integrações ou financeiro real |
| `bortys-valores-comerciais-privado.md` | Fonte comercial privada externa ao GitHub | Preços, planos, franquias e condições comerciais; nunca copiar o conteúdo para o repositório |
| `COMPETITIVE_AUDIT.md` | Evidência de mercado | Pesquisa e oportunidades; não altera arquitetura ou escopo sem ADR |

### Metadados mínimos para novas revisões

Cada documento normativo novo ou alterado deve registrar status, versão/data, autoridade superior, documentos dependentes e decisões que não pode contradizer. Documentos históricos devem exibir aviso de vigência e link para a fonte atual. Não manter cópias concorrentes de instruções operacionais.


## Painel de progresso

[PAINEL_DE_PROGRESSO.md](PAINEL_DE_PROGRESSO.md) é o registro oficial de status por capacidade e por onda, usando os estados 1 a 8 (planejada, especificada, implementada, testada, revisada em segurança, homologada, liberada, operacional). É atualizado a cada entrega integrada. Teste automatizado não equivale a homologação; revisão independente é pré-requisito do estado 5.

## 8. Diretrizes permanentes de execução (2026-12-09)

Vigentes até revogação expressa do responsável. Não alteram decisões arquiteturais; orientam *como* cada capacidade é entregue. A diretriz de superioridade competitiva está em [PARIDADE_COMPETITIVA.md §1A](PARIDADE_COMPETITIVA.md).

### 8.1 Entrega completa por capacidade (Definition of Done)

Planejar **todos** os requisitos antes de implementar e não fragmentar a entrega. Uma capacidade só é «concluída» com: regras e backend; dados consistentes; segurança, permissões e isolamento por tenant; interface funcional integrada; fluxos completos (inclusive erro e exceção); integrações com os demais módulos; histórico e auditoria; indicadores e relatórios; responsividade; testes automatizados e de ponta a ponta; verificação de regressão; documentação atualizada; critérios de aceitação demonstrados. Banco e testes de banco verdes **não** bastam. Não abrir nova auditoria geral sem motivo concreto; reaproveitar evidência; corrigir causa raiz com teste, regressão e documentação. Capacidade concluída só reabre por defeito real, regressão, risco de segurança/integridade ou requisito essencial não atendido.

### 8.2 Classificação das pendências

- **A — interna:** resolver na própria entrega.
- **B — dependência externa real** (provedor, conta, chave, certificado, autorização): preparar infraestrutura, adaptadores, simuladores, testes e documentação; reportar o que está pronto, o que depende de terceiros, qual ação/chave/conta/autorização é necessária e os próximos passos. **Simulação nunca é apresentada como integração real.**
- **C — melhoria não essencial:** vai ao Roadmap com justificativa e prioridade.

### 8.3 Níveis e três maturidades

Cada capacidade é medida em **maturidade técnica, de produto e de integração**, e situada em: **L1 Fundação · L2 Operacional · L3 Integrada · L4 Competitiva · L5 Diferencial** (escalas e pontuação em [MATRIZ_CAPACIDADES.md](MATRIZ_CAPACIDADES.md); a matriz usa 0–4 e é recalibrada para L1–L5 na próxima revisão, sem perder o histórico). Preservar o núcleo horizontal e a especialização vertical real. Benchmark competitivo é **permanente e direcionado** (documentação, demonstrações, preços, G2/Capterra/B2B Stack/Reclame Aqui/fóruns), distinguindo fato documentado, relato de usuário, inferência e hipótese, sem pesquisa interminável.

### 8.4 Sincronização GitHub × Supabase × Vercel e deploy

Monitorar continuamente a distância entre `main`, Supabase hospedado e produção e **avisar proativamente** quando houver marco coerente de deploy (marcos de produto/segurança, não contagem de PRs; nunca automático). **Nenhum deploy de produção sem autorização específica**; autorizações anteriores não se estendem. Autorizado o deploy, validar SHA, deployment, migrations, testes e runtime. Antes, uma verificação direcionada de compatibilidade (SHA de produção × `main`, migrations aplicadas × pendentes, código antigo × schema atual, rollback). Sem teste mutável no Supabase compartilhado; sem upgrade de plano, contratação ou infraestrutura nova sem autorização; sem operação destrutiva sem recuperação comprovada.

### 8.5 Assistant

O Bortys Assistant evolui para motor de execução (ações autorizadas, auditoria, aprovação) sobre as capacidades concluídas; não antecipa módulos incompletos.

