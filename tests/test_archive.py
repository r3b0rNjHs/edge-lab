"""Archivo de estrategias terminadas (28-12-2026, docs/ciclo_de_vida.md)."""
import json

from edge_lab import archive
from edge_lab.ledger import Ledger

DAY = 1_797_000_000.0


def test_export_and_load_snapshot(tmp_path):
    led = Ledger(tmp_path / "l.sqlite")
    led.account("market_maker_v3", 100.0)
    for i, (r, eq) in enumerate([(0.002, 100.2), (-0.05, 95.0), (0.001, 95.1)]):
        t = DAY + i * 86400
        led.record_round_trip(strategy="market_maker_v3", inst="X-USDT-SWAP", day="d", status="closed", entry_ts=t,
                              exit_ts=t + 60, entry_px=1.0, exit_px=1.0, qty=1.0, gross_ret=r, net_ret=r, fees=0.0,
                              ideal_ret=r, note="")
        led.record_equity("market_maker_v3", t + 60, eq, eq, 0.0)
    led.close()
    f = archive.export(tmp_path / "l.sqlite", "market_maker_v3", "freno", now=DAY + 10 * 86400)
    r = f["resumen"]
    assert r["operaciones"] == 3 and abs(r["ganadoras"] - 2 / 3) < 1e-9 and r["capital_inicial"] == 100.0
    assert abs(r["caida_maxima"] - (95.0 / 100.2 - 1)) < 1e-9 and abs(r["rentabilidad"] - (-0.049)) < 1e-9
    assert f["creada"] and len(f["curva_diaria"]) == 3 and f["motivo"] == "freno"
    archive.write(f, tmp_path / "archivo")
    rows = archive.load(tmp_path / "archivo")
    assert rows[0]["nombre"] == "market_maker_v3" and "operaciones" not in rows[0] and rows[0]["curva"][-1] == 95.1


def test_archived_strategies_are_out_of_the_bot():
    """Las archivadas no vuelven a arrancar: ni en la app ni en el director."""
    from edge_lab import director
    names = [p.stem for p in archive.DIR.glob("*.json")]
    assert len(names) >= 10
    assert not set(names) & set(director.META)
    for p in archive.DIR.glob("*.json"):
        assert json.loads(p.read_text())["motivo"]
