# Auditoria das proteções

Cada proteção do banco tem uma **sabotagem** em `mutations.py`: a mudança que a retira. A auditoria
aplica uma por vez numa cópia e exige que algum teste reprove. Se nenhum reprovar, a proteção não está
sendo testada.

## Regra

Proteção nova entra junto com a sua sabotagem. Trecho de SQL alterado sem sabotagem própria aparece
como aviso no resultado.

## Como roda

| Situação | O que é conferido |
|---|---|
| Pull request | suíte inteira no PostgreSQL 17 e as sabotagens atingidas pela mudança |
| Pull request com o rótulo `auditoria-completa` | suíte e todas as sabotagens |
| Entrada na `main` | suíte e todas as sabotagens |

O resultado que vale é o do passo `resultado`: reprova se qualquer parte falhar, for cancelada ou não rodar.

O passo `travas` roda antes de qualquer entrada na `main`:

- `tools/secret_scan.py`: recusa chaves, tokens, senhas em endereço de banco, arquivos sigilosos (`.env`, chaves, o arquivo comercial privado) e valores em reais em documentos, nos arquivos atuais e em cada linha e mensagem dos commits enviados. Cobre os formatos listados no script, não qualquer segredo: não substitui o cuidado de quem escreve.
- `tools/schema_check.py gate`: compara `contracts/schema-registry.json` com o da base.
- `tools/migration_check.py gate`: em `supabase/migrations`, migração já integrada não muda, não some e não é renomeada; a nova tem versão posterior; comando que apaga, renomeia ou desliga proteção exige o comentário `-- risco:` com o impacto e a volta. Lê o texto do SQL: não substitui a revisão da migração.

Se a trava de segredos acusar, trocar o segredo exposto vem antes de limpar o commit.

“Atingidas” são as sabotagens cujo comando SQL mudou, cujo teste mudou (inclusive um auxiliar
importado de outro arquivo) ou que são novas ou foram alteradas. Mudança em `conftest.py`, no script
do banco de teste, nas dependências, no fluxo da automação ou na própria auditoria confere todas.
Essa escolha não vê uma mudança que torne outra proteção redundante; quem vê é a auditoria completa.

## Como não se engana

- Antes de sabotar, os testes usados são rodados no código original: se já reprovam, nada é aceito.
- Sabotagem que apenas quebra o SQL é **inválida**, não detectada.
- Sabotagem cujo trecho sumiu do código é **obsoleta** e reprova a auditoria.
- Sabotagem retirada de `mutations.py` aparece como aviso.

## Na máquina local

```
pip install -r tools/requirements-test.txt
tools/test_db.sh -c tests/pytest.ini                  # suíte
python3 tools/audit/audit.py --affected origin/main   # só o que mudou
python3 tools/audit/audit.py --all                    # todas
python3 tools/audit/audit.py --only "nome" --update-detectors
```

`detectors.json` guarda o teste que detecta cada sabotagem, para rodá-lo primeiro. É só um atalho: se
ele não reprovar, roda o arquivo dele e depois a suíte inteira.

## Limite

A auditoria roda o código do próprio pull request, então quem altera a auditoria ou o fluxo altera o
resultado. Mudanças nesses arquivos precisam ser olhadas na revisão.


## Proteções adicionadas na correção final da Onda 1

A cobertura inclui consumo de liberação restrito à conta e aos proprietários congelados no bloqueio, além da aplicação de bloqueio administrativo a unidades já encerradas sem criar novo ciclo de encerramento. As sabotagens correspondentes devem ser executadas na auditoria completa.


### Mutação redundante removida

A mutação `bloqueio: provisionamento sem tenant confunde identidade` foi removida após análise do fluxo completo. Ela enfraquecia a pré-verificação de `platform_provision_tenant`, mas não alterava o resultado transacional: a inserção da empresa legal executa `guard_entity_blocks`, que repete a verificação de raiz e reverte a criação antes do commit. A proteção efetiva de titular bloqueado em nova conta permanece coberta pela mutação `bloqueio: conta nova do dono livre` e pelo teste `test_entity_block_and_new_accounts_of_the_same_owner`. A auditoria não deve contar uma mutação sem efeito observável como proteção independente.

## Regra: substituiu código, reaponte tudo que aponta para ele
Ao recriar uma função (`create or replace function`) em migração nova, no mesmo envio:
1. reaponte as sabotagens cujo trecho estava na versão antiga (`python3 tools/audit/dead_check.py` lista as mortas e reprova o CI);
2. procure testes, listas de superfície (`tests/test_isolation.py`), `db/down.sql` e o contrato que citem a função;
3. rode a auditoria só das sabotagens da área (`--only`) antes da suíte completa.
