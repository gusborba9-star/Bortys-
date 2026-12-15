# ADR-0013 — Banco principal + desenvolvimento isolado (arquitetura definitiva)

**Status:** decidido pelo responsável (diretriz consolidada de 2026-12-15); substitui a versão anterior deste ADR, que propunha um segundo projeto Supabase hospedado. **Estado de implantação:** decisão registrada; os controles marcados "pendente" não estão ativos.

## Decisão
1. O projeto Supabase hospedado existente (`bortys-teste`) é o **banco principal e a fonte oficial dos dados**. Não se cria nem se contrata outro projeto Supabase hospedado para desenvolvimento ou Preview.
2. Desenvolvimento, testes e homologação ocorrem em ambiente **isolado e descartável** (Supabase local + PostgreSQL local, dados sintéticos): migrations, RLS, políticas, ACLs, Auth, Storage, funções, gatilhos, extensões, Edge Functions aplicáveis, instalação limpa, atualização incremental e restauração.
3. **Preview** usa exclusivamente esse ambiente isolado (ou outro de homologação comprovadamente independente); **nunca** credenciais de Production. **Production** usa o banco principal com credenciais protegidas e só é publicado com autorização específica.
4. **Merge de código não autoriza alterar o banco principal.** A aplicação automática de migrations por merge (integração Supabase↔GitHub) deve ser desativada (**pendente: ação do responsável no painel**, não controlável por API).
5. Dados reais não são copiados para desenvolvimento sem autorização específica.

## Processo de mudança de banco
Desenvolver no isolado → versionar a migration → aplicar em banco descartável → testar instalação limpa e atualização incremental → validar segurança, compatibilidade e regressão → PR com evidências → aprovação e autorização específica → aplicar no principal (procedimento explícito e rastreável) → conferir (`drift_check`, `diagnostico_3a`) e atualizar a documentação.

## Estado atual × decisão (lacunas que impedem declarar "concluído")
| Critério | Estado | Evidência / lacuna |
|---|---|---|
| Desenvolvimento isolado do principal | **Atendido na prática**: a CI e os testes usam PostgreSQL e Supabase locais descartáveis | PG17 e Supabase local reais; nenhum teste escreve no hospedado |
| Preview sem acesso ao principal | **NÃO atendido**: as variáveis de Preview na Vercel apontam hoje para o mesmo projeto | Corrigir exige trocar variáveis de Preview (ação com autorização) e definir o ambiente de Preview isolado |
| Migrations sob controle | **NÃO atendido**: aplicação automática por merge ainda ativa | Painel do Supabase (responsável) |
| Preview em ambiente independente | Desenho na seção seguinte | Não implementado |

## Preview independente sem novo projeto hospedado (desenho)
Alternativas sem custo: (a) Preview da Vercel apontando para um **Supabase local exposto** não é viável (a Vercel não alcança a máquina local); (b) **Preview sem banco** (modo demonstração/estático com dados sintéticos embutidos e rotas de escrita desligadas); (c) homologação de interface **no ambiente local/CI** com navegador (já existe a suíte "ataques no navegador" contra Supabase real descartável). Recomendado: **(c) para homologação e (b) para a URL de Preview**, mantendo `deploymentEnabled` só em `previa/**`. Se o responsável quiser um Preview hospedado com Auth/Storage reais, a única via é um projeto hospedado, decisão **contrária** à diretriz atual; não será proposta sem pedido.

## Atualização (2026-12-15, alinhamento ao padrão do Ilê Conecta): Preview = API simulada + dados sintéticos
**Padrão reaproveitado (repositório `IleConecta`, lido sem alterar):** lá o app, sem as variáveis do Supabase, roda em modo demonstração com dados sintéticos (`mockData`) e as telas são validadas em teste com a API do Supabase simulada na fronteira de rede (nenhuma chamada sai). O Bortys aplica a mesma ideia no seu desenho: **o modo é decidido pelo ambiente, não por quem chama; a API simulada responde no lugar do banco; os dados são sintéticos e fixos; a CI prova o isolamento.** A diferença de forma é imposta pela arquitetura: o Bortys renderiza no servidor, então a simulação fica no ponto único que cria o cliente de dados (`createClient` e `createAnonymousClient`), e não no navegador.

**Arquitetura definitiva:** Desenvolvimento = Claude, Supabase local descartável. **Preview = Vercel, API simulada e dados sintéticos** (sem banco, sem rede, sem credencial). Production = Vercel + Supabase principal. Credencial de Production nunca é lida no Preview.

**Como funciona:** (1) `previewSimulated()` liga só com `VERCEL_ENV=preview` e sem `BORTYS_BACKEND=off`; (2) nesse modo `createClient`/`createAnonymousClient` devolvem `lib/preview/client.ts` **antes** de qualquer leitura de variável, e `readSupabaseEnv` continua recusando (`backendDisabled`); (3) leitura vem de `lib/preview/fixtures.ts` (empresa, unidade, módulos, clientes, catálogo, papéis; e-mails `.invalid`); (4) escrita responde sucesso **sem guardar nada**; (5) função ou tabela sem simulação responde `PREVIEW_UNSUPPORTED` em voz alta, nunca vazio inventado; (6) o proxy não cria cliente de banco, mantém CSP/noindex e recusa `/api/*` (webhooks e workers); e-mail e cobrança continuam desligados. `BORTYS_BACKEND=off` mantém o desligamento total (página explicativa, 503 a envios).
**Prévia não é backend permanente:** nada persiste, não há usuários, não há integração, e o conjunto de funções simuladas é a lista explícita em `fixtures.ts`; ampliar a cobertura é decisão por tela, com teste.
**Estado:** IMPLEMENTADO e TESTADO (unitário e sabotagens); HOMOLOGADO visualmente só após o deploy de Preview do PR; NÃO INTEGRADO; NÃO IMPLANTADO. As variáveis de Preview na Vercel **não foram removidas**: a implementação não depende delas para iniciar (a simulação não lê nenhuma), mas a remoção só ocorre após o PR estar integrado e com autorização.

### Complemento (2026-12-15, homologação funcional)
- **Detecção não manipulável:** o ambiente vem só de `process.env.VERCEL_ENV`, definido pela plataforma no servidor. Cabeçalhos, parâmetros e `Host` do pedido não participam; o teste de homologação envia esses sinais a um servidor em Production e confirma que não há simulação e que a página `/previa-indisponivel` não existe (login). Em Production o app tenta o banco (a armadilha local registra a conexão), o que prova que o contraste é real.
- **Isolamento comprovado em dois cenários**, no app compilado, com Chromium: (a) Preview com `SUPABASE_URL`/`SUPABASE_PUBLISHABLE_KEY` presentes apontando para um soquete-armadilha local: 0 conexões; (b) Preview sem elas. Ambos: sem erro de renderização, sem aviso de hidratação, sem requisição a outro host.
- **Indisponibilidade controlada:** erro `PREVIEW_UNSUPPORTED` (função, tabela, filtro ou segundo fator não simulados) vira o redirecionamento para `/previa-indisponivel`, nunca vazio nem dado inventado.
- **Observação:** `next start -H <endereço>` com `BORTYS_BACKEND=off` não responde (reescrita do proxy); a Vercel não usa `-H`, e a homologação sobe o app sem ele. Não afeta o modo simulado, que não reescreve.
- **Classificação:** IMPLEMENTADO e TESTADO; HOMOLOGADO localmente (falta o deploy de Preview); NÃO INTEGRADO; NÃO IMPLANTADO. Variáveis do Preview na Vercel: **mantidas**.
