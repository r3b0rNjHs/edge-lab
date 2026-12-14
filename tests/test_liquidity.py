import pytest

from edge_lab.chain import Q96, PoolState
from edge_lab.ledger import Ledger
from edge_lab.market import MarketState, Quote
from edge_lab.strategies.liquidity import (
    Q128, LiquidityStrategy, LPConfig, amounts, fees_from_growth, liquidity_for_value,
)

T0 = 1_797_200_000.0


def pool_state(price: float, fg0: int = 0, fg1: int = 0, ts: float = T0) -> PoolState:
    sp = int((price / 1e12) ** 0.5 * Q96)  # token0 WETH (18), token1 USDC (6)
    return PoolState(ts=ts, block=1, sqrt_price_x96=sp, tick=0, liquidity=10**18, fee_growth0=fg0, fee_growth1=fg1)


def test_pool_price_conversion():
    assert pool_state(1500.0).price(18, 6) == pytest.approx(1500.0, rel=1e-9)


def test_amounts_and_value():
    pa, pb, p = 1500 / 1.2, 1500 * 1.2, 1500.0
    L = liquidity_for_value(100.0, p, pa, pb)
    x, y = amounts(L, p, pa, pb)
    assert x * p + y == pytest.approx(100.0)
    assert 0.4 < x * p / 100 < 0.6  # rango centrado: ~mitad y mitad
    # por debajo del rango todo es ETH; por encima, todo USDC
    assert amounts(L, 1000, pa, pb)[1] == 0 and amounts(L, 2000, pa, pb)[0] == 0


def test_impermanent_loss_is_negative():
    pa, pb, p = 1250.0, 1800.0, 1500.0
    L = liquidity_for_value(100.0, p, pa, pb)
    x0, y0 = amounts(L, p, pa, pb)
    for p2 in (1300.0, 1700.0):
        x, y = amounts(L, p2, pa, pb)
        assert x * p2 + y < x0 * p2 + y0  # peor que guardar la mezcla inicial


def test_fees_from_growth_units():
    L = 2.0
    Lr = L * 1e12
    dfg1 = int(Q128 * 5 * 1e6 / Lr)  # 5 USDC
    fe, fu = fees_from_growth(L, 0, dfg1)
    assert fe == 0 and fu == pytest.approx(5.0, rel=1e-6)


def make(**kw):
    ledger, market = Ledger(":memory:"), MarketState()
    cfg = LPConfig(name="lp_t", title="t", width=kw.pop("width", 0.10), **kw)
    return ledger, market, LiquidityStrategy(ledger, market, 100.0, cfg)


def test_open_charges_costs_and_sets_hodl():
    ledger, market, s = make()
    s.on_pool(pool_state(1500.0), T0)
    pos = s.st["pos"]
    assert pos["pa"] == pytest.approx(1500 / 1.1) and pos["pb"] == pytest.approx(1650.0)
    assert s.account.cash == pytest.approx(0.0)
    assert 99.5 < s.total_equity() < 100.0  # 2 transacciones + cambio de ~50 $ al 0,3 %
    assert s.st["hodl"]["eth"] > 0


def test_fees_accrue_only_in_range():
    ledger, market, s = make()
    s.on_pool(pool_state(1500.0, fg1=0), T0)
    L = s.st["pos"]["L"]
    d = int(Q128 * 1e6 / (L * 1e12))  # 1 USDC por intervalo para nuestra L
    s.on_pool(pool_state(1500.0, fg1=d), T0 + 30)
    assert s.st["pos"]["fees_usdc"] == pytest.approx(1.0, rel=1e-6)
    s.on_pool(pool_state(1700.0, fg1=2 * d), T0 + 60)  # sale del rango: no cuenta
    assert s.st["pos"]["fees_usdc"] == pytest.approx(1.0, rel=1e-6)
    s.on_pool(pool_state(1500.0, fg1=3 * d), T0 + 90)  # vuelve, pero el inicio del intervalo estaba fuera
    assert s.st["pos"]["fees_usdc"] == pytest.approx(1.0, rel=1e-6)
    assert s.st["totals"]["secs_in"] == pytest.approx(30)


def test_rebalance_after_one_hour_out_of_range():
    ledger, market, s = make()
    s.on_pool(pool_state(1500.0), T0)
    s.on_pool(pool_state(1700.0), T0 + 30)
    s.on_pool(pool_state(1700.0), T0 + 30 + 1800)
    assert s.st["totals"]["rebalances"] == 0
    s.on_pool(pool_state(1700.0), T0 + 30 + 3600)
    assert s.st["totals"]["rebalances"] == 1
    assert s.st["pos"]["pa"] < 1700 < s.st["pos"]["pb"]
    assert len(ledger.round_trips("lp_t")) == 1


def test_hedged_variant_shorts_lp_eth():
    ledger, market, s = make(hedge=True, lp_fraction=0.75)
    market.on_quote(Quote("ETH-USDT-SWAP", 1499.9, 1500.1, 1, 1, T0))
    s.on_pool(pool_state(1500.0), T0)
    short = -s.account.positions["ETH-USDT-SWAP"]
    assert short == pytest.approx(s.lp_eth(1500.0))
    # sin precio de mercado nuevo no se rehace la cobertura; con precio, la exposición neta ~0
    assert abs(s.summary(T0)["eth_exposure"]) < 1e-9
    # el valor total apenas cambia con el precio de ETH
    e0 = s.total_equity()
    market.on_quote(Quote("ETH-USDT-SWAP", 1529.9, 1530.1, 1, 1, T0 + 30))
    s.on_pool(pool_state(1530.0), T0 + 30)
    assert abs(s.total_equity() - e0) < 0.2
