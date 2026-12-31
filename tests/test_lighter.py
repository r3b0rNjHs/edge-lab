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


# --- micro v16 en Lighter ---
from edge_lab.market import MarketState, Quote, Trade  # noqa: E402
from edge_lab.strategies.market_maker_v2 import LighterScanner, MarketMakerV16Lighter, MarketMakerV16  # noqa: E402

T0 = 1_797_000_000.0


def test_feed_feeds_micro_quotes_trades_and_funding():
    st = MarketState()
    got = []
    st.subscribe_trades(got.append)
    f = LighterFeed(None, ["SOXL"], mm_state=st)
    f.ids = {3: "DOGE"}
    f.apply({"channel": "ticker:3", "type": "update/ticker",
             "ticker": {"s": "DOGE", "a": {"price": "0.04650", "size": "1000"}, "b": {"price": "0.04640", "size": "500"}}}, T0)
    q = st.quote("LT:DOGE")
    assert (q.bid, q.ask, q.bid_sz, q.ask_sz) == (0.0464, 0.0465, 500.0, 1000.0)
    tr = {"type": "trade", "market_symbol": "DOGE", "price": "0.04641", "size": "200", "is_maker_ask": False,
          "timestamp": 1797000001000, "trade_id": 7}
    f.apply({"channel": "trade:3", "type": "subscribed/trade", "trades": [dict(tr, trade_id=6)]}, T0)  # foto inicial: fuera
    f.apply({"channel": "trade:3", "type": "update/trade", "trades": [tr, dict(tr, type="deleverage", trade_id=8),
                                                                      dict(tr, is_maker_ask=True, trade_id=9)]}, T0)
    assert [(t.inst, t.px, t.sz, t.side, t.ts) for t in got] == [("LT:DOGE", 0.04641, 200.0, "sell", 1797000001.0),
                                                                ("LT:DOGE", 0.04641, 200.0, "buy", 1797000001.0)]
    f.apply({"market_stats": {"3": {"market_id": 3, "best_bid_price": "0.0464", "best_ask_price": "0.0465",
                                    "daily_quote_token_volume": 2.5e6, "current_funding_rate": "0.0012"}}}, T0 + 10)
    fu = st.funding["LT:DOGE"]
    assert abs(fu.rate - 0.000012) < 1e-15 and fu.next_ts == (int((T0 + 10) // 3600) + 1) * 3600
    assert asyncio.run(f.perp_tickers(T0 + 20)) == [{"inst": "LT:DOGE", "bid": 0.0464, "ask": 0.0465, "vol_usd": 2.5e6}]


class FakeLt:
    async def perp_specs(self):
        return {"LT:XMR": {"ct": 1.0, "tick": 0.01}, "LT:BTC": {"ct": 1.0, "tick": 0.1}}

    async def perp_tickers(self, now=None):
        return [{"inst": "LT:XMR", "bid": 360.0, "ask": 360.7, "vol_usd": 2e6},
                {"inst": "LT:BTC", "bid": 45760.0, "ask": 45760.1, "vol_usd": 5e8}]


def test_lighter_micro_same_rule_zero_fee_and_slower_orders(tmp_path):
    ledger = Ledger(tmp_path / "l.sqlite")
    market = MarketState()
    sc = LighterScanner(ledger)
    assert asyncio.run(sc.scan(FakeLt(), T0)) == ["LT:XMR"]               # BTC: spread estrecho
    mm = MarketMakerV16Lighter(ledger, market, sc, 100.0, 0.0, 0.0)
    assert mm.cfg.stop_bp == MarketMakerV16.DEFAULT_CFG.stop_bp and mm.cfg.max_hold_secs == 7 * 86400
    assert mm.cfg.min_volume_usd == 0.5e6 and mm.ORDER_LATENCY == 0.41
    for k in range(40, -1, -1):
        market.on_quote(Quote("LT:XMR", 360.0, 360.7, 0.0, 0.0, T0 - k))
        mm.tick(T0 - k)
    assert mm.orders["LT:XMR"]["buy"].px == 360.01 and mm.orders["LT:XMR"]["sell"].px == 360.69
    market.on_trade(Trade("LT:XMR", 360.01, 5.0, "sell", T0 + 1))
    assert mm.account.positions["LT:XMR"] > 0
    market.on_quote(Quote("LT:XMR", 360.0, 360.7, 0.0, 0.0, T0 + 1.5))
    mm.tick(T0 + 1.5)
    market.on_trade(Trade("LT:XMR", 360.69, 5.0, "buy", T0 + 2.5))       # pasada la latencia de 0,41 s
    trip = ledger.round_trips("market_maker_v16_lt")[0]
    assert trip["net_ret"] > 0 and trip["fees"] == 0


class FakeCandlesHttp(FakeHttp):
    async def get(self, url, params=None, timeout=None, headers=None):
        if url.endswith("candles") and params and params.get("count_back") == 500:
            self.calls.append(("candles", params))
            return R({"code": 200, "c": [{"t": 6_000_000, "o": 1, "h": 2, "l": 0.5, "c": 1.5}, {"t": 6_060_000, "c": 1.4}]})
        return await super().get(url, params, timeout, headers)


def test_history_minutes_for_restart():
    fresh()
    f = LighterFeed(FakeCandlesHttp(), [])
    bars = asyncio.run(f.history_minutes("LT:BTC", 6_000, 6_200))
    assert bars == [(6000, 1.0, 2.0, 0.5, 1.5), (6060, 1.4, 1.4, 1.4, 1.4)]  # minuto sin operaciones: todo al cierre
