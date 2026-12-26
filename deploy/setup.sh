#!/usr/bin/env bash
# Instalación de edge-lab en el VPS de yoqze (Ubuntu 24.04), junto a Hanyo y el resto de servicios.
# Ejecutar como `ubuntu` (con sudo). Requiere lo que ya dejó yoqze-agents/scripts/vps-setup.sh:
# usuario `deploy`, PM2 y Caddy. Igual que Hanyo:
#
#   curl -fsSL https://raw.githubusercontent.com/r3b0rNjHs/edge-lab/main/deploy/setup.sh -o setup.sh && bash setup.sh
#
# Repositorio público: se clona por HTTPS sin credenciales. Si es privado, el script lo detecta y pide
# añadir una Deploy Key de solo lectura.
set -euo pipefail

DEPLOY_USER="deploy"
APP_DIR="/home/$DEPLOY_USER/edge-lab"
WEB_ROOT="/var/www/edge-lab"
DOMAIN="${EDGE_DOMAIN:-edge.yoqze.com}"
REPO="${EDGE_REPO:-https://github.com/r3b0rNjHs/edge-lab.git}"
SSH_REPO="git@github-edge-lab:r3b0rNjHs/edge-lab.git"
KEY="/home/$DEPLOY_USER/.ssh/edge_lab_ed25519"

say() { printf '\n\033[1;33m==> %s\033[0m\n' "$*"; }

say "[1/8] Comprobando requisitos"
id "$DEPLOY_USER" >/dev/null || { echo "Falta el usuario $DEPLOY_USER: ejecuta antes yoqze-agents/scripts/vps-setup.sh"; exit 1; }
command -v caddy >/dev/null || { echo "Falta Caddy"; exit 1; }
sudo -u "$DEPLOY_USER" bash -lc 'command -v pm2' >/dev/null || { echo "Falta PM2 para $DEPLOY_USER"; exit 1; }
FREE_MB=$(free -m | awk '/Mem:/{print $7}')
echo "Memoria disponible: ${FREE_MB} MB (edge-lab usa ~150 MB)"

say "[2/8] Python"
sudo apt-get update -y >/dev/null
sudo apt-get install -y python3 python3-venv sqlite3 >/dev/null
python3 --version

say "[3/8] Clonando el repositorio"
if ! sudo test -d "$APP_DIR/.git"; then
  if ! GIT_TERMINAL_PROMPT=0 sudo -u "$DEPLOY_USER" git clone -q "$REPO" "$APP_DIR" 2>/dev/null; then
    say "[4/8] El repositorio es privado: clave de despliegue (Deploy Key)"
    if ! sudo test -f "$KEY"; then
      sudo -u "$DEPLOY_USER" ssh-keygen -t ed25519 -N "" -C "edge-lab@$(hostname)" -f "$KEY" >/dev/null
    fi
    sudo -u "$DEPLOY_USER" bash -c "mkdir -p ~/.ssh && touch ~/.ssh/config && chmod 600 ~/.ssh/config
grep -q 'Host github-edge-lab' ~/.ssh/config || printf '\nHost github-edge-lab\n  HostName github.com\n  User git\n  IdentityFile $KEY\n  IdentitiesOnly yes\n' >> ~/.ssh/config
ssh-keyscan -t ed25519 github.com >> ~/.ssh/known_hosts 2>/dev/null; sort -u -o ~/.ssh/known_hosts ~/.ssh/known_hosts"
    until sudo -u "$DEPLOY_USER" git clone -q "$SSH_REPO" "$APP_DIR" 2>/dev/null; do
      echo
      echo "Añade esta clave en GitHub → r3b0rNjHs/edge-lab → Settings → Deploy keys → Add deploy key"
      echo "(título: vps, SIN marcar 'Allow write access'):"
      echo
      sudo cat "$KEY.pub"
      echo
      read -r -p "Pulsa Enter cuando la hayas añadido… " _
    done
  fi
fi

say "[5/8] Entorno virtual y dependencias"
sudo -u "$DEPLOY_USER" bash -c "cd $APP_DIR && python3 -m venv .venv && .venv/bin/pip install -q --upgrade pip && .venv/bin/pip install -q -e \".[dev]\""

say "[6/8] Configuración (.env)"
if ! sudo test -f "$APP_DIR/.env"; then
  echo "Avisos por Telegram (opcional, Enter para saltar). Ver README → Telegram."
  read -r -p "  Token del bot: " TG_TOKEN
  read -r -p "  Chat ID: " TG_CHAT
  sudo -u "$DEPLOY_USER" tee "$APP_DIR/.env" >/dev/null <<ENV
EDGE_FEED_MODE=ws
EDGE_DATA_DIR=$APP_DIR/data
EDGE_PUBLIC_DIR=$WEB_ROOT
EDGE_PAPER_CAPITAL=100
EDGE_PERP_MAKER_FEE=0.0002
EDGE_PERP_TAKER_FEE=0.0005
EDGE_OKX_SPOT_TAKER_FEE=0.002
EDGE_RETENTION_DAYS=120
TELEGRAM_BOT_TOKEN=$TG_TOKEN
TELEGRAM_CHAT_ID=$TG_CHAT
ENV
  sudo chmod 600 "$APP_DIR/.env"
