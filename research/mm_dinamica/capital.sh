#!/usr/bin/env bash
# ¿Hasta qué capital escala la v16? (idea mm-regla-lote, RESULTS §188; 30-12-2026, para la cola del agente del VPS)
#
#   bash research/mm_dinamica/capital.sh OUT [HORAS_ESPERA=20] [CAPITALES="100 300 1000 3000"] [A_LA_VEZ=2] [TRAMOS="jj sep on dic"]
# (TRAMOS, 1-1-2027: para simular solo los que caben en la memoria del VPS; jj está a medias en el VPS)
# (1-1-2027: capital-v16-1 se cortó a los 9 s con dos simulaciones a la vez y 2,5 GB; una sola de sep ya pasa de 2,5 GB)
# Espera hasta HORAS_ESPERA a que estén montados sep y on (los tramos en que gana la v16), y simula la v16 con impacto en los cierres a
# mercado (MM_IMPACT=1) para cada capital en todos los tramos montados. Deja OUT/c<capital>/<tramo>_A0.pkl y OUT/resumen.txt.
set -euo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
OUT="$1"; WAIT_H="${2:-20}"; CAPS="${3:-100 300 1000 3000}"; PAR="${4:-2}"; TRAMOS="${5:-jj sep on dic}"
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
echo "$(date -u +%FT%TZ) tramos: ${T[*]} · capitales: $CAPS"
pids=()
for c in $CAPS; do
  for t in "${T[@]}"; do
    ( [ -s "$OUT/c$c/${t}_A0.pkl" ] || bash "$HERE/sim_tramo.sh" "$t" A0 "$OUT/c$c" 9 9 9 MM_LATENCY=0.3 MM_MAX_HOLD=604800 MM_STOP_BP=4000 \
        MM_SIZING=cap MM_IMPACT=1 "MM_CAPITAL=$c" > /dev/null && echo "$(date -u +%FT%TZ) hecho c$c $t" ) &
    pids+=($!)
    if [ ${#pids[@]} -ge "$PAR" ]; then wait "${pids[0]}"; pids=("${pids[@]:1}"); fi
  done
done
wait
"$PY" "$HERE/capital_resumen.py" "$OUT" $CAPS | tee "$OUT/resumen.txt"
echo "$(date -u +%FT%TZ) FIN"
