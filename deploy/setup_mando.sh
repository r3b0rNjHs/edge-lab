#!/usr/bin/env bash
# Una sola vez, como ubuntu (usa sudo): que Caddy pase /api/ de la web al mando del bot (edge_lab/mando_web.py, solo en 127.0.0.1).
# La contraseña de la web (basic_auth) sigue delante; además cada orden pide la clave del mando (EDGE_MANDO_CLAVE del .env).
#   bash ~deploy/edge-lab/deploy/setup_mando.sh            (o con otro puerto: … setup_mando.sh 8791, igual que EDGE_MANDO_PUERTO)
set -euo pipefail
F=/etc/caddy/sites-enabled/edge-lab.caddy
PORT="${1:-8790}"
[ -f "$F" ] || { echo "No encuentro $F (¿se instaló con deploy/setup.sh?)"; exit 1; }
if sudo grep -q "reverse_proxy 127.0.0.1:$PORT" "$F"; then echo "Ya estaba puesto: nada que hacer."; exit 0; fi
sudo grep -q $'^\troot \\* /var/www/edge-lab' "$F" || { echo "El archivo de Caddy no es el esperado: ponlo a mano (mira deploy/edge-lab.caddy)"; exit 1; }
sudo cp "$F" "$F.antes_mando"
sudo sed -i "s|^\troot \* /var/www/edge-lab|\t# el mando del dinero real (deploy/setup_mando.sh)\n\thandle /api/* {\n\t\treverse_proxy 127.0.0.1:$PORT\n\t}\n\n\troot * /var/www/edge-lab|" "$F"
if sudo caddy validate --config /etc/caddy/Caddyfile --adapter caddyfile >/dev/null 2>&1; then
  sudo systemctl reload caddy
  echo "Hecho: la web ya llega al mando del bot. Copia del archivo anterior en $F.antes_mando"
else
  sudo mv "$F.antes_mando" "$F"
  echo "Caddy no acepta el cambio: lo dejo como estaba."
  exit 1
fi
