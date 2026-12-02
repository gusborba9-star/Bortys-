# Fatia 7 — como a empresa chama a sua equipe (2026-12-02)

O vínculo do Bortys é entre o cliente e **uma pessoa da equipe**. Isso serve ao vendedor de uma loja, ao cuidador, ao técnico e ao médico, mas as telas falavam «profissional» para todos.

## Mercado
Salesforce e HubSpot falam «proprietário do registro» e «usuário» para qualquer negócio; renomear exige configuração administrativa de rótulos campo a campo. Sistemas verticais (clínica, pet shop, assistência) vêm com o vocabulário do nicho, mas não servem a quem tem outro negócio.

## O que o Bortys faz
- A **proprietária** escolhe, na tela da guarda, como a equipe é chamada: profissional, vendedor, cuidador, técnico ou atendente. Vale para a empresa toda.
- As telas de carteira, guarda e ficha do cliente passam a falar assim («Carteira por vendedor», «Clientes sem cuidador», «Técnicos responsáveis»), em português e em inglês.
- **É só rótulo:** não muda permissão, visibilidade nem regra. Só a proprietária muda (o banco recusa as demais pessoas, inclusive quem administra acessos), valor fora da lista é recusado, repetir o valor não gera registro e cada troca fica na auditoria (antes e depois). A coluna não é editável por fora da função.
- Qualquer integrante da empresa lê o rótulo; outra empresa não.

## Testes
Banco: 3 testes, 5 proteções na auditoria. App: 2 unitários, 1 de navegador, 3 sabotagens. Gates de contrato, migração e segredos limpos.

## Próximo
Estender o vocabulário às demais telas (agenda, orçamentos) quando elas existirem; união de duplicados; ficha única.
