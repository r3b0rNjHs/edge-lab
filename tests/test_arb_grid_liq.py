import numpy as np
import pandas as pd
import pytest

from edge_lab.ledger import Ledger
from edge_lab.liquidations import analyse, minute_liquidations
from edge_lab.market import MarketState, Quote, Trade
from edge_lab.strategies.arbitrage import ArbitrageMonitor
from edge_lab.strategies.grid import GridConfig, GridStrategy, grid_prices
from edge_lab.venues import BitvavoBook, parse_kraken

T0 = 1_797_200_000.0
FEES = {"OKX": 0.001, "KRAKEN": 0.004, "BITVAVO": 0.0025}


# --- otros exchanges --------------------------------------------------------------
def test_parse_kraken_ticker():
    m = MarketState()
    parse_kraken({"channel": "ticker", "type": "update", "data": [
        {"symbol": "BTC/EUR", "bid": 43500.1, "bid_qty": 0.5, "ask": 43500.2, "ask_qty": 0.3, "last": 1}]}, m, T0)
    q = m.quote("KRAKEN:BTC-EUR")
    assert (q.bid, q.ask, q.bid_sz) == (43500.1, 43500.2, 0.5)
    parse_kraken({"channel": "heartbeat"}, m, T0)


def test_bitvavo_merges_partial_updates():
    m, b = MarketState(), BitvavoBook()
    b.parse({"event": "ticker", "market": "ETH-EUR", "bestBid": "1348.2", "bestBidSize": "1"}, m, T0)
    assert m.quote("BITVAVO:ETH-EUR") is None  # aún falta el ask
    b.parse({"event": "ticker", "market": "ETH-EUR", "bestAsk": "1348.3", "bestAskSize": "2"}, m, T0)
    b.parse({"event": "ticker", "market": "ETH-EUR", "bestBid": "1348.25"}, m, T0 + 1)
    q = m.quote("BITVAVO:ETH-EUR")
    assert (q.bid, q.ask, q.ask_sz) == (1348.25, 1348.3, 2.0)


# --- arbitraje ---------------------------------------------------------------------
def make_arb(live: bool = True):
    ledger, m = Ledger(":memory:"), MarketState()
    if live:  # los dos mercados han tenido operaciones reales hace poco
        m.last_trade_ts.update({"BTC-EUR": T0, "KRAKEN:BTC-EUR": T0})
        for v in ("OKX", "KRAKEN"):  # y llegan al momento (retraso < 0,5 s)
            m.venue_lags[v] = __import__("collections").deque([0.1] * 5, maxlen=2000)
    return ledger, m, ArbitrageMonitor(ledger, m, {"BTC-EUR": ("OKX", "KRAKEN")}, FEES, 100.0)


def test_arb_ignores_frozen_or_halted_venue():
    for setup in ("sin operaciones", "mantenimiento"):
        ledger, m, a = make_arb(live=setup != "sin operaciones")
        if setup == "mantenimiento":
            m.venue_status["KRAKEN"] = "maintenance"
        for dt in range(5):
            m.on_quote(Quote("BTC-EUR", 43500, 43501, 1, 1, T0 + dt))
            m.on_quote(Quote("KRAKEN:BTC-EUR", 43800, 43801, 1, 1, T0 + dt))
            a.tick(T0 + dt)
        assert ledger.round_trips("arbitrage") == [], setup


def test_parse_venue_trades_and_status():
    from edge_lab.venues import parse_kraken

    m = MarketState()
    parse_kraken({"channel": "trade", "type": "update", "data": [
        {"symbol": "BTC/EUR", "side": "buy", "price": 41000.5, "qty": 0.01, "trade_id": 7,
         "timestamp": "2026-12-15T08:39:00.500000Z"}]}, m)
    assert m.last_trade_ts["KRAKEN:BTC-EUR"] == pytest.approx(1797323940.5)
    parse_kraken({"channel": "status", "type": "update", "data": [{"system": "maintenance"}]}, m)
    assert m.venue_status["KRAKEN"] == "maintenance"
    b = BitvavoBook()
    b.parse({"event": "trade", "market": "ETH-EUR", "price": "1300.5", "amount": "0.2", "side": "sell",
             "timestamp": 1797323940500, "id": "x"}, m)
    assert m.last_trade_ts["BITVAVO:ETH-EUR"] == pytest.approx(1797323940.5)


