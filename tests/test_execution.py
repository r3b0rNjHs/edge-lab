import asyncio

from edge_lab import hl_sign
from edge_lab.execution import HlExecutor, round_px, round_sz
from edge_lab.ledger import Ledger


class FakeResp:
    def __init__(self, data):
        self.data = data

    def raise_for_status(self):
        pass

    def json(self):
        return self.data


class FakeHttp:
    """Responde a /info como Hyperliquid; cualquier POST a /exchange hace fallar el test (ensayo = no enviar)."""

    def __init__(self, oracle=26100.0):
        self.oracle = oracle
        self.sent = []

    async def post(self, url, json=None, timeout=None):
        if url.endswith("/exchange"):
            self.sent.append(json)
            raise AssertionError("en ensayo no se envía nada")
        t = json["type"]
        if t == "meta":
            return FakeResp({"universe": [{"name": "xyz:AAPL", "szDecimals": 3}, {"name": "xyz:XYZ100", "szDecimals": 4}]})
        if t == "perpDexs":
            return FakeResp([None, {"name": "xyz"}])
        if t == "metaAndAssetCtxs":
            return FakeResp([{"universe": [{"name": "xyz:XYZ100"}]}, [{"oraclePx": str(self.oracle)}]])
        raise AssertionError(t)


def make(tmp_path, http, **kw):
    kw.setdefault("batch_wait", 0)
    return HlExecutor(Ledger(tmp_path / "l.sqlite"), http, tmp_path, mode="ensayo", **kw)


def test_rounding_rules():
    assert round_px(26105.37, 4) == 26105.0  # 5 cifras significativas
    assert round_px(1.234567, 0) == 1.2346
    assert round_sz(0.003839, 4) == 0.0038
    assert hl_sign.float_to_wire(26131.0) == "26131" and hl_sign.float_to_wire(0.0038) == "0.0038"


def test_rehearsal_signs_but_never_sends(tmp_path):
    http = FakeHttp()
    ex = make(tmp_path, http, max_usd=100)
    row = asyncio.run(ex.order("ibs_hl", "xyz:XYZ100", True, 26105.0, 26106.0, paper_px=26106.0))
    assert row["status"] == "firmada (no enviada)" and row["asset"] == 110001
    assert row["sz"] == round_sz(50 / 26106.0, 4) and row["limit"] == round_px(26106.0 * 1.001, 4)  # sola: tope 50 %
    assert not http.sent and ex.st["sim_pos"]["xyz:XYZ100"] == row["sz"]
    # la clave desechable firma de verdad y la firma se puede verificar
    a = hl_sign.order_action(110001, True, "26132", "0.0038")
    sig = hl_sign.sign_action(ex.key, a, 1)
    assert hl_sign.recover_signer(a, 1, sig) == ex.signer
    out = asyncio.run(ex.order("ibs_hl", "xyz:XYZ100", False, 26200.0, 26201.0, paper_px=26200.0, close=True))
    assert out["sz"] == row["sz"] and ex.st["sim_pos"]["xyz:XYZ100"] == 0.0


def test_brakes(tmp_path):
    http = FakeHttp(oracle=20000.0)  # libro un 30 % lejos del oráculo
    ex = make(tmp_path, http)
    assert asyncio.run(ex.order("ibs_hl", "xyz:XYZ100", True, 26105.0, 26106.0, paper_px=26106.0)) is None
    assert asyncio.run(ex.order("ibs_hl", "xyz:TSLA", True, 1.0, 1.0, paper_px=1.0)) is None  # no autorizado
    http.oracle = 26100.0
    assert asyncio.run(make(tmp_path / "b", http, max_usd=5).order(
        "ibs_hl", "xyz:XYZ100", True, 26105.0, 26106.0, paper_px=26106.0)) is None  # < 10 $
    ex.halt("prueba")
    assert asyncio.run(ex.order("ibs_hl", "xyz:XYZ100", True, 26105.0, 26106.0, paper_px=26106.0)) is None
    ex.resume()
    assert asyncio.run(ex.order("ibs_hl", "xyz:XYZ100", True, 26105.0, 26106.0, paper_px=26106.0))["status"].startswith("firmada")
    assert ex.st["blocked"] == 3 and not http.sent  # el de < 10 $ fue en otro ejecutor


