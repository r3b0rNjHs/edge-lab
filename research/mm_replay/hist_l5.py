"""Desequilibrio del libro en 5 niveles para un día UTC de una moneda (idea mm-golpes-filtro): descarga el L2 de OKX,
lo reconstruye con cpp/book5 y guarda OUT/AAAA-MM-DD/INST.l5.npz con b5, a5 (float32, suma de tamaños de los 5
mejores niveles en s + 0,5, mismo muestreo que hist_day) y bid, ask para comprobar la alineación; borra el crudo.

  hist_l5.py OUT TMP INST AAAA-MM-DD
"""
from __future__ import annotations

import json
import os
import subprocess
import sys
from datetime import date, datetime, timezone
from pathlib import Path

import numpy as np

L2_URL = "https://static.okx.com/cdn/okx/match/orderbook/pro/L2/400lv/daily/{d}/{inst}-L2orderbook-400lv-{D}.tar.gz"
BIN = Path(__file__).resolve().parent.parent / "cpp" / "book5"


def main(out_dir, tmp_dir, inst, day_s):
    day = date.fromisoformat(day_s)
    out = Path(out_dir) / day_s / f"{inst}.l5.npz"
    if out.exists():
        print(json.dumps({"inst": inst, "day": day_s, "status": "ya"}))
        return
    t0 = int(datetime(day.year, day.month, day.day, tzinfo=timezone.utc).timestamp())
    tmp = Path(tmp_dir) / f"{inst}-{day_s}-{os.getpid()}.tar.gz"
    tmp.parent.mkdir(parents=True, exist_ok=True)
    try:
        r = subprocess.run(["curl", "-sS", "-f", "--retry", "3", "--max-time", "900", "-o", str(tmp),
                            L2_URL.format(d=day.strftime("%Y%m%d"), inst=inst, D=day_s)], capture_output=True)
        if r.returncode != 0:
            print(json.dumps({"inst": inst, "day": day_s, "status": "falta-libro"}))
            return
        cmd = f"{sys.executable!r} -m isal.igzip -d -c {str(tmp)!r} | tar xf - -O | {str(BIN)!r} {t0} {t0 + 86400}"
        a = np.frombuffer(subprocess.run(["bash", "-o", "pipefail", "-c", cmd], capture_output=True, check=True).stdout,
                          dtype=np.float64)[:-1].reshape(-1, 4)
        out.parent.mkdir(parents=True, exist_ok=True)
        np.savez_compressed(out.with_suffix(".tmp.npz"), bid=a[:, 0], ask=a[:, 1], b5=a[:, 2].astype(np.float32),
                            a5=a[:, 3].astype(np.float32))
        os.replace(out.with_suffix(".tmp.npz"), out)
        print(json.dumps({"inst": inst, "day": day_s, "status": "ok"}))
    finally:
        tmp.unlink(missing_ok=True)


if __name__ == "__main__":
    main(*sys.argv[1:5])
