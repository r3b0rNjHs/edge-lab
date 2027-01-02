from edge_lab.ideas import validate
from edge_lab.ledger import Ledger
from edge_lab.scoreboard import build, report, summary_line

NOW = 1_800_000_000.0
DAY = 86400


def idea(i, **kw):
    base = {"id": i, "fecha": "2026-12-17", "familia": "micro", "idea": f"idea {i}", "regla": "r", "estado": "papel",
            "resultado": "", "donde": "", "origen": "investigador"}
    base.update(kw)
    return base


def curve(led, name, start, days, daily):
    for d in range(days + 1):
        led.record_equity(name, start + d * DAY, 100 * (1 + daily) ** d, 100, 0)


def trips(led, name, start, n):
    for k in range(n):
        ts = start + 3600 + k * 600
        led.record_round_trip(strategy=name, inst="X", day="d", status="closed", entry_ts=ts - 60, exit_ts=ts,
                              entry_px=1, exit_px=1, qty=1, gross_ret=0, net_ret=0.001, fees=0, ideal_ret=None, note="")


def test_version_that_beats_base_in_both_halves_wins(tmp_path):
    led = Ledger(tmp_path / "ledger.sqlite")
    start = NOW - 20 * DAY
    curve(led, "base", start - 5 * DAY, 25, 0.001)
    curve(led, "mejor", start, 20, 0.003)
    trips(led, "mejor", start, 40)
    curve(led, "peor", start, 20, -0.001)
    trips(led, "peor", start, 40)
    curve(led, "nueva", NOW - 3 * DAY, 3, 0.01)
    ideas = [idea("a", version="mejor", base="base"), idea("b", version="peor", base="base"),
             idea("c", version="nueva", base="base"), idea("d", estado="probando", siguiente="esperando datos", datos={"usa": "ledger", "falta": "—"}),
             idea("e", estado="descartada", version="x", base="base"), idea("f", origen="conversación")]
    assert validate(ideas) == []
    sb = build(ideas, tmp_path / "ledger.sqlite", NOW)
    v = {r["id"]: r["verdict"] for r in sb["rows"]}
    assert v["a"].startswith("✅") and v["b"].startswith("❌") and v["c"].startswith("⏳")
    assert v["e"] == "descartada" and "f" not in v
    t = sb["totals"]
    assert (t["ideas"], t["propuestas"], t["papel"], t["ganan"], t["no_ganan"], t["rechazadas"]) == (5, 4, 3, 1, 1, 1)
    assert "1 ganan a su base" in summary_line(sb)
    assert "mejor frente a base" in report(sb)


def test_empty_scoreboard_and_validation(tmp_path):
    sb = build([], tmp_path / "no.sqlite", NOW)
    assert summary_line(sb) is None and "Todavía no hay" in report(sb)
    assert validate([idea("z", version="v11")])  # versión sin base: error
