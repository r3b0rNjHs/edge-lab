"""Datos públicos de Kraken y gemelo de la v10 en sus perpetuos (idea mm-v10-kraken)."""
import asyncio

from edge_lab.kraken import parse_message
from edge_lab.ledger import Ledger
from edge_lab.market import MarketState, Trade
from edge_lab.strategies.market_maker_v2 import KrakenScanner, MarketMakerV16Kraken

T0 = 1_797_000_000.0


def test_parse_ticker_and_trades():
    st = MarketState()
    got = []
    st.subscribe_trades(got.append)
    parse_message({"feed": "ticker_lite", "product_id": "PF_XMRUSD", "bid": 360.03, "ask": 360.63}, st, now=T0)
    q = st.quote("PF_XMRUSD")
    assert q.bid == 360.03 and q.ask == 360.63
    parse_message({"feed": "ticker_lite", "product_id": "PF_BAD", "bid": 2, "ask": 1}, st, now=T0)  # cruzado
    assert st.quote("PF_BAD") is None
    parse_message({"feed": "trade", "product_id": "PF_XMRUSD", "type": "fill", "side": "sell", "qty": 0.5,
                   "price": 360.1, "time": 1797000001000, "uid": "u1"}, st)
    parse_message({"feed": "trade", "product_id": "PF_XMRUSD", "type": "block", "side": "buy", "qty": 9,
                   "price": 1, "time": 1797000002000}, st)  # bloques fuera
    parse_message({"feed": "trade_snapshot", "product_id": "PF_XMRUSD", "trades": [{"price": 1}]}, st)
    assert [(t.px, t.sz, t.side, t.ts) for t in got] == [(360.1, 0.5, "sell", 1797000001.0)]


class FakeKr:
    async def perp_specs(self):
        return {"PF_XMRUSD": {"ct": 1.0, "tick": 0.01}, "PF_XBTUSD": {"ct": 1.0, "tick": 1.0}}

    async def perp_tickers(self):
        return [{"inst": "PF_XMRUSD", "bid": 360.0, "ask": 360.7, "vol_usd": 2e6},
                {"inst": "PF_XBTUSD", "bid": 45760.0, "ask": 45761.0, "vol_usd": 5e8}]


def test_kraken_twin_scans_and_trades_like_v16(tmp_path):
    ledger = Ledger(tmp_path / "l.sqlite")
    market = MarketState()
    sc = KrakenScanner(ledger)
    assert asyncio.run(sc.scan(FakeKr(), T0)) == ["PF_XMRUSD"]  # XBT: spread estrecho
    mm = MarketMakerV16Kraken(ledger, market, sc, 100.0, 0.0002, 0.0005)
    from edge_lab.market import Quote
    for k in range(40, -1, -1):  # la v16 mide su volatilidad con ~30 s de precios antes de poner órdenes
        market.on_quote(Quote("PF_XMRUSD", 360.0, 360.7, 0.0, 0.0, T0 - k))
        mm.tick(T0 - k)
    assert mm.orders["PF_XMRUSD"]["buy"].px == 360.01 and mm.orders["PF_XMRUSD"]["sell"].px == 360.69
    market.on_trade(Trade("PF_XMRUSD", 360.01, 5.0, "sell", T0 + 1))
    assert mm.account.positions["PF_XMRUSD"] > 0
    market.on_quote(Quote("PF_XMRUSD", 360.0, 360.7, 0.0, 0.0, T0 + 1.5))
    mm.tick(T0 + 1.5)  # al segundo siguiente se pone la orden de cierre, como en la v10
    assert mm.orders["PF_XMRUSD"]["sell"].px == 360.69
    market.on_trade(Trade("PF_XMRUSD", 360.69, 5.0, "buy", T0 + 2))
    trip = ledger.round_trips("market_maker_v16_kr")[0]
    assert trip["net_ret"] > 0
