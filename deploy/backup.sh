#!/usr/bin/env bash
# Copia diaria del registro (texto) al repositorio privado edge-lab-backup. La lanza cron como `deploy`.
set -euo pipefail
APP_DIR="$HOME/edge-lab"
BK_DIR="$HOME/edge-lab-backup"
cd "$APP_DIR"
# un paso que falla no para la copia, pero avisa por Telegram (antes solo quedaba en el correo de cron)
fail() { echo "$1" >&2; .venv/bin/python -m edge_lab avisar "⚠️ copia nocturna: $1" > /dev/null 2>&1 || true; }
# antes de copiar: poner el resultado a las oportunidades del cerebro que ya lo tienen (no para la copia si falla)
nice -n 10 .venv/bin/python -m edge_lab cerebro etiquetar || fail "cerebro: no se pudo etiquetar"
nice -n 10 .venv/bin/python -m edge_lab auditar > /dev/null || fail "el auditor falló (python -m edge_lab auditar para ver el error)"
# lo que el contenedor del investigador no puede descargar (research/recolectar.py); si falla, la copia sigue
nice -n 10 .venv/bin/python research/recolectar.py bybit-anuncios "$BK_DIR/externos" > /dev/null || fail "recolector de Bybit falló"
nice -n 10 .venv/bin/python research/recolectar.py upbit-avisos "$BK_DIR/externos" > /dev/null || fail "recolector de Upbit falló"
nice -n 10 .venv/bin/python research/recolectar.py dukascopy-fx "$BK_DIR/externos" > /dev/null || fail "recolector de divisas falló"
nice -n 10 .venv/bin/python research/recolectar.py gdelt-tono "$BK_DIR/externos" > /dev/null || fail "recolector de GDELT falló"
.venv/bin/python -m edge_lab backup "$BK_DIR"
cd "$BK_DIR"
git add -A
if git diff --cached --quiet; then
  echo "sin cambios"
  exit 0
fi
git -c user.name="edge-lab VPS" -c user.email="edge-lab@localhost" commit -q -m "Copia $(date -u +%Y-%m-%dT%H:%MZ)"
for i in 1 2 3 4; do
  git push -q origin HEAD:main && exit 0
  sleep $((i * 30))
done
cd "$APP_DIR" && fail "no se pudo subir la copia a GitHub"
exit 1
