// Proceso PM2 de edge-lab (mismo demonio PM2 que el resto de servicios, usuario `deploy`).
const path = require("node:path");
const root = path.resolve(__dirname, "..");

module.exports = {
  apps: [
    {
      name: "edge-lab",
      script: path.join(root, ".venv/bin/python"),
      args: "-m edge_lab run",
      interpreter: "none",
      cwd: root,
      max_memory_restart: "600M",  // 400 → 600 el 28-12: el VPS tiene 7,7 GB y ~5 GB libres; mientras se busca qué crece (memwatch.py)
      env: { MALLOC_ARENA_MAX: "2" },  // 28-12: la memoria crecía sin objetos nuevos (fragmentación con varios hilos)
      restart_delay: 5000,
      kill_timeout: 10000,
      out_file: path.join(root, "logs/edge-lab-out.log"),
      error_file: path.join(root, "logs/edge-lab-error.log"),
      merge_logs: true,
      log_date_format: "YYYY-MM-DD HH:mm:ss",
    },
  ],
};
