import json
import lzma
import struct
from datetime import datetime, timezone

from research import recolectar as R


class Resp:
    def __init__(self, code, content=b""):
        self.status_code, self.content = code, content


def bi5(rows):
    return lzma.compress(b"".join(struct.pack(">5if", *r) for r in rows))


def test_decode_candles_scales_points_and_time():
    base = datetime(2024, 1, 1, tzinfo=timezone.utc).timestamp()
    out = R.decode_candles(bi5([(3600, 110000, 110050, 109900, 110100, 12.5)]), base, 1e-5)
    t, o, h, l, c, v = out[0]
    assert t == base + 3600 and abs(o - 1.1) < 1e-9 and abs(h - 1.101) < 1e-9 and abs(l - 1.099) < 1e-9
    assert abs(c - 1.1005) < 1e-9 and v == 12.5
    assert R.decode_candles(b"", base, 1e-5) == []


def test_dukascopy_fx_resumes(tmp_path, monkeypatch):
    monkeypatch.setattr(R, "FX_START", 2025)
    calls = []

    def get(url):
        calls.append(url)
        return Resp(200, bi5([(0, 150000, 150100, 149900, 150200, 1.0)])) if "USDJPY" in url else Resp(404)

    monkeypatch.setattr(R.time, "sleep", lambda s: None)
    n1 = R.dukascopy_fx(tmp_path, pairs=("USDJPY",), pause=0, get=get)
    assert n1 >= 12 and (tmp_path / "fx" / "USDJPY_2025.csv").exists()
    first = (tmp_path / "fx" / "USDJPY_2025.csv").read_text().splitlines()
    assert first[0] == "t,open,high,low,close,volume" and len(first) == 13
    assert abs(float(first[1].split(",")[1]) - 150.0) < 1e-9
    calls.clear()
    assert R.dukascopy_fx(tmp_path, pairs=("USDJPY",), pause=0, get=get) == 0 and not calls
    st = json.loads((tmp_path / "fx" / "estado.json").read_text())
    assert "2025-00" in st["USDJPY"]
    assert R.dukascopy_fx(tmp_path, pairs=("EURUSD",), pause=0, get=get) == 0  # 404: no se da por hecho
    assert "EURUSD" not in json.loads((tmp_path / "fx" / "estado.json").read_text())


def test_dukascopy_fx_stops_after_repeated_failures(tmp_path, monkeypatch):
    monkeypatch.setattr(R, "FX_START", 2025)
    monkeypatch.setattr(R.time, "sleep", lambda s: None)
    calls = []

    def get(url):
        calls.append(url)
        return Resp(503)

    assert R.dukascopy_fx(tmp_path, pairs=("EURUSD",), pause=0, get=get, max_fail=2) == 0
    assert len(calls) == 6  # 2 meses × 3 intentos y para


def test_gdelt_tono_fills_gaps_and_never_writes_zero(tmp_path):
    from research.recolectar import gdelt_tono

    class R:
        def __init__(self, mode, fail):
            self.mode, self.fail = mode, fail

        def raise_for_status(self):
            if self.fail:
                raise RuntimeError("429")

        def json(self):
            v = -1.5 if self.mode == "timelinetone" else 120
            return {"timeline": [{"series": "x", "data": [{"date": "20260101T000000Z", "value": v},
                                                          {"date": "20260102T000000Z", "value": v}]}]}

    calls = []
    fail_vol = [True]

    def get(url, params=None, timeout=None):
        calls.append(params["mode"])
        return R(params["mode"], params["mode"] == "timelinevolraw" and fail_vol[0])

    gdelt_tono(tmp_path, get=get, pause=0, step_days=4000, waits=())  # el volumen falla: se guarda vacío
    lines = (tmp_path / "gdelt_tono.csv").read_text().splitlines()
    assert lines[0] == "dia,tono,articulos" and lines[1] == "2026-01-01,-1.5,"
    fail_vol[0] = False
    calls.clear()
    gdelt_tono(tmp_path, get=get, pause=0, step_days=4000, waits=())  # segunda pasada: solo pide lo que falta
    assert "timelinevolraw" in calls
    assert (tmp_path / "gdelt_tono.csv").read_text().splitlines()[1] == "2026-01-01,-1.5,120"


def test_gdelt_tono_stops_when_blocked(tmp_path, monkeypatch):
    """Si GDELT bloquea, la pasada para enseguida (no recorre todos los tramos) y la copia nocturna sigue."""
    from research import recolectar as R
    monkeypatch.setattr(R.time, "sleep", lambda s: None)
    calls = []

    def get(url, params=None, timeout=None):
        calls.append(params["mode"])
        raise RuntimeError("429")

    assert R.gdelt_tono(tmp_path, get=get, pause=0, waits=()) == 0
    assert len(calls) == 1


def test_bls_dates_from_archive_links(tmp_path):
    from research import recolectar as R
    html = ('<a href="/news.release/archives/cpi_01112024.htm">HTML</a> <a href="/news.release/archives/cpi_12122023.htm">x</a>'
            '<a href="/news.release/archives/cpi_01112024.pdf">PDF</a>')
    assert R.parse_bls_archive(html, "cpi") == ["2023-12-12", "2024-01-11"]

    class Resp:
        def __init__(self, t):
            self.text = t

        def raise_for_status(self):
            pass

    def get(url, **kw):
        return Resp(html if "cpi" in url else '<a href="/news.release/archives/empsit_01052024.htm">x</a>')

    assert R.bls_fechas(tmp_path, get=get) == 3
    assert (tmp_path / "bls_fechas.csv").read_text().splitlines()[1] == "cpi,2023-12-12"


def test_fred_dates(tmp_path):
    from research import recolectar as R
    seen = []

    class Resp:
        def __init__(self, d):
            self.d = d

        def raise_for_status(self):
            pass

        def json(self):
            return self.d

    def get(url, params=None, timeout=None):
        seen.append(params["release_id"])
        return Resp({"release_dates": [{"date": "2024-01-11"}, {"date": "2099-01-01"}]})

    assert R.fred_fechas(tmp_path, key="k", get=get) == 4  # la fecha futura no cuenta
    assert seen == [10, 50, 54, 46]
    assert (tmp_path / "bls_fechas.csv").read_text().splitlines() == [
        "tipo,dia", "cpi,2024-01-11", "empleo,2024-01-11", "pce,2024-01-11", "ipp,2024-01-11"]
