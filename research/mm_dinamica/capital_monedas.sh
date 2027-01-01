#!/usr/bin/env bash
# Más capital repartido en más monedas, con el lote según lo que aguanta cada moneda (idea mm-capital-monedas, petición del usuario,
# 1-1-2027; regla en ideas.json). §188 vio que más capital en las mismas 3 monedas no escala: esto prueba la otra vía.
#
#   bash research/mm_dinamica/capital_monedas.sh OUT [TRAMOS="dic on"] [CAPITALES="300 1000 3000"]
# Por capital C y tramo, dos variantes de la v16 (con impacto en los cierres a mercado, como capital.sh):
#   M   monedas a la vez = 3·C/100 (100 $ → 3, como la v16; 300 → 9; 1.000 → 30; 3.000 → 90), lote con el tope de 1/3 de siempre
#   MV  como M y además el lote de cada moneda ≤ 0,02 % de su volumen de 24 h (MM_LOT_VOL; el de §188)
# Una simulación cada vez. Deja OUT/<variante>_c<C>/<tramo>_A0.pkl y OUT/resumen.txt (con capital_resumen.py por variante).
set -euo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
OUT="$1"; TRAMOS="${2:-dic on}"; CAPS="${3:-300 1000 3000}"
PY="${PYTHON:-python3}"
mkdir -p "$OUT"
V16="MM_LATENCY=0.3 MM_MAX_HOLD=604800 MM_STOP_BP=4000 MM_SIZING=cap MM_IMPACT=1"
for t in $TRAMOS; do
  for c in $CAPS; do
    n=$(( 3 * c / 100 ))
    for v in M MV; do
      d="$OUT/${v}_c$c"
      [ -s "$d/${t}_A0.pkl" ] && continue
      extra=""; [ "$v" = MV ] && extra="MM_LOT_VOL=0.0002"
      # shellcheck disable=SC2086
      bash "$HERE/sim_tramo.sh" "$t" A0 "$d" 9 9 9 $V16 "MM_CAPITAL=$c" "MM_MAX_INST=$n" $extra > /dev/null \
        && echo "$(date -u +%FT%TZ) hecho $v c$c $t ($n monedas)"
    done
  done
done
{
  for v in M MV; do
    echo "=================== $v ==================="
    mkdir -p "$OUT/_$v"
    for c in $CAPS; do ln -sfn "$OUT/${v}_c$c" "$OUT/_$v/c$c"; done
    "$PY" "$HERE/capital_resumen.py" "$OUT/_$v" $CAPS || true
  done
} | tee "$OUT/resumen.txt"
echo "$(date -u +%FT%TZ) FIN"
