"""Funding extremo en papel: entra solo con la regla, cobra el funding, cierra a las 72 h y no opera lo viejo."""
from edge_lab.ledger import Ledger
from edge_lab.strategies.funding_extreme import HOLD, MAX_POS, FundingExtremeStrategy

T = 1_797_494_400  # una liquidación (00:00 UTC)
I = "AAA-USDT-SWAP"


def strat(tmp_path):
    s = FundingExtremeStrategy(Ledger(tmp_path / "l.sqlite"), http=None, capital=100.0, taker_fee=0.0005)
    s.process({I: (1.0, 1e7)}, {I: (T - 8 * 3600, 0.0001, 8.0)}, T - 8 * 3600 + 60)  # primera vuelta: solo mira
    return s


def test_opens_short_on_extreme_and_closes_after_72h(tmp_path):
    s = strat(tmp_path)
    s.process({I: (1.0, 1e7)}, {I: (T, 0.003, 8.0)}, T + 120)  # 0,3 % por 8 h
    pos = s.st["open"][I]
    assert pos["side"] == -1 and abs(pos["qty"] + 100 / MAX_POS) < 1e-9
    s.process({I: (0.95, 1e7)}, {I: (T + 8 * 3600, 0.003, 8.0)}, T + 8 * 3600 + 60)  # cobra funding
    assert pos["funding"] > 0
    s.process({I: (0.9, 1e7)}, {}, T + HOLD + 1)
    trip = s.ledger.round_trips("funding_extreme")[0]
    assert I not in s.st["open"] and abs(trip["gross_ret"] - 0.1) < 1e-9
    assert trip["net_ret"] > trip["gross_ret"] - 0.002  # funding cobrado compensa parte de los costes
    assert abs(s.account.cash - (100 + trip["net_ret"] * 10)) < 0.01


def test_hourly_funding_is_normalised_and_negative_goes_long(tmp_path):
    s = strat(tmp_path)
    s.process({I: (1.0, 1e7)}, {I: (T, -0.0003, 1.0)}, T + 60)  # −0,03 %/h = −0,24 % por 8 h
    assert s.st["open"][I]["side"] == 1


def test_ignores_small_late_illiquid_and_first_run(tmp_path):
    s = strat(tmp_path)
    s.process({I: (1.0, 1e7)}, {I: (T, 0.0015, 8.0)}, T + 60)  # 0,15 %: no llega
    s.process({I: (1.0, 1e7)}, {I: (T + 8 * 3600, 0.003, 8.0)}, T + 8 * 3600 + 2 * 3600)  # visto 2 h tarde
    s.process({I: (1.0, 1e6)}, {I: (T + 16 * 3600, 0.003, 8.0)}, T + 16 * 3600 + 60)  # poco volumen
    assert s.st["open"] == {}
    fresh = FundingExtremeStrategy(Ledger(tmp_path / "m.sqlite"), http=None, capital=100.0, taker_fee=0.0005)
    fresh.process({I: (1.0, 1e7)}, {I: (T, 0.003, 8.0)}, T + 60)  # al arrancar no entra en lo ya liquidado
    assert fresh.st["open"] == {}
