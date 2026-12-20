"""IBS en los perpetuos de Kraken (idea ibs-kraken): misma regla que Hyperliquid, ejecución y costes de Kraken."""
import asyncio

from edge_lab.kraken import FEE_TAKER
from edge_lab.ledger import Ledger
from edge_lab.strategies.ibs_hl import IbsHlSoxlStrategy
from edge_lab.strategies.ibs_kraken import IbsKrSoxlStrategy, KRAKEN_TWINS, RevKrTeslaStrategy


class R:
    def __init__(self, d):
        self.d = d

    def raise_for_status(self):
        pass

    def json(self):
        return self.d


class FakeHttp:
    async def get(self, url, timeout=None, **kw):
        if url.endswith("/instruments"):
            return R({"instruments": [{"symbol": "PF_SOXLUSD", "contractValueTradePrecision": 2}]})
        if "tickers/PF_SOXLUSD" in url:
            return R({"ticker": {"bid": 44.0, "ask": 44.04, "indexPrice": 44.01, "suspended": False}})
        if "historicalfundingrates" in url:
            return R({"rates": [{"timestamp": "2026-12-20T21:00:00Z", "relativeFundingRate": 1e-4},
                                {"timestamp": "2026-12-20T23:00:00Z", "relativeFundingRate": 2e-4}]})
        raise AssertionError(url)


def test_kraken_twin_uses_kraken_book_fee_step_and_funding(tmp_path):
    s = IbsKrSoxlStrategy(Ledger(tmp_path / "l.sqlite"), None, None, FakeHttp(), 100.0, executor=object())
    assert s.executor is None                              # solo papel, nunca el dinero real de Hyperliquid
    assert s.THR == IbsHlSoxlStrategy.THR and s.SIGNAL_SYM == "SOXL"   # misma regla que su versión de Hyperliquid
    assert asyncio.run(s.book(0)) == (44.0, 44.04) and asyncio.run(s.oracle()) == 44.01
    assert asyncio.run(s.current_fee(0)) == FEE_TAKER == 0.0005
    assert abs(s.size(44.04, FEE_TAKER) - 2.26) < 1e-9     # 100 / 44,04 / 1,0005 = 2,2694 → 2,26 (lote 0,01)
    since = 1797804000  # 2026-12-20 22:00 UTC: solo cuenta la de las 23:00
    assert abs(asyncio.run(s.funding_rate_sum(since)) - 2e-4) < 1e-12
    assert "Kraken" in s.summary(0)["subtitle"] and s.prices() == {}
    assert set(KRAKEN_TWINS) == {"ibs_kr_qqq", "ibs_kr_ewy", "ibs_kr_intc", "ibs_kr_soxl", "vix_kr_soxl", "rev_kr_tsla"}
    assert RevKrTeslaStrategy.SYMBOL == "PF_TSLAXUSD"
