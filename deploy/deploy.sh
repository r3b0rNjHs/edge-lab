#!/usr/bin/env bash
# Actualiza y (re)arranca edge-lab. Se ejecuta como `deploy` en el VPS: a mano o desde GitHub Actions.
set -euo pipefail
APP_DIR="$(cd "$(dirname "$0")/.." && pwd)"
WEB_ROOT="${WEB_ROOT:-/var/www/edge-lab}"
cd "$APP_DIR"

if [ "${1:-}" != "--no-pull" ] && [ "${1:-}" != "--rollback" ]; then
  git rev-parse HEAD > .deploy_prev   # versión que estaba en marcha: a ella se vuelve si la nueva no arranca
  git fetch -q origin main
  git reset -q --hard origin/main
  # bash sigue leyendo la copia del script que abrió antes de actualizarse: se relanza con la versión nueva
  exec bash "$APP_DIR/deploy/deploy.sh" --no-pull
fi

.venv/bin/pip install -q -e ".[dev]"
.venv/bin/python -m pytest -q   # no se despliega nada que no pase los tests
mkdir -p logs data
cp -r web/. "$WEB_ROOT/"   # panel + vendor/ (gráficos, fuentes e iconos sin depender de CDN)

if pm2 describe edge-lab >/dev/null 2>&1; then
  pm2 restart edge-lab --update-env
else
  pm2 start deploy/ecosystem.config.cjs
fi
# Comprobación de arranque: los tests no ejecutan el arranque real. Si a los 45 s el proceso no sigue en marcha
# (o se ha reiniciado), se vuelve solo a la versión anterior y se avisa por Telegram (pasó el 18-12-2026).
restarts() { pm2 jlist | python3 -c "import json,sys;print(next((p['pm2_env']['restart_time'], p['pm2_env']['status']) for p in json.load(sys.stdin) if p['name']=='edge-lab'))"; }
before="$(restarts)"
sleep 45
after="$(restarts)"
if [ "$before" != "$after" ] || [[ "$after" != *online* ]]; then
  echo "❌ edge-lab no arranca bien ($before → $after)" >&2
  if [ "${1:-}" != "--rollback" ] && [ -s .deploy_prev ]; then
    bad="$(git rev-parse --short HEAD)"; prev="$(cat .deploy_prev)"
    git reset -q --hard "$prev"
    .venv/bin/python -m edge_lab avisar "⚠️ despliegue: la versión $bad no arranca; vuelvo a ${prev:0:7}" > /dev/null 2>&1 || true
    exec bash "$APP_DIR/deploy/deploy.sh" --rollback
  fi
  .venv/bin/python -m edge_lab avisar "🚨 despliegue: edge-lab no arranca ni con la versión anterior" > /dev/null 2>&1 || true
  exit 1
fi
echo "edge-lab desplegado y en marcha: $(git rev-parse --short HEAD)"
