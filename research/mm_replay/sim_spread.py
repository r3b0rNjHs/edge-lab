"""mm-dynamic-spread (regla fijada el 25-12-2026 en ideas.json): ¿un spread mínimo que crece más con la volatilidad
(estilo Avellaneda-Stoikov) mejora la v13? Mismo simulador, datos y criterios que §103 (sim_ampliar.py); solo cambian
las políticas. A0 = v13 (spread ≥ 12 pb + 2·σ de 60 s), reutilizado de §103.

Uso: igual que sim_ampliar.py (--only D1…D4, luego --combine); copiar antes OUT_A0 a {out}.A0.pkl.
"""
from __future__ import annotations

import sys
from dataclasses import replace
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import sim_ampliar as sa  # noqa: E402

A0 = sa.A0
sa.POLICIES = [
    A0,
    replace(A0, name="D1", vol_widen_k=4.0),
    replace(A0, name="D2", vol_widen_k=6.0),
    replace(A0, name="D3", vol_widen_k=4.0, vol_secs=300),
    replace(A0, name="D4", vol_widen_k=2.0, vol_secs=300),
]

if __name__ == "__main__":
    sa.main()
