import asyncio
import json

from edge_lab.ledger import Ledger
from edge_lab.mando_web import Gate, handle
from edge_lab.real import parse
from edge_lab.real_control import Bot, Mando, saved_capital, send
from edge_lab.strategies.wick_hunter import WickHunterXPerpEspejo
from edge_lab.wick_real import OkxWickBridge, WickHunterXPerpReal

I = "xp:A"
X = "A-USD_UM_XPERP-310404"
T0 = 1_800_000_000 - 1_800_000_000 % 60


class FakeWS:
    def __init__(self):
        self.sent = []

    async def send(self, raw):
        self.sent.append(json.loads(raw))


def setup(tmp_path, mode="real"):
    led = Ledger(tmp_path / "l.sqlite")
    s = WickHunterXPerpReal(led, None, 100.0, coins=["A"])
    b = OkxWickBridge(s, mode, "k", "s", "p", tmp_path, approved=lambda n: True)
    b.inst[I] = {"id": X, "ct": 0.1, "lot": 1.0, "min": 1.0, "tick": 0.01, "code": 7, "max_mkt": None}
    b.back[X] = I
    b.lever_ok.add(I)
    b.ws = FakeWS()
    b.usdc = {"eq": 105.0, "avail": 105.0}
    s.bridge = b
    m = WickHunterXPerpEspejo(led, None, 100.0, coins=["A"])
    notes = []
    mando = Mando(led, {"mechas": Bot("mechas", s, b, m, "Cazar mechas")}, notify=notes.append, data_dir=tmp_path)
    return led, s, b, m, mando, notes


def test_real_starts_off_and_does_not_trade_until_switched_on(tmp_path):
    led, s, b, m, mando, _ = setup(tmp_path)
    assert mando.status()["mechas"]["estado"] == "apagado" and s.hold and m.hold and b.halted
    s.process("A", T0, 99.0, 100.0, T0 + 63)
    assert not s.orders  # apagado: no pide compras
    m.process("A", T0, 100.0, 100.0, T0 + 3)
    m.process("A", T0 + 60, 90.0, 95.0, T0 + 63)
    assert not m.st["open"]  # el espejo tampoco compra


def test_demo_starts_operating(tmp_path):
    *_, mando, _ = setup(tmp_path, mode="demo")
    assert mando.status()["mechas"]["estado"] == "operando"


def test_switch_on_sets_capital_cap_limit_and_mirror(tmp_path):
    led, s, b, m, mando, notes = setup(tmp_path)
    r = mando.run({"orden": "encender", "bot": "mechas", "capital": "50", "cupo": "50", "tope": "12,5"}, "vps")
    assert r.ok, r.msg
    assert s.account.start_capital == s.account.cash == 50 and m.account.start_capital == m.account.cash == 50
    assert b.share == 0.5 and b.max_loss_usd == 12.5 and not s.hold and not m.hold and not b.halted
    assert saved_capital(led, "mechas", "real") == 50
    assert notes and "encendido" in notes[-1]
    # queda guardado: otro mando (un reinicio) lo lee igual
    m2 = Mando(led, {"mechas": Bot("mechas", s, b, m, "Cazar mechas")})
    assert m2.status()["mechas"]["estado"] == "operando" and m2.status()["mechas"]["tope"] == 12.5
    assert not mando.run({"orden": "encender", "bot": "mechas", "capital": "50", "tope": "5"}, "vps").ok  # ya encendido


def test_switch_on_checks_limits(tmp_path):
    *_, mando, _ = setup(tmp_path)
    assert "no caben" in mando.run({"orden": "encender", "bot": "mechas", "capital": "80", "cupo": "50", "tope": "5"}, "vps").msg
    assert not mando.run({"orden": "encender", "bot": "mechas", "capital": "50", "cupo": "50", "tope": "60"}, "vps").ok
    assert not mando.run({"orden": "encender", "bot": "mechas", "capital": "abc", "tope": "5"}, "vps").ok
    assert not mando.run({"orden": "encender", "bot": "todo", "capital": "50", "tope": "5"}, "vps").ok


def on(mando):
    assert mando.run({"orden": "encender", "bot": "mechas", "capital": "50", "cupo": "50", "tope": "12.5"}, "vps").ok


def test_pause_stop_resume(tmp_path):
    led, s, b, m, mando, _ = setup(tmp_path)
    on(mando)
    assert mando.run({"orden": "pausar", "bot": "todo"}, "telegram").ok
    assert s.hold and m.hold and not b.halted  # en pausa el puente sigue (cierra lo abierto)
    assert mando.run({"orden": "parar", "bot": "mechas"}, "web").ok
    assert b.halted and b.manual
    b.stopped = "la posición no cuadra"
    assert mando.run({"orden": "reanudar", "bot": "mechas"}, "web").ok
    assert not s.hold and not b.halted and b.stopped is None


