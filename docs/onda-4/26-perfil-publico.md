# 4.1 — Perfil público da empresa (O3-11)

Estado: **base implementada e testada** (estado 4); sem homologação. A **evolução comercial** (seção «Fila comercial») está planejada em tarefas próprias e não faz parte do estado 4 desta entrega. Isto não encerra a Onda 3 (ver painel: O3-4 `.xlsx`, O3-9 reconciliação e homologação externa seguem abertos). Dados sintéticos; nenhum piloto.

## Definição de pronto
- A empresa tem **uma página pública** em `/p/<endereço>` com nome, apresentação, contato (telefone, WhatsApp, e-mail), cidade, endereço, horários, política de cancelamento e os **serviços que ela escolher** mostrar.
- Nada aparece sozinho: serviços, preços e indexação por buscadores são escolhas explícitas. Padrão: rascunho, sem preço, sem indexar.
- Quem está de fora lê a página **sem login e sem acesso a nenhuma tabela**. Endereço inexistente, rascunho, empresa suspensa e recurso retirado respondem **igual (404)**: sem enumeração.
- A Bortys libera por empresa (recurso `crm.public_profile`, desligado por padrão, T-10). Retirar o recurso esconde a página na hora e preserva o cadastro.

## O que o mercado entrega e o que o Bortys entrega
- **Mercado (Booksy, Trinks, Fresha, análise pública):** página de vitrine presa ao aplicativo do concorrente, endereço do tipo «marca/empresa», fotos e avaliações; o dado da página mora no produto deles e a empresa pouco controla o que é indexado.
- **Bortys:** página mínima e **segura por construção**: projeção fixa no banco (nunca identificador interno), seleção item a item dos serviços, preço só se pedido, não indexa por padrão, endereço trancado enquanto a página está no ar (um link divulgado não troca de dono), endereços de rota do produto reservados, cópia da empresa leva o perfil.

## Banco
Migrations `20261207120000_public_profile.sql` e `20261207130000_public_profile_review.sql` (cor de destaque e limite de leitura).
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

## Revisão (segunda passada)
- **404 uniforme:** o proxy abre `GET/HEAD` em qualquer `/p/<um segmento>`; a página decide e responde 404 (endereço malformado, inexistente, rascunho…). Nada de redirecionar a visitante para o login.
- **Abuso da leitura anônima (chamada direta ao Supabase, fora da Vercel):** `public_profile` conta chamadas por minuto, **sem usar IP nem cabeçalho** (forjáveis): balde por empresa publicada (300/min), um balde único para endereços inexistentes (varredura não cria linhas) e teto global (3000/min); excesso devolve 53400. Sem CAPTCHA na leitura: não há ganho (a página é pública por desenho) e ele quebraria SEO e compartilhamento. Limite por visitante e WAF ficam na borda (dependência externa: autorização de regras de WAF na Vercel). Risco conhecido: quem esgotar o teto de uma empresa a deixa fora do ar por até um minuto; aceito frente a proteger o banco, e visível em log.
- **Uma consulta por pedido:** `publicProfile` é memoizada (`cache`), os metadados e a página dividem o resultado.
- **Cache e metadados:** a resposta é `private, no-store`; ao despublicar, suspender ou retirar o recurso a página responde 404 no pedido seguinte e os metadados voltam ao padrão sem indexar. Testado de ponta a ponta.
- **Apresentação:** cabeçalho com nome, frase e cidade; botões de WhatsApp, ligar e e-mail (o principal é o primeiro disponível); compartilhar (menu do aparelho ou cópia do link); cartões de sobre, contato, serviços (preço só se pedido), onde e quando (com «como chegar») e política; cor de destaque em **lista fechada** (azul, verde, grafite, vinho, laranja; contraste ≥ 4,5 nos dois temas, testado); mobile-first, alvos de toque de 2,75 rem, sem JavaScript obrigatório (só o botão de compartilhar); Open Graph e `twitter:card`; dados estruturados `LocalBusiness` **só** se a empresa liberou a indexação (com `<` escapado).

