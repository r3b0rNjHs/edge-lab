import json

from edge_lab.lab_view import REVIEWS, attach_reviews


def test_reviews_attach_by_date_and_text(tmp_path):
    p = tmp_path / "r.json"
    p.write_text(json.dumps({"revisiones": [
        {"auditoria": "2026-12-25", "contiene": "reinicios", "estado": "arreglado", "nota": "x"},
        {"auditoria": "2026-12-24", "contiene": "errores", "estado": "conocido", "nota": "y"}]}))
    f = [{"text": "3 Reinicios del laboratorio"}, {"text": "1 errores en 24 h"}]
    assert attach_reviews(f, "2026-12-25", p) == 1
    assert f[0]["review"]["estado"] == "arreglado" and "review" not in f[1]


def test_real_review_file_is_valid():
    d = json.loads(REVIEWS.read_text(encoding="utf-8"))
    ok = {"arreglado", "conocido", "sin acción", "a medir"}
    assert all(r["estado"] in ok and r["contiene"] and r["nota"] for r in d["revisiones"])


def test_all_findings_of_25_12_are_reviewed():
    import pathlib
    st = pathlib.Path("/home/user/edge-lab-backup/state/state.json")
    if not st.exists():
        return
    a = json.loads(st.read_text())["lab"].get("audit") or {}
    if a.get("date") != "2026-12-25":
        return
    f = [dict(x) for x in a["findings"]]
    assert attach_reviews(f, "2026-12-25") == len(f)
