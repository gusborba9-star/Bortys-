# Fatia 11 — compartilhamento pontual da ficha com alguém de fora (2026-12-02)

Lacuna 5 do [comparativo de mercado](../COMPARATIVO_MERCADO_ONDAS_2_3.md).

## Mercado
O que se acha: link público que qualquer pessoa com o endereço abre (e que costuma não vencer), ou exportar PDF e mandar por e-mail, sem rastro e sem como desfazer. Em sistemas de saúde, o compartilhamento com outro profissional costuma exigir uma conta completa no sistema.

## O que o Bortys faz
- **Compartilha com uma pessoa, não com um link.** A pessoa entra com o e-mail da conta dela (o mesmo e-mail validado do convite). Quem tem o endereço, mas não é ela, não abre nada; para ele é igual a um compartilhamento que não existe.
- **Só o que a empresa escolhe:** pedidos, orçamentos, agendamentos e ordens de serviço, além do nome do cliente. Nunca telefone, e-mail, responsáveis, consentimentos ou conversas.
- **Vence sozinho** (1, 7, 14 ou 30 dias; o banco recusa mais de 31) e a empresa **revoga na hora**. Empresa suspensa fecha todos os compartilhamentos.
- **Registro de abertura:** a empresa vê quantas vezes e quando foi aberto, e o registro ninguém altera nem apaga (nem administrador do banco).
- **Sem escalada:** quem compartilha precisa ver o cliente (carteira incluída, o dono não herda a carteira de clínica) e só entrega seções que ele mesmo lê na empresa inteira. Nova permissão `customers.share`, que a proprietária dá ao papel que quiser.
- Quem recebe tem uma área «Compartilhados comigo» só de leitura. A ficha real do cliente continua fechada para ele.
- No máximo 20 compartilhamentos ativos por ficha. Cada compartilhar e revogar fica na auditoria da empresa (sem o e-mail).

## Decisões
- A pessoa de fora não vira membro da empresa e não ocupa vaga.
- O compartilhamento é da empresa: se quem compartilhou sai, ele continua valendo até vencer ou ser revogado por quem tem a permissão.
- Base legal e aviso ao titular sobre o compartilhamento são decisões do jurídico (pendência registrada, junto com a da custódia do prontuário).

## Testes
Banco: 9 testes (seções, contato nunca exposto, só a pessoa nomeada, vencimento, revogação e registro de aberturas, empresa suspensa, quem pode compartilhar e o que pode entregar, clínica, teto de ativos, registro imutável) e 24 proteções na auditoria, todas detectadas. App: 1 teste unitário, 2 de navegador (compartilhar, abrir, revogar, ficha real fechada) e 3 sabotagens.

## Próximo
União de cadastros duplicados. Depois, o fechamento da onda.
