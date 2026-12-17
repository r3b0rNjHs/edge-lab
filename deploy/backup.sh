#!/usr/bin/env bash
# Copia diaria del registro (texto) al repositorio privado edge-lab-backup. La lanza cron como `deploy`.
set -euo pipefail
APP_DIR="$HOME/edge-lab"
BK_DIR="$HOME/edge-lab-backup"
cd "$APP_DIR"
# antes de copiar: poner el resultado a las oportunidades del cerebro que ya lo tienen (no para la copia si falla)
nice -n 10 .venv/bin/python -m edge_lab cerebro etiquetar || echo "cerebro: no se pudo etiquetar" >&2
nice -n 10 .venv/bin/python -m edge_lab auditar > /dev/null || echo "auditor: falló" >&2
# lo que el contenedor del investigador no puede descargar (research/recolectar.py); si falla, la copia sigue
nice -n 10 .venv/bin/python research/recolectar.py bybit-anuncios "$BK_DIR/externos" > /dev/null || echo "recolector: falló" >&2
nice -n 10 .venv/bin/python research/recolectar.py upbit-avisos "$BK_DIR/externos" > /dev/null || echo "recolector Upbit: falló" >&2
nice -n 10 .venv/bin/python research/recolectar.py dukascopy-fx "$BK_DIR/externos" > /dev/null || echo "recolector divisas: falló" >&2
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
echo "no se pudo subir la copia" >&2
exit 1
