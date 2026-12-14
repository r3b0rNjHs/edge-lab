from datetime import datetime, timezone

import pytest

from edge_lab.ledger import Ledger
from edge_lab.market import MarketState, Quote, Trade
from edge_lab.strategies.night_hour import NightHourStrategy, SimOrder

INST = "BTC-USDT-SWAP"
DAY = datetime(2026, 12, 14, tzinfo=timezone.utc).timestamp()
T21 = DAY + 21 * 3600
T23 = DAY + 23 * 3600


def make(instruments=(INST,)):
    ledger = Ledger(":memory:")
    market = MarketState()
    strat = NightHourStrategy(ledger, market, instruments, capital=100.0, maker_fee=0.0002, taker_fee=0.0005)
    return ledger, market, strat


def quote(market, bid, ask, ts, inst=INST):
    market.on_quote(Quote(inst, bid, ask, 1, 1, ts))


def test_sim_order_needs_trade_through():
    o = SimOrder("buy", 100.0, 1.0, placed_ts=10)
    assert not o.fills_on(Trade(INST, 100.0, 1, "sell", 11))  # a nuestro precio: no cuenta (cola)
    assert o.fills_on(Trade(INST, 99.9, 1, "sell", 11))
    assert not o.fills_on(Trade(INST, 99.9, 1, "sell", 9))  # anterior a la orden
    s = SimOrder("sell", 100.0, 1.0, placed_ts=10)
    assert s.fills_on(Trade(INST, 100.1, 1, "buy", 11))
    assert not s.fills_on(Trade(INST, 100.0, 1, "buy", 11))


def test_nothing_happens_before_21_utc():
    ledger, market, strat = make()
    quote(market, 100, 100.1, T21 - 10)
    strat.tick(T21 - 10)
    assert strat.legs == {}


def test_full_round_trip_with_maker_fills():
    ledger, market, strat = make()
    quote(market, 100.0, 100.1, T21)
    strat.tick(T21)
    leg = strat.legs[INST]
    assert leg.phase == "entering" and leg.order["px"] == 100.0
    market.on_trade(Trade(INST, 99.9, 1, "sell", T21 + 5))
    assert leg.phase == "holding"
    assert strat.account.positions[INST] > 0

    quote(market, 102.0, 102.1, T23)
    strat.tick(T23)
    assert leg.phase == "exiting" and leg.order["px"] == 102.1
    market.on_trade(Trade(INST, 102.2, 1, "buy", T23 + 3))
    assert leg.phase == "done"

    trips = ledger.round_trips("night_hour")
    assert len(trips) == 1 and trips[0]["status"] == "closed"
    gross = 102.1 / 100.0 - 1
    assert trips[0]["gross_ret"] == pytest.approx(gross)
    # neto ≈ bruto - 2 comisiones de maker
    assert trips[0]["net_ret"] == pytest.approx(gross - 0.0004, abs=2e-4)
    assert strat.account.positions == {}
    assert strat.account.cash == pytest.approx(100 * (1 + trips[0]["net_ret"]), rel=1e-6)


def test_reprice_follows_bid_and_keeps_notional():
    ledger, market, strat = make()
    quote(market, 100.0, 100.1, T21)
    strat.tick(T21)
    notional = strat.legs[INST].order["px"] * strat.legs[INST].order["qty"]
    quote(market, 101.0, 101.1, T21 + 61)
    strat.tick(T21 + 61)
    o = strat.legs[INST].order
    assert o["px"] == 101.0
    assert o["px"] * o["qty"] == pytest.approx(notional)


def test_missed_entry_records_ideal_return():
    ledger, market, strat = make()
    quote(market, 100.0, 100.0, T21)
    strat.tick(T21)
    # el precio se escapa hacia arriba y nunca vuelve: no hay ejecución
    for k in range(1, 20):
        quote(market, 100.0 + k, 100.0 + k, T21 + 60 * k)
        strat.tick(T21 + 60 * k - 1)  # justo antes de poder recolocar
    strat.tick(T21 + 15 * 60)
    assert strat.legs[INST].phase == "missed"
    quote(market, 110.0, 110.0, T23)
    strat.tick(T23)
    trips = ledger.round_trips("night_hour")
    assert trips[0]["status"] == "missed"
    assert trips[0]["ideal_ret"] == pytest.approx(0.10)
    assert strat.account.cash == 100.0


def test_exit_falls_back_to_taker_after_deadline():
    ledger, market, strat = make()
    quote(market, 100.0, 100.1, T21)
    strat.tick(T21)
    market.on_trade(Trade(INST, 99.0, 1, "sell", T21 + 1))
    quote(market, 99.0, 99.1, T23)
    strat.tick(T23)
    quote(market, 98.0, 98.1, T23 + 600)
    strat.tick(T23 + 600)
    trip = ledger.round_trips("night_hour")[0]
    assert trip["exit_px"] == 98.0 and trip["note"] == "salida taker"


def test_capital_is_split_between_instruments():
    ledger, market, strat = make(("BTC-USDT-SWAP", "ETH-USDT-SWAP"))
    quote(market, 100.0, 100.1, T21, "BTC-USDT-SWAP")
    quote(market, 10.0, 10.01, T21, "ETH-USDT-SWAP")
    strat.tick(T21)
    a = strat.legs["BTC-USDT-SWAP"].order
    b = strat.legs["ETH-USDT-SWAP"].order
    assert a["px"] * a["qty"] == pytest.approx(50 / 1.0002)
    assert b["px"] * b["qty"] == pytest.approx(50 / 1.0002)


def test_state_survives_restart():
    ledger, market, strat = make()
    quote(market, 100.0, 100.1, T21)
    strat.tick(T21)
    market.on_trade(Trade(INST, 99.0, 1, "sell", T21 + 1))
    again = NightHourStrategy(ledger, MarketState(), (INST,), 100.0, 0.0002, 0.0005)
    assert again.legs[INST].phase == "holding"
    assert again.account.positions[INST] == pytest.approx(strat.account.positions[INST])


def test_only_one_round_trip_per_day():
    ledger, market, strat = make()
    quote(market, 100.0, 100.1, T21)
    strat.tick(T21)
    market.on_trade(Trade(INST, 99.0, 1, "sell", T21 + 1))
    quote(market, 101.0, 101.1, T23)
    strat.tick(T23)
    market.on_trade(Trade(INST, 102.0, 1, "buy", T23 + 1))
    assert strat.legs[INST].phase == "done"
    quote(market, 101.0, 101.1, T21 + 60)
    strat.tick(T21 + 60)  # mismo día: no repite
    assert strat.legs[INST].phase == "done"
    nxt = T21 + 86400
    quote(market, 101.0, 101.1, nxt)
    strat.tick(nxt)
    assert strat.legs[INST].phase == "entering"
