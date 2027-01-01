import asyncio
import json

from edge_lab.ledger import Ledger
from edge_lab.mando_web import Gate, handle
from edge_lab.real import parse
from edge_lab.real_control import Bot, Mando, name_of, saved_capital, send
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


def test_resume_refuses_a_bot_that_never_started(tmp_path):
    led, s, b, m, mando, _ = setup(tmp_path)
    on(mando)
    b.stopped = "no se pudo arrancar: Invalid OK-ACCESS-KEY"
    r = mando.run({"orden": "reanudar", "bot": "mechas"}, "web")
    assert not r.ok and "reinicia" in r.msg and b.stopped


def test_state_survives_a_restart_in_real(tmp_path):
    led, s, b, m, mando, _ = setup(tmp_path)
    on(mando)
    mando.run({"orden": "aportar", "bot": "mechas", "cantidad": "10"}, "vps")
    # reinicio: estrategias, puente y mando nuevos sobre el mismo registro
    s2 = WickHunterXPerpReal(led, None, 100.0, coins=["A"])
    b2 = OkxWickBridge(s2, "real", "k", "s", "p", tmp_path, approved=lambda n: True)
    m2 = WickHunterXPerpEspejo(led, None, 100.0, coins=["A"])
    mando2 = Mando(led, {"mechas": Bot("mechas", s2, b2, m2, "Cazar mechas")})
    st = mando2.status()["mechas"]
    assert st["estado"] == "operando" and st["capital"] == 60 and st["cupo"] == 50 and st["tope"] == 12.5
    assert s2.account.start_capital == 60 and m2.account.start_capital == 60 and not s2.hold and not b2.halted
    assert saved_capital(led, "mechas", "real") == 60


def test_general_stop_is_shown(tmp_path):
    led, s, b, m, mando, _ = setup(tmp_path)
    on(mando)
    (tmp_path / "PARAR").write_text("x")
    assert mando.status()["mechas"]["parada_general"] and "PARADA GENERAL" in mando.run({"orden": "estado"}, "vps").msg
    mando.run({"orden": "pausar", "bot": "mechas"}, "vps")
    assert "PARADA GENERAL" in mando.run({"orden": "reanudar", "bot": "mechas"}, "vps").msg


def test_telegram_real_commands_do_not_fall_into_the_general_stop(tmp_path):
    """/parar_real empieza como /parar: tiene que ir al mando, no a la parada general."""
    from edge_lab.execution import HlExecutor

    class R:
        def __init__(self, items):
            self.items = items

        def json(self):
            return {"result": self.items}

    class Http:
        def __init__(self):
            self.calls = 0

        async def get(self, url, params=None, timeout=None):
            self.calls += 1
            if self.calls == 1:
                return R([{"update_id": 1, "message": {"chat": {"id": 7}, "text": "/parar_real mechas"}},
                          {"update_id": 2, "message": {"chat": {"id": 7}, "text": "/reanudar_real"}}])
            raise asyncio.CancelledError

    led = Ledger(tmp_path / "l.sqlite")
    ex = HlExecutor(led, Http(), tmp_path, telegram=("t", "7"))
    seen = []
    ex.on_command = lambda text: seen.append(text) or True
    try:
        asyncio.run(ex._telegram_commands())
    except asyncio.CancelledError:
        pass
    assert seen == ["/parar_real mechas", "/reanudar_real"] and not ex.halted


def test_web_server_warns_on_short_key_or_busy_port(tmp_path):
    import socket

    from edge_lab.mando_web import serve

    *_, mando, _ = setup(tmp_path)
    notes = []
    asyncio.run(serve(mando, "corta", 0, notes.append))
    assert "12 caracteres" in notes[-1]
    sk = socket.socket()
    sk.bind(("127.0.0.1", 0))
    sk.listen()
    port = sk.getsockname()[1]
    asyncio.run(serve(mando, "una-clave-larga-de-verdad", port, notes.append))
    sk.close()
    assert "ocupado" in notes[-1]


def test_stop_and_close_really_sends_a_market_sell_while_stopped(tmp_path, monkeypatch):
    led, s, b, m, mando, _ = setup(tmp_path)
    on(mando)
    b.inst[I]["ct"] = 0.01  # con 50 $, el 10 % (5 $) son 5 contratos de 0,01 A
    monkeypatch.setattr("edge_lab.wick_real.time.time", lambda: T0 + 63)
    s.process("A", T0, 99.0, 100.0, T0 + 63)
    asyncio.run(b.sync())
    (op, a), = [(x["op"], x["args"][0]) for x in b.ws.sent]
    b.ws.sent.clear()
    assert a["sz"] == "5"
    # OKX la llena: 5 contratos de 0,01 A a 97
    b.on_message({"arg": {"channel": "orders"}, "data": [{"clOrdId": a["clOrdId"], "ordId": "1", "instId": X, "state": "filled",
                  "side": "buy", "fillSz": "5", "fillPx": "97", "accFillSz": "5", "sz": "5", "fillFee": "0", "fillFeeCcy": "USDC",
                  "tradeId": "t1", "fillTime": str((T0 + 70) * 1000), "px": "97", "ordType": "post_only"}]})
    assert abs(s.account.positions.get(I, 0) - 0.05) < 1e-9
    assert mando.run({"orden": "parar", "bot": "mechas", "cerrar": True, "si": True}, "web").ok
    assert b.halted
    asyncio.run(b.sync())
    asyncio.run(b.flush())
    sent = [x["args"][0] for x in b.ws.sent if x["op"] == "order"]
    assert sent and sent[-1]["ordType"] == "market" and sent[-1]["side"] == "sell" and sent[-1]["reduceOnly"] is True
    assert not [x for x in b.ws.sent if x["op"] == "order" and x["args"][0]["ordType"] == "post_only"]  # y ninguna compra


