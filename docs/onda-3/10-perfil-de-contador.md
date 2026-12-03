# Fatia 10 — perfil de contador e consultor externo (2026-12-02)

Lacuna §3.1 do [comparativo de mercado](../COMPARATIVO_MERCADO_ONDAS_2_3.md). O Blueprint não citava contador; no Brasil ele costuma decidir a ferramenta de muita micro e pequena empresa.

## Mercado
Conta Azul vende licença para escritório contábil; Aegro, Cora e QuickBooks têm «perfil contador». Em geral o acesso é de uma empresa por vez, sem prazo (fica aberto até alguém lembrar de tirar) e sem uma visão que junte as empresas atendidas.

## O que o Bortys faz
- **Convite de contador em um passo.** A empresa digita o e-mail; o Bortys cria o papel «Contador» (só lê financeiro, catálogo e estoque; não vê clientes, conversas nem auditoria) e gera o link. Quem convida precisa ter esses acessos: ninguém dá mais do que tem.
- **Acesso com prazo que vence sozinho** (30, 90, 180 ou 365 dias, contados do aceite, ou sem prazo). Vencido, a pessoa deixa de ver a empresa na hora, sem ninguém precisar lembrar. A empresa estende, encurta ou tira o prazo depois; cada troca fica registrada. Vale também para qualquer pessoa da equipe, não só contador. A proprietária não recebe prazo (a empresa não fica sem proprietária) e ninguém muda o próprio prazo.
- **«Minhas empresas»:** uma tela com todas as empresas em que a pessoa lê o financeiro, lado a lado, com entradas, saídas e lançamentos do período (7, 30, 90 ou 365 dias), por moeda. Roda com o papel de quem consulta: empresa sem acesso ao financeiro não aparece. O atalho só surge para quem atende mais de uma empresa.
- Nenhuma conta nova: é a mesma identidade com um vínculo por empresa.

## Decisões
- O papel não inclui auditoria: o registro de auditoria pode conter dado pessoal de clientes.
- O e-mail do convidado não vai para o registro de auditoria.
- Se a empresa já tinha um papel com a chave `accountant`, o convite o usa como está (a regra de «não dar mais do que se tem» continua valendo).

## Testes
Banco: 9 testes (leitura do financeiro e nada pessoal, papel criado uma vez e registro sem e-mail, prazo que vence, visão de várias empresas e moedas, empresa sem financeiro, entradas inválidas e quem não pode convidar, prazo trocado e registrado, alvos e autores errados, retorno de quem foi revogado) e 16 proteções na auditoria, todas detectadas. App: 1 teste unitário, 2 de navegador (duas empresas de ponta a ponta) e 3 sabotagens.

## Próximo
Compartilhamento pontual somente-leitura de um cliente ou documento (reaproveita o prazo desta fatia); união de duplicados; estender a visão do contador a indicadores além do financeiro conforme os módulos nascerem.
