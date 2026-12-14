#!/usr/bin/env bash
# Actualiza y (re)arranca edge-lab. Se ejecuta como `deploy` en el VPS: a mano o desde GitHub Actions.
set -euo pipefail
APP_DIR="$(cd "$(dirname "$0")/.." && pwd)"
WEB_ROOT="${WEB_ROOT:-/var/www/edge-lab}"
cd "$APP_DIR"

if [ "${1:-}" != "--no-pull" ]; then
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
echo "edge-lab desplegado: $(git rev-parse --short HEAD)"