def test_stop_and_close_needs_confirmation_and_sells(tmp_path, monkeypatch):
    led, s, b, m, mando, _ = setup(tmp_path)
    on(mando)
    s.account.positions[I] = 1.0
    calls = []
    monkeypatch.setattr(b, "market_close", lambda inst, q, why: calls.append((inst, q, why)))
    assert not mando.run({"orden": "parar", "bot": "mechas", "cerrar": True}, "web").ok
    assert not calls
    assert mando.run({"orden": "parar", "bot": "mechas", "cerrar": True, "si": True}, "web").ok
    assert calls == [(I, 1.0, "mando")]


def test_telegram_only_lowers_risk(tmp_path):
    *_, mando, _ = setup(tmp_path)
    assert "no se puede por Telegram" in mando.telegram("/encender_real mechas")
    assert mando.telegram("/estado_real").startswith("✅")
    assert mando.telegram("/algo") is None


def test_contribute_and_withdraw_move_capital_and_mirror(tmp_path):
    led, s, b, m, mando, _ = setup(tmp_path)
    on(mando)
    assert mando.run({"orden": "aportar", "bot": "mechas", "cantidad": "20"}, "vps").ok
    assert s.account.start_capital == 70 and s.account.cash == 70 and m.account.start_capital == 70
    assert not mando.run({"orden": "aportar", "bot": "mechas", "cantidad": "500"}, "vps").ok  # no hay tanto libre
    assert mando.run({"orden": "retirar", "bot": "mechas", "cantidad": "30"}, "vps").ok
    assert s.account.start_capital == 40 and m.account.cash == 40
    assert not mando.run({"orden": "retirar", "bot": "mechas", "cantidad": "40"}, "vps").ok
    assert saved_capital(led, "mechas", "real") == 40


def test_limit_and_cap_changes_and_rearm(tmp_path):
    led, s, b, m, mando, _ = setup(tmp_path)
    on(mando)
    assert mando.run({"orden": "tope", "bot": "mechas", "cantidad": "10"}, "vps").ok and b.max_loss_usd == 10
    assert mando.run({"orden": "cupo", "bot": "mechas", "cantidad": "60"}, "vps").ok and b.share == 0.6
    assert not mando.run({"orden": "cupo", "bot": "mechas", "cantidad": "150"}, "vps").ok
    assert not mando.run({"orden": "rearmar", "bot": "mechas"}, "vps").ok  # no había tope tocado
    b.winding = "pérdida de 11 $"
    led.kv_set(f"{s.name}.tope", {"motivo": "x"})
    assert not mando.run({"orden": "reanudar", "bot": "mechas"}, "vps").ok  # primero rearmar
    assert mando.run({"orden": "rearmar", "bot": "mechas"}, "vps").ok and b.winding is None and led.kv_get(f"{s.name}.tope") is None


def test_every_order_goes_to_history_and_journal(tmp_path):
    led, s, b, m, mando, _ = setup(tmp_path)
    on(mando)
    mando.run({"orden": "pausar", "bot": "mechas"}, "web")
    h = mando.status()["mechas"]["historial"]
    assert [x["orden"] for x in h][:2] == ["pausar", "encender"] and h[0]["origen"] == "web"
    kinds = [json.loads(ln)["k"] for f in b.journal_dir.glob("*.jsonl") for ln in f.read_text().splitlines()]
    assert kinds.count("mando") == 2
    assert "mando" in mando.run({"orden": "diario", "bot": "mechas", "n": 5}, "vps").msg


def test_file_queue_round_trip(tmp_path):
    *_, mando, _ = setup(tmp_path)
    box = mando.inbox()
    box.mkdir(parents=True)
    (box / "1.json").write_text(json.dumps({"orden": "estado"}))
    assert mando.poll_files() == 1
    out = json.loads((tmp_path / "mando" / "salida" / "1.json").read_text())
    assert out["ok"] and "APAGADO" in out["msg"]
    assert send(tmp_path / "nadie", {"orden": "estado"}, wait=0.5)["ok"] is False  # sin bot que conteste


