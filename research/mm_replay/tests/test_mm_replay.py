import sqlite3
import sys
from dataclasses import replace
from pathlib import Path

import numpy as np
import pytest

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import mm_replay as mr  # noqa: E402
import okx_hist  # noqa: E402

T0 = 1797552000  # 18-12-2026 00:00 UTC
INST = "TEST-USDT-SWAP"
SPECS = {INST: {"tick": 0.0001, "ct": 1.0}}
P = replace(mr.V10, min_volume_usd=0.0)


def make_db(path: Path, T: int, bbo, trades):
    """bbo(s) -> (bid, ask, bsz, asz) · trades: lista (ts, px, sz, side)."""
    c = sqlite3.connect(path)
    c.executescript(okx_hist.SCHEMA)
    c.executemany("INSERT INTO bbo_1s VALUES (?,?,?,?,?,?)", [(T0 + s, INST, *bbo(s)) for s in range(T)])
    tk = [(T0 + ts, INST, px, sz, side) for ts, px, sz, side in trades]
    c.executemany("INSERT INTO trades_tick VALUES (?,?,?,?,?)", tk)
    c.executemany("INSERT INTO trades_1s VALUES (?,?,?,?,?,?,?,?)", okx_hist.aggregate(sorted(tk)) if tk else [])
    c.commit()
    c.close()
    return mr.load([path], SPECS)


def flat_book(s):
    return (1.0, 1.003, 500.0, 500.0)


def test_round_trip_maker(tmp_path):
    ds = make_db(tmp_path / "a.sqlite", 100, flat_book, [(10.7, 1.0001, 1000, "sell"), (20.6, 1.0029, 1000, "buy")])
    for mode in ("tick", "agg", "agg_pes"):
        r = mr.run(ds, replace(P, fill_mode=mode))
        if mode == "agg_pes":  # solo toca nuestro precio, no lo atraviesa: el pesimista no llena
            assert r.trips == []
            continue
        assert len(r.trips) == 1, mode
        t = r.trips[0]
        assert t["side"] == "long" and t["how"] == "maker"
        assert t["entry_px"] == pytest.approx(1.0001) and t["exit_px"] == pytest.approx(1.0029)
        assert t["net_ret"] == pytest.approx(1.0029 / 1.0001 - 1 - 0.0002 * (1 + 1.0029 / 1.0001), abs=1e-9)
        assert t["notional"] == pytest.approx(90.0 * 1.0001 / 1.0015, rel=1e-6)  # todo el capital ·0,9 con una moneda activa
        assert r.equity_end == pytest.approx(100 + t["pnl_usd"])


def test_same_side_trade_does_not_fill(tmp_path):
    ds = make_db(tmp_path / "a.sqlite", 50, flat_book, [(10.7, 1.0001, 1000, "buy")])
    assert mr.run(ds, P).trips == []


def test_partial_entry(tmp_path):
    ds = make_db(tmp_path / "a.sqlite", 100, flat_book, [(10.7, 1.0001, 10, "sell"), (20.6, 1.0029, 3, "buy"),
                                                          (21.6, 1.0029, 1000, "buy")])
    r = mr.run(ds, P)
    assert len(r.trips) == 1
    assert r.trips[0]["qty"] == pytest.approx(10)  # entrada: solo lo que mide la operación
    assert r.trips[0]["exit_px"] == pytest.approx(1.0029)  # cierre en dos partes al mismo precio


def test_stop(tmp_path):
    def book(s):
        return (1.0, 1.003, 500, 500) if s < 30 else (0.89, 0.8903, 500, 500)
    ds = make_db(tmp_path / "a.sqlite", 60, book, [(10.7, 1.0001, 1000, "sell")])
    r = mr.run(ds, P)
    assert [t["how"] for t in r.trips] == ["taker-stop"]
    t = r.trips[0]
    assert t["exit_px"] == pytest.approx(0.89)
    assert t["net_ret"] == pytest.approx(0.89 / 1.0001 - 1 - 0.0002 - 0.0005 * 0.89 / 1.0001, abs=1e-6)


def test_breakeven_and_timeout(tmp_path):
    T = 4 * 3600 + 200
    # tras la entrada el libro baja un 0,5 %: el objetivo original no se alcanza; a los 30 min baja al empate
    def book(s):
        return (1.0, 1.003, 500, 500) if s < 15 else (0.995, 0.998, 500, 500)
    trades = [(10.7, 1.0001, 1000, "sell"), (1900.6, 1.0001 * 1.0005, 1000, "buy")]
    ds = make_db(tmp_path / "a.sqlite", T, book, trades)
    r = mr.run(ds, replace(P, min_inner_bp=1e9))  # una sola entrada (después no cotiza)
    assert r.trips == []  # sin escáner no entra nunca
    r = mr.run(ds, P)
    assert r.trips[0]["how"] == "maker-empate"
    assert r.trips[0]["exit_px"] == pytest.approx(1.0001 * 1.0005)
    ds = make_db(tmp_path / "b.sqlite", T, book, trades[:1])
    r = mr.run(ds, replace(P, cooldown_secs=0))
    assert r.trips[0]["how"] == "taker-timeout"
    assert r.trips[0]["exit_ts"] - r.trips[0]["entry_ts"] == pytest.approx(4 * 3600, abs=2)


