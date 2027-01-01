import asyncio
import json

from edge_lab.ledger import Ledger
from edge_lab.wick_real import OkxWickBridge, WickHunterXPerpReal

I = "xp:A"
X = "A-USD_UM_XPERP-310404"
T0 = 1_800_000_000 - 1_800_000_000 % 60


class FakeWS:
    def __init__(self):
        self.sent = []

    async def send(self, raw):
        self.sent.append(json.loads(raw))


def setup(tmp_path, minimum=1.0, mode="demo", approved=lambda n: False, busy=None):
    led = Ledger(tmp_path / "l.sqlite")
    s = WickHunterXPerpReal(led, None, 100.0, coins=["A"])
    b = OkxWickBridge(s, mode, "k", "s", "p", tmp_path, approved=approved, busy=busy)
    b.inst[I] = {"id": X, "ct": 0.1, "lot": 1.0, "min": minimum, "tick": 0.01, "code": 7, "max_mkt": None}
    b.back[X] = I
    b.lever_ok.add(I)
    b.ws = FakeWS()
    return led, s, b


def ops(b):
    out = [(m["op"], m["args"][0]) for m in b.ws.sent]
    b.ws.sent.clear()
    return out


def test_buy_post_only_fill_then_sell_at_market_after_60_min(tmp_path, monkeypatch):
    led, s, b = setup(tmp_path)
    monkeypatch.setattr("edge_lab.wick_real.time.time", lambda: T0 + 63)
    assert s.process("A", T0, 99.0, 100.0, T0 + 63) == "quote"
    asyncio.run(b.sync())
    (op, a), = ops(b)
    # −3 % del cierre, 10 % de 100 $ = 10 $ / 97 = 0,103 A = 1 contrato de 0,1 (se redondea hacia abajo)
    assert op == "order" and a["ordType"] == "post_only" and a["px"] == "97" and a["sz"] == "1" and a["reduceOnly"] is False
    assert a["tag"] == "mh" and a["clOrdId"].startswith("mh") and a["side"] == "buy"
    b.on_message({"op": "order", "data": [{"clOrdId": a["clOrdId"], "ordId": "o1", "sCode": "0"}]})
    # OKX la llena en el minuto siguiente
    b.on_order({"instId": X, "side": "buy", "clOrdId": a["clOrdId"], "fillSz": "1", "fillPx": "97", "fillFee": "-0.00194",
                "fillTime": str((T0 + 90) * 1000), "state": "filled", "execType": "M"})
    assert abs(s.account.positions[I] - 0.1) < 1e-12 and "A" in s.st["open"]
    assert I not in s.orders  # lo que falta (0,003 A) no llega a la orden mínima: no se sigue pidiendo
    # las velas de los 60 min siguientes: no se compra más ni se vende antes de tiempo
    for m in range(2, 61):
        assert s.process("A", T0 + 60 * m, 95.0, 96.0, T0 + 60 * m + 3) is None
    asyncio.run(b.sync())
    assert [o for o, _ in ops(b)] == []
    assert s.process("A", T0 + 60 * 61, 98.0, 99.0, T0 + 60 * 61 + 3) == "sell"
    asyncio.run(b.flush())
    (op, a), = ops(b)
    assert op == "order" and a["ordType"] == "market" and a["side"] == "sell" and a["reduceOnly"] is True and a["sz"] == "1"
    b.on_order({"instId": X, "side": "sell", "clOrdId": a["clOrdId"], "fillSz": "1", "fillPx": "98.9", "fillFee": "-0.0049",
                "fillTime": str((T0 + 60 * 62 + 4) * 1000), "state": "filled", "execType": "T"})
    assert not s.st["open"] and not s.closing and s.account.positions[I] == 0.0
    trip, = led.round_trips("cazar_mechas_xp_real")
    assert abs(trip["net_ret"] - (9.89 - 9.7 - 0.00194 - 0.0049) / 9.7) < 1e-9


