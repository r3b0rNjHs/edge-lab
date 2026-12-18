"""X-Perps de OKX Europe: medidor (idea mm-xperps) y su veredicto fijado; IBS en X-Perps (idea ibs-xperps)."""
import asyncio
import importlib.util
import math
from pathlib import Path

from edge_lab.ledger import Ledger
from edge_lab.strategies.ibs_xperp import IbsXPerpSoxlStrategy, IbsXPerpStrategy
from edge_lab.xperps import FEE_TAKER, snapshot_rows

spec = importlib.util.spec_from_file_location("xperp_spreads", Path(__file__).parents[1] / "research/xperp_spreads.py")
mod = importlib.util.module_from_spec(spec)
spec.loader.exec_module(mod)


def tick(inst, bid, ask, last, vol):
    return {"instId": inst, "bidPx": str(bid), "askPx": str(ask), "last": str(last), "volCcy24h": str(vol),
            "bidSz": "2", "askSz": "3"}


def test_snapshot_rows_keeps_xperps_and_matching_swaps():
    xi = [{"instId": "NOT-USD_UM_XPERP-310905", "ctVal": "100"}, {"instId": "BTC-USD-261225", "ctVal": "100"}]
    si = [{"instId": "NOT-USDT-SWAP", "ctVal": "100"}, {"instId": "DOGE-USDT-SWAP", "ctVal": "1000"}]
    xt = [tick("NOT-USD_UM_XPERP-310905", 1.0, 1.002, 1.001, 1000), tick("BTC-USD-261225", 1, 2, 1, 1),
          {"instId": "NOT-USD_UM_XPERP-310905", "bidPx": "", "askPx": "", "last": ""}]
    st = [tick("NOT-USDT-SWAP", 1.0, 1.0005, 1.0, 5000), tick("DOGE-USDT-SWAP", 1, 2, 1, 1)]
    rows = snapshot_rows(xi, xt, si, st, 7)
    assert [(r[1], r[2], r[7]) for r in rows] == [("NOT-USD_UM_XPERP-310905", "xperp", 100.0),
                                                   ("NOT-USDT-SWAP", "swap", 100.0)]
    assert math.isclose(rows[0][8], 1001.0)


def test_judge_rule():
    days = [f"2026-12-{d}" for d in range(19, 24)]
    rows = []
    for d in days:
        for coin, ask in (("W1", 1.0015), ("W2", 1.0013), ("W3", 1.002), ("N", 1.001)):
            rows.append((d, 0, f"{coin}-USD_UM_XPERP-310101", "xperp", 1.0, ask, 1e6))
            rows.append((d, 0, f"{coin}-USDT-SWAP", "swap", 1.0, 1.0005, 9e6))
    rows.append((days[0], 0, "LOW-USD_UM_XPERP-310101", "xperp", 1.0, 1.01, 1e5))  # mucho spread, poco volumen
    r = mod.judge(rows)
    assert sorted(r["sirven"]) == ["W1", "W2", "W3"] and r["pasa"]
    w1 = next(m for m in r["monedas"] if m["coin"] == "W1")
    assert round(w1["cociente"], 1) == 3.0
    assert not mod.judge([x for x in rows if x[0] != days[0]])["pasa"]  # 4 días: no basta


class FakeXP:
    def __init__(self, bid, ask, idx, fund=0.0, step=0.01):
        self.b, self.a, self.i, self.f, self._step = bid, ask, idx, fund, step

    def step(self):
        return self._step

    async def book(self):
        return self.b, self.a

    async def index(self):
        return self.i

    async def funding_sum(self, since):
        return self.f


def make(cls, tmp_path, xp, sig):
    s = cls(Ledger(tmp_path / "l.sqlite"), market=None, yahoo=None, http=None, capital=100.0)
    s.xp = xp

    async def live(now):
        return sig

    async def chk():
        return None

    s.live_signal, s.check_official = live, chk
    return s


def test_ibs_xperp_buys_lot_rounded_with_taker_fee_and_sells(tmp_path):
    xp = FakeXP(660.0, 661.0, 660.5, fund=0.001)
    s = make(IbsXPerpStrategy, tmp_path, xp, ("2026-12-18", 0.2))
    asyncio.run(s.decide(1000.0))
    op = s.st["open"]
    assert op["px"] == 661.0 and op["fee"] == FEE_TAKER
    assert math.isclose(op["qty"], 0.15) and s.account.cash > 0  # 100/661 = 0,151 → lote 0,01
    assert s.prices() == {s.INST: 660.5}
    s.live_signal = make(IbsXPerpStrategy, tmp_path / "x", xp, ("2026-12-19", 0.8)).live_signal
    asyncio.run(s.decide(2000.0))
    t = s.ledger.round_trips(s.NAME)[0]
    assert s.st["open"] is None and math.isclose(t["net_ret"], 660 / 661 - 1 - 2 * FEE_TAKER - 0.001)


def test_ibs_xperp_skips_when_far_from_index(tmp_path):
    s = make(IbsXPerpSoxlStrategy, tmp_path, FakeXP(41.0, 41.02, 43.0), ("2026-12-18", 0.05))
    asyncio.run(s.decide(1000.0))
    assert s.st["open"] is None and s.st["skipped"] == 1


def test_vix_xperp_soxl_buys_when_vix_high(tmp_path):
    from edge_lab.strategies.ibs_xperp import VixXPerpSoxlStrategy
    s = make(VixXPerpSoxlStrategy, tmp_path, FakeXP(41.0, 41.02, 41.01), ("2026-12-18", 1.15))
    asyncio.run(s.decide(1000.0))
    assert s.st["open"]["fee"] == FEE_TAKER and s.st["open"]["px"] == 41.02
    s2 = make(VixXPerpSoxlStrategy, tmp_path / "b", FakeXP(41.0, 41.02, 41.01), ("2026-12-18", 1.05))
    asyncio.run(s2.decide(1000.0))
    assert s2.st["open"] is None
