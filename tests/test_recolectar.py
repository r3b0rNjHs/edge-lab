"""Recolector del VPS: historial de anuncios de Bybit (paginado) y su lectura desde la copia."""
import importlib.util
import sys
from pathlib import Path

R = Path(__file__).parents[1] / "research"


def load(name):
    spec = importlib.util.spec_from_file_location(name, R / f"{name}.py")
    mod = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(mod)
    return mod


def test_bybit_announcements_roundtrip(tmp_path, monkeypatch):
    rec = load("recolectar")
    pages = {1: [{"title": "New Listing: FOOUSDT Perpetual Contract", "publishTime": 2000},
                 {"title": "New listing: IVVUSDT TradFi Perpetual Contract", "publishTime": 1500}],
             2: [{"title": "Bybit to List Bar Coin (BAR) on Spot", "publishTime": 1000}], 3: []}

    class Resp:
        def __init__(self, d):
            self.d = d

        def raise_for_status(self):
            pass

        def json(self):
            return self.d

    class Client:
        def __init__(self, **kw):
            pass

        def __enter__(self):
            return self

        def __exit__(self, *a):
            pass

        def get(self, url, params=None):
            return Resp({"retCode": 0, "result": {"total": 3, "list": pages[params["page"]]}})

    monkeypatch.setattr(rec.httpx, "Client", Client)
    monkeypatch.setattr(rec.time, "sleep", lambda s: None)
    out = tmp_path / "externos"
    assert rec.bybit_anuncios(out) == 3
    sys.path.insert(0, str(R))
    ext = load("externos")
    df = ext.bybit_announcements(tmp_path)
    assert list(df["title"].str[:12]) == ["Bybit to Lis", "New listing:", "New Listing:"]
    assert list(df["tipo"].fillna("-")) == ["contado", "-", "perpetuo"] and df["monedas"].iloc[0] == ["BAR"]
