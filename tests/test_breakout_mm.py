import asyncio
from datetime import datetime, timezone

import pytest

from edge_lab.ledger import Ledger, PaperAccount
from edge_lab.market import Funding, MarketState, Quote, Trade
from edge_lab.strategies.breakout import BreakoutStrategy, compute_plan
from edge_lab.strategies.common import FundingSettler
from edge_lab.strategies.market_maker import MarketMakerStrategy, MMConfig

BTC = "BTC-USDT-SWAP"
ADA = "ADA-USDT-SWAP"
DAY = datetime(2026, 12, 14, tzinfo=timezone.utc).timestamp()
MS = 86_400_000


def candles(n_closed=25, close=100.0, prev=(110.0, 95.0, 105.0), today_open=105.0):
    """n velas cerradas planas en `close`, la de ayer con (máx, mín, cierre) y la de hoy abierta."""
    start = int(DAY * 1000) - (n_closed) * MS
    rows = [(start + i * MS, close, close + 1, close - 1, close, True) for i in range(n_closed - 1)]
    h, l, c = prev
    rows.append((start + (n_closed - 1) * MS, close, h, l, c, True))
    rows.append((int(DAY * 1000), today_open, today_open, today_open, today_open, False))
    return rows


class FakeRest:
    def __init__(self, rows):
        self.rows = rows

    async def daily_candles(self, inst, n=30):
        return self.rows


def quote(market, bid, ask, ts, inst=BTC, bsz=1.0, asz=1.0):
    market.on_quote(Quote(inst, bid, ask, bsz, asz, ts))


# --- ruptura ------------------------------------------------------------------
def test_compute_plan_level_and_filter():
    p = compute_plan(candles())
    assert p["level"] == pytest.approx(105.0 + 0.6 * 15.0)
    assert p["trend_ok"]  # 105 > media de 20 días (~100,25)
    p2 = compute_plan(candles(prev=(101.0, 90.0, 92.0)))
    assert not p2["trend_ok"]
    assert compute_plan(candles(n_closed=10)) is None


def make_breakout():
    ledger, market = Ledger(":memory:"), MarketState()
    return ledger, market, BreakoutStrategy(ledger, market, (BTC,), 100.0, taker_fee=0.0005)


def test_breakout_enters_on_level_and_exits_next_day():
    ledger, market, s = make_breakout()
    asyncio.run(s.prepare_day(FakeRest(candles()), DAY + 60))
    level = s.plan["insts"][BTC]["level"]  # 114
    quote(market, 110, 110.1, DAY + 100)
    s.tick(DAY + 100)
    assert not s.open
    quote(market, 114.0, 114.1, DAY + 200)
    s.tick(DAY + 200)
    assert BTC in s.open and s.open[BTC]["entry_px"] == 114.1
    # no vuelve a entrar el mismo día
    quote(market, 120, 120.1, DAY + 300)
    s.tick(DAY + 300)
    assert len(ledger.fills("breakout")) == 1
    # al día siguiente cierra al bid
    quote(market, 118.0, 118.1, DAY + 86400 + 5)
    s.tick(DAY + 86400 + 5)
    assert not s.open and not s.account.positions
    trip = ledger.round_trips("breakout")[0]
    assert trip["exit_px"] == 118.0
    assert trip["net_ret"] == pytest.approx(118.0 / 114.1 - 1 - 0.0005 - 0.0005 * 118.0 / 114.1, rel=1e-6)
    assert trip["note"].startswith("slip=") and float(trip["note"][5:]) == pytest.approx(114.1 / level - 1, rel=1e-3)


def test_breakout_skips_when_below_sma():
    ledger, market, s = make_breakout()
    asyncio.run(s.prepare_day(FakeRest(candles(prev=(101.0, 90.0, 92.0))), DAY + 60))
    quote(market, 500, 500.1, DAY + 100)
    s.tick(DAY + 100)
    assert not s.open


