#!/usr/bin/env bash
# Una simulación de fase_b sobre un tramo montado con research/mm_replay/montar.sh (28-12-2026; para la cola del agente del VPS).
#
#   bash research/mm_dinamica/sim_tramo.sh TRAMO VARIANTE OUT [u1 u2 u3] [MM_X=valor ...]
#     TRAMO     jj (10-06 a 31-07), sep (01-08 a 30-09), on (01-10 a 30-11), dic (01-12 a 25-12): los cuatro de RESULTS §147-§152
#     VARIANTE  la de fase_b (A0 = la regla base, X1 = puerta de desplomes, ...); u1 u2 u3 por defecto 9 9 9
#     MM_X=...  parámetros del simulador (MM_LATENCY, MM_MAX_HOLD, MM_STOP_BP, MM_SIZING, MM_VPIN, ...). Solo nombres MM_*.
# Deja OUT/<TRAMO>_<VARIANTE>.pkl (las operaciones) y su registro. La v16 de base: MM_LATENCY=0.3 MM_MAX_HOLD=604800
# MM_STOP_BP=4000 MM_SIZING=cap con A0.
set -euo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
TRAMO="$1"; VAR="$2"; OUT="$3"; shift 3
U=(9 9 9)
if [ $# -ge 3 ] && [[ "$1" =~ ^[0-9.]+$ ]]; then U=("$1" "$2" "$3"); shift 3; fi
for kv in "$@"; do
  [[ "$kv" =~ ^MM_[A-Z0-9_]+=[^[:space:]]+$ ]] || { echo "parámetro no válido: $kv" >&2; exit 2; }
  export "${kv?}"
done
case "$TRAMO" in
  jj)  D0=2026-06-10 D1=2026-07-31 M2=1782864000 ;;
  sep) D0=2026-08-01 D1=2026-09-30 M2=1788220800 ;;
  on)  D0=2026-10-01 D1=2026-11-30 M2=1793491200 ;;
  dic) D0=2026-12-01 D1=2026-12-25 M2=1797120000 ;;
  *) echo "tramo desconocido: $TRAMO" >&2; exit 2 ;;
esac
H="${EDGE_DATOS:-$HOME/agente/datos}/historia/$TRAMO"
[ -s "$H/candles_ext.pkl" ] || { echo "falta el tramo $TRAMO: bash research/mm_replay/montar.sh $TRAMO $D0 $D1" >&2; exit 3; }
mkdir -p "$OUT" "$OUT/vacio"
PY="${PYTHON:-python3}"
TAG="${TRAMO}_${VAR}"
env | grep '^MM_' | sort > "$OUT/$TAG.parametros"
"$PY" "$HERE/fase_b.py" sim "$H/data" "$H/candles_ext.pkl" "$H/ct_day.json" "$H/specs.json" "$OUT/vacio" \
  "$D0" "$D1" "$M2" "$VAR" "${U[@]}" "$OUT/$TAG.pkl" > "$OUT/$TAG.out" 2> "$OUT/$TAG.err"
rmdir "$OUT/vacio" 2>/dev/null || true
"$PY" "$HERE/fase_b.py" summary "$M2" "$OUT/$TAG.pkl" > "$OUT/$TAG.resumen" 2>&1 || true
echo "hecho: $OUT/$TAG.pkl"
