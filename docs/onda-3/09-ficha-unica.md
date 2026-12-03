# Fatia 9 — ficha única do cliente: linha do tempo (2026-12-02)

Lacuna 9 do [comparativo de mercado](../COMPARATIVO_MERCADO_ONDAS_2_3.md): os dados existiam, faltava a visão.

## Mercado
CRMs (Salesforce, HubSpot) mostram a linha do tempo do contato, mas só do que o próprio CRM guarda. Sistemas de clínica, oficina e pet shop mostram o histórico de atendimento, em geral sem as conversas e os orçamentos, e a leitura de quem tem acesso parcial é mal definida (tela vazia sem explicar, ou erro). Em ambos, a busca do histórico completo costuma ser lenta em clientes antigos.

## O que o Bortys faz
- **Uma só linha do tempo na ficha**, da mais nova para a mais antiga: cadastro, responsáveis, consentimentos, pedidos, orçamentos (com valor na moeda do orçamento), agendamentos, ordens de serviço e conversas.
- **Respeita quem olha.** Roda com o papel de quem consulta: carteira (por profissional ou supervisão), permissões e unidade valem como em qualquer outra tela. O que a pessoa não pode ler simplesmente não aparece, sem avisar que existe, e cliente fora do alcance responde vazio, igual a inexistente.
- **Rápida em cliente antigo:** páginas de 50 (teto de 200 no banco), por data, com índice próprio por cliente e tempo. «Ver mais antigos» caminha para trás.
- **Português e inglês**, e valores desconhecidos aparecem como estão em vez de quebrar a tela.

## Testes
Banco: 5 testes (conteúdo e ordem, carteira alheia e dono, permissões parciais, outra empresa, página e cursor) e 6 proteções na auditoria. App: 3 unitários, 1 sabotagem, e o teste de navegador de consentimento agora confere a linha do tempo.

## Próximo
Compartilhamento pontual com prazo e somente-leitura; perfil de contador; união de duplicados. Conforme novos módulos nascerem (financeiro, estoque), eles entram na mesma linha do tempo.
