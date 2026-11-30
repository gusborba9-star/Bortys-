# ADR-0011 — Escopo completo antes dos pilotos e eficiência de execução

- **Data:** 2026-11-30
- **Estado:** aceito
- **Responsável pela decisão:** fundador do produto
- **Supersede:** parcialmente a ADR-0010
- **Documentos operacionais:** ROADMAP, ROADMAP_ONDAS, Matriz de capacidades, dependências e execução e Governança de execução

## Contexto

A direção aprovada na D7 e reafirmada neste ADR é construir o escopo completo da Bortys antes dos pilotos, mantendo módulos com ativação governada pelo painel administrativo. A versão anterior da linha D7 no ADR-0001 continha uma inconsistência documental (MVP estreito/pilotos ao fim da Onda 3), corrigida nesta consolidação; não é uma decisão operacional válida. A ADR-0010 alterou essa sequência e passou a postergar capacidades para depois de pilotos iniciais.

A revisão posterior esclareceu que o problema observado não é necessariamente a amplitude do escopo. O Blueprint e o Roadmap já descrevem o produto, as capacidades, os contratos, as dependências e os critérios. O gargalo é o processo de construção: ciclos longos, reabertura de decisões, auditorias repetidas, mudanças de escopo durante a execução e validações redundantes.

Reduzir o produto para compensar ineficiência de execução criaria risco de arquitetura incompleta, retrabalho e perda de coerência comercial. A resposta correta é melhorar a engenharia e a governança de execução, não retirar capacidades aprovadas.

## Decisão

1. **Reafirmar a D7:** construir o escopo completo aprovado no Blueprint e no Roadmap antes de iniciar os pilotos externos.
2. **Pilotos externos:** realizar com 1 a 2 empresas de dois nichos distintos, inicialmente pet shop e assistência técnica/manutenção, conforme ADR-0001.
3. **Uma plataforma e um Core:** preservar a arquitetura horizontal, adaptativa e multiempresa. Solo e Business permanecem experiências comerciais sobre o mesmo Core, não produtos, bancos ou aplicações independentes.
4. **Escopo não é ativação:** todos os módulos e capacidades aprovados devem ser construídos, integrados e homologados antes dos pilotos. Sua disponibilização a cada tenant será controlada pelo ciclo de vida, dependências, entitlements, permissões, rollout e painel administrativo.
5. **MVP como marco técnico:** o fluxo operacional de ponta a ponta é um marco de integração e qualidade dentro da construção; não substitui nem reduz o escopo total, e não autoriza antecipar os pilotos antes das demais ondas.
6. **Sequência por dependências:** executar Onda 1 → Onda 2 → Onda 3 → Ondas 5 e 6 (paralelizadas quando contratos e dependências permitirem) → Onda 4 (pilotos).
7. **Capacidades externas:** implementar a camada e os adaptadores previstos. Credenciais, contratos, certificações ou autorizações de terceiros são gates externos explícitos; nunca marcar integração como homologada sem evidência do fornecedor. Recursos dependentes de autorização permanecem desativados.
8. **Invariantes preservados:** isolamento multi-tenant, autorização no servidor, integridade transacional/financeira, concorrência, idempotência, auditoria, LGPD, contratos versionados, proveniência e recuperação de falhas.
9. **Monetização:** a fonte oficial é o Blueprint, seções 11, 25, 29 e 44. Estrutura de assinatura, Solo/Business, direitos, módulos, add-ons, créditos, usage e Control Center devem ser arquitetados desde o início. Valores e franquias identificados como hipóteses continuam não homologados até validação comercial.
10. **Sem escopo implícito:** não adicionar funcionalidades ao Blueprint/Roadmap durante uma implementação sem registrar impacto, dependências, custo, testes e aprovação por ADR. Correções de defeitos e lacunas necessárias para cumprir requisitos existentes não são expansão de escopo.

## Protocolo de execução para reduzir tempo e retrabalho

