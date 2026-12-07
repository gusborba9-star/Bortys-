# 4.1 — Perfil público da empresa (O3-11)

Fecha o escopo da Onda 3 («perfil público básico»). Estado: **implementado e testado** (estado 4) no banco e no app; sem homologação. Dados sintéticos; nenhum piloto.

## Definição de pronto
- A empresa tem **uma página pública** em `/p/<endereço>` com nome, apresentação, contato (telefone, WhatsApp, e-mail), cidade, endereço, horários, política de cancelamento e os **serviços que ela escolher** mostrar.
- Nada aparece sozinho: serviços, preços e indexação por buscadores são escolhas explícitas. Padrão: rascunho, sem preço, sem indexar.
- Quem está de fora lê a página **sem login e sem acesso a nenhuma tabela**. Endereço inexistente, rascunho, empresa suspensa e recurso retirado respondem **igual (404)**: sem enumeração.
- A Bortys libera por empresa (recurso `crm.public_profile`, desligado por padrão, T-10). Retirar o recurso esconde a página na hora e preserva o cadastro.

## O que o mercado entrega e o que o Bortys entrega
- **Mercado (Booksy, Trinks, Fresha, análise pública):** página de vitrine presa ao aplicativo do concorrente, endereço do tipo «marca/empresa», fotos e avaliações; o dado da página mora no produto deles e a empresa pouco controla o que é indexado.
- **Bortys:** página mínima e **segura por construção**: projeção fixa no banco (nunca identificador interno), seleção item a item dos serviços, preço só se pedido, não indexa por padrão, endereço trancado enquanto a página está no ar (um link divulgado não troca de dono), endereços de rota do produto reservados, cópia da empresa leva o perfil.

## Banco
- Tabelas `public_profiles` e `public_profile_services` (RLS, sem privilégio para nenhum papel; só funções).
- `save_public_profile` (rascunho), `publish_public_profile`, `set_public_services` (≤ 30, só serviços ativos do próprio catálogo, sem repetição), `my_public_profile` (permissão `access.manage`), `public_profile(slug)` (**única** função executável por `anon`).
- Publicar exige ao menos um contato e a empresa ativa. Telefone guardado só com dígitos. Auditoria sem o texto da página.

## Exceção declarada à regra «anon não tem privilégio»
`public.public_profile(text)` é a única exceção, declarada no registro de esquemas (`anonymousFunctions`, versão 9). Os testes provam: anon executa **exatamente uma** função, nenhuma tabela; a projeção é fixa; isolamento entre empresas; tentativas hostis (injeção, endereços malformados) não vazam nada. O app lê com um cliente sem cookies (`supabase/anon.ts`); o proxy abre `/p/<endereço válido>` só para GET/HEAD.

## Modelo de ameaças (resumo)
Enumeração de empresas (mesma resposta 404); vazamento de dado interno (projeção fixa); sequestro de endereço de rota (lista reservada, formato estrito); troca de endereço de página divulgada (trava enquanto no ar); publicação sem direito (gatilho no banco); tela de escrita sem sessão (proxy só abre leitura); indexação indevida (padrão `noindex`); texto livre em auditoria (só o endereço).

## Classificação da inteligência competitiva
- **A (crítico, feito):** nenhuma, a página nasce segura.
- **B (incorporado):** contato obrigatório para publicar; serviços escolhidos; preço opcional; política de cancelamento.
- **C (independente):** SEO básico (mapa do site), cache de borda.
- **D (futuro, fila do Blueprint):** formulário de pedido anônimo (exige captcha, externo), avaliações, portfólio/fotos (depende de armazenamento privado), página por unidade, domínio próprio, vitrine/marketplace.

## Telas
`/empresas/[conta]/perfil-publico` (situação, dados, serviços; só quem administra o acesso) e `/p/[endereço]` (pública). Tradução em inglês.

## Testes
`tests/test_public_profile.py` (15), `web/tests/profile.test.ts` (50), `web/e2e/test_z_profile.py` (visitante anônimo, rascunho, publicação, outra empresa, fora do ar, recurso retirado), 31 mutações e 7 sabotagens web.
