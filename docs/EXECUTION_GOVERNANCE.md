# Governança de execução da Bortys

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
6. **Auditoria competitiva:** fonte de evidências e oportunidades, não autorização isolada para adicionar escopo.
7. **README e índices:** navegação e status; nunca contradizem as fontes acima.

A monetização oficial está no Blueprint, não em um arquivo independente: §§11 (modelo comercial), 25 (acessos), 29 (Assistant e créditos) e 44 (Control Center e governança comercial). Preços, franquias e limites identificados como hipótese não devem ser tratados como oferta validada.

## 2. Escopo de construção e pilotos

O escopo a construir é o conjunto aprovado no Blueprint e no Roadmap, incluindo capacidades universais, módulos, motores compartilhados, experiências Solo/Business, conectividade, inteligência, presença digital, relacionamento, marketplace e capacidades Enterprise/ecossistema previstas.

**Todo esse escopo deve estar implementado, integrado, testado, revisado em segurança e homologado antes dos pilotos externos.** A ativação por tenant é progressiva e controlada por ciclo de vida, dependências, entitlements, permissões, rollout e Control Center. Desativar para um tenant não equivale a excluir do escopo.

Os pilotos externos ocorrerão com 1 a 2 empresas de dois nichos distintos. Homologações internas, testes de contrato, ambientes de demonstração e testes de módulo podem ocorrer ao longo da construção; não são os pilotos externos da Onda 4.

Credenciais, contratos e certificações de terceiros são dependências explícitas. Não declarar conectores certificados ou integrações de produção sem evidência, e não simular autorização inexistente.

## 3. Como iniciar cada fatia

Antes de codificar, o agente deve localizar e citar internamente:
- seção do Blueprint que descreve a capacidade;
- item/gate correspondente do Roadmap;
- ADRs vigentes;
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