def test_breakout_rejects_stale_candles():
    ledger, market, s = make_breakout()
    with pytest.raises(ValueError):
        asyncio.run(s.prepare_day(FakeRest(candles()), DAY + 86400 + 60))  # la "vela de hoy" es de ayer


# --- funding --------------------------------------------------------------------
def test_funding_charged_once_at_settlement():
    ledger, market = Ledger(":memory:"), MarketState()
    acc = PaperAccount("x", 1000.0, 1000.0, {BTC: 1.0})
    f = FundingSettler(ledger, market, acc, "x")
    quote(market, 100, 100, DAY + 10)
    market.on_funding(Funding(BTC, 0.001, DAY + 8 * 3600, DAY))
    assert f.check(DAY + 100) == 0
    # OKX actualiza la tasa/hora del siguiente periodo justo después de liquidar
    quote(market, 100, 100, DAY + 8 * 3600 + 1)
    market.on_funding(Funding(BTC, 0.002, DAY + 16 * 3600, DAY + 8 * 3600))
    assert f.check(DAY + 8 * 3600 + 1) == pytest.approx(0.1)  # 1 BTC × 100 × 0,1 %
    assert f.check(DAY + 8 * 3600 + 2) == 0
    assert acc.cash == pytest.approx(999.9)


def test_funding_not_charged_without_position_at_settlement():
    ledger, market = Ledger(":memory:"), MarketState()
    acc = PaperAccount("x", 1000.0, 1000.0, {BTC: 1.0})
    f = FundingSettler(ledger, market, acc, "x")
    quote(market, 100, 100, DAY + 10)
    market.on_funding(Funding(BTC, 0.001, DAY + 8 * 3600, DAY))
    f.check(DAY + 100)
    acc.positions.clear()
    f.check(DAY + 200)  # cerrada antes de la liquidación
    acc.positions[BTC] = 1.0  # reabierta después
    quote(market, 100, 100, DAY + 9 * 3600)
    assert f.check(DAY + 9 * 3600) == 0


# --- market making ----------------------------------------------------------------
def make_mm(**cfg):
    ledger, market = Ledger(":memory:"), MarketState()
    s = MarketMakerStrategy(ledger, market, (ADA,), 100.0, maker_fee=0.0002, taker_fee=0.0005,
                            config=MMConfig(**cfg))
    s.ct_val = {ADA: 100.0}
    return ledger, market, s


def test_mm_does_not_quote_tight_spread():
    ledger, market, s = make_mm()
    quote(market, 0.4000, 0.40010, DAY, inst=ADA)  # 2,5 pb
    s.tick(DAY)
    assert s.orders[ADA] == {}


def test_mm_queue_model_and_round_trip():
    ledger, market, s = make_mm()
    quote(market, 0.4000, 0.4004, DAY, inst=ADA, bsz=50, asz=50)  # 10 pb
    s.tick(DAY)
    bid = s.orders[ADA]["buy"]
    assert bid.px == 0.4000 and bid.queue == 50
    ours = bid.qty / 100  # en contratos
    # se negocian 50 contratos a nuestro precio: solo consumen la cola de delante
    market.on_trade(Trade(ADA, 0.4000, 50, "sell", DAY + 1))
    assert "buy" in s.orders[ADA]
    # una compra a nuestro precio no cuenta (lado equivocado)
    market.on_trade(Trade(ADA, 0.4000, 100, "buy", DAY + 1))
    assert "buy" in s.orders[ADA]
    market.on_trade(Trade(ADA, 0.4000, ours, "sell", DAY + 2))
    assert s.account.positions[ADA] > 0 and s.inv[ADA]["side"] == "long"
    # la venta (ya colocada) cierra con un trade por encima
    quote(market, 0.4000, 0.4004, DAY + 3, inst=ADA, bsz=50, asz=50)
    s.tick(DAY + 3)
    market.on_trade(Trade(ADA, 0.4005, 1, "buy", DAY + 4))
    assert not s.account.positions
    trip = ledger.round_trips("market_maker")[0]
    assert trip["gross_ret"] == pytest.approx(0.4004 / 0.4 - 1)
    assert trip["net_ret"] == pytest.approx(0.4004 / 0.4 - 1 - 0.0002 - 0.0002 * 0.4004 / 0.4, rel=1e-6)
    assert trip["note"] == "long maker"


