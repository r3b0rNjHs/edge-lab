"""Lighter (idea lighter-coste-cero, §213): cliente, IBS y cazar mechas en papel con comisión 0."""
import asyncio

from edge_lab.ledger import Ledger
from edge_lab.lighter import LighterFeed, LighterRest
from edge_lab.strategies.ibs_hl import IbsHlSoxlStrategy
from edge_lab.strategies.ibs_lighter import LIGHTER_TWINS, IbsLtSoxlStrategy, LighterExecution
from edge_lab.strategies.wick_hunter import COINS, LighterCandles, WickHunterLighter, WickHunterLighterLever

DET = {"code": 200, "order_book_details": [
    {"symbol": "SOXL", "market_id": 197, "market_type": "perp", "status": "active", "size_decimals": 2},
    {"symbol": "BTC", "market_id": 1, "market_type": "perp", "status": "active", "size_decimals": 5},
    {"symbol": "1000PEPE", "market_id": 4, "market_type": "perp", "status": "active", "size_decimals": 0},
    {"symbol": "OLD", "market_id": 9, "market_type": "perp", "status": "inactive", "size_decimals": 0}]}


class R:
    def __init__(self, d):
        self.d = d

    def raise_for_status(self):
        pass

    def json(self):
        return self.d


class FakeHttp:
    def __init__(self):
        self.calls = []

    async def get(self, url, params=None, timeout=None, headers=None):
        self.calls.append((url.rsplit("/", 1)[1], params))
        if url.endswith("orderBookDetails"):
            return R(DET)
        if url.endswith("fundings"):
            return R({"code": 200, "fundings": [{"timestamp": 1000, "rate": "0.0026", "direction": "long"},
                                                {"timestamp": 4600, "rate": "0.0040", "direction": "long"},
                                                {"timestamp": 8200, "rate": "0.0010", "direction": "short"}]})
        if url.endswith("candles"):
            return R({"code": 200, "c": [{"t": 60_000, "l": 1.0, "c": 1.1}, {"t": 120_000, "l": 0.9, "c": 1.0},
                                         {"t": 180_000, "l": 0.95, "c": 0.97}]})
        raise AssertionError(url)


def fresh():
    LighterRest._details, LighterRest._details_ts, LighterRest._stamps = None, 0.0, []
    LighterCandles._cache = {}


def test_rest_details_funding_and_closed_candles():
    fresh()
    h = FakeHttp()
    rest = LighterRest(h)
    det = asyncio.run(rest.details())
    assert set(det) == {"SOXL", "BTC", "1000PEPE"}                   # solo perpetuos activos
    assert asyncio.run(rest.market("PEPE"))["market_id"] == 4          # PEPE se llama 1000PEPE en Lighter
    # desde 500: cuentan la de 4600 (paga el largo 0,0040 %) y la de 8200 (cobra 0,0010 %); la de 1000 no
    assert abs(asyncio.run(rest.funding_paid_by_long("SOXL", 500, 9000)) - (0.000026 + 0.000040 - 0.000010)) < 1e-12
    assert abs(asyncio.run(rest.funding_paid_by_long("SOXL", 1000, 9000)) - 0.000030) < 1e-12
    # a las 230 s la vela de 180 s no ha cerrado: solo vuelven las dos primeras
    assert asyncio.run(rest.candles_1m("BTC", 230)) == [(60, 1.0, 1.1), (120, 0.9, 1.0)]


def test_feed_merges_partial_updates():
    f = LighterFeed(None, ["SOXL", "BTC"])
    f.ids = {197: "SOXL", 1: "BTC"}
    f.apply({"market_stats": {"197": {"market_id": 197, "best_bid_price": "33.5", "best_ask_price": "33.6",
                                      "index_price": "33.55", "mark_price": "33.56"},
                              "5": {"market_id": 5, "best_bid_price": "1"}}}, now=100.0)
    f.apply({"market_stats": {"197": {"market_id": 197, "best_ask_price": "33.7"}}}, now=110.0)  # parcial: solo lo que cambia
    assert f.quote("SOXL", now=120) == (33.5, 33.7)
    assert f.quote("SOXL", max_age=5, now=120) is None and f.quote("BTC", now=120) is None
    assert f.stats["SOXL"]["index"] == 33.55 and "5" not in f.stats


def test_ibs_lighter_twin_same_rule_zero_fee_and_lighter_prices(tmp_path):
    fresh()
    feed = LighterFeed(None, ["SOXL"])
    feed.ids = {197: "SOXL"}
    import time
    feed.apply({"market_stats": {"197": {"market_id": 197, "best_bid_price": "44.00", "best_ask_price": "44.04",
                                         "index_price": "44.01"}}}, now=time.time())
    LighterExecution.feed = feed
    s = IbsLtSoxlStrategy(Ledger(tmp_path / "l.sqlite"), None, None, FakeHttp(), 100.0, executor=object())
    assert s.executor is None                                            # solo papel
    assert s.THR == IbsHlSoxlStrategy.THR and s.SIGNAL_SYM == "SOXL"     # misma regla que en Hyperliquid
    assert asyncio.run(s.current_fee(0)) == 0.0
    assert asyncio.run(s.book(time.time())) == (44.0, 44.04) and asyncio.run(s.oracle()) == 44.01
    assert abs(s.size(44.04, 0.0) - 2.27) < 1e-9                         # 100 / 44,04 = 2,2706 → 2,27 (2 decimales)
    s.account.cash = 9.0
    assert s.size(44.04, 0.0) == 0.0                                     # por debajo de la orden mínima de 10 $
    assert "Lighter" in s.summary(0)["subtitle"]
    assert LIGHTER_TWINS["ibs_lt_soxl"] == "ibs_hl_soxl" and len(LIGHTER_TWINS) == 7
    LighterExecution.feed = None


def test_wick_lighter_zero_fee_every_3_min_shared_candles(tmp_path):
    fresh()
    h = FakeHttp()
    led = Ledger(tmp_path / "l.sqlite")
    a = WickHunterLighter(led, h, 100.0)
    b = WickHunterLighterLever(led, h, 100.0)
    assert a.coins == list(COINS) and b.coins == list(COINS) and a.MAKER == a.TAKER == 0.0 and b.MMR == 0.06
    assert a.inst("BTC") == "lt:BTC" and b.LEVER == 3
    a.coins = b.coins = ["BTC"]
    asyncio.run(a.step(61 * 60))                                         # minuto 61: no toca (cada 3 min)
    assert not [c for c in h.calls if c[0] == "candles"]
    asyncio.run(a.step(60 * 60 + 5))
    asyncio.run(b.step(60 * 60 + 6))                                     # mismo minuto: comparte las velas
    assert len([c for c in h.calls if c[0] == "candles"]) == 1
    assert a.st["prev"]["BTC"][0] == 180 and b.st["prev"]["BTC"][0] == 180
