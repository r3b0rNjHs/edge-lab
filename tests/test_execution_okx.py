import asyncio
import base64
import hashlib
import hmac

from edge_lab.execution_okx import OkxEuExecutor, floor_to, okx_sign, round_to
from edge_lab.ledger import Ledger


class R:
    def __init__(self, data):
        self.data = data

    def raise_for_status(self):
        pass

    def json(self):
        return self.data


class FakeOkx:
    """Datos públicos de una X-Perp de QQQ; cualquier petición privada hace fallar el test (ensayo = no enviar)."""

    def __init__(self, idx=500.0):
        self.idx = idx
        self.private = []

    async def get(self, url, params=None, headers=None, timeout=None):
        if headers:
            self.private.append(url)
            raise AssertionError("en ensayo no se llama a la API privada")
        if url.endswith("public/instruments"):
            return R({"code": "0", "data": [{"instId": "QQQ-USD_UM_XPERP-310613", "ctVal": "1", "lotSz": "0.01",
                                             "minSz": "0.01", "tickSz": "0.01", "state": "live"}]})
        if url.endswith("market/index-tickers"):
            return R({"code": "0", "data": [{"idxPx": str(self.idx)}]})
        if url.endswith("market/ticker"):
            return R({"code": "0", "data": [{"bidPx": "499.9", "askPx": "500.1"}]})
        raise AssertionError(url)

    async def post(self, *a, **kw):
        self.private.append(a)
        raise AssertionError("en ensayo no se envía nada")


def make(tmp_path, http, **kw):
    kw.setdefault("batch_wait", 0)
    return OkxEuExecutor(Ledger(tmp_path / "l.sqlite"), http, tmp_path, mode="ensayo", **kw)


def test_okx_signature_matches_documented_recipe():
    ts, body = "2020-12-08T09:08:57.715Z", '{"instId":"BTC-USDT"}'
    want = base64.b64encode(hmac.new(b"s3cr3t", (ts + "POST/api/v5/trade/order" + body).encode(),
                                     hashlib.sha256).digest()).decode()
    assert okx_sign("s3cr3t", ts, "post", "/api/v5/trade/order", body) == want
    assert floor_to(0.0999, 0.01) == 0.09 and round_to(500.6004, 0.01) == 500.6


def test_rehearsal_sizes_in_contracts_and_never_sends(tmp_path):
    http = FakeOkx()
    ex = make(tmp_path, http, max_usd=100)
    row = asyncio.run(ex.order("ibs_xp_qqq", "QQQ", True, 499.9, 500.1, paper_px=500.1))
    assert row["status"] == "firmada (no enviada)" and row["inst"] == "QQQ-USD_UM_XPERP-310613"
    assert row["sz"] == floor_to(50 / 500.1, 0.01) == 0.09  # sola: tope del 50 % de 100
    assert row["limit"] == round_to(500.1 * 1.001, 0.01)
    assert not http.private and ex.st["sim_pos"]["QQQ"] == 0.09
    out = asyncio.run(ex.order("ibs_xp_qqq", "QQQ", False, 499.9, 500.1, paper_px=499.9, close=True))
    assert out["sz"] == 0.09 and ex.st["sim_pos"]["QQQ"] == 0.0
    assert ex.summary()["venue"] == "OKX Europe"


def test_okx_brakes(tmp_path):
    http = FakeOkx(idx=520.0)  # libro a un 4 % del índice
    ex = make(tmp_path, http)
    assert asyncio.run(ex.order("ibs_xp_qqq", "QQQ", True, 499.9, 500.1, paper_px=500.1)) is None
    assert asyncio.run(ex.order("x", "TSLA", True, 1, 1, paper_px=1)) is None  # no autorizado
    ex.halt("prueba")  # la parada es la misma archivo que la de Hyperliquid
    assert (tmp_path / "PARAR").exists()
    assert asyncio.run(ex.order("ibs_xp_qqq", "QQQ", True, 499.9, 500.1, paper_px=500.1)) is None
    assert ex.st["blocked"] == 3 and not http.private


def test_real_without_keys_stays_in_rehearsal(tmp_path):
    ex = OkxEuExecutor(Ledger(tmp_path / "l.sqlite"), FakeOkx(), tmp_path, mode="real", key="k")
    assert ex.mode == "ensayo"


def test_director_marks_which_real_module_trades_each(tmp_path):
    from edge_lab.director import real_executor
    assert real_executor("OKX Europe: X-Perp QQQ (MiFID II)") == "OKX Europe"
    assert real_executor("Hyperliquid: perpetuo xyz:SOXL") == "Hyperliquid"
    assert real_executor("Interactive Brokers: micro futuro MES") is None


