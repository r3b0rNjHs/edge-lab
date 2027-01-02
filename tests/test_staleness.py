from datetime import date

from edge_lab.staleness import check, foto


def test_overdue_review_and_stale_ideas():
    reviews = [(date(2026, 12, 20), "A", "cmd"), (date(2026, 12, 30), "B", "cmd")]
    ideas = [
        {"id": "x", "estado": "probando", "idea": "x", "fecha": "2026-12-10", "resultado": "Revisión el 22-12-2026"},
        {"id": "y", "estado": "probando", "idea": "y", "fecha": "2026-12-10", "resultado": "Revisión el 15-01-2027"},
        {"id": "z", "estado": "pendiente", "idea": "z", "fecha": "2026-11-01", "resultado": None},
        {"id": "w", "estado": "probada", "idea": "w", "fecha": "2026-11-01", "resultado": "Revisión el 01-12-2026"},
    ]
    out = check(date(2026, 12, 25), reviews, ideas)
    kinds = [(o["kind"], o["what"][:1]) for o in out]
    assert ("revisión atrasada", "A") in kinds and ("idea desfasada", "x") in kinds and ("idea desfasada", "z") in kinds
    assert len(out) == 3


def test_real_data_is_up_to_date_today():
    # el calendario y las ideas reales no deben tener nada atrasado a la fecha de este cambio
    assert check(date(2026, 12, 25)) == []


def test_foto_corta_sections_and_dates():
    res = "## 10. a\n\n## 11. b\n"
    txt = "Repasado hasta: §10 de RESULTS.\n| x | **05-01** |\n| y | **20-01** |"
    out = foto(date(2027, 1, 9), txt, res)
    assert [o["days"] for o in out] == [1, 4]                      # §11 sin repasar y el 05-01 ya pasó
    assert foto(date(2027, 1, 2), txt.replace("§10", "§11"), res) == []
    assert foto(date(2026, 12, 30), "Repasado hasta: §11\n**02-01**", res) == []   # 02-01 es del año que viene


def test_foto_corta_is_up_to_date_with_results():
    # una sección nueva en RESULTS obliga a repasar docs/lo_que_vale.md en el mismo commit (petición del usuario, 02-01-2027)
    assert [o for o in foto(date(2027, 1, 2)) if "RESULTS" in o["what"]] == []
