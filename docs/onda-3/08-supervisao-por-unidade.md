# Fatia 8 — o gerente enxerga a carteira da sua equipe (2026-12-02)

Lacuna 4 do [comparativo de mercado](../COMPARATIVO_MERCADO_ONDAS_2_3.md): só havia «compartilhado» ou «por profissional». Pet shop e assistência com gerente de loja, e clínica com coordenação, ficavam sem meio-termo.

## Mercado
Salesforce (hierarquia de papéis, equipes) e HubSpot (equipes e equipes aninhadas) deixam o chefe ver o que o time possui. Limites que encontramos: o acesso vem do cargo, não de uma permissão que se conceda e retire; o dono da empresa costuma ver tudo por ser dono; e não há rastro de quem olhou o registro do outro.

## Decisão de arquitetura (CTO)
Em vez de um terceiro modo de visibilidade, a supervisão é **uma permissão** (`customers.supervise`) somada ao modelo por profissional que já existe. Motivos: menos regras para errar e para auditar; funciona em qualquer negócio; e o gerente pode ser de uma unidade, de várias ou da empresa toda, só pela atribuição do papel.

## O que o Bortys faz
- **Gerente de unidade** vê os clientes de quem atende naquela unidade (quem tem atribuição de papel nela). Não vê os de outras unidades.
- **Supervisão da empresa toda** quando a permissão é atribuída à empresa.
- **A proprietária não vê tudo por ser proprietária.** Em clínica, o prontuário de um profissional não pertence ao dono da empresa. Só vê quem recebeu a supervisão de forma explícita por um papel; quem quer ver tudo usa a empresa «compartilhada».
- **Supervisionar é só enxergar.** Editar continua dependendo da permissão de escrita do papel.
- **Tem rastro:** toda consulta de quem não é responsável vai para o registro de leitura da fatia 3, marcada como acesso fora da própria carteira.
- A visão acaba sozinha quando a pessoa sai da unidade ou o vínculo do gerente é suspenso ou revogado. Em empresa compartilhada nada muda. Outra empresa nunca é alcançada.

## Testes
Banco: 8 testes (gerente de unidade, gerente da empresa, proprietária sem atalho, só ver, saída da unidade, outra empresa, empresa compartilhada, registro de leitura, vínculo suspenso) e 3 proteções novas na auditoria. Uma sabotagem era equivalente (a leitura já exige vínculo ativo) e foi descartada.

## Próximo
Compartilhamento pontual com prazo e somente-leitura; perfil de contador com visão de várias empresas; ficha única do cliente.
