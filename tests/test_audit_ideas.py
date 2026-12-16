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
    assert any(f["data"]["dim"] == "motivo de cierre" and f["data"]["group"] == "taker-stop" for f in weak)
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