fi
sudo mkdir -p "$WEB_ROOT" && sudo chown "$DEPLOY_USER:$DEPLOY_USER" "$WEB_ROOT"

say "[7/8] PM2"
sudo -u "$DEPLOY_USER" bash -lc "cd $APP_DIR && bash deploy/deploy.sh --no-pull && pm2 save"

say "[8/8] Caddy ($DOMAIN, protegido con contraseña)"
PASS=""
while [ -z "$PASS" ]; do
  read -r -s -p "Contraseña para el panel (usuario: edge): " PASS; echo
done
HASH=$(caddy hash-password --plaintext "$PASS")
sudo mkdir -p /etc/caddy/sites-enabled
# /home/deploy es privado (750): se lee con sudo. El hash bcrypt solo usa [./A-Za-z0-9$], seguro para sed.
sudo cat "$APP_DIR/deploy/edge-lab.caddy" | sed -e "s|edge.yoqze.com|$DOMAIN|" -e "s|__HASH__|$HASH|" \
  | sudo tee /etc/caddy/sites-enabled/edge-lab.caddy.new >/dev/null
CANDIDATE=$(sudo mktemp)
sudo cp /etc/caddy/Caddyfile "$CANDIDATE"
if ! sudo grep -q "sites-enabled" "$CANDIDATE"; then
  printf '\n# Extra sites\nimport /etc/caddy/sites-enabled/*.caddy\n' | sudo tee -a "$CANDIDATE" >/dev/null
fi
sudo mv /etc/caddy/sites-enabled/edge-lab.caddy.new /etc/caddy/sites-enabled/edge-lab.caddy
if ! sudo caddy validate --config "$CANDIDATE" --adapter caddyfile; then
  sudo rm -f /etc/caddy/sites-enabled/edge-lab.caddy
  echo "La configuración de Caddy no es válida; no se ha cambiado nada."; exit 1
fi
sudo cp /etc/caddy/Caddyfile "/etc/caddy/Caddyfile.bak.$(date +%s)"
sudo install -m 644 "$CANDIDATE" /etc/caddy/Caddyfile
sudo rm -f "$CANDIDATE"
sudo systemctl reload caddy
# la lectura de Claude (deploy/setup_lectura.sh) vive en ese mismo archivo: si ya estaba, se vuelve a poner
if sudo test -s /etc/caddy/edge-lab-lectura.token; then bash "$APP_DIR/deploy/setup_lectura.sh" >/dev/null; fi

# Copia de seguridad diaria de la contabilidad (03:40 UTC, 14 días)
CRON="40 3 * * * sqlite3 $APP_DIR/data/ledger.sqlite \".backup '$APP_DIR/data/backups/ledger-\$(date +\\%F).sqlite'\" && find $APP_DIR/data/backups -name 'ledger-*.sqlite' -mtime +14 -delete"
sudo -u "$DEPLOY_USER" bash -c "mkdir -p $APP_DIR/data/backups; (crontab -l 2>/dev/null | grep -v 'ledger.sqlite'; echo \"$CRON\") | crontab -"

# Las actualizaciones automáticas de Ubuntu (apt-daily-upgrade, ~06:10 UTC) reiniciaban pm2-deploy cada día mediante
# needrestart y cortaban las operaciones abiertas (25-12-2026). PM2 queda fuera: lo reinicia cada despliegue.
sudo mkdir -p /etc/needrestart/conf.d
echo '$nrconf{override_rc}{qr(^pm2-)} = 0;' | sudo tee /etc/needrestart/conf.d/50-edge-lab-pm2.conf >/dev/null

IP=$(curl -4 -s --max-time 10 ifconfig.me || echo "<IPv4_DEL_VPS>")
RESOLVED=$(getent ahostsv4 "$DOMAIN" 2>/dev/null | awk 'NR==1{print $1}' || true)
if [ "$RESOLVED" = "$IP" ]; then
  DNS_STEP="1. DNS: $DOMAIN ya apunta a $IP."
else
  DNS_STEP="1. DNS (IONOS → yoqze.com → DNS): añade un registro A   edge → $IP
   Caddy obtiene el certificado HTTPS solo en cuanto resuelva."
fi
cat <<DONE

=== edge-lab instalado ===
$DNS_STEP
2. Abre https://$DOMAIN (usuario: edge) y añádelo a la pantalla de inicio del móvil.
3. Estado y logs:  sudo -u deploy pm2 logs edge-lab   ·   sudo -u deploy pm2 status
4. Despliegues automáticos: añade en r3b0rNjHs/edge-lab los secretos VPS_HOST, VPS_USER, VPS_SSH_KEY
   y la variable DEPLOY_ENABLED=true (los mismos que en Hanyo).
DONE