def test_mirror_stops_when_the_real_cannot_trade(tmp_path):
    led, s, b, m, mando, _ = setup(tmp_path)
    on(mando)
    mando.follow()
    assert m.hold is False
    b.winding = "pérdida de 26 $"  # tocó su tope
    mando.follow()
    assert m.hold is True
    b.winding = None
    b.stopped = "la posición no cuadra"
    mando.follow()
    assert m.hold is True
    b.stopped = None
    (tmp_path / "PARAR").write_text("x")  # parada general
    mando.follow()
    assert m.hold is True
    (tmp_path / "PARAR").unlink()
    b.maint = "mantenimiento de OKX"
    mando.follow()
    assert m.hold is True
    b.maint = None
    mando.follow()
    assert m.hold is False


def test_equalize_mirror_copies_the_real_and_keeps_what_paper_did(tmp_path):
    """Usuario, 1-1-2027: el real no pudo operar un rato (sin saldo) y el papel sí; «igualar» pone el papel como el real."""
    from edge_lab.market import MarketState
    from edge_lab.mm_real import MarketMakerV16XPerpReal, OkxMMBridge
    from edge_lab.strategies.market_maker_v2 import MarketMakerV16XPerpEspejo, SpreadScanner

    A, B = "LIT-USD_UM_XPERP-310704", "BICO-USD_UM_XPERP-310704"
    led, market = Ledger(tmp_path / "l.sqlite"), MarketState()
    s = MarketMakerV16XPerpReal(led, market, SpreadScanner(led), 100.0, 0.0002, 0.0005)
    b = OkxMMBridge(s, "real", "k", "s", "p", tmp_path, approved=lambda n: True)
    b.usdc = {"eq": 105.0, "avail": 105.0}
    s.bridge = b
    m = MarketMakerV16XPerpEspejo(led, market, SpreadScanner(led), 100.0, 0.0002, 0.0005)
    mando = Mando(led, {"micro": Bot("micro", s, b, m, "Micro", market=market)})
    assert mando.run({"orden": "igualar", "bot": "micro"}, "web").ok is False  # apagado
    assert mando.run({"orden": "encender", "bot": "micro", "capital": "100", "cupo": "100", "tope": "17"}, "web").ok
    t = mando.state(mando.bots["micro"])["desde"] + 1
    # el real: compra LIT; el papel: opera BICO (el real no tenía saldo)
    f = s.account.apply_fill("buy", A, 12.0, 2.4661, 0.0002)
    led.record_fill(s.name, A, "buy", 12.0, 2.4661, f, "maker", t)
    s.inv[A] = {"side": "long", "qty": 12.0, "entry_px": 2.4661, "entry_ts": t, "fee": 0.006}
    f = m.account.apply_fill("sell", B, 17.0, 0.01, 0.0002)
    led.record_fill(m.name, B, "sell", 17.0, 0.01, f, "maker", t)
    m.inv[B] = {"side": "short", "qty": 17.0, "entry_px": 0.01, "entry_ts": t, "fee": 0.00003}
    r = mando.run({"orden": "igualar", "bot": "micro"}, "web")
    assert r.ok, r.msg
    assert m.account.positions == {A: 12.0} and m.account.cash == s.account.cash and m.inv == s.inv and m.inv is not s.inv
    assert m.account.start_capital == s.account.start_capital
    rows = [tuple(x) for x in led.conn.execute("SELECT strategy, inst FROM fills").fetchall()]
    assert (m.name, B) not in rows and (m.name, A) in rows  # lo del papel, aparte; lo del real, copiado
    assert any(x[0].startswith("market_maker_v16_xp_espejo__apartado_") and x[1] == B for x in rows)
    assert led.open_cost(m.name, A) == led.open_cost(s.name, A)  # la web ve la misma entrada
    assert mando.run({"orden": "igualar", "bot": "micro"}, "web").ok and m.account.positions == {A: 12.0}  # se puede repetir
    base = mando.state(mando.bots["micro"])["base_espejo"]
    assert abs(Mando._fees(m) - base["comisiones"] - Mando._fees(s)) < 1e-12  # la comparación arranca igual



def test_status_counts_won_trades_since_start(tmp_path):
    led, s, b, m, mando, _ = setup(tmp_path)
    assert mando.status()["mechas"]["ganadas"] == {"real": None, "papel": None}  # apagado: sin encendido no cuenta
    assert mando.run({"orden": "encender", "bot": "mechas", "capital": "100", "cupo": "100", "tope": "26"}, "vps").ok
    t = mando.state(mando.bots["mechas"])["desde"]
    rn, mn = name_of(s), name_of(m)
    for name, ts, net in ((rn, t - 10, 0.01), (rn, t + 1, 0.01), (rn, t + 2, -0.02), (rn, t + 3, 0.005), (mn, t + 1, 0.01)):
        led.record_round_trip(strategy=name, inst="A", day="2027-01-01", status="closed", entry_ts=ts - 1, exit_ts=ts,
                              entry_px=1.0, exit_px=1.0, qty=1.0, gross_ret=net, net_ret=net)
    assert mando.status()["mechas"]["ganadas"] == {"real": [3, 2], "papel": [1, 1]}  # la de antes del encendido no cuenta
