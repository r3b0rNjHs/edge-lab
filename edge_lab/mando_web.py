"""La puerta web del mando del dinero real (1-1-2027): un servidor HTTP mínimo, solo en 127.0.0.1, al que Caddy pasa /api/.

- La web ya pide usuario y contraseña (basic_auth de Caddy). Además, cada orden lleva la clave del mando en la cabecera
  «X-Mando-Clave» (EDGE_MANDO_CLAVE en el .env). Una cabecera propia no la puede mandar otra web desde tu navegador (haría falta
  un permiso CORS que aquí no se da), así que una página ajena no puede dar órdenes aunque tu navegador recuerde la contraseña.
- Tras 5 claves mal en 10 min, la puerta se cierra 30 min y avisa por Telegram.
- Sin dependencias: asyncio.start_server y un análisis de HTTP/1.1 justo para POST /api/mando con un JSON pequeño.
"""
from __future__ import annotations

import asyncio
import hmac
import json
import logging
import time
from typing import Callable

log = logging.getLogger(__name__)

MAX_BODY = 4096
FAILS, FAIL_WINDOW, LOCK_SECS = 5, 600, 1800


class Gate:
    def __init__(self, clave: str, notify: Callable[[str], None] | None = None):
        self.clave = clave.encode()
        self.notify = notify or (lambda m: None)
        self.fails: list[float] = []
        self.locked_until = 0.0

    def check(self, given: str, now: float | None = None) -> str | None:
        """None si la clave vale; si no, el motivo."""
        now = now or time.time()
        if now < self.locked_until:
            return f"puerta cerrada por claves equivocadas; se abre en {int((self.locked_until - now) / 60) + 1} min"
        if given and hmac.compare_digest(given.encode(), self.clave):
            self.fails.clear()
            return None
        self.fails = [t for t in self.fails if t > now - FAIL_WINDOW] + [now]
        if len(self.fails) >= FAILS:
            self.locked_until = now + LOCK_SECS
            self.fails.clear()
            self.notify("🔒 Mando de la web: 5 claves equivocadas en 10 min. Cerrado 30 min. Si no has sido tú, cambia EDGE_MANDO_CLAVE.")
        return "clave del mando equivocada"


def handle(mando, gate: Gate, method: str, path: str, headers: dict, body: bytes) -> tuple[int, dict]:
    if path.split("?")[0] != "/api/mando":
        return 404, {"ok": False, "msg": "no existe"}
    if method != "POST":
        return 405, {"ok": False, "msg": "solo POST"}
    why = gate.check(headers.get("x-mando-clave", ""))
    if why:
        return 403, {"ok": False, "msg": why}
    try:
        cmd = json.loads(body or b"{}")
        if not isinstance(cmd, dict):
            raise ValueError
    except ValueError:
        return 400, {"ok": False, "msg": "la orden no es un JSON válido"}
    cmd.pop("clave", None)
    r = mando.run(cmd, "web")
    return 200, {"ok": r.ok, "msg": r.msg}


async def _client(reader: asyncio.StreamReader, writer: asyncio.StreamWriter, mando, gate: Gate) -> None:
    code, out = 400, {"ok": False, "msg": "petición mal formada"}
    try:
        head = await asyncio.wait_for(reader.readuntil(b"\r\n\r\n"), timeout=10)
        lines = head.decode("latin-1").split("\r\n")
        method, path, _ = lines[0].split(" ", 2)
        headers = {}
        for ln in lines[1:]:
            if ":" in ln:
                k, v = ln.split(":", 1)
                headers[k.strip().lower()] = v.strip()
        n = int(headers.get("content-length") or 0)
        if n > MAX_BODY:
            code, out = 413, {"ok": False, "msg": "demasiado grande"}
        else:
            body = await asyncio.wait_for(reader.readexactly(n), timeout=10) if n else b""
            code, out = handle(mando, gate, method, path, headers, body)
    except (asyncio.IncompleteReadError, asyncio.LimitOverrunError, asyncio.TimeoutError, ValueError):
        pass
    except Exception:  # noqa: BLE001
        log.exception("mando web")
        code, out = 500, {"ok": False, "msg": "error del bot"}
    data = json.dumps(out, ensure_ascii=False).encode()
    reason = {200: "OK", 400: "Bad Request", 403: "Forbidden", 404: "Not Found", 405: "Method Not Allowed", 413: "Too Large", 500: "Error"}
    writer.write(f"HTTP/1.1 {code} {reason.get(code, 'OK')}\r\nContent-Type: application/json; charset=utf-8\r\n"
                 f"Content-Length: {len(data)}\r\nCache-Control: no-store\r\nConnection: close\r\n\r\n".encode() + data)
    try:
        await writer.drain()
    finally:
        writer.close()


async def serve(mando, clave: str, port: int, notify: Callable[[str], None] | None = None) -> None:
    gate = Gate(clave, notify)
    if len(clave) < 12:
        (notify or log.warning)("🎛️ El panel del mando de la web no arranca: EDGE_MANDO_CLAVE tiene que tener 12 caracteres o más. "
                                "El comando del VPS y Telegram siguen funcionando.")
        return
    try:
        server = await asyncio.start_server(lambda r, w: _client(r, w, mando, gate), "127.0.0.1", port)
    except OSError as e:
        (notify or log.warning)(f"🎛️ El panel del mando de la web no arranca ({e}): ¿el puerto {port} está ocupado? Cambia "
                                "EDGE_MANDO_PUERTO y lanza otra vez deploy/setup_mando.sh con ese puerto. El comando del VPS y Telegram siguen.")
        return
    log.info("mando web en 127.0.0.1:%s", port)
    async with server:
        await server.serve_forever()
