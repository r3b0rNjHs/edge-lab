#!/usr/bin/env bash
# Instala el agente del VPS (deploy/agente.sh): despliegue automático y cola de investigación (28-12-2026).
# Se lanza UNA vez como el usuario con sudo (ubuntu):   bash /home/deploy/edge-lab/deploy/setup_agente.sh
# 1) systemd de usuario para `deploy` siempre encendido (loginctl enable-linger): así cada simulación corre con su propio
#    tope de memoria (MemoryMax) y no puede tocar al bot ni a los otros servicios.
# 2) cron de `deploy`: el agente cada 10 min.
# 3) Una primera pasada a mano, y el estado.
# Para pararlo: sudo -u deploy touch /home/deploy/agente.off   (y rm para volver a encenderlo).
set -euo pipefail
DEPLOY_USER="${DEPLOY_USER:-deploy}"
HOME_DIR="$(getent passwd "$DEPLOY_USER" | cut -d: -f6)"
APP_DIR="$HOME_DIR/edge-lab"
[ -x "$APP_DIR/deploy/agente.sh" ] || { echo "No encuentro $APP_DIR/deploy/agente.sh (¿falta desplegar?)"; exit 1; }

echo "[1/3] systemd de usuario para $DEPLOY_USER"
sudo loginctl enable-linger "$DEPLOY_USER"
sleep 2
UID_D="$(id -u "$DEPLOY_USER")"
if sudo -u "$DEPLOY_USER" XDG_RUNTIME_DIR="/run/user/$UID_D" systemd-run --user --scope --quiet -p MemoryMax=100M true; then
  echo "    topes de memoria por simulación: sí"
else
  echo "    sin systemd de usuario: el agente usará un tope de memoria virtual (prlimit)"
fi

echo "[2/3] cron cada 10 min"
LINE="*/10 * * * * bash $APP_DIR/deploy/agente.sh >/dev/null 2>&1"
( sudo -u "$DEPLOY_USER" crontab -l 2>/dev/null | grep -v 'deploy/agente.sh' ; echo "$LINE" ) | sudo -u "$DEPLOY_USER" crontab -
sudo -u "$DEPLOY_USER" crontab -l | grep agente.sh

echo "[3/3] primera pasada"
sudo -u "$DEPLOY_USER" bash -lc "bash $APP_DIR/deploy/agente.sh"
sudo -u "$DEPLOY_USER" cat "$APP_DIR/data/agente.json"; echo
echo "Listo. Interruptor: sudo -u $DEPLOY_USER touch $HOME_DIR/agente.off"