def test_real_without_key_falls_back_to_rehearsal(tmp_path):
    ex = HlExecutor(Ledger(tmp_path / "l.sqlite"), FakeHttp(), tmp_path, mode="real", batch_wait=0)
    assert ex.mode == "ensayo"


class MultiHttp(FakeHttp):
    """Cuatro mercados a 100 $ el contrato, oráculo pegado al libro."""
    COINS = ["xyz:XYZ100", "xyz:EWY", "xyz:INTC", "xyz:TSLA"]

    async def post(self, url, json=None, timeout=None):
        t = json["type"]
        if url.endswith("/exchange"):
            raise AssertionError("en ensayo no se envía nada")
        if t == "meta":
            return FakeResp({"universe": [{"name": c, "szDecimals": 3} for c in self.COINS]})
        if t == "metaAndAssetCtxs":
            return FakeResp([{"universe": [{"name": c} for c in self.COINS]}, [{"oraclePx": "100"}] * 4])
        if t == "l2Book":
            return FakeResp({"levels": [[{"px": "99.99"}], [{"px": "100.01"}]]})
        return await super().post(url, json, timeout)


def test_shared_allocation_with_50pct_cap(tmp_path):
    ex = make(tmp_path, MultiHttp(), max_usd=1000, capital=100.0, allowed=tuple(MultiHttp.COINS))
    names = ["ibs_hl", "ibs_hl_ewy", "ibs_hl_intc", "rev_hl_tsla"]

    async def day(buys=(), sells=()):
        return await asyncio.gather(
            *[ex.order(n, MultiHttp.COINS[names.index(n)], True, 99.99, 100.01, 100.01) for n in buys],
            *[ex.order(n, MultiHttp.COINS[names.index(n)], False, 99.99, 100.01, 99.99, close=True) for n in sells])

    rows = asyncio.run(day(buys=names))  # las 4 a la vez: 25 $ cada una
    assert all(abs(r["sz"] * 100.01 - 25) < 0.2 for r in rows)
    asyncio.run(day(sells=["ibs_hl", "ibs_hl_ewy"]))  # quedan 2: suben a 50 $ cada una con un ajuste
    pos = ex.st["sim_pos"]
    assert pos["xyz:XYZ100"] == 0 and pos["xyz:EWY"] == 0
    assert abs(pos["xyz:INTC"] * 100 - 50) < 0.5 and abs(pos["xyz:TSLA"] * 100 - 50) < 0.5
    assert set(ex.st["holding"]) == {"ibs_hl_intc", "rev_hl_tsla"}
    asyncio.run(day(buys=["ibs_hl"]))  # entran 3: objetivo 33 $; las dos de 50 $ se reducen
    assert abs(pos["xyz:XYZ100"] * 100 - 33.3) < 0.5 and abs(pos["xyz:INTC"] * 100 - 33.3) < 0.5
    assert ex.summary()["holding"] == {"ibs_hl_intc": "xyz:INTC", "rev_hl_tsla": "xyz:TSLA", "ibs_hl": "xyz:XYZ100"}


def test_rehearsal_is_quiet_on_telegram_but_emergencies_are_not(tmp_path):
    """Usuario, 1-1-2027: los ensayos no avisan por Telegram; la parada de emergencia sí."""
    sent = []
    ex = make(tmp_path, FakeHttp(), max_usd=100, notify=sent.append)
    assert asyncio.run(ex.order("ibs_hl", "xyz:XYZ100", True, 26105.0, 26106.0, paper_px=26106.0))
    assert asyncio.run(ex.order("ibs_hl_otra", "xyz:AAPL", True, 1.0, 1.0, paper_px=1.0)) is None  # no autorizado: bloqueada
    assert sent == [] and ex.st["blocked"] == 1
    ex.halt("prueba")
    assert len(sent) == 1 and "PARADA" in sent[0]


def test_funding_extreme_is_quiet_on_telegram(tmp_path):
    from edge_lab.strategies.funding_extreme import FundingExtremeStrategy
    sent = []
    s = FundingExtremeStrategy(Ledger(tmp_path / "l.sqlite"), None, 100.0, 0.0005, notify=sent.append)
    s._event("largo X a 1 · funding −1 % por 8 h", 1.0)
    assert sent == []
