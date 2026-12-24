"""La v13 en Hyperliquid (ideas mm-hyperliquid y mm-v13-papel, 24-12-2026)."""
import asyncio

from edge_lab.events import HL_MAKER, HL_TAKER
from edge_lab.hyperliquid import hl_tick
from edge_lab.ledger import Ledger
from edge_lab.market import MarketState, Quote
from edge_lab.strategies.market_maker_v2 import HLScanner, MarketMakerV13HL

T0 = 1_797_000_000.0


def test_hl_tick_matches_live_books():
    assert hl_tick(0.0734, 2) == 1e-4        # EIGEN: lo limitan los decimales (6 − 2)
    assert abs(hl_tick(0.000844, 0) - 1e-6) < 1e-15   # GALA
    assert hl_tick(45000.0, 5) == 1.0       # BTC: 5 cifras significativas
    assert hl_tick(123456.0, 5) == 1.0      # los enteros siempre valen
    assert hl_tick(0.0, 2) == 0.0


class FakeHL:
    def __init__(self):
        self.calls = []

    async def perp_specs(self):
        return {"HL:XTEN": {"ct": 1.0, "tick": 0.0, "sz": 0}, "HL:EIGEN": {"ct": 1.0, "tick": 0.0, "sz": 2}}

    async def perp_tickers(self, min_vlm, min_impact_bp):
        self.calls.append((min_vlm, min_impact_bp))
        return [{"inst": "HL:XTEN", "bid": 0.1000, "ask": 0.1003, "vol_usd": 3e6},     # 30 pb, salto 1e-5: cabe
                {"inst": "HL:EIGEN", "bid": 0.0734, "ask": 0.0735, "vol_usd": 3e6}]   # un solo salto: no cabe


def test_scanner_uses_price_dependent_tick(tmp_path):
    sc, rest = HLScanner(Ledger(tmp_path / "l.sqlite")), FakeHL()
    sel = asyncio.run(sc.scan(rest, T0))
    assert sel == ["HL:XTEN"] and rest.calls == [(1e6, 6.0)]
    assert abs(sc.specs["HL:XTEN"]["tick"] - 1e-5) < 1e-15 and sc.specs["HL:EIGEN"]["tick"] == 1e-4


def test_v13_hl_quotes_inside_with_hl_fees(tmp_path):
    ledger, market = Ledger(tmp_path / "l.sqlite"), MarketState()
    sc = HLScanner(ledger)
    asyncio.run(sc.scan(FakeHL(), T0))
    mm = MarketMakerV13HL(ledger, market, sc, 100.0, HL_MAKER, HL_TAKER)
    assert mm.name == "market_maker_v13_hl" and mm.cfg.vol_widen_k == 2.0 and mm.cfg.min_volume_usd == 1e6
    for k in range(61):
        market.on_quote(Quote("HL:XTEN", 0.1000, 0.1003, 1.0, 1.0, T0 + k))
        mm.tick(T0 + k)
    o = mm.orders.get("HL:XTEN")
    assert o and abs(o["buy"].px - 0.10001) < 1e-12 and abs(o["sell"].px - 0.10029) < 1e-12
