"""Lo que OKX Europe solo enseña con la cuenta del usuario (29-12-2026, petición del usuario: leer la documentación y
pedirle lo que solo se ve con su cuenta). SOLO LEE: no envía órdenes ni cambia nada.

Pregunta a OKX, con la clave del .env (operar sí, retirar no):
- account/config: nivel de comisiones, modo de cuenta y de posición, modo anti-autoejecución (acctStpMode).
- account/trade-fee de las X-Perps (FUTURES) y del contado: comisiones maker/taker y la de las órdenes RPI («rpiMaker»).
- account/instruments de las X-Perps: si la cuenta puede poner órdenes RPI (campo rpi: 0 no existe, 1 existe sin permiso,
  2 permitido) y el apalancamiento máximo.
- trade/account-rate-limit: límite de órdenes por 2 s.
- account/liquidity-booster-budget: si la cuenta está en el programa «X-Perps & Spot Booster».
- system/status: mantenimientos anunciados.

Uso en el VPS (lo lanza el usuario, una vez):  cd ~/edge-lab && .venv/bin/python research/okx_cuenta.py
Escribe data/cuenta_okx_<fecha>.json y un resumen. Nunca imprime la clave.
"""
from __future__ import annotations

import asyncio
import collections
import json
import sys
from datetime import datetime, timezone
from pathlib import Path

import httpx

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from edge_lab.config import Settings  # noqa: E402
from edge_lab.execution_okx import OkxEuExecutor  # noqa: E402
from edge_lab.ledger import Ledger  # noqa: E402

KEEP_CFG = ("acctLv", "posMode", "level", "levelTmp", "acctStpMode", "perm", "type", "enableSpotBorrow", "ctIsoMode",
            "mgnIsoMode", "feeType", "settleCcy")


async def ask(ex: OkxEuExecutor, method: str, path: str, params: dict | None = None):
    try:
        return await ex._private(method, path, params=params)
    except Exception as e:  # noqa: BLE001 — se apunta y se sigue con lo demás
        return {"error": str(e)[:200]}


async def main() -> None:
    s = Settings.from_env(Path(__file__).resolve().parents[1])
    if not (s.okx_api_key and s.okx_api_secret and s.okx_api_passphrase):
        raise SystemExit("Faltan EDGE_OKX_API_KEY, EDGE_OKX_API_SECRET o EDGE_OKX_API_PASSPHRASE en .env")
    res: dict = {"fecha": datetime.now(timezone.utc).isoformat(timespec="seconds")}
    async with httpx.AsyncClient() as h:
        ex = OkxEuExecutor(Ledger(s.data_dir / "ledger.sqlite"), h, s.data_dir, mode="real", key=s.okx_api_key,
                           secret=s.okx_api_secret, passphrase=s.okx_api_passphrase)
        cfg = await ask(ex, "GET", "account/config")
        res["config"] = {k: v for k, v in cfg[0].items() if k in KEEP_CFG} if isinstance(cfg, list) and cfg else cfg
        res["comisiones"] = {}
        for typ, extra in (("FUTURES", {"instFamily": "BTC-USD_UM_XPERP"}), ("FUTURES", {}), ("SPOT", {})):
            r = await ask(ex, "GET", "account/trade-fee", {"instType": typ, **extra})
            key = typ + ("" if not extra else "/" + extra["instFamily"])
            res["comisiones"][key] = r if not isinstance(r, list) else [
                {k: v for k, v in x.items() if k in ("level", "maker", "taker", "makerU", "takerU", "makerUSDC",
                                                        "takerUSDC", "rpiMaker", "fiat", "category", "ruleType")}
                for x in r] + [{"grupos": [{k: g.get(k) for k in ("groupId", "maker", "taker", "rpiMaker")}
                                           for x in r for g in (x.get("feeGroup") or [])]}]
        ins = await ask(ex, "GET", "account/instruments", {"instType": "FUTURES"})
        if isinstance(ins, list):
            xp = [i for i in ins if "XPERP" in i.get("instId", "")]
            res["xperps"] = {"cuantas": len(xp), "rpi": dict(collections.Counter(str(i.get("rpi")) for i in xp)),
                             "apalancamiento_max": dict(collections.Counter(str(i.get("lever")) for i in xp)),
                             "con_rpi_permitido": [i["instId"] for i in xp if str(i.get("rpi")) == "2"][:40],
                             "grupos_de_comision": dict(collections.Counter(str(i.get("groupId")) for i in xp))}
        else:
            res["xperps"] = ins
        res["limite_ordenes"] = await ask(ex, "GET", "trade/account-rate-limit")
        res["booster"] = await ask(ex, "GET", "account/liquidity-booster-budget")
        try:
            r = await h.get("https://eea.okx.com/api/v5/system/status", timeout=20)
            res["mantenimientos"] = [{k: x.get(k) for k in ("title", "state", "begin", "end", "serviceType", "system")}
                                     for x in r.json().get("data", [])]
        except Exception as e:  # noqa: BLE001
            res["mantenimientos"] = {"error": str(e)[:200]}
    out = s.data_dir / f"cuenta_okx_{datetime.now(timezone.utc):%Y%m%d_%H%M}.json"
    out.write_text(json.dumps(res, ensure_ascii=False, indent=1))
    print(json.dumps(res, ensure_ascii=False, indent=1))
    print(f"\nGuardado en {out}. Pégame lo de arriba (no lleva la clave).")


if __name__ == "__main__":
    asyncio.run(main())
