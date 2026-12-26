#!/usr/bin/env bash
# Lectura de solo lectura para Claude (26-12-2026). Se lanza UNA vez como el usuario con sudo:
#   bash ~/edge-lab/deploy/setup_lectura.sh        (o: sudo -u deploy ... no; necesita sudo para Caddy)
# 1) Genera una clave (se guarda en /etc/caddy/edge-lab-lectura.token, solo root) si no existe.
# 2) Caddy: quien traiga la cabecera X-Lectura-Token con esa clave ve el panel sin contraseña (solo lectura: archivos).
# 3) cron (usuario deploy): cada 10 min escribe lectura.json (foto del VPS) fuera del proceso del laboratorio.
# Al final imprime la clave UNA vez, para pegarla en el formulario seguro de Claude (nunca en el chat).
set -euo pipefail
DEPLOY_USER="${DEPLOY_USER:-deploy}"
APP_DIR="$(getent passwd "$DEPLOY_USER" | cut -d: -f6)/edge-lab"
SITE=/etc/caddy/sites-enabled/edge-lab.caddy
TOKEN_FILE=/etc/caddy/edge-lab-lectura.token

[ -f "$SITE" ] || { echo "No encuentro $SITE"; exit 1; }
if ! sudo test -s "$TOKEN_FILE"; then
  openssl rand -hex 24 | sudo tee "$TOKEN_FILE" >/dev/null
  sudo chmod 600 "$TOKEN_FILE"
fi
TOKEN=$(sudo cat "$TOKEN_FILE")

if ! sudo grep -q "X-Lectura-Token" "$SITE"; then
  sudo cp "$SITE" "$SITE.bak.$(date +%s)"
  sudo sed -i "s|^\tbasic_auth {|\t@sin_lectura not header X-Lectura-Token $TOKEN\n\tbasic_auth @sin_lectura {|" "$SITE"
  sudo sed -i "s|^\t@nocache path /state.json /index.html /|\t@nocache path /state.json /index.html / /lectura.json|" "$SITE"
  if ! sudo caddy validate --config /etc/caddy/Caddyfile >/dev/null 2>&1; then
    sudo cp "$(ls -t $SITE.bak.* | head -1)" "$SITE"
    echo "La configuración de Caddy no es válida; se deja como estaba."; exit 1
  fi
  sudo systemctl reload caddy
fi

LINE="*/10 * * * * cd $APP_DIR && .venv/bin/python -m edge_lab lectura >/dev/null 2>&1"
( sudo -u "$DEPLOY_USER" crontab -l 2>/dev/null | grep -v 'edge_lab lectura' ; echo "$LINE" ) | sudo -u "$DEPLOY_USER" crontab -
sudo -u "$DEPLOY_USER" bash -lc "cd $APP_DIR && .venv/bin/python -m edge_lab lectura"

echo
echo "Listo. Clave para el formulario de Claude (cabecera X-Lectura-Token):"
echo "$TOKEN"
