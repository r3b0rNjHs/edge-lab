import asyncio
from datetime import datetime, timezone

import pytest

from edge_lab.ledger import Ledger, PaperAccount
from edge_lab.market import Funding, MarketState, Quote, Trade
from edge_lab.strategies.breakout import BreakoutStrategy, compute_plan
from edge_lab.strategies.common import FundingSettler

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
