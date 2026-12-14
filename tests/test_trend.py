import asyncio

import numpy as np
import pandas as pd
import pytest

from edge_lab.ledger import Ledger, PaperAccount
from edge_lab.market import Quote
from edge_lab.strategies.trend import TrendStrategy, target_weights


def series(start, drift, n=300, noise=0.01, seed=0):
    rng = np.random.default_rng(seed)
    r = drift + rng.normal(0, noise, n)
    return start * np.cumprod(1 + r)


def frame(**cols):
    idx = pd.date_range("2026-01-01", periods=len(next(iter(cols.values()))), freq="D")
    return pd.DataFrame(cols, index=idx)


def test_uptrend_gets_weight_downtrend_does_not():
    df = frame(BTC=series(100, 0.003), ETH=series(100, 0.003, seed=1), XRP=series(100, -0.003, seed=2))
    w = target_weights(df)
    assert w["BTC"] > 0 and w["ETH"] > 0
    assert w["XRP"] == 0
    assert w.sum() <= 1 + 1e-9


def test_regime_filter_zeroes_alts_when_btc_bearish():
    df = frame(BTC=series(100, -0.003), ETH=series(100, 0.004, seed=1))
    w = target_weights(df)
    assert w["ETH"] == 0 and w["BTC"] == 0


def test_short_history_is_excluded():
    btc = series(100, 0.003)
    new = np.full(300, np.nan)
    new[-50:] = series(10, 0.01, n=50, seed=3)
    w = target_weights(frame(BTC=btc, NEW=new))
    assert w["NEW"] == 0


def test_lower_volatility_gets_more_weight():
    df = frame(BTC=series(100, 0.003, noise=0.01), ETH=series(100, 0.003, noise=0.04, seed=1))
    w = target_weights(df)
    assert w["BTC"] > w["ETH"]


def test_matches_backtest_formula_on_last_row():
    df = frame(BTC=series(100, 0.002), ETH=series(100, 0.001, seed=4))
    w = target_weights(df, regime_asset=None)
    score = sum((df > df.rolling(n).mean()).astype(float) for n in (20, 50, 100, 200)) / 4
    vol = df.pct_change().rolling(60).std() * np.sqrt(365)
    expected = (score.iloc[-1] * 0.5 / vol.iloc[-1]) / 2
    if expected.sum() > 1:
        expected = expected / expected.sum()
    pd.testing.assert_series_equal(w.sort_index(), expected.sort_index(), check_names=False)


class FakeRest:
    def __init__(self, closes: pd.DataFrame, px: dict[str, float]):
        self.closes, self.px = closes, px

    async def daily_closes(self, inst, days=260):
        coin = inst.split("-")[0]
        s = self.closes[coin].dropna()
        return [(int(ts.value // 1_000_000), float(v)) for ts, v in s.items()]

    async def quote(self, inst):
        p = self.px[inst.split("-")[0]]
        return Quote(inst, p * 0.999, p * 1.001, 1, 1, 0)


def test_rebalance_buys_targets_and_pays_fees():
    df = frame(BTC=series(100, 0.003), ETH=series(100, 0.003, seed=1))
    rest = FakeRest(df, {"BTC": df["BTC"].iloc[-1], "ETH": df["ETH"].iloc[-1]})
    ledger = Ledger(":memory:")
    strat = TrendStrategy(ledger, rest, ("BTC", "ETH"), capital=100.0, fee=0.001)
    snap = asyncio.run(strat.run_daily(force=True))
    assert snap["rebalanced"]
    assert set(strat.account.positions) == {"BTC-USDT", "ETH-USDT"}
    assert ledger.fee_total("trend") > 0
    eq = strat.account.equity(strat.prices())
    assert eq < 100.0 and eq > 99.0  # solo comisiones y spread


def test_paper_account_rejects_short_sales():
    acc = PaperAccount("x", 100, 100)
    with pytest.raises(ValueError):
        acc.apply_fill("sell", "BTC-USDT", 1, 10, 0.001)
