"""IBS SOXL en el contado tokenizado de OKX Europe (idea ibs-contado-okx): misma regla, costes del contado."""
import asyncio

from edge_lab.ledger import Ledger
from edge_lab.strategies.ibs_hl import IbsHlSoxlStrategy
from edge_lab.strategies.ibs_okx_spot import IbsSpSoxlStrategy, SPOT_TWINS


class R:
    def __init__(self, d):
        self.d = d

    def raise_for_status(self):
        pass

    def json(self):
        return self.d


class FakeHttp:
    async def get(self, url, params=None, timeout=None):
        assert url.startswith("https://eea.okx.com/") and params["instId"] == "XSOXL-USDT"
        if url.endswith("/public/instruments"):
            return R({"code": "0", "data": [{"lotSz": "0.00001"}]})
        if url.endswith("/market/ticker"):
            return R({"code": "0", "data": [{"bidPx": "42.38", "askPx": "42.40"}]})
        raise AssertionError(url)


class FakeYahoo:
    async def bars(self, sym, interval="1m", rng="1d"):
        assert sym == "SOXL"
        return [(0, 42.3, 42.4, 42.2, 42.31)]


def test_spot_twin_uses_okx_eea_book_fee_lot_and_no_funding(tmp_path):
    s = IbsSpSoxlStrategy(Ledger(tmp_path / "l.sqlite"), None, FakeYahoo(), FakeHttp(), 100.0,
                          executor=object(), fee=0.002)
    assert s.executor is None                                   # solo papel
    assert s.THR == IbsHlSoxlStrategy.THR and s.SIGNAL_SYM == "SOXL"
    assert asyncio.run(s.book(0)) == (42.38, 42.40) and asyncio.run(s.oracle()) == 42.31
    assert asyncio.run(s.current_fee(0)) == 0.002 and asyncio.run(s.funding_rate_sum(0)) == 0.0
    assert abs(s.size(42.40, 0.002) - 2.35378) < 1e-9          # 100 / 42,40 / 1,002 = 2,353783 → lote 0,00001
    assert "OKX Europe" in s.summary(0)["subtitle"] and SPOT_TWINS == {"ibs_sp_soxl": "ibs_hl_soxl"}
