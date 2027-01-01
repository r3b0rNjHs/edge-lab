"""El comando del mando del dinero real (se lanza en el VPS, como deploy):

    sudo -u deploy bash -lc 'cd ~/edge-lab && .venv/bin/python -m edge_lab.real estado'

Deja la orden al bot en marcha (data/mando/entrada) y enseña su respuesta. Las órdenes, en edge_lab/real_control.py (AYUDA).
"""
from __future__ import annotations

import argparse
import sys

from .config import Settings
from .real_control import AYUDA, send


def parse(argv: list[str]) -> dict:
    p = argparse.ArgumentParser(prog="python -m edge_lab.real", description=AYUDA, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("orden", nargs="?", default="ayuda")
    p.add_argument("bot", nargs="?", default=None)
    p.add_argument("cantidad", nargs="?", default=None, help="$ para aportar, retirar o tope; %% para cupo; líneas para diario")
    p.add_argument("--capital")
    p.add_argument("--cupo")
    p.add_argument("--tope")
    p.add_argument("--cerrar", action="store_true", help="con parar: vender todo a mercado")
    p.add_argument("--si", action="store_true", help="confirmar lo que no tiene vuelta atrás")
    a = p.parse_args(argv)
    cmd = {"orden": a.orden, "bot": a.bot or ("todo" if a.orden in ("estado", "pausar", "parar", "reanudar") else None),
           "capital": a.capital, "cupo": a.cupo, "tope": a.tope, "cerrar": a.cerrar, "si": a.si}
    if a.cantidad is not None:
        cmd["n" if a.orden == "diario" else "cantidad"] = a.cantidad
    return {k: v for k, v in cmd.items() if v not in (None, False)}


def main(argv: list[str] | None = None) -> int:
    cmd = parse(sys.argv[1:] if argv is None else argv)
    if cmd["orden"] in ("ayuda", "help", "-h"):
        print(AYUDA)
        return 0
    r = send(Settings.from_env().data_dir, cmd)
    print(("✅ " if r.get("ok") else "⚠️  ") + str(r.get("msg")))
    return 0 if r.get("ok") else 1


if __name__ == "__main__":
    raise SystemExit(main())
