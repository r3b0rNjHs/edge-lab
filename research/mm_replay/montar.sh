#!/usr/bin/env bash
# Monta un tramo del historial de OKX para el simulador de las microtransacciones (28-12-2026). Reúne los pasos que hasta el
# 28-12 se hacían a mano en el contenedor de Claude (AMPLIAR.md, «Cómo reproducirlo»), para correrlos en el VPS desde la cola
# del agente (deploy/agente.sh).
#
#   bash research/mm_replay/montar.sh NOMBRE D0 D1 [SPECS] [OUT] [P]
#     NOMBRE  carpeta del tramo dentro de $EDGE_DATOS/historia (p. ej. dic)
#     D0 D1   primer y último día (AAAA-MM-DD) que el simulador puede operar
#     SPECS   especificaciones de contrato (por defecto entradas/specs_2026-12-24.json; diciembre usó entradas/specs_dic.json)
#     OUT     carpeta del resumen que sube el agente (opcional)
#     P       moneda-días a la vez (por defecto 3; cada uno ~80 MB y ~10 s de CPU; dar a la vez más CPU con «cpu» en cola.json)
#
# Pasos: (1) velas de 1 min de todas las monedas del universo, de D0−3 a D1+2 (el volumen de 24 h necesita días previos);
# (2) prep_ampliar.py: volumen por minuto, tamaño de contrato por día y la lista de moneda-día con ≥ 1 M$ (más el día siguiente);
# (3) hist_day.py: operaciones y libro de cada moneda-día, en el formato mínimo del simulador (umbral 8 pb), borrando los crudos;
# (4) borra las velas crudas (el simulador usa candles_ext.pkl). Se puede relanzar: lo ya hecho no se repite.
set -uo pipefail
HERE="$(cd "$(dirname "$0")" && pwd)"
NOMBRE="$1"; D0="$2"; D1="$3"
SPECS="${4:-$HERE/entradas/specs_2026-12-24.json}"; OUT="${5:-}"; P="${6:-3}"
[ -n "$SPECS" ] || SPECS="$HERE/entradas/specs_2026-12-24.json"
[[ "$P" =~ ^[0-9]+$ ]] && [ "$P" -ge 1 ] && [ "$P" -le 16 ] || P=3
PY="${PYTHON:-python3}"
"$PY" -c "import numpy, orjson" 2>/dev/null || "$PY" -c "import numpy" || { echo "ERROR: $PY no tiene numpy (usar el python del bot: PYTHON=...)"; exit 1; }
UNI="${UNIVERSE:-$HERE/entradas/universe.json}"
DEST="${EDGE_DATOS:-$HOME/agente/datos}/historia/$NOMBRE"
CAND="$DEST/velas"
mkdir -p "$DEST/data" "$DEST/tmp" "$CAND"
log() { echo "$(date -u +%FT%TZ) $*" | tee -a "$DEST/montar.log"; }

log "tramo $NOMBRE: $D0 a $D1 en $DEST"
# (1) velas
"$PY" - "$UNI" "$D0" "$D1" > "$DEST/cjobs.txt" <<'PYEOF'
import json, sys
from datetime import date, timedelta
u = json.load(open(sys.argv[1])); d0 = date.fromisoformat(sys.argv[2]) - timedelta(days=3); d1 = date.fromisoformat(sys.argv[3]) + timedelta(days=2)
d = d0
while d <= d1:
    for i in u:
        print(i, d.strftime("%Y%m%d"), d.isoformat())
    d += timedelta(days=1)
PYEOF
log "velas: $(wc -l < "$DEST/cjobs.txt") archivos"
export CAND DEST
xargs -P 8 -n 3 sh -c '
  o="$CAND/$0-candlesticks-$2.zip"; [ -s "$o" ] && exit 0
  c=$(curl -sS --retry 3 --max-time 120 -w "%{http_code}" -o "$o.part" "https://static.okx.com/cdn/okex/traderecords/candlesticks/daily/$1/$0-candlesticks-$2.zip")
  if [ "$c" = 200 ]; then mv "$o.part" "$o"; else rm -f "$o.part"; echo "$0 $2 $c" >> "$DEST/velas_faltan.txt"; fi' < "$DEST/cjobs.txt"
log "velas bajadas: $(ls "$CAND" | wc -l)"
# (2) preparación
if [ ! -s "$DEST/jobs.txt" ]; then
  MM_D0="$D0" MM_D1="$D1" "$PY" "$HERE/prep_ampliar.py" "$CAND" "$UNI" "$SPECS" "$DEST" 2>&1 | tee -a "$DEST/montar.log"
fi
[ -s "$DEST/jobs.txt" ] || { log "ERROR: la preparación no dejó jobs.txt (¿falta numpy en $PY?): paro aquí"; [ -n "$OUT" ] && cp "$DEST/montar.log" "$OUT/"; exit 1; }
cp "$SPECS" "$DEST/specs.json"
# (3) operaciones y libro por moneda-día (lo hecho deja su .npz y no se repite)
find "$DEST/data" -name "*.tmp.npz" -delete  # restos de un montaje cortado a medias (29-12)
log "moneda-días: $(wc -l < "$DEST/jobs.txt")"
export PY HERE
( while sleep 600; do log "avance: $(find "$DEST/data" -name '*.npz' ! -name '*.tmp.npz' | wc -l) de $(wc -l < "$DEST/jobs.txt") moneda-días · $(du -sh "$DEST/data" | cut -f1)"; done ) &
AVANCE=$!
log "a la vez: $P"
xargs -P "$P" -n 3 sh -c '[ -s "$DEST/data/$1/$0.npz" ] && exit 0; "$PY" "$HERE/hist_day.py" "$DEST/data" "$DEST/tmp" "$0" "$1" "$2" 8 >> "$DEST/log.jsonl" 2>> "$DEST/err.log"' < "$DEST/jobs.txt"
kill "$AVANCE" 2>/dev/null || true
# (4) limpieza
hechos=$(find "$DEST/data" -name '*.npz' ! -name '*.tmp.npz' | wc -l)
log "hechos: $hechos de $(wc -l < "$DEST/jobs.txt") · $(du -sh "$DEST/data" | cut -f1)"
[ "$hechos" -ge "$(( $(wc -l < "$DEST/jobs.txt") * 95 / 100 ))" ] && rm -rf "$CAND" "$DEST/tmp" && log "velas crudas borradas"
if [ -n "$OUT" ]; then
  cp "$DEST/montar.log" "$OUT/"; cp "$DEST/velas_faltan.txt" "$OUT/" 2>/dev/null
  tail -n 50 "$DEST/err.log" > "$OUT/err_ultimas.log" 2>/dev/null
  du -sh "$DEST"/* > "$OUT/tamanos.txt"; df -h "$DEST" >> "$OUT/tamanos.txt"
fi
log "FIN"
