#!/usr/bin/env bash
# Configura la copia diaria del registro en el repositorio privado r3b0rNjHs/edge-lab-backup.
# Ejecutar una vez como `ubuntu`:
#   sudo -u deploy bash -lc 'cd ~/edge-lab && git pull -q' && bash /home/deploy/edge-lab/deploy/setup_backup.sh
set -euo pipefail

DEPLOY_USER="deploy"
HOME_DIR="/home/$DEPLOY_USER"
KEY="$HOME_DIR/.ssh/edge_lab_backup_ed25519"
SSH_REPO="git@github-edge-lab-backup:${EDGE_BACKUP_REPO:-r3b0rNjHs/edge-lab-backup}.git"
BK_DIR="$HOME_DIR/edge-lab-backup"
HOUR_UTC="${EDGE_BACKUP_HOUR_UTC:-4}"

say() { printf '\n\033[1;33m==> %s\033[0m\n' "$*"; }

say "[1/4] Clave solo para el repositorio de copias"
if ! sudo test -f "$KEY"; then
  sudo -u "$DEPLOY_USER" ssh-keygen -t ed25519 -N "" -C "edge-lab-backup@$(hostname)" -f "$KEY" >/dev/null
fi
sudo -u "$DEPLOY_USER" bash -c "mkdir -p ~/.ssh && touch ~/.ssh/config && chmod 600 ~/.ssh/config
grep -q 'Host github-edge-lab-backup' ~/.ssh/config || printf '\nHost github-edge-lab-backup\n  HostName github.com\n  User git\n  IdentityFile $KEY\n  IdentitiesOnly yes\n' >> ~/.ssh/config
ssh-keyscan -t ed25519 github.com >> ~/.ssh/known_hosts 2>/dev/null; sort -u -o ~/.ssh/known_hosts ~/.ssh/known_hosts"

say "[2/4] Conectando con el repositorio"
until sudo -u "$DEPLOY_USER" git ls-remote "$SSH_REPO" >/dev/null 2>&1; do
  echo
  echo "Añade esta clave en GitHub → r3b0rNjHs/edge-lab-backup → Settings → Deploy keys → Add deploy key"
  echo "(título: vps-backup, MARCANDO 'Allow write access'; solo afecta a ese repositorio):"
  echo
  sudo cat "$KEY.pub"
  echo
  read -r -p "Pulsa Enter cuando la hayas añadido… " _
done

if ! sudo test -d "$BK_DIR/.git"; then
  sudo -u "$DEPLOY_USER" bash -c "git clone -q '$SSH_REPO' '$BK_DIR' 2>/dev/null || (mkdir -p '$BK_DIR' && cd '$BK_DIR' && git init -q -b main && git remote add origin '$SSH_REPO')"
fi

say "[3/4] Primera copia"
sudo -H -u "$DEPLOY_USER" bash "$HOME_DIR/edge-lab/deploy/backup.sh"

say "[4/4] Copia diaria (cron, ${HOUR_UTC}:20 UTC)"
LINE="20 $HOUR_UTC * * * bash $HOME_DIR/edge-lab/deploy/backup.sh >> $HOME_DIR/edge-lab/logs/backup.log 2>&1"
( sudo -u "$DEPLOY_USER" crontab -l 2>/dev/null | grep -v 'deploy/backup.sh' ; echo "$LINE" ) | sudo -u "$DEPLOY_USER" crontab -
sudo -u "$DEPLOY_USER" crontab -l | grep backup.sh
echo
echo "Listo: copia diaria en https://github.com/${EDGE_BACKUP_REPO:-r3b0rNjHs/edge-lab-backup}"
