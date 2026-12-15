#!/usr/bin/env bash
# Prova que o verificador REPROVA: usa entradas adulteradas de propósito e exige saída diferente de 0 em cada uma.
set -u; V="$(cd "$(dirname "$0")" && pwd)/verificar_resultados.sh"; T="$(mktemp -d)"; F=0
bom() { { for i in $(seq 1 64); do echo "T$i    OK     teste $i"; done; echo "=== RESUMO: 64 OK, 0 FALHA"; } > "$T/pg.txt"
        { for i in $(seq 1 52); do echo "V$i      OK     verificação $i"; done; echo "=== RESUMO: 52 OK, 0 FALHA"; } > "$T/sb.txt"
        { echo "NOVO  1";echo "NOVO  2";echo "NOVO  3";echo "NOVO  4";echo "NOVO  5";echo "NOVO  6"; echo "verify.sql COMPLETO"; for i in 1 2 3 4 5; do echo "VOLUME OK    c$i"; done; } > "$T/vol.txt"; }
espera() { # descrição, esperado (0 ou 1), comando...
  local d="$1" e="$2"; shift 2; "$@" > /dev/null 2>&1; local r=$?; [ "$r" = "$e" ] || { echo "AUTOTESTE FALHOU: $d (saída $r, esperado $e)"; F=1; }; [ "$r" = "$e" ] && echo "autoteste ok: $d (saída $r)"; }
bom
espera "controle positivo pg17" 0 "$V" pg17 "$T/pg.txt" 0
espera "controle positivo supabase" 0 "$V" supabase "$T/sb.txt" 0
espera "controle positivo volume" 0 "$V" volume "$T/vol.txt" 0
espera "código de saída 1 reprova" 1 "$V" pg17 "$T/pg.txt" 1
espera "código de saída ausente reprova" 1 "$V" pg17 "$T/pg.txt" ausente
espera "arquivo ausente reprova" 1 "$V" pg17 "$T/nao_existe.txt" 0
: > "$T/vazio.txt"; espera "arquivo vazio reprova" 1 "$V" supabase "$T/vazio.txt" 0
sed -i 's/^T7    OK /T7    FALHA /' "$T/pg.txt"; espera "uma FALHA reprova" 1 "$V" pg17 "$T/pg.txt" 0; bom
sed -i '/^T9 /d' "$T/pg.txt"; espera "teste faltando (63 de 64) reprova" 1 "$V" pg17 "$T/pg.txt" 0; bom
sed -i '/^=== RESUMO/d' "$T/sb.txt"; espera "resumo ausente reprova" 1 "$V" supabase "$T/sb.txt" 0; bom
sed -i 's/^=== RESUMO: 64 OK/=== RESUMO: 52 OK/' "$T/pg.txt"; espera "resumo inconsistente reprova" 1 "$V" pg17 "$T/pg.txt" 0; bom
sed -i 's/^VOLUME OK    c4/VOLUME FALHA c4/' "$T/vol.txt"; espera "volume com FALHA reprova" 1 "$V" volume "$T/vol.txt" 0; bom
sed -i 's/^NOVO  3/NOVO  3 ERRO/' "$T/vol.txt"; espera "volume com ERRO no método novo reprova" 1 "$V" volume "$T/vol.txt" 0; bom
sed -i '/^NOVO  6/d' "$T/vol.txt"; espera "volume incompleto reprova" 1 "$V" volume "$T/vol.txt" 0
rm -rf "$T"; [ "$F" = 0 ] && echo "AUTOTESTE: o verificador reprova todas as adulterações" || exit 1
