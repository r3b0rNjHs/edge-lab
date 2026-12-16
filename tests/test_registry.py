from edge_lab.registry import CHANGES, CREATED, DATA, changes, lines, ts
from edge_lab.summary import LABELS


def test_every_strategy_has_created_at():
    assert set(LABELS) <= set(CREATED), set(LABELS) - set(CREATED)
    for when, _ in CREATED.values():
        ts(when)


def test_changes_point_to_known_strategies_and_sorted():
    for when, names, _ in CHANGES:
        ts(when)
        assert set(names) <= set(CREATED)
    assert [c[0] for c in CHANGES] == sorted(c[0] for c in CHANGES)
    assert [d[0] for d in DATA] == sorted(d[0] for d in DATA)


def test_lines():
    out = lines("market_maker_v4", ts("2026-12-15 18:00"), ts("2026-12-17 18:00"))
    assert out[0].startswith("Creada: 2026-12-15 17:48") and "2.0 días" in out[1]
    assert any("ejecución parcial" in x for x in out)
    assert changes("night_hour") == []