## Fila comercial (separada do que está entregue)
Classificação: **R** = correção necessária agora (feita); **A** = aperfeiçoamento da O3-11 (feito); **C** = evolução comercial posterior (tarefa própria); **D** = diferencial competitivo futuro.
| Item | Classe | Observação |
|---|---|---|
| 404 sem login, limite anti-abuso, consulta única, metadados | R | Feitos |
| Cor, botões, compartilhar, Open Graph, dados estruturados | A | Feitos |
| Captação protegida (pedido de contato, orçamento, agendamento) → registro operacional | C1 | **C1a e C1b feitas** (pedido protegido, caixa de entrada, conversão em cliente + solicitação + orçamento rascunho); confirmação do contato e Turnstile pendentes (dependem de terceiros); ver abaixo |
| Logotipo e imagem de capa | C2 | Exige armazenamento privado/público e varredura (externos) |
| Blocos por segmento (campos que cada nicho mostra) | C3 | Modelo de «blocos» configuráveis sobre os mesmos dados; sem página por nicho |
| Mapa do site, cache de borda | C4 | Depende de domínio |
| Métricas de visita e conversão | C5 | Contagem agregada sem identificar visitante |
| Página por unidade, domínio próprio | D | Depende de domínio e do modelo de unidades |
| Avaliações reais após o serviço, portfólio | D | Avaliação só de cliente com atendimento comprovado no Bortys |
| Pagamento e sinal online | D | Depende de provedor de pagamento (Onda 5) |
| Bortys Assistant respondendo na página | D | Depende do Assistant |
| Marketplace | D | Quando ativado |

### C1a entregue (construída e testada; sem homologação)
- `request_public_contact` (única outra função de `anon`) grava o pedido em `public_contact_requests` (recurso `crm.public_contact`, desligado por padrão; tabela com RLS, sem privilégio direto, expira em 90 dias, aceito não expira). Resposta só `{ok}`/`invalid`/`unavailable`; formato é validado **antes** de qualquer consulta, então um erro não revela se o endereço existe.
- Camadas: limite global, por empresa (20/min, 60/h), por contato (3/dia) e por endereço desconhecido; campo-isca e tempo mínimo de preenchimento (descartados em silêncio, com resposta igual); reenvio idêntico não duplica; link na mensagem ou mesma mensagem de contatos diferentes na hora → **quarentena** (aba à parte, liberar ou descartar); consentimento obrigatório e versionado (`contato-v1`, texto-rascunho a aprovar pelo jurídico).
- Equipe (permissão `customers.write`): caixa de entrada com abas, aceitar/descartar/liberar, contador de pendentes; auditoria sem dado pessoal; exportação da empresa inclui a tabela (sem a chave de contato).
- Limites honestos: aceitar só marca o pedido (C1b o converte em cliente + orçamento/agendamento); sem confirmação por e-mail/WhatsApp (precisa de provedor); sem Turnstile (precisa de conta externa); Preview e Produção compartilham o mesmo Supabase.
- Testes: `tests/test_public_contact.py`, `web/tests/contact.test.ts`, `web/e2e/test_z_contact.py`, 31 sabotagens de banco e 7 de web (C1a); `tests/test_public_contact_convert.py` (9), 23 sabotagens de banco e 6 de web (C1b).

