#!/usr/bin/env bash
# La v16 con comisión 0 y la latencia de Lighter (idea mm-sim-comision-cero, regla en ideas.json; 31-12-2026, para la cola del VPS).
#
#   bash research/mm_dinamica/comision_cero.sh OUT [HORAS_ESPERA=30] [TRAMOS="jj sep on dic"]
# Espera hasta HORAS_ESPERA a que estén montados sep y on, y simula cuatro configuraciones de la v16 en los tramos montados:
#   BASE     0,02 % maker · 0,05 % taker · latencia 0,3 s (la v16 de siempre)
#   CERO     0 · 0 · 0,3 s                 (solo quitar la comisión)
#   LIGHTER  0 · 0 · 0,6 s                 (más los 300 ms de la cuenta estándar de Lighter al cancelar y mover)
#   LIGHTER8 como LIGHTER con spread mínimo de 8 pb en vez de 12
# Una simulación cada vez (pide «cpu»: 100). Deja OUT/<config>/<tramo>_A0.pkl y OUT/resumen.txt con research/verificar.py.
set -euo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
OUT="$1"; WAIT_H="${2:-30}"; TRAMOS="${3:-jj sep on dic}"
DATOS="${EDGE_DATOS:-$HOME/agente/datos}"
PY="${PYTHON:-python3}"
mkdir -p "$OUT"
end=$(( $(date +%s) + WAIT_H * 3600 ))
until [ -s "$DATOS/historia/sep/candles_ext.pkl" ] && [ -s "$DATOS/historia/on/candles_ext.pkl" ]; do
  [ "$(date +%s)" -lt "$end" ] || { echo "$(date -u +%FT%TZ) sin sep y on montados tras ${WAIT_H} h: sigo con lo que hay"; break; }
  echo "$(date -u +%FT%TZ) esperando a que se monten sep y on…"; sleep 900
done
T=()
for t in $TRAMOS; do [ -s "$DATOS/historia/$t/candles_ext.pkl" ] && T+=("$t"); done
[ ${#T[@]} -gt 0 ] || { echo "no hay ningún tramo montado" >&2; exit 3; }
echo "$(date -u +%FT%TZ) tramos: ${T[*]}"
V16="MM_MAX_HOLD=604800 MM_STOP_BP=4000 MM_SIZING=cap"
declare -A CFG=(
  [base]="MM_LATENCY=0.3"
  [cero]="MM_LATENCY=0.3 MM_MAKER_FEE=0 MM_TAKER_FEE=0"
  [lighter]="MM_LATENCY=0.6 MM_MAKER_FEE=0 MM_TAKER_FEE=0"
  [lighter8]="MM_LATENCY=0.6 MM_MAKER_FEE=0 MM_TAKER_FEE=0 MM_MIN_INNER_BP=8"
)
for c in base cero lighter lighter8; do
  for t in "${T[@]}"; do
    [ -s "$OUT/$c/${t}_A0.pkl" ] && continue
    # shellcheck disable=SC2086
    bash "$HERE/sim_tramo.sh" "$t" A0 "$OUT/$c" 9 9 9 $V16 ${CFG[$c]} > /dev/null && echo "$(date -u +%FT%TZ) hecho $c $t"
  done
done
files() { local c="$1" f=(); for t in "${T[@]}"; do f+=("$OUT/$c/${t}_A0.pkl"); done; (IFS=,; echo "${f[*]}"); }
{
  echo "Tramos: ${T[*]}"
  for pair in "base cero" "base lighter" "lighter lighter8"; do
    set -- $pair
    echo; echo "=================== $1 frente a $2 ==================="
    "$PY" "$HERE/../verificar.py" "$1:$(files "$1")" "$2:$(files "$2")" || true
  done
  echo; echo "=================== capital por configuración ==================="
  for c in base cero lighter lighter8; do for t in "${T[@]}"; do echo "$c $t: $(tail -3 "$OUT/$c/${t}_A0.resumen" 2>/dev/null | tr '\n' ' ')"; done; done
} | tee "$OUT/resumen.txt"
echo "$(date -u +%FT%TZ) FIN"
