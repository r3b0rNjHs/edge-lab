import json
import os

import pytest

from edge_lab import genome as G
from edge_lab import tournament as T
from edge_lab.ledger import Ledger

NOW = 1_800_000_000.0
DAY = 86400


def var(i, **params):
    return {"id": f"g{i:03d}", "familia": "microtransacciones", "fecha": "2026-12-17", "idea": f"idea {i}",
            "regla": "gana a la v4", "params": params or {"cooldown_secs": 0.0}}


def test_validate_rejects_out_of_range_unknown_and_bad_ids():
    assert G.validate(var(1, stop_bp=20.0, stop_on_mid=True, breakeven_after_secs=None)) == []
    assert G.validate(var(1, stop_bp=5000.0))            # fuera de rango
    assert G.validate(var(1, kill_drawdown=0.9))         # el freno no se puede tocar
    assert G.validate(var(1, stop_on_mid=1))             # tiene que ser true/false
    assert G.validate(var(1, min_inner_bp=8.0))          # menos que lo que pide el escáner
    assert G.validate({**var(1), "id": "x1"})
    assert G.validate({**var(1), "familia": "otra"})
    assert G.validate({**var(1), "regla": ""})


def test_admit_freezes_limits_per_day_and_alive():
    known, msgs = G.admit({}, [var(i) for i in range(1, 6)] + [var(9, stop_bp=-1.0)], "2026-12-17")
    assert sorted(known) == ["g001", "g002", "g003"]           # 3 nuevas al día
    assert any("en espera" in m for m in msgs) and any("rechazada" in m for m in msgs)
    known, _ = G.admit(known, [{**var(1), "params": {"cooldown_secs": 99.0}}], "2026-12-18")
    assert known["g001"]["params"] == {"cooldown_secs": 0.0}   # congelada
    day = 18
    for i in range(10, 40):
        known, _ = G.admit(known, [var(i)], f"2026-12-{day}")
        day += 1 if i % 3 == 0 else 0
    alive = [v for v in known.values() if v["status"] == "viva"]
    assert len(alive) == G.MAX_ALIVE                            # como mucho 12 vivas


def test_variant_strategy_is_v4_with_params(tmp_path):
    from edge_lab.market import MarketState
    from edge_lab.strategies.market_maker_v2 import MarketMakerV4, SpreadScanner

    led = Ledger(tmp_path / "l.sqlite")
    v = G.admit({}, [var(7, stop_bp=20.0, breakeven_after_secs=None)], "d")[0]["g007"]
    s = G.build_strategy(v, led, MarketState(), SpreadScanner(led), 100.0, 0.0002, 0.0005)
    assert isinstance(s, MarketMakerV4) and s.name == "market_maker_g007"
    assert s.cfg.stop_bp == 20.0 and s.cfg.breakeven_after_secs is None
    assert s.cfg.max_hold_secs == MarketMakerV4.DEFAULT_CFG.max_hold_secs and s.cfg.kill_drawdown == 0.20


def curve(led, name, start, days, daily):
    for d in range(days + 1):
        led.record_equity(name, start + d * DAY, 100 * (1 + daily) ** d, 100, 0)


def trips(led, name, start, n, mean, spread=0.0005):
    for k in range(n):
        ts = start + 3600 + k * 1800
        r = mean + (spread if k % 2 else -spread)
        led.record_round_trip(strategy=name, inst="X", day="d", status="closed", entry_ts=ts - 60, exit_ts=ts,
                              entry_px=1, exit_px=1, qty=1, gross_ret=r, net_ret=r, fees=0, ideal_ret=None, note="")


def test_tournament_retires_losers_crowns_clear_winners_and_waits():
    led = Ledger(":memory:")
    start = NOW - 20 * DAY
    curve(led, "market_maker_v4", start - DAY, 21, 0.0005)
    trips(led, "market_maker_v4", start, 60, 0.0002)
    known = {}
    for i, (daily, m) in enumerate([(0.003, 0.003), (-0.001, -0.001), (0.0006, 0.00021)], start=1):
        known, _ = G.admit(known, [var(i)], f"d{i}")
        curve(led, f"market_maker_g{i:03d}", start, 20, daily)
        trips(led, f"market_maker_g{i:03d}", start, 60, m)
    known, _ = G.admit(known, [var(4)], "d4")
    curve(led, "market_maker_g004", NOW - 2 * DAY, 2, 0.01)
    known, _ = G.admit(known, [var(5)], "d5")
    changes = T.run(led, known, {"g005": True}, NOW)
    st = {k: v["status"] for k, v in known.items()}
    assert st == {"g001": "ganadora", "g002": "retirada", "g003": "viva", "g004": "viva", "g005": "retirada"}
    assert "aún sin ventaja clara" in known["g003"]["why"]       # va mejor, pero no lo bastante claro
    assert len(changes) == 3
    assert T.t_needed(1) == 2 and T.t_needed(16) == 4


def test_app_admits_variants_from_genome_and_runs_tournament(tmp_path, monkeypatch):
    from edge_lab.app import App
    from edge_lab.config import Settings

    monkeypatch.setenv("EDGE_DATA_DIR", str(tmp_path / "data"))
    monkeypatch.setenv("EDGE_PUBLIC_DIR", str(tmp_path / "public"))
    monkeypatch.setenv("EDGE_TELEGRAM_TOKEN", "")
    app = App(Settings.from_env(tmp_path))
    n = len(app.ticking)
    text = json.dumps({"variantes": [var(1, stop_bp=20.0), var(2, stop_bp=9999.0)]})
    msgs = app.genome_step(text, NOW)
    assert "market_maker_g001" in app.strategies and len(app.ticking) == n + 1
    assert any("admitida" in m for m in msgs) and any("rechazada" in m for m in msgs)
    assert app.genome_step(text, NOW + 60) == []                # los avisos salen una sola vez
    # la variante sobrevive a un reinicio
    app2 = App(Settings.from_env(tmp_path))
    assert "market_maker_g001" in app2.strategies
    # el director no le da capital mientras no gane el torneo
    state = {"strategies": {"market_maker_g001": {"criteria": [], "equity_series": []}}}
    assert all(r["name"] != "market_maker_g001" for r in app2.director.decide(state, NOW)["rows"])


def test_sucesos_allows_sixteen_alive():
    """23-12 (decisión del usuario): la familia sucesos admite 16 vivas; el resto sigue en 12."""
    assert G.max_alive("sucesos") == 16 and G.max_alive("microtransacciones") == G.MAX_ALIVE == 12
    known = {f"s{i:03d}": {"id": f"s{i:03d}", "familia": "sucesos", "status": "viva", "admitted_day": "x"}
             for i in range(1, 13)}
    cand = {"id": "s014", "familia": "sucesos", "fecha": "2026-12-23", "idea": "i", "regla": "r",
            "params": {"fuente": "funding", "lado": "contra", "umbral": 0.002, "entrada_h": 0, "plazo_h": 72}}
    known, msgs = G.admit(known, [cand], "2026-12-23")
    assert "s014" in known, msgs
    for i in range(15, 19):
        known, msgs = G.admit(known, [{**cand, "id": f"s{i:03d}"}], f"2026-12-{i + 9}")
    assert sum(v["status"] == "viva" for v in known.values()) == 16 and any("ya hay 16" in m for m in msgs)
