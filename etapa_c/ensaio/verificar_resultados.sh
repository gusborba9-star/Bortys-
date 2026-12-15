#!/usr/bin/env bash
# Verifica, de forma independente do código de saída dos ensaios, que os resultados existem, estão completos e consistentes.
# Reprova (saída 1) por: arquivo ausente/vazio, código de saída não numérico ou diferente de 0, contagem de aprovados diferente da esperada,
# qualquer FALHA, linha-resumo ausente ou inconsistente com as linhas de teste.
#   verificar_resultados.sh pg17|supabase|volume <arquivo> <código de saída do ensaio>
set -u
TIPO="${1:?tipo}"; F="${2:?arquivo}"; RC="${3-ausente}"; ERRO=0
EXPECT_PG17=68; EXPECT_SUPABASE=52; EXPECT_VOLUME_OK=5
rep() { echo "REPROVADO ($TIPO): $*"; ERRO=1; }
[ -s "$F" ] || { echo "REPROVADO ($TIPO): resultados ausentes ou vazios: $F"; exit 1; }
case "$RC" in ''|*[!0-9]*) rep "código de saída do ensaio ausente ou não numérico: '$RC'";; 0) ;; *) rep "o ensaio terminou com código de saída $RC";; esac
case "$TIPO" in
  pg17|supabase)
    if [ "$TIPO" = pg17 ]; then ESP=$EXPECT_PG17; PAD='^[A-Za-z0-9_-]+ +OK '; PADF='^[A-Za-z0-9_-]+ +FALHA '; else ESP=$EXPECT_SUPABASE; PAD='^[A-Z][0-9]+ +OK '; PADF='^[A-Z][0-9]+ +FALHA '; fi
    NOK="$(grep -cE "$PAD" "$F")"; NF="$(grep -cE "$PADF" "$F")"
    RES="$(grep -E '^=== RESUMO: [0-9]+ OK, [0-9]+ FALHA' "$F" | tail -1)"
    [ -n "$RES" ] || rep "linha === RESUMO ausente (ensaio incompleto)"
    ROK="$(sed -nE 's/^=== RESUMO: ([0-9]+) OK, ([0-9]+) FALHA.*/\1/p' <<<"$RES")"; RF="$(sed -nE 's/^=== RESUMO: ([0-9]+) OK, ([0-9]+) FALHA.*/\2/p' <<<"$RES")"
    [ "$NOK" = "$ESP" ] || rep "testes aprovados nas linhas: $NOK (esperado $ESP)"
    [ "$NF" = 0 ] || rep "$NF teste(s) com FALHA"
    [ "${ROK:--1}" = "$NOK" ] || rep "resumo ($ROK OK) inconsistente com as linhas ($NOK OK)"
    [ "${RF:--1}" = "$NF" ] || rep "resumo ($RF FALHA) inconsistente com as linhas ($NF FALHA)"
    echo "($TIPO) aprovados=$NOK reprovados=$NF esperado=$ESP resumo='${RES:-ausente}'";;
  volume)
    NOK="$(grep -c '^VOLUME OK ' "$F")"; NF="$(grep -c '^VOLUME FALHA' "$F")"; NNOVO="$(grep -cE '^NOVO  ' "$F")"; NERR="$(grep -E '^(NOVO  |verify.sql COMPLETO)' "$F" | grep -c 'ERRO')"
    [ "$NOK" = "$EXPECT_VOLUME_OK" ] || rep "verificações de volume aprovadas: $NOK (esperado $EXPECT_VOLUME_OK)"
    [ "$NF" = 0 ] || rep "$NF verificação(ões) de volume com FALHA"
    [ "$NNOVO" -ge 6 ] || rep "medições do método novo incompletas ($NNOVO de 6)"
    [ "$NERR" = 0 ] || rep "medição do método novo ou do verify.sql completo com ERRO"
    grep -q '^verify.sql COMPLETO' "$F" || rep "medição do verify.sql completo ausente"
    echo "(volume) aprovadas=$NOK reprovadas=$NF medicoes_novo=$NNOVO erros=$NERR";;
  *) rep "tipo desconhecido: $TIPO";;
esac
[ "$ERRO" = 0 ] && echo "APROVADO ($TIPO)" || exit 1
