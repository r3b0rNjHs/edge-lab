"""Medidor de spreads de Hyperliquid y su veredicto fijado (idea mm-hyperliquid)."""
import asyncio
import importlib.util
from pathlib import Path

from edge_lab import hyperliquid as hl

spec = importlib.util.spec_from_file_location("hl_mm_spreads", Path(__file__).parents[1] / "research/hl_mm_spreads.py")
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)


def test_spreads_only_crypto_with_volume():
    class R:
        def json(self):
            return {"levels": [[{"px": "1.0", "sz": "5"}], [{"px": "1.001", "sz": "7"}]]}

    class C:
        async def post(self, url, json=None):
            return R()

    rows = [{"coin": "AAA", "vlm": 2e6}, {"coin": "BBB", "vlm": 5e5}, {"coin": "xyz:GOLD", "vlm": 9e9}]
    out = asyncio.run(hl.spreads(C(), rows, pause=0))
    assert [(r[1], r[2], r[3], r[6]) for r in out] == [("AAA", 1.0, 1.001, 2e6)]


def test_judge_rule():
    days = [f"2026-12-{d}" for d in range(18, 23)]
    rows = []
    for d in days:
        for coin, ask in (("W1", 1.0012), ("W2", 1.001), ("W3", 1.0011), ("N", 1.0002)):
            rows.append((d, 0, coin, 1.0, ask, 2e6))
    r = mod.judge(rows)
    assert r["sirven"] == ["W1", "W2", "W3"] and r["pasa"]
    assert not mod.judge([x for x in rows if x[0] != days[0]])["pasa"]  # 4 días: no basta
