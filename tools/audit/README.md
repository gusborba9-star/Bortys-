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