def test_arb_small_gap_is_not_an_opportunity():
    ledger, m, a = make_arb()
    m.on_quote(Quote("BTC-EUR", 43500, 43501, 1, 1, T0))
    m.on_quote(Quote("KRAKEN:BTC-EUR", 43520, 43521, 1, 1, T0))  # +0,04 % bruto < 0,5 % de comisiones
    a.tick(T0)
    st = a.stats["BTC-EUR OKX→KRAKEN"]
    assert st["secs"] == 1 and st["pos_secs"] == 0 and st["best"] < 0


def test_arb_executes_only_if_it_persists():
    ledger, m, a = make_arb()
    for dt, kb in ((0, 43800), (1, 43800), (2, 43800)):  # +0,69 % bruto
        m.on_quote(Quote("BTC-EUR", 43500, 43501, 1, 1, T0 + dt))
        m.on_quote(Quote("KRAKEN:BTC-EUR", kb, kb + 1, 0.001, 1, T0 + dt))
        a.tick(T0 + dt)
    st = a.stats["BTC-EUR OKX→KRAKEN"]
    assert st["opps"] == 1 and st["opps_2s"] == 1 and st["executed"] == 1
    trip = ledger.round_trips("arbitrage")[0]
    assert float(trip["note"]) == pytest.approx(43.8)  # limitado por el tamaño en el bid de Kraken
    assert a.account.cash > 100
    # una oportunidad que desaparece antes de 2 s no se ejecuta
    ledger2, m2, a2 = make_arb()
    m2.on_quote(Quote("BTC-EUR", 43500, 43501, 1, 1, T0))
    m2.on_quote(Quote("KRAKEN:BTC-EUR", 43800, 43801, 1, 1, T0))
    a2.tick(T0)
    m2.on_quote(Quote("KRAKEN:BTC-EUR", 43510, 43511, 1, 1, T0 + 1))
    m2.on_quote(Quote("BTC-EUR", 43500, 43501, 1, 1, T0 + 1))
    a2.tick(T0 + 1)
    assert a2.stats["BTC-EUR OKX→KRAKEN"]["executed"] == 0


# --- rejilla -----------------------------------------------------------------------
def make_grid():
    ledger, m = Ledger(":memory:"), MarketState()
    g = GridStrategy(ledger, m, 100.0, maker_fee=0.0008, taker_fee=0.001, cfg=GridConfig(levels=10, width=0.10))
    m.on_quote(Quote("ETH-USDT", 1499.9, 1500.1, 1, 1, T0))
    g.tick(T0)
    return ledger, m, g


def test_grid_prices_geometric():
    p = grid_prices(1500, 0.10, 10)
    assert p[0] == pytest.approx(1500 / 1.1) and p[-1] == pytest.approx(1650)
    assert p[1] / p[0] == pytest.approx(p[10] / p[9])


def test_grid_build_and_cycle():
    ledger, m, g = make_grid()
    orders = g.st["orders"]
    assert sum(o["side"] == "sell" for o in orders.values()) == 5
    assert sum(o["side"] == "buy" for o in orders.values()) == 5
    assert g.account.positions["ETH-USDT"] == pytest.approx(5 * g.st["qty"])
    lvl = g.st["prices"]
    # baja y atraviesa el escalón 4: compra ahí y pone venta en el 5
    m.on_trade(Trade("ETH-USDT", lvl[4] - 0.01, 1, "sell", T0 + 1))
    assert "4" not in g.st["orders"] and g.st["orders"]["5"] == {"side": "sell", "entry": lvl[4], "entry_ts": T0 + 1}
    # sube y atraviesa el 5: cierra el ciclo con ganancia de un escalón menos comisiones
    m.on_trade(Trade("ETH-USDT", lvl[5] + 0.01, 1, "buy", T0 + 2))
    trips = ledger.round_trips("grid")
    assert len(trips) == 1
    assert trips[0]["net_ret"] == pytest.approx(lvl[5] / lvl[4] - 1 - 0.0008 * (1 + lvl[5] / lvl[4]))
    assert g.st["orders"]["4"]["side"] == "buy"


