import pytest

from edge_lab.market import Trade
from edge_lab.strategies import mm_adaptive as M
from tests.test_mm_v2 import FEE_M, FEE_T, T0, X, q, setup


def trips(led, strat, rets, t0=T0 - 10_000):
    for k, r in enumerate(rets):
        led.record_round_trip(strategy=strat, inst=X, day="2026-12-15", status="closed", entry_ts=t0 + k,
                              exit_ts=t0 + k + 1, entry_px=1.0, exit_px=1.0, qty=1.0, gross_ret=r, net_ret=r,
                              fees=0.0, ideal_ret=None, note="long maker")


def test_discounted_stats_and_cusum():
    s = M.discounted_stats([0.001] * 40)
    assert s["mean"] == pytest.approx(0.001) and s["lcb"] == pytest.approx(0.001)
    assert M.discounted_stats([])["lcb"] is None
    # las recientes pesan más: una racha mala reciente baja la media más que una antigua
    assert M.discounted_stats([0.001] * 100 + [-0.01] * 5)["mean"] < M.discounted_stats([-0.01] * 5 + [0.001] * 100)["mean"]
    assert M.cusum_loss([0.001, 0.001]) == 0
    assert M.cusum_loss([-0.03, -0.01]) == pytest.approx(0.04 - 2 * M.DELTA)


def test_selects_best_version_by_lower_bound_or_none(tmp_path):
    led, market, scanner, _ = setup(tmp_path)
    a = M.MarketMakerAdaptive(led, market, scanner, 100.0, FEE_M, FEE_T)
    assert a.decide(X, T0) is None  # sin datos: no opera
    trips(led, "market_maker_v2", [0.001, -0.02] * 20)  # pierde
    trips(led, "market_maker_v3", [0.001] * 20)  # gana, pero pocas operaciones
    trips(led, "market_maker_v4", [0.0012, 0.0008] * 20)  # gana con 40
    assert a.decide(X, T0 + 100) == "v4"
    # cotiza solo si decide operar, y la operación usa las reglas elegidas
    q(market, 100.0, 100.5, T0 + 200)
    a.tick(T0 + 200)
    market.on_trade(Trade(X, 100.01, 1.0, "sell", T0 + 201))
    assert a.inv[X]["ver"] == "v4" and a._exit_cfg(X).stop_bp == 1000


def test_pauses_coin_when_it_stops_working_and_resumes(tmp_path):
    led, market, scanner, _ = setup(tmp_path)
    a = M.MarketMakerAdaptive(led, market, scanner, 100.0, FEE_M, FEE_T)
    trips(led, "market_maker_v4", [0.001] * 40)
    assert a.decide(X, T0) == "v4"
    # sus propias operaciones pierden: salta el freno de la moneda
    for k in range(3):
        led.record_round_trip(strategy=a.name, inst=X, day="d", status="closed", entry_ts=T0 + k, exit_ts=T0 + k + 1,
                              entry_px=1, exit_px=1, qty=1, gross_ret=-0.03, net_ret=-0.03, fees=0, ideal_ret=None,
                              note="long taker-stop v4")
    assert a.decide(X, T0 + 100) is None and X in a.paused
    # vuelve cuando las versiones en papel ganan otra vez DESPUÉS de la pausa
    trips(led, "market_maker_v4", [0.001] * 25, t0=T0 + 200)
    assert a.decide(X, T0 + 400) == "v4" and X not in a.paused
