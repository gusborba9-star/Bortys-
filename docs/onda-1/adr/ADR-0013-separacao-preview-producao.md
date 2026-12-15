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
