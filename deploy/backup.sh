#!/usr/bin/env bash
# Copia diaria del registro (texto) al repositorio privado edge-lab-backup. La lanza cron como `deploy`.
set -euo pipefail
APP_DIR="$HOME/edge-lab"
BK_DIR="$HOME/edge-lab-backup"
cd "$APP_DIR"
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
