#!/usr/bin/env bash
# Agente del VPS (28-12-2026, decisión del usuario): despliegue automático e investigación en el propio VPS.
# Lo lanza cron como `deploy` cada 10 min (deploy/setup_agente.sh). Una sola copia a la vez (flock).
#
# INTERRUPTOR del usuario: `touch ~/agente.off` lo para todo (despliegue y cola); `rm ~/agente.off` lo vuelve a encender.
# Solo el despliegue: `touch ~/agente.nodeploy`. Solo la cola: `touch ~/agente.nocola`.
#
# 1) Despliegue. Si origin/main trae un commit nuevo:
#    - si solo cambian archivos que el bot no carga (documentación, research/, tests/), se pone el código al día SIN reiniciar;
#    - si cambia código del bot, se prueba antes en una copia aparte (los tests); solo si pasan, y en horario permitido
#      (nunca de 20:45 a 23:10 UTC) y con al menos MIN_GAP desde el último despliegue, se lanza deploy/deploy.sh, que ya vuelve
#      solo a la versión anterior si la nueva no arranca y avisa por Telegram;
#    - un commit con «[manual]» en su mensaje no se despliega solo;
#    - si cambia deploy/ecosystem.config.cjs, avisa: PM2 necesita recargarse a mano.
# 2) Cola de investigación (rama `cola`, archivo cola.json, la escribe Claude): cada trabajo es una orden de research/ que corre en
#    una copia de main, con tope de memoria (MEM_MAX), la CPU que pida («cpu», 2 núcleos si no dice), prioridad baja y un plazo.
#    Hasta 4 a la vez mientras la CPU pedida entre todos no pase de núcleos × 100 % (31-12; antes, 2 trabajos fijos). Lo que deja en su carpeta de salida se
#    sube a edge-lab-backup (investigacion/<id>/). El bot y los otros servicios del VPS no lo notan.
# Estado en data/agente.json (lo enseña lectura.json).
set -uo pipefail
APP_DIR="$HOME/edge-lab"
BK_DIR="$HOME/edge-lab-backup"
WORK="$HOME/agente"
CHECK="$WORK/check"      # copia de main para probar antes de desplegar
JOBS="$WORK/jobs"        # una carpeta por trabajo
STATE="$APP_DIR/data/agente.json"
MIN_GAP=$((2 * 3600))    # entre despliegues que reinician el bot (la v19 tarda 12 h en calentar su VPIN)
MEM_MAX="${MEM_MAX:-2500M}"  # tope de memoria de un trabajo que no dice «mem»
MEM_JOB_MAX=8000             # MB: lo más que puede pedir un trabajo con «mem» en cola.json (1-1-2027)
MEM_RESERVE=2048             # MB que nunca se reparten entre los trabajos: el bot (el dinero real) y el sistema (1-1-2027)
MAX_JOBS=8  # y la CPU que piden entre todos ≤ núcleos × 100 % y la memoria (31-12: antes 2 fijos; 1-1-2027: 8, porque 4 grabaciones de ~40 MB llenaban los 4 sitios y no dejaban entrar las simulaciones)
PY="$APP_DIR/.venv/bin/python"
export XDG_RUNTIME_DIR="/run/user/$(id -u)"
export EDGE_DATOS="$WORK/datos" PYTHON="$PY"  # datos que duran entre trabajos (historial) y el python del bot para los .sh
mkdir -p "$WORK" "$JOBS" "$WORK/datos"
exec 9>"$WORK/.lock"
flock -n 9 || exit 0
[ -e "$HOME/agente.off" ] && { echo '{"estado": "apagado por el usuario (~/agente.off)", "ts": '"$(date +%s)"'}' > "$STATE"; exit 0; }

job_rss_mb() {  # memoria que usa de verdad un trabajo (el proceso y sus descendientes, RSS en MB; 1-1-2027)
  local t=0 p k
  for p in $(killtree_list "${1:-}"); do
    k="$(awk '/^VmRSS:/ {print $2}' "/proc/$p/status" 2>/dev/null)"; [[ "$k" =~ ^[0-9]+$ ]] && t=$((t + k))
  done
  echo $((t / 1024))
}