def test_mm_requote_goes_to_back_of_queue():
    ledger, market, s = make_mm()
    quote(market, 0.4000, 0.4004, DAY, inst=ADA, bsz=50, asz=50)
    s.tick(DAY)
    market.on_trade(Trade(ADA, 0.4000, 40, "sell", DAY + 1))
    quote(market, 0.4001, 0.4005, DAY + 2, inst=ADA, bsz=30, asz=50)  # sube el bid
    s.tick(DAY + 2)
    o = s.orders[ADA]["buy"]
    assert o.px == 0.4001 and o.queue == 30 and o.traded == 0


def test_mm_short_and_timeout_taker_exit():
    ledger, market, s = make_mm(max_hold_secs=60)
    quote(market, 0.4000, 0.4004, DAY, inst=ADA)
    s.tick(DAY)
    market.on_trade(Trade(ADA, 0.4005, 1, "buy", DAY + 1))  # atraviesa nuestra venta
    assert s.account.positions[ADA] < 0 and s.inv[ADA]["side"] == "short"
    quote(market, 0.4002, 0.4006, DAY + 70, inst=ADA)
    s.tick(DAY + 70)
    assert not s.account.positions
    trip = ledger.round_trips("market_maker")[0]
    assert trip["note"] == "short taker-timeout" and trip["exit_px"] == 0.4006
    assert trip["net_ret"] < 0


def test_mm_stop_on_adverse_move():
    ledger, market, s = make_mm(stop_bp=30)
    quote(market, 0.4000, 0.4004, DAY, inst=ADA)
    s.tick(DAY)
    market.on_trade(Trade(ADA, 0.3999, 1, "sell", DAY + 1))
    assert s.account.positions[ADA] > 0
    quote(market, 0.3980, 0.3984, DAY + 5, inst=ADA)  # -50 pb
    s.tick(DAY + 5)
    assert not s.account.positions
    assert ledger.round_trips("market_maker")[0]["note"] == "long taker-stop"


def test_mm_summary_keys():
    ledger, market, s = make_mm()
    out = s.summary(DAY)
    assert {"trades", "criteria", "quoted_hours", "round_trips"} <= set(out)


def test_mm_kill_switch_ignores_missing_prices_after_restart():
    ledger, market = Ledger(":memory:"), MarketState()
    s = MarketMakerStrategy(ledger, market, (ADA,), 100.0, maker_fee=0.0002, taker_fee=0.0005)
    # posición abierta de antes del reinicio y todavía sin precios
    s.account.apply_fill("buy", ADA, 75.0, 0.4, 0.0002)
    s.tick(DAY)
    assert not s.halted
    # con precio real y una caída de verdad sí se detiene
    quote(market, 0.1, 0.1004, DAY + 1, inst=ADA)
    s.tick(DAY + 1)
    assert s.halted


def test_mm_one_time_fix_clears_false_halt():
    ledger = Ledger(":memory:")
    ledger.kv_set("market_maker.halted", True)
    ledger.record_equity("market_maker", DAY, 31.0, 31.0, 0.0)
    ledger.record_equity("market_maker", DAY + 1, 99.9, 99.9, 0.0)
    s = MarketMakerStrategy(ledger, MarketState(), (ADA,), 100.0, maker_fee=0.0002, taker_fee=0.0005)
    assert not s.halted
    assert [v for _, v in ledger.equity_series("market_maker")] == [99.9]
    ledger.kv_set("market_maker.halted", True)  # una parada posterior (real) se respeta
    assert MarketMakerStrategy(ledger, MarketState(), (ADA,), 100.0, 0.0002, 0.0005).halted
