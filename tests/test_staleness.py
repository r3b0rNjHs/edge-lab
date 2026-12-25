from datetime import date

from edge_lab.staleness import check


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