def test_grid_rebuilds_after_hour_out_of_range():
    ledger, m, g = make_grid()
    m.on_quote(Quote("ETH-USDT", 1799.9, 1800.1, 1, 1, T0 + 10))
    g.tick(T0 + 10)
    g.tick(T0 + 10 + 3599)
    assert g.st["rebuilds"] == 0
    m.on_quote(Quote("ETH-USDT", 1799.9, 1800.1, 1, 1, T0 + 3700))
    g.tick(T0 + 3700)
    assert g.st["rebuilds"] == 1 and g.st["prices"][0] < 1800 < g.st["prices"][-1]


# --- liquidaciones -------------------------------------------------------------------
def test_liquidation_analysis_detects_planted_rebound():
    rng = np.random.default_rng(0)
    idx = pd.date_range("2027-01-01", periods=20000, freq="min")
    rets = rng.normal(0, 0.0005, len(idx))
    liq_rows = []
    for k in range(200, len(idx) - 300, 400):  # grandes liquidaciones de largos seguidas de rebote
        rets[k + 1: k + 31] += 0.0004
        liq_rows.append((idx[k].timestamp() + 5, "sell", "long", 100.0, 1000.0))
    for k in range(50, len(idx), 7):
        liq_rows.append((idx[k].timestamp() + 5, "sell", "long", 100.0, 1.0))  # ruido pequeño
    mid = pd.Series(1000 * np.exp(np.cumsum(rets)), index=idx)
    liq = pd.DataFrame(liq_rows, columns=["ts", "side", "pos_side", "px", "sz"])
    per_min = minute_liquidations(liq, 1.0, idx)
    r = analyse(mid, per_min)
    s = r["sides"]["long"]
    assert s["events"] >= 20 and s["horizons"]["1 h"]["mean_net"] > 0 and s["passes"]


def test_arb_measurement_restarts_once_with_guard():
    ledger, m, a = make_arb()
    a.account.cash = 100.32
    ledger.save_account(a.account)
    ledger.conn.execute("DELETE FROM kv WHERE key='arbitrage.lag_guard_since'")  # como un registro anterior al control
    a2 = ArbitrageMonitor(ledger, m, {"BTC-EUR": ("OKX", "KRAKEN")}, FEES, 100.0)
    assert a2.account.cash == 100.0 and a2.since is not None
    a2.account.cash = 100.05
    ledger.save_account(a2.account)
    a3 = ArbitrageMonitor(ledger, m, {"BTC-EUR": ("OKX", "KRAKEN")}, FEES, 100.0)
    assert a3.account.cash == 100.05 and a3.since == a2.since  # solo se reinicia una vez


def test_arb_ignores_lagging_feed():
    """23-12: si los datos de un exchange llegan con retraso (salto brusco, laboratorio atascado) no se cuenta nada."""
    import collections
    ledger, m, arb = make_arb()
    m.venue_lags["KRAKEN"] = collections.deque([2.0] * 5, maxlen=2000)
    m.on_quote(Quote("BTC-EUR", 44000.0, 44001.0, 1, 1, T0))
    m.on_quote(Quote("KRAKEN:BTC-EUR", 43000.0, 43001.0, 1, 1, T0))  # «oportunidad» enorme, pero con datos viejos
    for i in range(3):
        arb.tick(T0 + i)
    assert ledger.round_trips("arbitrage") == [] and arb.stats["BTC-EUR KRAKEN→OKX"]["lagged"] == 3
    assert m.recent_lag("KRAKEN") == 2.0 and m.recent_lag("BITVAVO") is None
