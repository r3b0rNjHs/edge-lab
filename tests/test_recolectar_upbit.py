"""Recolector de Upbit: lo nuevo, el relleno hacia atrás que retoma donde se quedó y el límite de ritmo."""
import importlib.util
import json
from pathlib import Path

spec = importlib.util.spec_from_file_location("recolectar", Path(__file__).parents[1] / "research/recolectar.py")
rec = importlib.util.module_from_spec(spec)
spec.loader.exec_module(rec)


def test_upbit_backfill_resumes(tmp_path, monkeypatch):
    calls = {"n": 0}

    class R:
        def __init__(self, code, d):
            self.status_code, self.d, self.headers = code, d, {}

        def raise_for_status(self):
            pass

        def json(self):
            return self.d

    class C:
        def __init__(self, **kw):
            pass

        def __enter__(self):
            return self

        def __exit__(self, *a):
            pass

        def get(self, url, params=None):
            calls["n"] += 1
            if params["per_page"] == 100:
                return R(400, {})
            if calls["n"] in (6, 7, 8, 9, 10):
                return R(429, {})
            p = params["page"]
            items = [] if p > 7 else [{"id": 1000 - (p * 10 + i), "title": f"t{p}{i}"} for i in range(2)]
            return R(200, {"data": {"notices": items}})

    monkeypatch.setattr(rec.httpx, "Client", C)
    monkeypatch.setattr(rec.time, "sleep", lambda s: None)
    (tmp_path / "upbit_avisos.jsonl").write_text(
        "".join(json.dumps({"id": 1000 - (p * 10 + i)}) + "\n" for p in (1, 2) for i in range(2)))
    assert rec.upbit_anuncios(tmp_path, budget_s=1e9) == 8
    st = json.loads((tmp_path / "upbit_estado.json").read_text())
    assert st["next_page"] == 5 and not st["done"] and st["per_page"] == 20
    calls["n"] = 100
    assert rec.upbit_anuncios(tmp_path, budget_s=1e9) == 14
    assert json.loads((tmp_path / "upbit_estado.json").read_text())["done"]