### C1b entregue: do pedido ao cliente, sem digitar de novo (construída e testada; sem homologação)
- `convert_public_contact`: **um passo, atômico e idempotente**. Cria (ou reaproveita) o cliente, grava a solicitação no funil comum com a origem `public_profile` e, se a equipe marcar, o orçamento **em rascunho** já com o serviço pedido (preço do catálogo). Converter de novo devolve o mesmo resultado e não cria nada; o vínculo (cliente, solicitação, orçamento) fica no pedido e não muda.
- **Ambiguidade resolvida por gente**: se o telefone ou o e-mail já batem com um cadastro **que quem converte pode ver** (a carteira de outro profissional não aparece nem conta), o banco recusa até a equipe escolher usar o existente ou confirmar «é outra pessoa». Cadastro novo guarda `perfil_publico` + o código do pedido como origem (a mesma lógica da importação).
- **Nada vira compromisso**: orçamento nasce rascunho; agendamento continua sendo escolher o horário na agenda; cliente de outra pessoa jurídica que a unidade, pedido em quarentena, descartado ou vencido não convertem.
- Permissões: `customers.write` + `requests.write` na unidade (+ `quotes.write` se gerar orçamento). Auditoria sem dado pessoal. Eliminação física do cliente apaga os pedidos que viraram o cadastro dele; convertidos vencem em 90 dias (os dados já vivem no cadastro).
- Pesquisa desta rodada (fatos verificados nas páginas oficiais da Jobber): a conversão de pedido em orçamento abre a tela de criação com os dados do pedido numa gaveta lateral, e a informação **não** passa para as linhas do orçamento. Relatos de usuários (fórum da Jobber, não generalizáveis): cadastros e endereços duplicados criados por formulários de pedido, e o aviso «cliente já existe» chegando ao visitante. Inferência: o ponto fraco é a conversão não ser decisão da equipe com o cadastro existente à vista. Não houve coleta nova sobre Omie/Conta Azul/Bling para este fluxo (as reclamações recentes do Reclame Aqui sobre Conta Azul tratam de importação de vendas e cobrança, não de formulário público).
- Limites: sem confirmação do contato por e-mail/WhatsApp (provedor) e sem Turnstile (conta externa); consentimento do formulário vale só para responder ao pedido (não é consentimento de marketing, que continua sendo registrado à parte); agendamento direto com disponibilidade é a próxima etapa da jornada.

### C2 entregue: agendamento público com disponibilidade real (construída e testada localmente; sem homologação; em produção desde o deploy de 2026-12-09, `89dcb5f`)
- **Um só motor de agenda**: a reserva grava em `bookings` (a mesma agenda); a exclusão `bookings_no_double` do banco é o árbitro definitivo. `app.slot_fits` é a definição única de «horário livre» (unidade ativa, profissional ativo e habilitado no serviço, escala semanal, horário da unidade, ausências, reservas e **retenções válidas**, folgas do serviço), usada tanto para oferecer horários quanto para revalidar na confirmação.
- **Dois modos por empresa e por serviço** (`public_booking_policy`, `public_booking_services`): «Solicitar atendimento» (nunca confirma sozinho) e «Reservar horário» (serviço → profissional ou qualquer habilitado → horários reais → dados → **retenção de 5 min a 24 h** até a equipe confirmar ou recusar). Confirmação automática **não** foi entregue: exigiria criar cliente a partir de dado anônimo sem aprovação humana (regra comercial ainda não decidida).
- **Concorrência**: 6 requisições simultâneas no mesmo horário geram exatamente 1 reserva; o banco devolve «tomado» às demais. Retenção expira sozinha (varredura ao consultar/reservar/listar); horário volta à oferta após expirar, recusar ou cancelar; confirmar revalida (ausência criada depois bloqueia); expirada/cancelada nunca confirma; repetição com a mesma chave devolve a mesma reserva (idempotência); teto de 50 retenções públicas por empresa; suspeito vai para quarentena **sem segurar horário**.
- **Privacidade**: a visitante vê só horários livres e o nome público do profissional (`resources.public_label`), nunca o recurso interno, outros clientes ou motivos de ausência. Status da reserva só pela chave secreta da própria visitante.
- **Integração C1a/C1b**: reserva cria pedido de contato do tipo reserva ligado ao `booking`; ao confirmar, usa `convert_public_contact` (cliente novo ou existente escolhido pela equipe, sem duplicar, sem vazar carteira alheia, origem `public_profile`), **sem orçamento nem cobrança**. A reserva confirmada aparece na agenda normal; pendentes ficam na caixa de pedidos (sem agenda ou inbox paralelos). Auditoria sem dado pessoal. Regressão corrigida durante a construção: a guarda de pedidos convertidos foi recriada a partir da versão C1b.
- **Configuração da equipe**: tela `agenda/disponibilidade` (política, modo por serviço, horário da unidade, profissionais com nome público/serviços/escala, ausências) — recurso `scheduling.public_booking` desligado por padrão.
- **Pesquisa (fatos verificados)**: Jobber (página oficial de agendamento online): antecedência mínima, intervalo entre horários, horários por membro da equipe, folgas/deslocamento, confirmação automática por padrão e aprovação opcional só para avaliações; membro atribuído aleatoriamente; um evento de calendário **não** bloqueia a pessoa (só visita/tarefa); a página não explica como evita reserva dupla. Trinks (ajuda): página não acessível nesta rodada — **a confirmar**. Fresha (divulga disponibilidade em plataformas de IA, segundo a documentação, e lista de espera) e Square (política de cancelamento): **não lidos nesta rodada — a confirmar**. Inferência: o diferencial do Bortys é o árbitro único no banco e a retenção com validade, que evitam reserva dupla e agenda paralela.
- **Classificação das capacidades**: lista de espera = pequena evolução (reusa retenções/pedidos); notificações ao visitante (e-mail/WhatsApp) = estruturalmente suportada, depende de provedor externo; sinal/política de cancelamento = pequena evolução + regra comercial; recorrência e pacotes/multi-serviço = futuro (hoje 1 serviço por reserva); multi-profissional/recurso = estruturalmente suportado (alocação por profissional habilitado); **agendamento conversacional pelo Bortys Assistant = decisão arquitetural registrada**: o Assistant consumirá as mesmas funções (`public_booking_slots`/`request_public_booking`), sem segundo motor; APIs/canais externos = futuro.
- **Limites/riscos residuais**: sem aviso ao visitante (provedor), sem Turnstile (conta externa), o balde global `public_booking:read` (600/min) pode ser esgotado por um atacante, a URL de status carrega uma chave secreta, texto de consentimento `reserva-v1` pendente de aprovação jurídica.
- Testes: `tests/test_public_booking.py` (18), `web/tests/booking.test.ts`, `web/tests/availability.test.ts`, `web/e2e/test_zz_booking.py`, ~55 sabotagens de banco e 10 de web. Migração `20261207160000` (fora de produção até autorização).

