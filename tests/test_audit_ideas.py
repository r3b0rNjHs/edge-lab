"""Investigador, pasos A (auditor) y B (registro de ideas)."""

import json
import time

from edge_lab.audit import run, summary_lines, to_markdown, write
from edge_lab.ideas import STATES, load, table, validate
from edge_lab.ledger import Ledger
from edge_lab.summary import build_summary

NOW = 1_797_000_000.0


def trip(led, s, inst, ts, net, note):
    led.record_round_trip(strategy=s, inst=inst, day="d", status="closed", entry_ts=ts - 300, exit_ts=ts,
                          entry_px=1.0, exit_px=1.0 + net, qty=1, gross_ret=net, net_ret=net, fees=0, ideal_ret=None,
                          note=note)


def test_audit_finds_weak_point_big_loss_and_stale(tmp_path):
    led = Ledger(tmp_path / "ledger.sqlite")
    for i in range(40):  # gana con maker; las pérdidas vienen todas de pocos stops en una moneda
        trip(led, "market_maker_v4", "AAA-USDT-SWAP", NOW - 20 * 3600 + i * 60, 0.001, "buy maker")
    for i in range(4):
        trip(led, "market_maker_v4", "BBB-USDT-SWAP", NOW - 3600 + i, -0.03, "buy taker-stop")
    trip(led, "market_maker_v4", "BBB-USDT-SWAP", NOW - 600, -0.09, "sell taker-stop")
    led.record_equity("ibs", NOW - 20 * 3600, 100, 100, 0)
    led.record_equity("market_maker_v4", NOW - 60, 100, 100, 0)
    led.event("error", "app", "algo se rompió", ts=NOW - 100)
    rep = run(tmp_path, NOW, {"market_maker_v4": "v4"})
    kinds = [(f["kind"], f["importance"]) for f in rep["findings"]]
    assert ("pérdida grande", "alta") in kinds
    weak = [f for f in rep["findings"] if f["kind"] == "punto débil"]
    assert any("motivo de cierre = taker-stop" in f["text"] for f in weak)
    assert not any(f["kind"] == "punto fuerte" and f["data"]["dim"] == "motivo de cierre" for f in rep["findings"])
    assert any("no apunta su capital" in f["text"] for f in rep["findings"])
    assert any(f["kind"] == "salud" and "errores" in f["text"] for f in rep["findings"])
    assert rep["findings"][0]["importance"] == "alta"
    p = write(tmp_path, rep)
    assert p.exists() and json.loads((tmp_path / "audit" / "latest.json").read_text())["date"] == rep["date"]
    assert "## Hallazgos" in to_markdown(rep)
    lines = summary_lines(tmp_path, NOW + 3600)
    assert lines[0].startswith("🔎 Auditor") and len(lines) <= 6
    assert summary_lines(tmp_path, NOW + 40 * 3600) == []  # auditoría vieja: no se muestra
    assert "🔎 Auditor" in build_summary({"strategies": {}}, led, NOW, audit=lines)


def test_audit_groups_versions(tmp_path):
    led = Ledger(tmp_path / "ledger.sqlite")
    for s in ("market_maker_v4", "market_maker_v5", "market_maker_v6"):
        for i in range(30):
            trip(led, s, "AAA-USDT-SWAP", NOW - 20 * 3600 + i * 60, 0.001, "buy maker")
        trip(led, s, "BBB-USDT-SWAP", NOW - 600, -0.09, "sell taker-stop")
        led.record_equity(s, NOW - 60, 100, 100, 0)
    fs = run(tmp_path, NOW)["findings"]
    big = [f for f in fs if f["kind"] == "pérdida grande"]
    assert len(big) == 1 and big[0]["n"] == 3
    common = [f for f in fs if f["kind"] == "patrón común"]
    assert any(f["data"]["group"] == "taker-stop" for f in common)
    assert not any(f["kind"] == "punto débil" and "taker-stop" in f["text"] for f in fs)


def test_audit_lab_stopped(tmp_path):
    led = Ledger(tmp_path / "ledger.sqlite")
    for s in ("a", "b", "c"):
        led.record_equity(s, NOW - 5 * 3600, 100, 100, 0)
    fs = run(tmp_path, NOW)["findings"]
    assert len(fs) == 1 and "parado" in fs[0]["text"]


def test_audit_empty_lab(tmp_path):
    rep = run(tmp_path, time.time())
    assert rep["findings"] == []


def test_ideas_registry_is_valid():
    ideas = load()
    assert validate(ideas) == []
    assert len(ideas) >= 30 and {i["estado"] for i in ideas} <= set(STATES)
    assert "Registro de ideas" in table(ideas) and "== descartada" in table(ideas, "descartada")


