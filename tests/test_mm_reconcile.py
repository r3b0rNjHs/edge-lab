"""Microtransacciones tras un reinicio (RESULTS §96): las órdenes habrían seguido en el exchange."""
from edge_lab.ledger import Ledger
from edge_lab.market import MarketState
from edge_lab.strategies.market_maker_v2 import MarketMakerV10, SpreadScanner

I = "AAA-USDT-SWAP"
T = 1_798_000_000.0


def mm(tmp_path, side="long", entry=1.0, target=1.0015):
    led = Ledger(tmp_path / "l.sqlite")
    s = MarketMakerV10(led, MarketState(), SpreadScanner(led), 100.0, 0.0002, 0.0005)
    qty = 25.0
    s.account.apply_fill("buy" if side == "long" else "sell", I, qty, entry, 0.0002)
    s.inv[I] = {"side": side, "qty": qty, "entry_px": entry, "entry_ts": T, "fee": qty * entry * 0.0002,
                "target": target, "spread": 0.0015}
    s.alive_ts = T + 120
    return s, led


def trips(led):
    return led.round_trips("market_maker_v10")


def test_target_crossed_during_gap_closes_as_maker(tmp_path):
    s, led = mm(tmp_path)
    bars = [(int(T + 60), 1.0, 1.0001, 0.999, 1.0), (int(T + 180), 1.0, 1.003, 0.999, 1.002)]
    assert s.reconcile_gap(I, bars, T + 600) == "reinicio"
    t = trips(led)[0]
    assert t["note"] == "long maker-reinicio" and abs(t["exit_px"] - 1.0015) < 1e-12
    assert I not in s.inv and not s.account.positions.get(I)


def test_stop_wins_when_same_minute_and_gap_open_beyond_stop(tmp_path):
    s, led = mm(tmp_path)
    assert s.reconcile_gap(I, [(int(T + 180), 0.95, 1.01, 0.85, 0.9)], T + 600) == "stop-reinicio"
    t = trips(led)[0]
    assert t["note"] == "long taker-stop-reinicio" and abs(t["exit_px"] - 0.9) < 1e-12   # stop 10 % (0,90)
    s2, led2 = mm(tmp_path / "b")
    s2.reconcile_gap(I, [(int(T + 180), 0.88, 0.89, 0.85, 0.86)], T + 600)
    assert abs(trips(led2)[0]["exit_px"] - 0.88) < 1e-12   # abrió por debajo del stop: a la apertura


def test_bars_before_last_alive_are_ignored_and_nothing_happens_if_untouched(tmp_path):
    s, led = mm(tmp_path)
    assert s.reconcile_gap(I, [(int(T), 1.0, 1.01, 0.5, 1.0)], T + 600) is None   # el laboratorio aún vigilaba
    assert s.reconcile_gap(I, [(int(T + 180), 1.0, 1.001, 0.999, 1.0)], T + 600) is None
    assert I in s.inv


def test_breakeven_and_timeout_during_gap(tmp_path):
    s, led = mm(tmp_path, target=1.01)
    # a los 30 min el objetivo baja al empate (1 + 2,5 × 0,02 % = 1,0005)
    assert s.reconcile_gap(I, [(int(T + 2000), 1.0, 1.0008, 0.999, 1.0)], T + 3000) == "reinicio"
    assert abs(trips(led)[0]["exit_px"] - 1.0005) < 1e-12
    s2, led2 = mm(tmp_path / "b", target=1.01)
    assert s2.reconcile_gap(I, [(int(T + 4 * 3600), 0.99, 0.9995, 0.98, 0.985)], T + 5 * 3600) == "timeout-reinicio"
    assert abs(trips(led2)[0]["exit_px"] - 0.985) < 1e-12
