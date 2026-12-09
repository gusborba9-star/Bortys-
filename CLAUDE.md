# Bortys — Instruções obrigatórias para Claude Code

Antes de analisar, planejar ou alterar código, leia nesta ordem:

1. [Governança de execução](docs/EXECUTION_GOVERNANCE.md) — processo obrigatório e autoridade documental.
2. [Blueprint](docs/BLUEPRINT.md) — definição autoritativa do produto e da arquitetura.
3. [Roadmap](docs/ROADMAP.md) — backlog completo, prioridades, dependências e gates.
4. [Plano de Ondas](docs/ROADMAP_ONDAS.md) — sequência efetiva de construção.
5. [Matriz de capacidades e execução](docs/EXECUTION_REDUCTION_MATRIX.md) — profundidade, dependências e sequência.
6. [Paridade competitiva](docs/PARIDADE_COMPETITIVA.md) — diretriz permanente, critério de aceitação por segmento e registro de lacunas.
7. [Índice da Onda 1](docs/onda-1/README.md) e os contratos/ADRs relevantes para a tarefa.

## Decisões que não podem ser reinterpretadas

- Construir e homologar o escopo completo aprovado no Blueprint e no Roadmap antes dos pilotos externos.
- Os pilotos externos acontecem na Onda 4, depois das Ondas 1, 2, 3, 5 e 6, conforme dependências.
- O MVP é um marco técnico de integração do fluxo operacional; não é redução do escopo nem autorização para pilotar antes das demais ondas.
- A ativação progressiva pelo Control Center controla disponibilidade, rollout, direitos e permissões. Não é justificativa para deixar capacidades aprovadas sem implementação.
- Bortys Solo e Bortys Business são experiências sobre o mesmo Core, não produtos, bancos ou aplicações independentes.
- Não criar versões por nicho nem duplicar motores compartilhados.
- Não reabrir decisões aprovadas por preferência. Só propor mudança quando houver evidência técnica, regulatória, comercial ou operacional nova; registrar em ADR e reconciliar todos os documentos afetados.
- ADR-0010 é histórico e parcialmente supersedido. ADR-0011 registra a direção vigente. ADR-0001 mantém D1–D6 e D7 corrigida conforme ADR-0011.

## Diretrizes permanentes (2026-12-09)

- Entrega completa por capacidade (Definition of Done), pendências A/B/C, níveis L1–L5 com três maturidades, monitoramento main × Supabase × produção e regra de deploy: [Governança §8](docs/EXECUTION_GOVERNANCE.md).
- Superioridade competitiva, otimização e diferenciação com evidência: [Paridade §1A](docs/PARIDADE_COMPETITIVA.md).
- **Nunca** fazer deploy de produção sem autorização específica e atual; simulação nunca é apresentada como integração real.

## Método obrigatório de execução

1. Antes de codificar, produza Definition of Ready: problema/jornada, comportamento esperado, regras, exceções, permissões, dados, contratos, dependências, critérios de aceite, testes, observabilidade e impacto documental.
2. Faça uma única revisão consolidada da etapa. Não repita auditorias sem alteração de código, falha, mudança de requisito ou evidência nova.
3. Implemente fatias verticais integradas; paralelize apenas com contratos estáveis, ownership e limites de arquivo/módulo definidos.
4. Preserve invariantes de tenant, RBAC, RLS, auditoria, idempotência, concorrência e integridade financeira. Não enfraqueça testes para reduzir CI.
5. Use seleção de testes e sabotagens por impacto. Mudanças em identidade, isolamento, autorização, RLS, entitlements, ledger, eventos privilegiados ou motor de auditoria exigem a cobertura ampliada definida na governança. Full runs nos marcos de integração, release e alterações do próprio motor de auditoria.
6. Não marque itens como concluídos com base em documentação, schema de referência ou feature flag. Exija código integrado, testes e evidência de homologação.
7. Atualize Blueprint/Roadmap/ADRs/índices de forma coordenada quando uma decisão ou contrato mudar. Não deixe guias concorrentes.

## Estado real do repositório e do ambiente

- `supabase/migrations` contém as migrações do modelo e `tests` os testes; isso não é, por si só, uma aplicação nem prova de implantação.
- O projeto Supabase `bortys-teste` é o banco definitivo provisório ([ADR-0012](docs/onda-1/adr/ADR-0012-banco-unico-provisorio-e-migracoes.md)): as migrações são aplicadas pela integração com o GitHub quando entram na `main`; só dado sintético. Confira o estado atual no próprio projeto antes de afirmar.
- `web/` contém o app em construção (login, sessão no servidor, leitura isolada, acessos e painéis de módulos), com prévia na Vercel fechada a quem não entra na Vercel ([etapa 4](docs/onda-2/02-hospedagem.md)); nenhuma produção foi liberada (a primeira publicação saiu rotulada como produção pela Vercel e só responde erro). Há convite, aceite, suspensão, revogação, papéis e segundo fator da equipe ([etapa 5](docs/onda-2/03-acessos.md)) e os painéis de ativação de módulos, da empresa e da Bortys ([etapa 6](docs/onda-2/04-paineis.md)). O banco entrega eventos com um worker próprio, rodando a cada minuto, com painel da fila para a equipe ([etapa 7](docs/onda-2/05-eventos-e-observabilidade.md)), e cada pessoa escolhe idioma (português ou inglês) e tema ([etapa 7](docs/onda-2/06-temas-e-idiomas.md)). A cópia de segurança do que a Bortys possui (`tools/backup.py`) foi restaurada em banco novo e conferida ([etapa 8](docs/onda-2/07-copia-e-restauracao.md)); a cópia das contas é a do plano do Supabase. Regra: uma prévia fechada na Vercel ao fim de cada onda; produção e plano pago só no mercado real. Não há módulo de negócio liberado, Control Center completo (provisionamento, limites, bloqueios), envio de e-mail, recuperação de acesso nem fluxo operacional na aplicação. Não declare essas capacidades implementadas. Ver [etapa 3](docs/onda-2/01-aplicacao.md).
- Registre versão, ambiente e commit de qualquer resultado de teste. Resultado antigo ou de banco temporário não prova homologação do estado atual.
- Não aplique SQL no Supabase, não altere dados persistentes, não faça merge de PR, não publique deploy nem altere segredos sem autorização explícita do responsável.
- A fonte comercial é o arquivo privado `bortys-valores-comerciais-privado.md`, mantido fora do GitHub. Não copie, recrie ou resuma preços, franquias, add-ons ou condições comerciais no repositório. Blueprint §§11, 25, 29 e 44 descrevem mecanismos, não os valores privados.
- Não inclua credenciais, dados pessoais ou segredos no repositório. Valores comerciais só entram em artefatos de produto após validação e aprovação expressa.

## Regra para conflitos

Se este arquivo, a governança, o Blueprint, o Roadmap, um ADR ou a matriz parecerem contraditórios, interrompa a alteração dependente, identifique a decisão e os documentos afetados e proponha uma reconciliação. Não escolha silenciosamente o documento mais conveniente.
- Antes de construir cada etapa, confronte o Blueprint com o que os grandes consolidados praticam (como a empresa recebe o sistema, direciona filiais, entrega acessos e faz a gestão) e registre lacunas e diferenciais: ver [docs/COMPARATIVO_MERCADO_ONDAS_2_3.md](docs/COMPARATIVO_MERCADO_ONDAS_2_3.md). Mudança de arquitetura vai ao responsável.