def test_cli_parse():
    assert parse(["encender", "mechas", "--capital", "50", "--cupo", "50", "--tope", "12.5"]) == {
        "orden": "encender", "bot": "mechas", "capital": "50", "cupo": "50", "tope": "12.5"}
    assert parse(["parar", "todo", "--cerrar", "--si"]) == {"orden": "parar", "bot": "todo", "cerrar": True, "si": True}
    assert parse(["aportar", "micro", "20"]) == {"orden": "aportar", "bot": "micro", "cantidad": "20"}
    assert parse(["pausar"])["bot"] == "todo" and parse(["diario", "mechas", "30"])["n"] == "30"


def test_web_gate_needs_the_key_and_locks_after_failures(tmp_path):
    *_, mando, notes = setup(tmp_path)
    g = Gate("buena-clave", notes.append)
    ok = handle(mando, g, "POST", "/api/mando", {"x-mando-clave": "buena-clave"}, b'{"orden": "estado"}')
    assert ok[0] == 200 and ok[1]["ok"]
    assert handle(mando, g, "GET", "/api/mando", {}, b"")[0] == 405
    assert handle(mando, g, "POST", "/api/otra", {}, b"")[0] == 404
    for _ in range(5):
        assert handle(mando, g, "POST", "/api/mando", {"x-mando-clave": "mala"}, b"{}")[0] == 403
    assert "cerrada" in handle(mando, g, "POST", "/api/mando", {"x-mando-clave": "buena-clave"}, b"{}")[1]["msg"]
    assert any("5 claves equivocadas" in n for n in notes)


def test_web_server_answers_over_http(tmp_path):
    from edge_lab.mando_web import _client

    *_, mando, _ = setup(tmp_path)
    g = Gate("k1")

    async def go():
        srv = await asyncio.start_server(lambda r, w: _client(r, w, mando, g), "127.0.0.1", 0)
        port = srv.sockets[0].getsockname()[1]
        r, w = await asyncio.open_connection("127.0.0.1", port)
        body = b'{"orden": "estado"}'
        w.write(b"POST /api/mando HTTP/1.1\r\nHost: x\r\nX-Mando-Clave: k1\r\nContent-Type: application/json\r\n"
                b"Content-Length: " + str(len(body)).encode() + b"\r\n\r\n" + body)
        await w.drain()
        data = await r.read()
        srv.close()
        return data

    data = asyncio.run(go())
    assert data.startswith(b"HTTP/1.1 200") and json.loads(data.split(b"\r\n\r\n", 1)[1])["ok"]


def test_micro_stop_and_close_sells_real_and_mirror(tmp_path, monkeypatch):
    from edge_lab.market import MarketState, Quote
    from edge_lab.mm_real import MarketMakerV16XPerpReal, OkxMMBridge
    from edge_lab.strategies.market_maker_v2 import MarketMakerV16XPerpEspejo, SpreadScanner

    XM = "NOT-USD_UM_XPERP-310905"
    led, market = Ledger(tmp_path / "l.sqlite"), MarketState()
    s = MarketMakerV16XPerpReal(led, market, SpreadScanner(led), 100.0, 0.0002, 0.0005)
    b = OkxMMBridge(s, "real", "k", "s", "p", tmp_path, approved=lambda n: True)
    b.usdc = {"eq": 105.0, "avail": 105.0}
    s.bridge = b
    m = MarketMakerV16XPerpEspejo(led, market, SpreadScanner(led), 100.0, 0.0002, 0.0005)
    mando = Mando(led, {"micro": Bot("micro", s, b, m, "Micro", market=market)})
    assert mando.run({"orden": "encender", "bot": "micro", "capital": "50", "cupo": "50", "tope": "8"}, "vps").ok
    assert s.hold is False and m.hold is False
    s.account.positions[XM] = 100.0
    m.account.positions[XM] = 100.0
    m.account.cash -= 3.0
    m.inv[XM] = {"entry_ts": T0, "entry_px": 0.03, "qty": 100.0, "side": "long", "fee": 0.0}
    market.quotes[XM] = Quote(XM, 0.0299, 0.0301, 1.0, 1.0, T0)
    calls = []
    monkeypatch.setattr(b, "market_close", lambda inst, q, why: calls.append((inst, q, why)))
    assert mando.run({"orden": "parar", "bot": "micro", "cerrar": True, "si": True}, "vps").ok
    assert calls == [(XM, 100.0, "mando")]
    assert not m.account.positions.get(XM)  # el espejo vende en papel


def test_switch_on_needs_all_three(tmp_path):
    *_, mando, _ = setup(tmp_path)
    assert "las tres cosas" in mando.run({"orden": "encender", "bot": "mechas", "capital": "50", "tope": "5"}, "vps").msg