def test_cooldown_after_loss(tmp_path):
    def book(s):
        return (1.0, 1.003, 500, 500) if s < 30 or s > 40 else (0.89, 0.8903, 500, 500)
    trades = [(10.7, 1.0001, 1000, "sell"), (100.7, 1.0001, 1000, "sell")]
    ds = make_db(tmp_path / "a.sqlite", 200, book, trades)
    assert len(mr.run(ds, P).trips) == 1  # la segunda llega dentro de los 5 min de pausa
    sim = mr.Sim(ds, replace(P, cooldown_secs=0))
    sim.run()
    assert len(sim.res.trips) == 1 and INST in sim.pos  # sin pausa entra otra vez (queda abierta al final)


def test_queue_when_joining(tmp_path):
    # offset 0: nos ponemos al mejor precio detrás de 500 contratos: 300 a nuestro precio no bastan, 300 más sí
    ds = make_db(tmp_path / "a.sqlite", 100, flat_book, [(10.7, 1.0, 300, "sell"), (11.7, 1.0, 300, "sell"),
                                                          (30.6, 1.003, 1000, "buy")])
    r = mr.run(ds, replace(P, offset_ticks=0))
    assert len(r.trips) == 1
    assert r.trips[0]["entry_ts"] == pytest.approx(T0 + 11.7)
    assert r.trips[0]["qty"] == pytest.approx(90 / 1.0015, rel=1e-6)  # el lote entero (100 > lote)


def test_one_side_filters(tmp_path):
    def book(s):
        return (1.0, 1.003, 100.0, 900.0)  # libro cargado en venta: imb = 0,1
    ds = make_db(tmp_path / "a.sqlite", 100, book, [(10.7, 1.0001, 1000, "sell"), (12.7, 1.0029, 1000, "buy")])
    r = mr.run(ds, replace(P, imb_lo=0.3))
    assert all(t["side"] == "short" for t in r.trips)  # no compra contra un libro vendedor
    r = mr.run(ds, replace(P, imb_lo=0.3, imb_invert=True))
    assert all(t["side"] == "long" for t in r.trips)


def test_random_tick_vs_agg(tmp_path):
    """En un mercado sintético con muchas operaciones, el modo agregado fiel se acerca al exacto."""
    rng = np.random.default_rng(1)
    T = 3 * 3600
    mid = 1.0 * np.exp(np.cumsum(rng.normal(0, 2e-4, T)))
    half = 0.0012 + 0.0004 * rng.random(T)

    def book(s):
        m = round(mid[s], 4)
        return (round(m - half[s] * m, 4), round(m + half[s] * m, 4), 200.0, 200.0)
    trades = []
    for s in range(T):
        b, a, *_ = book(s)
        for _ in range(rng.poisson(1.5)):
            side = "buy" if rng.random() < 0.5 else "sell"
            px = a if side == "buy" else b
            if rng.random() < 0.3:  # a veces atraviesa varios niveles
                px = round(px + (1 if side == "buy" else -1) * 0.0001 * rng.integers(1, 30), 4)
            trades.append((s + 0.01 + 0.98 * rng.random(), px, float(rng.integers(1, 200)), side))
    ds = make_db(tmp_path / "a.sqlite", T, book, sorted(trades))
    s_tick = mr.run(ds, P).summary()
    s_agg = mr.run(ds, replace(P, fill_mode="agg", agg_lag=1)).summary()
    s_pes = mr.run(ds, replace(P, fill_mode="agg_pes", agg_lag=1)).summary()
    assert s_tick["n"] > 50
    assert abs(s_agg["n"] - s_tick["n"]) / s_tick["n"] < 0.5
    assert s_pes["n"] <= s_agg["n"]


def test_book_reconstruction(tmp_path):
    import json
    import tarfile
    lines = [
        {"instId": INST, "action": "snapshot", "ts": str(T0 * 1000 + 100), "asks": [["1.003", "5", "1"], ["1.004", "7", "1"]],
         "bids": [["1.0", "3", "1"], ["0.999", "4", "1"]]},
        {"instId": INST, "action": "update", "ts": str(T0 * 1000 + 1700), "asks": [["1.003", "0", "0"]], "bids": [["1.001", "2", "1"]]},
    ]
    raw = tmp_path / "x.data"
    raw.write_text("\n".join(json.dumps(x) for x in lines) + "\n")
    tgz = tmp_path / "x.tar.gz"
    with tarfile.open(tgz, "w:gz") as t:
        t.add(raw, arcname="x.data")
    samples, events = okx_hist.read_book(tgz, INST, T0, T0 + 4)
    assert samples[0] == (T0, INST, 1.0, 1.003, 3.0, 5.0)  # s + 0,5: aún la foto inicial
    assert samples[1] == (T0 + 1, INST, 1.0, 1.003, 3.0, 5.0)  # 1,7 s llega después de 1,5 s
    assert samples[2] == (T0 + 2, INST, 1.001, 1.004, 2.0, 7.0)
    assert len(events) == 2