killtree_list() {  # el proceso y todos sus descendientes
  [ -n "${1:-}" ] || return
  local c; for c in $(pgrep -P "$1" 2>/dev/null); do killtree_list "$c"; done
  echo "$1"
}
log() { echo "$(date -u +%FT%TZ) $*" >> "$WORK/agente.log"; }
avisar() { (cd "$APP_DIR" && "$PY" -m edge_lab avisar "$1" > /dev/null 2>&1) || true; log "aviso: $1"; }
get() { cat "$WORK/$1" 2>/dev/null || echo "${2:-}"; }
put() { echo "$2" > "$WORK/$1"; }

# ---------------------------------------------------------------- 1) despliegue
deploy_step() {
  [ -e "$HOME/agente.nodeploy" ] && { put deploy_msg "despliegue apagado por el usuario (~/agente.nodeploy)"; return; }
  cd "$APP_DIR" || return
  git fetch -q origin main 2>>"$WORK/agente.log" || { put deploy_msg "no se pudo leer main de GitHub"; return; }
  local head new
  head="$(git rev-parse HEAD)"; new="$(git rev-parse origin/main)"
  [ "$head" = "$new" ] && { put deploy_msg "al día ($(git rev-parse --short HEAD))"; return; }
  git merge-base --is-ancestor "$head" "$new" || { avisar "🤖 agente: main no sigue a la versión en marcha (¿historia reescrita?); no despliego"; put deploy_msg "main reescrita: a mano"; return; }
  local files code=0
  files="$(git diff --name-only "$head" "$new")"
  if echo "$files" | grep -qE '^(edge_lab/|web/|pyproject\.toml|deploy/ecosystem\.config\.cjs|deploy/deploy\.sh)'; then code=1; fi
  if [ "$code" = 0 ]; then  # nada que el bot cargue: al día sin reiniciar
    git reset -q --hard "$new" && log "al día sin reiniciar: ${new:0:7}"
    put deploy_msg "al día sin reiniciar (${new:0:7}: solo documentación o research)"
    return
  fi
  if git log --format=%B "$head..$new" | grep -q '\[manual\]'; then
    put deploy_msg "hay un commit [manual] sin desplegar (${new:0:7}): lo despliega el usuario"; return
  fi
  local hm last now
  hm=$((10#$(date -u +%H) * 60 + 10#$(date -u +%M)))
  if [ "$hm" -ge $((20 * 60 + 45)) ] && [ "$hm" -lt $((23 * 60 + 10)) ]; then put deploy_msg "esperando: 20:45-23:10 UTC sin despliegues"; return; fi
  now=$(date +%s); last=$(get last_deploy 0)
  if [ $((now - last)) -lt "$MIN_GAP" ]; then put deploy_msg "esperando: menos de 2 h desde el último despliegue"; return; fi
  [ "$(get failed_sha)" = "$new" ] && { put deploy_msg "${new:0:7} no pasó los tests: esperando un commit nuevo"; return; }
  # probar antes en una copia aparte: el bot sigue en marcha con su versión mientras tanto
  if [ ! -d "$CHECK/.git" ]; then git clone -q "$APP_DIR" "$CHECK" || return; fi
  (cd "$CHECK" && git fetch -q "$APP_DIR" refs/remotes/origin/main && git reset -q --hard FETCH_HEAD) || return
  [ "$(cd "$CHECK" && git rev-parse HEAD)" = "$new" ] || return
  if ! (cd "$CHECK" && nice -n 10 "$PY" -m pytest -q -x -p no:cacheprovider > "$WORK/check.log" 2>&1); then
    put failed_sha "$new"
    avisar "🤖 agente: ${new:0:7} no pasa los tests en el VPS; no despliego ($(tail -1 "$WORK/check.log" | cut -c1-120))"
    return
  fi
  local eco=0
  echo "$files" | grep -q '^deploy/ecosystem\.config\.cjs$' && eco=1
  log "despliego ${head:0:7} → ${new:0:7}"
  if bash "$APP_DIR/deploy/deploy.sh" >> "$WORK/deploy.log" 2>&1; then
    put last_deploy "$now"
    put deploy_msg "desplegado ${new:0:7} a las $(date -u +%H:%M) UTC"
    avisar "🤖 agente: desplegado $(cd "$APP_DIR" && git log -1 --format='%h %s' | cut -c1-140)"
    [ "$eco" = 1 ] && avisar "🤖 agente: cambió deploy/ecosystem.config.cjs; PM2 solo lo lee al recargarse (a mano: pm2 delete edge-lab && pm2 start deploy/ecosystem.config.cjs && pm2 save)"
  else
    put failed_sha "$new"; put last_deploy "$now"
    put deploy_msg "el despliegue de ${new:0:7} falló (deploy.sh avisó y volvió atrás)"
  fi
}

# ---------------------------------------------------------------- 2) cola de investigación
# cola.json (rama cola): {"trabajos": [{"id": "x1", "orden": "python research/... {OUT}", "horas": 12}, ...]}
# La orden corre en $JOBS/<id>/src (copia de main) y escribe en {OUT} = $JOBS/<id>/out. Solo órdenes que empiezan por
# «python research/» o «bash research/»: nada más.
cola_step() {
  [ -e "$HOME/agente.nocola" ] && return
  cd "$APP_DIR" || return
  git fetch -q origin cola 2>/dev/null || return
  local cola
  cola="$(git show FETCH_HEAD:cola.json 2>/dev/null)" || return
  local running=0 d
  # trabajos que hay que parar («parar» en cola.json, 29-12): se cortan todos sus procesos (los que corren desde su copia de main)
  local stop
  stop="$(echo "$cola" | "$PY" -c 'import json,sys
for i in json.load(sys.stdin).get("parar", []): print(i)' 2>/dev/null)"
  while read -r id; do
    [[ "$id" =~ ^[A-Za-z0-9_-]+$ ]] && [ -d "$JOBS/$id" ] && [ ! -e "$JOBS/$id/fin" ] || continue
    local tree
    tree="$(killtree_list "$(cat "$JOBS/$id/pid" 2>/dev/null)")"
    [ -n "$tree" ] && kill -TERM $tree 2>/dev/null; sleep 5; [ -n "$tree" ] && kill -KILL $tree 2>/dev/null
    sleep 2; echo "parado $(date -u +%FT%TZ)" > "$JOBS/$id/fin"; log "parado $id"
  done <<< "$stop"
  local cpu_used=0 c mem_used=0
  for d in "$JOBS"/*/; do
    [ -e "$d/pid" ] && kill -0 "$(cat "$d/pid")" 2>/dev/null || continue
    running=$((running + 1))
    # memoria reservada (1-1-2027, decisión del usuario): la que pida su «mem» en cola.json (se puede bajar con el trabajo en marcha),
    # si no la de su arranque (los de antes del 1-1, el tope por defecto); nunca menos de 1,5 × lo que usa de verdad, por si crece
    c="$(echo "$cola" | "$PY" -c 'import json,sys
print(next((int(t.get("mem", 0)) for t in json.load(sys.stdin).get("trabajos", []) if t["id"] == sys.argv[1]), 0))' "$(basename "$d")" 2>/dev/null)"
    [[ "$c" =~ ^[0-9]+$ ]] && [ "$c" -gt 0 ] || c="$(cat "$d/mem" 2>/dev/null)"
    [[ "$c" =~ ^[0-9]+$ ]] || c=${MEM_MAX%M}
    local real; real="$(job_rss_mb "$(cat "$d/pid")")"; echo "$real" > "$d/mem_real"
    [ $((real * 3 / 2)) -le "$c" ] || c=$((real * 3 / 2))
    echo "$c" > "$d/mem_reservada"
    mem_used=$((mem_used + c))
    c="$(cat "$d/cpu" 2>/dev/null)"
    [ -n "$c" ] || c="$(echo "$cola" | "$PY" -c 'import json,sys
print(max(25, next((int(t.get("cpu", 200)) for t in json.load(sys.stdin).get("trabajos", []) if t["id"] == sys.argv[1]), 200)))' "$(basename "$d")" 2>/dev/null)"
    [[ "$c" =~ ^[0-9]+$ ]] || c=200
    [ -e "$d/cpu" ] || echo "$c" > "$d/cpu"  # los de antes del 31-12 no lo guardaban (lectura.json enseñaba 0)
    cpu_used=$((cpu_used + c))
  done
  local cpu_budget=$(( $(nproc) * 100 ))  # los trabajos van con nice 19: el bot siempre pasa primero
  # memoria (1-1-2027): cada trabajo con su tope; entre todos, nunca más que la del VPS menos MEM_RESERVE para el bot
  local mem_budget=$(( $(awk '/^MemTotal:/ {print int($2 / 1024)}' /proc/meminfo) - MEM_RESERVE ))
  # y nunca más de lo que hay libre de verdad (1-1-2027): el VPS tiene 7,6 GB y lo comparte con otros servicios, así que lo que
  # queda para trabajos nuevos es lo disponible ahora menos 1 GB de margen (lo que ya usan los trabajos en marcha está descontado)
  local mem_free=$(( $(awk '/^MemAvailable:/ {print int($2 / 1024)}' /proc/meminfo) - 1024 ))
  # trabajos que han terminado: subir lo que dejaron
  for d in "$JOBS"/*/; do
    [ -e "$d/pid" ] || continue
    kill -0 "$(cat "$d/pid")" 2>/dev/null && continue
    [ -e "$d/subido" ] && continue
    local id; id="$(basename "$d")"
    mkdir -p "$BK_DIR/investigacion/$id"
    cp -r "$d/out/." "$BK_DIR/investigacion/$id/" 2>/dev/null
    cp "$d/log" "$d/fin" "$BK_DIR/investigacion/$id/" 2>/dev/null
    find "$BK_DIR/investigacion/$id" -type f -size +90M -delete  # GitHub no admite archivos de más de 100 MB
    (cd "$BK_DIR" && git add "investigacion/$id" && git -c user.name="edge-lab VPS" -c user.email="edge-lab@localhost" commit -q -m "investigación: $id" && \
      for i in 1 2 3; do git pull -q --rebase origin main; git push -q origin HEAD:main && break; sleep 20; done) >> "$WORK/agente.log" 2>&1
    touch "$d/subido"; log "subido $id"
  done
  # trabajos nuevos
  local ids
  ids="$(echo "$cola" | "$PY" -c 'import json,sys
for t in json.load(sys.stdin).get("trabajos", []): print(t["id"], t.get("horas", 12), int(t.get("cpu", 200)), int(t.get("mem", 0)), sep="\t")' 2>/dev/null)" || return
  local cpu_max=$(( ($(nproc) - 1) * 100 )); [ "$cpu_max" -ge 200 ] || cpu_max=200
  while IFS=$'\t' read -r id horas cpu mem; do
    [ -n "$id" ] || continue
    [[ "$id" =~ ^[A-Za-z0-9_-]+$ ]] || continue
    [ -d "$JOBS/$id" ] && continue
    [ "$running" -ge "$MAX_JOBS" ] && break
    local orden
    orden="$(echo "$cola" | "$PY" -c 'import json,sys
print(next(t["orden"] for t in json.load(sys.stdin)["trabajos"] if t["id"]==sys.argv[1]))' "$id")"
    [[ "$cpu" =~ ^[0-9]+$ ]] || cpu=200; [ "$cpu" -le "$cpu_max" ] || cpu=$cpu_max; [ "$cpu" -ge 25 ] || cpu=25  # «cpu» en cola.json (29-12), con tope núcleos − 1
    [ $((cpu_used + cpu)) -le "$cpu_budget" ] || continue  # no cabe ahora: se prueba el siguiente (uno más pequeño puede caber)
    [[ "$mem" =~ ^[0-9]+$ ]] && [ "$mem" -gt 0 ] || mem=${MEM_MAX%M}; [ "$mem" -le "$MEM_JOB_MAX" ] || mem=$MEM_JOB_MAX
    [ $((mem_used + mem)) -le "$mem_budget" ] || continue  # tampoco si no cabe su memoria: el bot se queda siempre con su parte
    [ "$mem" -le "$mem_free" ] || continue  # ni si no está libre de verdad ahora mismo
    [[ "$orden" =~ ^(python|bash)\ research/ ]] || { log "orden rechazada ($id): $orden"; mkdir -p "$JOBS/$id"; echo "rechazada" > "$JOBS/$id/fin"; continue; }
    mkdir -p "$JOBS/$id/out"
    # el código de main más reciente (los scripts de research/ no esperan al despliegue)
    git clone -q "$APP_DIR" "$JOBS/$id/src" && (cd "$JOBS/$id/src" && git fetch -q "$APP_DIR" refs/remotes/origin/main && git reset -q --hard FETCH_HEAD) || continue
    orden="${orden//\{OUT\}/$JOBS/$id/out}"
    orden="${orden/#python /$PY }"  # el python del bot (código propio de research/, no archivos bajados)
    local lim="systemd-run --user --scope --quiet -p MemoryMax=${mem}M -p MemorySwapMax=0 -p CPUQuota=${cpu}%"
    $lim true 2>/dev/null || lim="prlimit --as=$((4 * 1024 * 1024 * 1024))"  # sin systemd de usuario: tope de memoria virtual
    (
      cd "$JOBS/$id/src" || exit 1
      date -u +%FT%TZ > "$JOBS/$id/inicio"
      $lim nice -n 19 ionice -c3 timeout "${horas}h" bash -c "echo 1000 > /proc/self/oom_score_adj 2>/dev/null; $orden" > "$JOBS/$id/log" 2>&1
      # ↑ oom_score_adj 1000 (1-1-2027): si un día faltara memoria en el VPS, el sistema corta antes un trabajo que el bot
      echo "salida $? $(date -u +%FT%TZ)" > "$JOBS/$id/fin"
    ) < /dev/null 9>&- &  # sin el candado: el agente sigue pasando cada 10 min mientras el trabajo corre
    echo $! > "$JOBS/$id/pid"
    echo "$cpu" > "$JOBS/$id/cpu"; echo "$mem" > "$JOBS/$id/mem"; echo "$mem" > "$JOBS/$id/mem_reservada"
    running=$((running + 1)); cpu_used=$((cpu_used + cpu)); mem_used=$((mem_used + mem)); mem_free=$((mem_free - mem))
    log "lanzado $id ($horas h, CPU $cpu %): $orden"
  done <<< "$ids"
}

# ---------------------------------------------------------------- 3) ¿está revisada la auditoría del día?
# Decisión del usuario (28-12): que nada se quede sin mirar. A partir de las 12:00 UTC, una vez al día: si la auditoría de esta
# noche tiene hallazgos sin revisar en research/auditoria_revisada.json (main), aviso por Telegram.
audit_check() {
  [ "$((10#$(date -u +%H)))" -ge 12 ] || return
  local today; today="$(date -u +%F)"
  [ "$(get audit_alert_day)" = "$today" ] && return
  local msg
  msg="$(cd "$APP_DIR" && "$PY" - <<'PYEOF'
import json
from pathlib import Path
from edge_lab.lab_view import attach_reviews
try:
    a = json.loads(Path("data/audit/latest.json").read_text())
except (OSError, ValueError):
    raise SystemExit
f = a.get("findings", [])
n = attach_reviews(f, a.get("date"))
if f and n < len(f):
    print(f"{len(f) - n} de {len(f)} hallazgos de la auditoría del {a.get('date')} siguen sin revisar")
PYEOF
)"
  put audit_alert_day "$today"
  [ -n "$msg" ] && avisar "🤖 agente: $msg (el investigador no ha pasado o su PR no se ha fusionado)"
}

# ---------------------------------------------------------------- 4) copia de la grabadora (política de datos, 28-12)
# La grabadora (data/market/AAAA-MM-DD.sqlite, ~250-400 MB/día) solo vivía en el VPS: hasta el 28-12 la copia era a mano. Ahora,
# a partir de la 01:00 UTC, el agente comprime cada día cerrado que falte en edge-lab-backup (externos/grabadora/, xz; en trozos
# de 90 MB si pasa de eso, porque GitHub no admite archivos de más de 100 MB) y lo sube. Un día por pasada. En el VPS se quedan
# los últimos EDGE_RETENTION_DAYS (120) y, si falta disco, el bot borra los más viejos (recorder.purge_for_space): ya están copiados.
grabadora_step() {
  [ "$((10#$(date -u +%H)))" -ge 1 ] || return
  local dst="$BK_DIR/externos/grabadora" today f d tmp
  [ -d "$BK_DIR/.git" ] || return
  mkdir -p "$dst"
  today="$(date -u +%F)"
  for f in $(ls "$APP_DIR/data/market/"20??-??-??.sqlite 2>/dev/null | sort); do
    d="$(basename "$f" .sqlite)"
    [ "$d" \< "2026-12-27" ] && continue  # lo anterior ya se copió a mano
    [ "$d" = "$today" ] && continue
    ls "$dst/$d.sqlite.xz"* > /dev/null 2>&1 && continue
    tmp="$WORK/grab_$d.sqlite"
    "$PY" -c 'import sqlite3,sys; a=sqlite3.connect(f"file:{sys.argv[1]}?mode=ro", uri=True); b=sqlite3.connect(sys.argv[2]); a.backup(b); b.close()' "$f" "$tmp" || { rm -f "$tmp"; return; }
    nice -n 19 xz -T2 -6 -c "$tmp" > "$tmp.xz" && rm -f "$tmp" || { rm -f "$tmp" "$tmp.xz"; return; }
    if [ "$(stat -c %s "$tmp.xz")" -gt $((90 * 1024 * 1024)) ]; then
      split -b 90M -d "$tmp.xz" "$dst/$d.sqlite.xz.part"; rm -f "$tmp.xz"
    else
      mv "$tmp.xz" "$dst/$d.sqlite.xz"
    fi
    (cd "$BK_DIR" && git add externos/grabadora && git -c user.name="edge-lab VPS" -c user.email="edge-lab@localhost" commit -q -m "grabadora: $d" && \
      for i in 1 2 3; do git pull -q --rebase origin main; git push -q origin HEAD:main && break; sleep 20; done) >> "$WORK/agente.log" 2>&1
    put grabadora_last "$d"; log "grabadora copiada: $d"
    return  # un día por pasada
  done
}

# ---------------------------------------------------------------- 5) copia de la grabadora Binance-OKX (leadlag, 29-12)
# data/leadlag/AAAA-MM-DD.csv.gz (~10 MB/día, ya comprimido) se borraba a los 45 días sin copia. Cada día cerrado que falte va a
# edge-lab-backup (externos/leadlag/), con coins.json (las monedas fijas). Todos los que falten en un solo commit.
leadlag_step() {
  [ "$((10#$(date -u +%H)))" -ge 1 ] || return
  local src="$APP_DIR/data/leadlag" dst="$BK_DIR/externos/leadlag" today f d n=0
  [ -d "$BK_DIR/.git" ] && [ -d "$src" ] || return
  mkdir -p "$dst"
  today="$(date -u +%F)"
  for f in $(ls "$src/"20??-??-??.csv.gz 2>/dev/null | sort); do
    d="$(basename "$f" .csv.gz)"
    [ "$d" = "$today" ] && continue
    [ -s "$dst/$d.csv.gz" ] && continue
    [ "$(stat -c %s "$f")" -gt $((90 * 1024 * 1024)) ] && { log "leadlag: $d pasa de 90 MB, no se copia"; continue; }
    cp "$f" "$dst/" && n=$((n + 1))
  done
  [ -s "$src/coins.json" ] && cp "$src/coins.json" "$dst/"
  [ "$n" -gt 0 ] || return
  (cd "$BK_DIR" && git add externos/leadlag && git -c user.name="edge-lab VPS" -c user.email="edge-lab@localhost" commit -q -m "leadlag: $n días" && \
    for i in 1 2 3; do git pull -q --rebase origin main; git push -q origin HEAD:main && break; sleep 20; done) >> "$WORK/agente.log" 2>&1
  log "leadlag copiado: $n días"
}

# ---------------------------------------------------------------- 6) copia del diario de las órdenes de verdad (1-1-2027)
# data/real_diario/<estrategia>/AAAA-MM-DD.jsonl (edge_lab/mm_real.py: cada orden, respuesta, llenado, saldo y cuadre de los bots de
# verdad) → edge-lab-backup (externos/real_diario/<estrategia>/AAAA-MM-DD.jsonl.gz), cada día cerrado que falte, para analizar la prueba.
real_diario_step() {
  local src="$APP_DIR/data/real_diario" dst="$BK_DIR/externos/real_diario" today f d st n=0
  [ -d "$BK_DIR/.git" ] && [ -d "$src" ] || return
  today="$(date -u +%F)"
  for f in $(ls "$src"/*/20??-??-??.jsonl 2>/dev/null | sort); do
    d="$(basename "$f" .jsonl)"; st="$(basename "$(dirname "$f")")"
    [ "$d" = "$today" ] && continue
    [[ "$st" =~ ^[A-Za-z0-9_-]+$ ]] || continue
    [ -s "$dst/$st/$d.jsonl.gz" ] && continue
    mkdir -p "$dst/$st" && gzip -c "$f" > "$dst/$st/$d.jsonl.gz" && n=$((n + 1))
  done
  [ "$n" -gt 0 ] || return
  (cd "$BK_DIR" && git add externos/real_diario && git -c user.name="edge-lab VPS" -c user.email="edge-lab@localhost" commit -q -m "diario real: $n días" && \
    for i in 1 2 3; do git pull -q --rebase origin main; git push -q origin HEAD:main && break; sleep 20; done) >> "$WORK/agente.log" 2>&1
  log "diario real copiado: $n días"
}

# ---------------------------------------------------------------- estado
write_state() {
  "$PY" - "$WORK" "$JOBS" "$STATE" <<'EOF'
import json, os, sys, time
work, jobs, state = sys.argv[1:4]
def r(p, d=""):
    try: return open(p).read().strip()
    except OSError: return d
out = {"ts": int(time.time()), "cpus": os.cpu_count(), "carga": [round(x, 2) for x in os.getloadavg()], "despliegue": r(f"{work}/deploy_msg"), "ultimo_despliegue": int(r(f"{work}/last_deploy", "0") or 0),
       "grabadora_copiada_hasta": r(f"{work}/grabadora_last"), "trabajos": {}}
def du(p):
    t = 0
    for root, _, files in os.walk(p):
        for f in files:
            try: t += os.path.getsize(os.path.join(root, f))
            except OSError: pass
    return round(t / 1e9, 1)
st = os.statvfs(work)
home = os.path.dirname(work)
mi = {}
for line in open("/proc/meminfo"):
    k, v = line.split(":", 1); mi[k] = int(v.split()[0]) // 1024
out["memoria_mb"] = {"total": mi.get("MemTotal"), "disponible": mi.get("MemAvailable"), "para_el_bot": 2048}
out["disco_gb"] = {"libre": round(st.f_bavail * st.f_frsize / 1e9, 1), "total": round(st.f_blocks * st.f_frsize / 1e9, 1),
                   "grabadora": du(f"{home}/edge-lab/data/market"), "historial": du(f"{work}/datos"), "trabajos": du(jobs)}
def _alive(j):
    pid = r(f"{jobs}/{j}/pid"); return bool(pid) and os.path.exists(f"/proc/{pid}")
# 02-01-2027: los 20 más recientes por hora de inicio y TODOS los que están en marcha (antes, los 20 últimos por orden alfabético:
# lighter-libro-1, comision-* o capital-* no salían aunque estuvieran corriendo)
_all = sorted(os.listdir(jobs), key=lambda j: (r(f"{jobs}/{j}/inicio"), j))
for j in [x for x in _all if _alive(x) and x not in _all[-20:]] + _all[-20:]:
    d = f"{jobs}/{j}"
    pid = r(f"{d}/pid"); alive = bool(pid) and os.path.exists(f"/proc/{pid}")
    log = r(f"{d}/log").splitlines()
    out["trabajos"][j] = {"inicio": r(f"{d}/inicio"), "fin": r(f"{d}/fin"), "en_marcha": alive, "subido": os.path.exists(f"{d}/subido"),
                          "ultimas_lineas": log[-3:]}
    if alive:  # 1-1-2027: lo que reserva y lo que usa de verdad (MB), y la CPU que tiene permitida (%)
        out["trabajos"][j].update({"mem_reservada": int(r(f"{d}/mem_reservada", r(f"{d}/mem", "0")) or 0),
                                   "mem_real": int(r(f"{d}/mem_real", "0") or 0), "cpu": int(r(f"{d}/cpu", "0") or 0)})
tmp = state + ".tmp"; json.dump(out, open(tmp, "w"), ensure_ascii=False); os.replace(tmp, state)
EOF
}

deploy_step
cola_step
audit_check
grabadora_step
leadlag_step
real_diario_step
write_state
tail -n 2000 "$WORK/agente.log" > "$WORK/agente.log.tmp" 2>/dev/null && mv "$WORK/agente.log.tmp" "$WORK/agente.log"
