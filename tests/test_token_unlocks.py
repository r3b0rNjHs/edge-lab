"""Desbloqueos en papel: filtro del calendario, entrada en D−7 por la mañana, salida en D+3 y funding de las dos patas."""
from edge_lab.ledger import Ledger
from edge_lab.strategies.token_unlocks import BTC, DAY, TokenUnlocksStrategy, cliffs_from_emission

D = 1_798_761_600  # un día a las 00:00 UTC
I = "AAA-USDT-SWAP"


def strat(tmp_path, ev=None):
    s = TokenUnlocksStrategy(Ledger(tmp_path / "l.sqlite"), http=None, capital=100.0, taker_fee=0.0005)
    s.st["upcoming"] = ev or {f"AAA|{D}": {"sym": "AAA", "day": D, "size": 0.02}}
    return s


def test_filter_skips_first_cliff_and_small():
    d = {"gecko_id": "aaa", "supplyMetrics": {"maxSupply": 1000},
         "metadata": {"events": [{"unlockType": "cliff", "timestamp": D - 100 * DAY, "noOfTokens": [500]},
                                 {"unlockType": "cliff", "timestamp": D + 5, "noOfTokens": [6]},
                                 {"unlockType": "cliff", "timestamp": D + 9, "noOfTokens": [6]},
                                 {"unlockType": "cliff", "timestamp": D + 30 * DAY, "noOfTokens": [5]},
                                 {"unlockType": "linear", "timestamp": D + 40 * DAY, "noOfTokens": [900]}]}}
    sym, cl = cliffs_from_emission(d, {"aaa": "AAA"}, {})
    assert sym == "AAA" and cl == [(D, 0.012)]


def test_open_close_and_funding(tmp_path):
    s = strat(tmp_path)
    s.process({I: 1.0, BTC: 100.0}, {}, D - 8 * DAY + 3600)  # demasiado pronto
    assert s.st["open"] == {}
    s.process({I: 1.0, BTC: 100.0}, {}, D - 7 * DAY + 3600)
    key = f"AAA|{D}"
    assert key in s.st["open"]
    s.process({I: 1.0, BTC: 100.0}, {I: (int(D - 6 * DAY), 0.001), BTC: (int(D - 6 * DAY), 0.0)}, D - 6 * DAY + 60)
    assert abs(s.st["open"][key]["funding"] - 0.01) < 1e-9  # el corto cobra 0,1 % de 10 $
    s.process({I: 0.9, BTC: 100.0}, {}, D + 2 * DAY + 3600)  # aún dentro de D+2
    assert key in s.st["open"]
    s.process({I: 0.9, BTC: 100.0}, {}, D + 3 * DAY + 60)
    trip = s.ledger.round_trips("token_unlocks")[0]
    assert abs(trip["gross_ret"] - 0.1) < 1e-9 and s.st["open"] == {}
    assert abs(s.account.cash - (100 + trip["net_ret"] * 10)) < 0.01


def test_late_entry_and_limit(tmp_path):
    ev = {f"S{i}|{D}": {"sym": f"S{i}", "day": D, "size": 0.02} for i in range(7)}
    s = strat(tmp_path, ev)
    px = {f"S{i}-USDT-SWAP": 1.0 for i in range(7)} | {BTC: 100.0}
    s.process(px, {}, D - 7 * DAY + 13 * 3600)  # pasadas las 12:00 UTC: no cuenta
    assert s.st["open"] == {} and s.st["missed"] == 7
    s2 = strat(tmp_path / "b", ev) if (tmp_path / "b").mkdir() is None else None
    s2.process(px, {}, D - 7 * DAY + 60)
    assert len(s2.st["open"]) == 5 and s2.st["missed"] == 2
