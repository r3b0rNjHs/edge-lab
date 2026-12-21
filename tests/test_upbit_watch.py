from edge_lab import upbit_watch as U


def test_new_rows_measures_latency_and_skips_noise():
    items = [{"id": 1, "title": "디라이브(DRV) 신규 거래지원 안내 (KRW, BTC, USDT 마켓)",
              "first_listed_at": "2026-12-21T10:00:00+09:00"},
             {"id": 2, "title": "서비스 점검 안내", "first_listed_at": "2026-12-21T10:00:00+09:00"}]
    seen: set[str] = set()
    pub = 1797814800.0  # 2026-12-21 01:00 UTC
    rows = U.new_rows(items, seen, pub + 42)
    assert len(rows) == 1 and rows[0]["syms"] == ["DRV"] and rows[0]["tipo"] == "alta" and rows[0]["latency"] == 42
    assert seen == {"1", "2"} and U.new_rows(items, seen, pub + 99) == []
    st = {"rows": rows, "stats": {"reads": 10, "r429": 1, "every": 60}}
    s = U.stats(st)
    assert s["n"] == 1 and s["median"] == 42 and s["under90"] == 1 and s["r429"] == 1


def test_observe_and_due_photos(tmp_path):
    """EventHub apunta cada aviso nuevo; las fotos de precio tocan a 0, +1, +5 y +15 min (no lee Upbit por su cuenta)."""
    from edge_lab.ledger import Ledger
    led = Ledger(tmp_path / "l.sqlite")
    pub = 1797814800.0
    a = {"id": 7, "title": "디라이브(DRV) 신규 거래지원 안내 (KRW 마켓)", "first_listed_at": "2026-12-21T10:00:00+09:00"}
    assert U.observe(led, a, pub + 100)["latency"] == 100
    assert U.observe(led, a, pub + 220) is None   # el mismo aviso no se apunta dos veces
    assert U.observe(led, {"id": 8, "title": "점검 안내", "first_listed_at": "2026-12-21T10:00:00+09:00"}, pub) is None
    st = led.kv_get(U.KEY)
    assert [off for _, off in U.due(st, pub + 100)] == [0]
    assert [off for _, off in U.due(st, pub + 100 + 301)] == [0, 60, 300]
    U.count_read(led, 429, 120)
    assert led.kv_get(U.KEY)["stats"] == {"mode": "pasivo", "reads": 1, "r429": 1, "every": 120}