def test_xperp_scanner_uses_lower_volume_rule(tmp_path):
    from edge_lab.strategies.market_maker_v2 import XPerpScanner

    class Rest:
        async def get(self, path, params=None):
            if path.endswith("instruments"):
                return [{"instId": "GRVT-USD_UM_XPERP-310801", "instFamily": "GRVT-USD_UM_XPERP", "state": "live",
                         "ctVal": "1", "tickSz": "0.0001"},
                        {"instId": "BTC-USD-251226", "instFamily": "BTC-USD", "state": "live", "ctVal": "100", "tickSz": "0.1"}]
            return [{"instId": "GRVT-USD_UM_XPERP-310801", "bidPx": "0.1000", "askPx": "0.1020", "volCcy24h": "8000000",
                     "last": "0.101"},
                    {"instId": "BTC-USD-251226", "bidPx": "1", "askPx": "2", "volCcy24h": "1e9", "last": "1"}]

    sc = XPerpScanner(Ledger(tmp_path / "l.sqlite"))
    sel = asyncio.run(sc.scan(Rest(), 1e9))  # 0,81 M$/día: no pasaría los 5 M$ de la v10, sí los 0,5 M$ del gemelo
    assert sel == ["GRVT-USD_UM_XPERP-310801"]
    assert sc.KEY == "market_maker_v10_xp.scanner" and sc.ledger.kv_get("market_maker_v2.scanner") is None


def test_check_flags_withdraw_permission_and_real_falls_back(tmp_path, monkeypatch):
    monkeypatch.setattr(OkxEuExecutor, "FEE_PAUSE", 0.0)
    class Priv(FakeOkx):
        def __init__(self, perm):
            super().__init__()
            self.perm = perm

        async def get(self, url, params=None, headers=None, timeout=None):
            if headers:
                if "account/config" in url:
                    return R({"code": "0", "data": [{"perm": self.perm, "ip": "1.2.3.4", "posMode": "net_mode"}]})
                if "account/balance" in url:
                    return R({"code": "0", "data": [{"totalEq": "100"}]})
                if "account/positions" in url:
                    return R({"code": "0", "data": []})
                if "account/trade-fee" in url:
                    if "instId=BTC-USDC" in url:
                        return R({"code": "0", "data": [{"level": "Lv1", "maker": "-0.0008", "taker": "-0.001",
                                                         "feeGroup": [{"groupId": "1", "maker": "-0.0008",
                                                                       "taker": "-0.001"}]}]})
                    return R({"code": "0", "data": [{"level": "Lv1", "maker": "-0.0008", "taker": "-0.001"}]})
            return await super().get(url, params=params)

    ok = OkxEuExecutor(Ledger(tmp_path / "a.sqlite"), Priv("read_only,trade"), tmp_path, mode="real",
                       key="k", secret="s", passphrase="p")
    rows = asyncio.run(ok.check())
    assert all(x for x, _ in rows)
    assert any("comisiones de contado (nivel Lv1): maker 0.0800% · taker 0.1000%" in m for _, m in rows)
    assert any("BTC-USDC: maker 0.0800% · taker 0.1000% (grupo 1 0.0800%/0.1000%)" in m for _, m in rows)
    bad = OkxEuExecutor(Ledger(tmp_path / "b.sqlite"), Priv("read_only,trade,withdraw"), tmp_path, mode="real",
                        key="k", secret="s", passphrase="p")
    rows = asyncio.run(bad.check())
    assert not rows[0][0]  # con permiso de retiro no pasa

    async def start():
        t = asyncio.create_task(bad.run())
        await asyncio.sleep(0.05)
        t.cancel()
    asyncio.run(start())
    assert bad.mode == "ensayo"


def test_estado_line_and_twin_summary(tmp_path):
    ex = make(tmp_path, FakeOkx())
    assert ex.status_line().startswith("💶 OKX Europe: modo ensayo · activo")
    from edge_lab.summary import twin_lines
    st = {"strategies": {"market_maker_v10": {"return": 0.07}, "market_maker_v10_xp": {"return": -0.01}}}
    lines = twin_lines(st, ex.ledger, 0)
    assert "OKX Europe" in lines[1]
    assert lines[2] == "  🔁 Microtransacciones v10: +7.00% (0 op.) · en OKX Europe -1.00% (0 op.)"


def test_team_lines_list_open_prs_and_vigilante_actions(tmp_path):
    from edge_lab.team import team_lines
    led = Ledger(tmp_path / "t.sqlite")
    led.event("info", "vigilante", "acción a010: market_maker_v4: AXIS-USDT-SWAP en pausa 6 h · motivo: bandazos", 100.0)
    led.event("info", "vigilante", "acción a011: market_maker_v5: AXIS-USDT-SWAP en pausa 6 h · motivo: bandazos", 100.0)
    lines = team_lines(led, 0, [{"number": 3, "title": "Investigador 18-12 (tarde)", "created": ""}])
    assert any("#3" in l for l in lines)
    assert any("2 acciones" in l for l in lines)