def test_partial_fill_keeps_rest_until_next_candle(tmp_path, monkeypatch):
    led, s, b = setup(tmp_path)
    s.FRACTION = 0.30  # 30 $ / 97 → 3 contratos
    monkeypatch.setattr("edge_lab.wick_real.time.time", lambda: T0 + 63)
    s.process("A", T0, 99.0, 100.0, T0 + 63)
    asyncio.run(b.sync())
    (_, a), = ops(b)
    assert a["sz"] == "3"
    b.on_message({"op": "order", "data": [{"clOrdId": a["clOrdId"], "ordId": "o1", "sCode": "0"}]})
    b.on_order({"instId": X, "side": "buy", "clOrdId": a["clOrdId"], "fillSz": "1", "fillPx": "97", "fillFee": "0",
                "fillTime": str((T0 + 70) * 1000), "state": "partially_filled", "execType": "M"})
    asyncio.run(b.sync())
    assert ops(b) == []  # lo que falta sigue puesto, sin moverlo
    s.process("A", T0 + 60, 96.0, 97.5, T0 + 123)  # cierra el minuto: lo que falta, fuera
    asyncio.run(b.sync())
    assert [o for o, _ in ops(b)] == ["cancel-order"]


def test_below_exchange_minimum_places_nothing(tmp_path, monkeypatch):
    _, s, b = setup(tmp_path, minimum=2.0)  # como BTC con poco capital: 10 % < la orden mínima
    monkeypatch.setattr("edge_lab.wick_real.time.time", lambda: T0 + 63)
    s.process("A", T0, 99.0, 100.0, T0 + 63)
    asyncio.run(b.sync())
    assert ops(b) == [] and b.counts.get("bajo_minimo")


def test_stale_order_and_busy_coin_are_not_placed(tmp_path, monkeypatch):
    _, s, b = setup(tmp_path, busy=lambda: {X})
    monkeypatch.setattr("edge_lab.wick_real.time.time", lambda: T0 + 63)
    s.process("A", T0, 99.0, 100.0, T0 + 63)
    asyncio.run(b.sync())
    assert ops(b) == [] and b.counts.get("ocupada")
    b.busy = lambda: set()
    monkeypatch.setattr("edge_lab.wick_real.time.time", lambda: T0 + 63 + 120)  # la vela siguiente no llegó
    asyncio.run(b.sync())
    assert ops(b) == []


def test_real_mode_needs_director_approval(tmp_path):
    _, s, b = setup(tmp_path, mode="real")

    async def no_rest(*a, **kw):
        return []
    b.rest = no_rest
    asyncio.run(b.start_checks())
    assert b.stopped and "cazar_mechas_xp" in b.stopped and b.halted


def test_rejected_buy_waits_for_next_candle(tmp_path, monkeypatch):
    _, s, b = setup(tmp_path)
    clock = [T0 + 63]
    monkeypatch.setattr("edge_lab.wick_real.time.time", lambda: clock[0])
    s.process("A", T0, 99.0, 100.0, T0 + 63)
    asyncio.run(b.sync())
    (_, a), = ops(b)
    clock[0] += 1
    b.on_message({"op": "order", "data": [{"clOrdId": a["clOrdId"], "sCode": "51121", "sMsg": "post only"}]})
    for _ in range(3):
        asyncio.run(b.sync())
    assert ops(b) == []  # no se reintenta en ese minuto
    clock[0] = T0 + 123
    s.process("A", T0 + 60, 99.0, 100.0, T0 + 123)
    asyncio.run(b.sync())
    assert [o for o, _ in ops(b)] == ["order"]


def test_wick_bridge_has_no_backup_stop(tmp_path):
    """Cazar mechas no tiene stop (a 1×): sin stop de respaldo en OKX (1-1-2027)."""
    b = setup(tmp_path)[-1]
    assert b.backup_on is False