def test_investigator_rebuilds_data_from_backup(tmp_path):
    import importlib.util
    from pathlib import Path

    from edge_lab.backup import run as backup_run
    from edge_lab.brain import features as F
    from edge_lab.brain.memory import Memory

    lab = tmp_path / "lab"
    led = Ledger(lab / "ledger.sqlite")
    trip(led, "ibs", "QQQ", NOW, 0.01, "long close")
    mem = Memory(lab / "brain" / "memory.sqlite")
    mem.add(int(NOW), "X-USDT-SWAP", 1, "vivo_v4", "market_maker_v4", F.VERSION, {"b_ret_5": 0.1, "_p_logistica": 0.02},
            {"filled": 1, "net": 0.001, "how": "maker", "bad": 0, "big": 0, "fill_ts": NOW})
    mem.close()
    write(lab, run(lab, NOW))
    pub = tmp_path / "public"
    pub.mkdir()
    (pub / "state.json").write_text('{"strategies": {}}')
    backup_run(lab, tmp_path / "backup", pub)
    spec = importlib.util.spec_from_file_location(
        "datos", Path(__file__).resolve().parents[1] / "research" / "investigador" / "datos.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    done = mod.build(tmp_path / "backup", tmp_path / "data")
    assert any("cerebro: 1" in d for d in done)
    assert Ledger(tmp_path / "data" / "ledger.sqlite").round_trips("ibs")[0]["net_ret"] == 0.01
    m2 = Memory(tmp_path / "data" / "brain" / "memory.sqlite")
    assert m2.counts()[0]["src"] == "vivo_v4"
    assert list((tmp_path / "data" / "audit").glob("*.md"))
    assert (tmp_path / "data" / "public" / "state.json").read_text() == '{"strategies": {}}'


def test_lab_view_for_dashboard(tmp_path):
    from edge_lab.lab_view import build
    from edge_lab.summary import LABELS

    led = Ledger(tmp_path / "ledger.sqlite")
    trip(led, "market_maker_v4", "AAA-USDT-SWAP", NOW, 0.001, "buy maker")
    write(tmp_path, run(tmp_path, NOW))
    lab = build(tmp_path, NOW, names=list(LABELS))
    for k in ("calendar", "registry", "ideas", "audit", "brain", "diaries", "compare", "reviews"):
        assert lab.get(k) is not None, k
    assert lab["reviews"]["market_maker_v4"]["date"] == "2027-01-14"
    assert lab["reviews"]["ibs_hl_intc"]["date"] == "2027-09-15"
    json.dumps(lab, default=float)


def test_attribution_tolerates_missing_entry_time():
    """Algunas operaciones antiguas de la rejilla no tienen hora de entrada: la auditoría no debe romperse (18-12)."""
    from edge_lab.audit import attribution
    trips = [{"strategy": "grid", "inst": "ETH-USDT", "entry_ts": None, "exit_ts": 1000.0, "net_ret": -0.01,
              "note": "escalón 6→7"}] + [
        {"strategy": "grid", "inst": "ETH-USDT", "entry_ts": 100.0 * i, "exit_ts": 100.0 * i + 50, "net_ret": 0.002,
         "note": "escalón"} for i in range(1, 6)]
    attribution(trips)  # no lanza


def test_audit_silent_failures(tmp_path):
    """22-12: posiciones repetidas, sucesos perdidos y paradas nuevas salen en salud, sin error de por medio."""
    led = Ledger(tmp_path / "ledger.sqlite")
    led.record_equity("suceso_s005", NOW - 60, 100, 100, 0)
    led.kv_set("suceso_s005.state", {"open": {"a": {"sym": "O"}, "b": {"sym": "O"}, "c": {"sym": "X"}},
                                     "done": [f"k{i}" for i in range(30)], "missed": 20})
    led.kv_set("suceso_s006.state", {"open": {"a": {"sym": "O"}}, "done": [f"k{i}" for i in range(30)], "missed": 2})
    rep = run(tmp_path, NOW)
    texts = [f["text"] for f in rep["findings"] if f["kind"] == "salud"]
    assert any("misma moneda (O)" in t for t in texts) and any("pierde 20 de 30" in t for t in texts)
    assert not any("suceso_s006" in t for t in texts)
    assert rep["tables"]["halted"] == [] and not any("freno" in t for t in texts)  # primera vez: sin referencia
    write(tmp_path, rep)
    led.kv_set("market_maker_v11.halted", True)
    texts = [f["text"] for f in run(tmp_path, NOW + 86400)["findings"]]
    assert any("market_maker_v11: parada por su freno" in t for t in texts)


def test_idea_groups_for_the_web():
    """Tres grupos (28-12, docs/ciclo_de_vida.md): por hacer, esperando hasta su fecha y cerradas; en papel aparte."""
    from datetime import date

    from edge_lab.lab_view import idea_group
    t = date(2026, 12, 28)
    assert idea_group({"estado": "descartada"}, t) == ("cerradas", None)
    assert idea_group({"estado": "papel", "siguiente": "Revisión el 28-01 (Claude)."}, t) == ("en papel", "2027-01-28")
    assert idea_group({"estado": "pendiente", "siguiente": "Por hacer (investigador): medir el spread"}, t)[0] == "por hacer"
    assert idea_group({"estado": "pendiente", "siguiente": ""}, t)[0] == "por hacer"
    # la fecha en que se mira, no la de «desde» ni el final de un tramo de datos
    g = idea_group({"estado": "probando", "siguiente": "Esperando datos (Claude, ~27-01): historial del 26-12 al 25-01."}, t)
    assert g == ("esperando", "2027-01-27")
    assert idea_group({"estado": "pendiente", "siguiente": "Grabando desde el 14-12; revisar con ≥ 30 sucesos"}, t) == ("esperando", None)
    # su revisión ya pasó: vuelve a «por hacer»
    assert idea_group({"estado": "probando", "siguiente": "Medidor en marcha; revisión el 06-01-2027."}, date(2027, 1, 10)) == \
        ("por hacer", "2027-01-06")


def test_brain_inventory_dates_are_in_the_calendar():
    """Cada pieza del cerebro con revisión tiene esa fecha en el calendario (el calendario y el inventario coinciden)."""
    from datetime import date

    from edge_lab import reviews
    from edge_lab.brain.inventory import PIECES, rows
    cal = {r[0].isoformat() for r in reviews.REVIEWS}
    for p in PIECES:
        assert p["estado"] in ("en uso", "a la sombra", "grabando", "archivado")
        if p["revision"]:
            assert p["revision"] in cal, p["pieza"]
    assert rows(date(2027, 1, 7))[0]["dias"] == 21


def test_audit_counts_open_losses(tmp_path):
    """29-12: «Ganadoras» solo cuenta lo cerrado; lo aparcado en contra sale aparte y, si es ≥ 2 % de la cuenta, como hallazgo."""
    led = Ledger(tmp_path / "ledger.sqlite")
    for i in range(20):
        trip(led, "market_maker_v16_hl", "HL:INIT", NOW - 3600 + i, 0.01, "buy maker")  # +0,20 $ cerrados, todas ganadoras
    acc = led.account("market_maker_v16_hl", 100.0)
    acc.positions = {"HL:INIT": 100.0}
    led.save_account(acc)
    led.kv_set("market_maker_v16_hl.inv", {"HL:INIT": {"side": "long", "qty": 100.0, "entry_px": 0.3, "entry_ts": NOW - 7200}})
    led.record_equity("market_maker_v16_hl", NOW - 7200, 100, 100, 0)
    led.record_equity("market_maker_v16_hl", NOW - 60, 94.7, 94.7, 0)  # 100 + 0,20 cerrado − 5,50 abierto
    rep = run(tmp_path, NOW, {})
    row = rep["tables"]["strategies"]["market_maker_v16_hl"]
    assert row["wins"] == 20 and row["open_n"] == 1 and abs(row["open_usd"] + 5.5) < 1e-6
    assert abs(row["open_ret"] + 5.5 / 30) < 1e-6
    f = [x for x in rep["findings"] if x["kind"] == "pérdida abierta"]
    assert len(f) == 1 and f[0]["importance"] == "alta" and "HL:INIT" in f[0]["text"]
    md = to_markdown(rep)
    assert "Abierto ahora" in md and "1 · -5.50 $" in md


def test_compare_lines_cached(tmp_path, monkeypatch):
    """29-12: el comparador se rehace como mucho cada 10 min (era lo que más atascaba el bucle)."""
    from edge_lab import compare, lab_view
    calls = []
    monkeypatch.setattr(compare, "report", lambda db, now, cut: calls.append(now) or [f"r{now}"])
    Ledger(tmp_path / "ledger.sqlite")
    lab_view._COMPARE.clear()
    assert lab_view.compare_lines(tmp_path, NOW) == [f"r{NOW}"]
    assert lab_view.compare_lines(tmp_path, NOW + 30) == [f"r{NOW}"] and len(calls) == 1
    assert lab_view.compare_lines(tmp_path, NOW + 601) == [f"r{NOW + 601}"] and len(calls) == 2


def test_open_idea_needs_its_data():
    from edge_lab.ideas import validate
    base = {"id": "x", "fecha": "2027-01-02", "familia": "f", "idea": "i", "regla": "r", "estado": "pendiente", "resultado": "—",
            "donde": "—", "origen": "o", "siguiente": "s"}
    assert any("datos" in e for e in validate([base]))
    assert validate([{**base, "datos": {"usa": "ledger", "falta": "—"}}]) == []
    assert validate([{**base, "estado": "descartada"}]) == []  # lo cerrado no lo necesita
