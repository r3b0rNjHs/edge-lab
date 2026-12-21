from edge_lab import upbit_watch as U


def test_pacer_backs_off_and_recovers():
    p = U.Pacer(60)
    assert p.on_result(429, 0) == 120 and p.on_result(429, 10) == 240
    assert p.on_result(200, 100) == 240          # aún no ha pasado 1 h tranquila
    assert p.on_result(200, 10 + 3600) == 230    # 1 h sin 429: baja 10 s
    assert p.on_result(200, 10 + 3700) == 230    # y espera otra hora para volver a bajar
    q = U.Pacer(25)
    assert q.on_result(200, 4000) == 20 and q.on_result(200, 9000) == 20  # nunca por debajo de 20 s
    assert U.Pacer(400).on_result(429, 0) == 600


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