### Especificação original da captação protegida (C1)
- Uma função anônima nova (`request_public_contact`) que grava um **pedido** (nome, contato, mensagem curta, serviço de interesse opcional, tipo: contato, orçamento ou agendamento) na fila da empresa; nunca devolve dado interno.
- Proteções em camadas (padrão que falta ao Jobber, onde há relato de spam): limite por empresa e por contato no banco (como na leitura); campo-isca e tempo mínimo de preenchimento; tamanho máximo e validação no banco; **confirmação do contato** (código por e-mail ou WhatsApp) antes de o pedido entrar na caixa da equipe; quarentena para pedidos suspeitos; consentimento explícito e base legal registrados (LGPD), com texto aprovado pelo jurídico; Turnstile (ou equivalente) só no envio, jamais na leitura, **depende de contas externas**.
- Destino: o pedido vira `channel_request`/lead da empresa e, aceito, cliente + orçamento ou agendamento, sem digitação dupla. Recurso avulso próprio (desligado por padrão).

## Pesquisa competitiva (resumo desta rodada)
Fresha e Booksy ligam o perfil ao Reserve with Google e ao marketplace, mas a marca da empresa se dilui e o perfil é igual para todo segmento. A Jobber leva a solicitação de orçamento direto ao fluxo de trabalho (ponto a igualar), mas há relatos de spam no formulário (ponto a superar). Calendly serve a reuniões, não a serviço com preço. Doctoralia compara profissionais lado a lado. Parte dos itens (Trinks, Simples Agenda, Housecall Pro) não foi confirmada nas páginas oficiais e fica marcada «a confirmar». Oportunidades: perfil adaptativo por segmento sobre os mesmos dados; funil único visitante→cliente→orçamento→pagamento; marca da empresa em primeiro lugar; anti-abuso em camadas; conversão ativa (recompra, avaliação real).

## Testes
`tests/test_public_profile.py` (18), `web/tests/profile.test.ts`, `web/tests/theme.test.ts` (contraste das cores), `web/e2e/test_z_profile.py` (visitante anônimo, rascunho, publicação, cor, indexação, outra empresa, fora do ar, recurso retirado, endereços malformados), mutações e sabotagens web dedicadas.
