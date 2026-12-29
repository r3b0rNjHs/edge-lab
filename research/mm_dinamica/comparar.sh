#!/usr/bin/env bash
# Compara una variante con la v16 en los tramos montados en el VPS y pasa el verificador (29-12-2026; para la cola del agente).
#
#   bash research/mm_dinamica/comparar.sh OUT VARIANTE [u1 u2 u3] [MM_X=valor ...]
#     VARIANTE y u1-u3 como en fase_b (A0 9 9 9 = la regla base); MM_X=... los cambios de la variante sobre la v16
#     (la v16 = MM_LATENCY=0.3 MM_MAX_HOLD=604800 MM_STOP_BP=4000 MM_SIZING=cap con A0; lo que se pase aquí se añade encima).
# Usa los tramos que estén montados (jj, sep, on, dic, por ese orden: el verificador empareja por orden). La v16 de cada tramo
# se simula una vez por versión del simulador y se guarda en $EDGE_DATOS/base/ para las siguientes comparaciones.
# Deja en OUT: los pkl, sus registros y verificador.txt (lo que se copia en RESULTS).
set -euo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
OUT="$1"; VAR="$2"; shift 2
U=(9 9 9)
if [ $# -ge 3 ] && [[ "$1" =~ ^[0-9.]+$ ]]; then U=("$1" "$2" "$3"); shift 3; fi
for kv in "$@"; do [[ "$kv" =~ ^MM_[A-Z0-9_]+=[^[:space:]]+$ ]] || { echo "parámetro no válido: $kv" >&2; exit 2; }; done
DATOS="${EDGE_DATOS:-$HOME/agente/datos}"
PY="${PYTHON:-python3}"
V16=(MM_LATENCY=0.3 MM_MAX_HOLD=604800 MM_STOP_BP=4000 MM_SIZING=cap)
SIMV="$(cd "$HERE/../.." && git log -1 --format=%h -- research/mm_replay research/mm_dinamica 2>/dev/null || echo sin-git)"
BASE="$DATOS/base/$SIMV"
mkdir -p "$OUT" "$BASE"
T=()
for t in jj sep on dic; do [ -s "$DATOS/historia/$t/candles_ext.pkl" ] && T+=("$t"); done
[ ${#T[@]} -gt 0 ] || { echo "no hay ningún tramo montado en $DATOS/historia (bash research/mm_replay/montar.sh)" >&2; exit 3; }
echo "$(date -u +%FT%TZ) tramos: ${T[*]} · simulador $SIMV · variante $VAR ${U[*]} $*"
run() {  # run DONDE tramo var u1 u2 u3 params...
  local d="$1" t="$2" v="$3"; shift 3
  local u=("$1" "$2" "$3"); shift 3
  [ -s "$d/${t}_$v.pkl" ] && return 0
  bash "$HERE/sim_tramo.sh" "$t" "$v" "$d" "${u[@]}" "$@" > /dev/null && echo "$(date -u +%FT%TZ) hecho $d/${t}_$v.pkl"
}
pids=()
for t in "${T[@]}"; do
  run "$BASE" "$t" A0 9 9 9 "${V16[@]}" &
  pids+=($!)
  if [ ${#pids[@]} -ge 2 ]; then wait "${pids[0]}"; pids=("${pids[@]:1}"); fi
  run "$OUT" "$t" "$VAR" "${U[@]}" "${V16[@]}" "$@" &
  pids+=($!)
  if [ ${#pids[@]} -ge 2 ]; then wait "${pids[0]}"; pids=("${pids[@]:1}"); fi
done
wait
B=$(printf "$BASE/%s_A0.pkl," "${T[@]}"); V=$(printf "$OUT/%s_$VAR.pkl," "${T[@]}")
"$PY" "$HERE/../verificar.py" "v16:${B%,}" "variante:${V%,}" | tee "$OUT/verificador.txt"
echo "$(date -u +%FT%TZ) FIN"