1. **Uma leitura consolidada antes de cada onda:** mapear os itens do Roadmap, seções do Blueprint, ADRs, contratos, SQL existente, testes e dependências. Não repetir a auditoria se os artefatos não mudaram.
2. **Definition of Ready:** cada fatia inicia com requisito rastreável, comportamento esperado, contrato/API/schema, permissões, estados, erros, eventos, critérios de aceite e testes previstos.
3. **Congelamento da decisão:** depois de aprovada a Definition of Ready, a implementação não reabre decisões por preferência. Bloqueio ou contradição real gera uma solicitação objetiva de decisão, com impacto e alternativas.
4. **Execução vertical:** implementar a fatia de ponta a ponta (persistência, domínio, API, interface, autorização, auditoria, observabilidade e testes) sem deixar camadas desconectadas.
5. **Paralelização controlada:** dividir trabalho por módulos com ownership e contratos estáveis; não permitir edições concorrentes nas mesmas migrações, contratos ou arquivos centrais.
6. **Testes por impacto:** mudanças localizadas executam testes diretamente afetados e dependências; alterações em Core, identidade, RLS, permissões, eventos, billing, isolamento ou runtime de auditoria exigem suíte ampliada e sabotagens relacionadas. Mudanças estruturais, release e marcos de onda exigem suíte completa e auditoria de segurança completa.
7. **Uma revisão consolidada:** revisão independente por etapa, baseada em diff, testes, riscos e evidências. Não fazer rodadas repetidas de auditoria sem mudança de código ou evidência nova.
8. **Definition of Done:** código integrado, migração/reversão, testes, segurança, observabilidade, documentação e evidência anexados; item do Roadmap só é marcado após cumprir todos os critérios.
9. **Fechamento da etapa:** registrar commit, artefatos, testes executados, resultados, pendências reais e próximo bloco. Não reabrir etapa concluída por melhorias opcionais.
10. **Instruções ao agente de implementação:** Blueprint/Roadmap/ADRs vigentes são fontes de verdade. O agente deve localizar a especificação antes de codificar, implementar o que está aprovado, não redesenhar produto nem criar escopo por iniciativa própria.

## Consequências

### Positivas
- preserva a ambição horizontal e a coerência de produto;
- evita reconstruir arquitetura para capacidades já previstas;
- permite testar módulos internamente à medida que ficam prontos;
- reduz ciclos improdutivos e auditorias repetidas;
- entrega aos pilotos um produto integrado, não um conjunto de promessas ou módulos ausentes.

### Custos e controles
- maior investimento antes da validação externa;
- maior necessidade de coordenação, automação e paralelização por contratos;
- risco de construir recursos sem credenciais ou homologação de terceiros, mitigado por sandbox, mocks contratuais, testes de contrato e estados explícitos de maturidade;
- o piloto final ainda pode revelar defeitos e ajustes, mas não será usado para postergar capacidades já aprovadas.

## Documentos afetados

- README: atualizar a direção e apontar fontes vigentes.
- Blueprint: eliminar a interpretação de MVP estreito como redução do produto; manter o Blueprint como autoridade de produto/arquitetura.
- Roadmap: manter o backlog completo e ordenar as fases para que os pilotos sejam o último gate.
- Plano de Ondas: executar as Ondas 1, 2, 3, 5 e 6 antes da Onda 4.
- Matriz de execução: preservar o caminho histórico do arquivo, mas substituir a redução de escopo por matriz de dependências e execução.
- Escopo MVP da Onda 1: manter os fluxos do núcleo como referência técnica, não como escopo total dos pilotos.
- ADR-0010: marcar como parcialmente supersedido; preservar decisões compatíveis como histórico.

## Critério de revisão

Reabrir esta decisão somente diante de evidência material de inviabilidade, mudança aprovada de estratégia comercial, dependência externa impeditiva ou risco arquitetural/segurança que exija alteração. Lentidão causada por retrabalho, auditoria redundante ou execução mal delimitada deve ser tratada no processo, não por redução do escopo.
