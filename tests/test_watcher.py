import json
from datetime import datetime, timezone

from edge_lab import watcher as W

NOW = 1_800_000_000.0


def iso(ts):
    return datetime.fromtimestamp(ts, timezone.utc).isoformat()


def make_app(tmp_path, monkeypatch, token=True):
    from edge_lab.app import App
    from edge_lab.config import Settings

    monkeypatch.setenv("EDGE_DATA_DIR", str(tmp_path / "data"))
    monkeypatch.setenv("EDGE_PUBLIC_DIR", str(tmp_path / "public"))
    monkeypatch.setenv("TELEGRAM_BOT_TOKEN", "")
    if token:
        monkeypatch.setenv("EDGE_WATCH_URL", "https://api.anthropic.com/v1/claude_code/routines/trig_x/fire")
        monkeypatch.setenv("EDGE_WATCH_TOKEN", "sk-ant-oat01-prueba")
    return App(Settings.from_env(tmp_path))


def loss(led, name, ts, net=-0.08, qty=30):  # unos 30 $ de 100 (un lote de micro)
    led.record_round_trip(strategy=name, inst="X-USDT-SWAP", day="d", status="closed", entry_ts=ts - 60, exit_ts=ts,
                          entry_px=1, exit_px=1 + net, qty=qty, gross_ret=net, net_ret=net, fees=0, ideal_ret=None,
                          note="sell taker-stop")


def test_detects_big_losses_brakes_and_director_and_throttles(tmp_path):
    from edge_lab.ledger import Ledger

    led = Ledger(tmp_path / "l.sqlite")
    loss(led, "market_maker_v4", NOW - 30)
    loss(led, "market_maker_v4", NOW - 20, -0.01)          # pequeña: no cuenta
    led.event("error", "market_maker_v5", "detenido: la cuenta ha caído un 20%", NOW - 10)
    led.event("error", "radar", "radar de Hyperliquid: 429", NOW - 10)  # ruido
    led.event("info", "director", "ibs_hl: en prueba → aprobada (…)", NOW - 5)
    ev = W.detect(led, NOW - 60, NOW)
    assert sorted(e["kind"] for e in ev) == ["director", "freno:market_maker_v5", "perdida:market_maker_v4"]
    ok = W.throttle(led, ev, NOW)
    W.mark_fired(led, ok, NOW)
    assert W.throttle(led, ev, NOW + 3600) == []            # mismo tipo antes de 3 h: no
    assert len(W.throttle(led, ev, NOW + 4 * 3600)) == 3
    for k in range(W.MAX_PER_DAY):
        W.mark_fired(led, [], NOW + 10 + k)
    assert W.throttle(led, ev, NOW + 4 * 3600) == []        # tope diario


def test_fire_sends_token_text_and_never_retries():
    calls = []

    class R:
        def raise_for_status(self):
            pass

        def json(self):
            return {"claude_code_session_url": "https://claude.ai/code/session_x"}

    def post(url, headers, json, timeout):
        calls.append((url, headers, json))
        return R()

    res = W.fire(post, "https://u/fire", "tok", "hola")
    assert res["claude_code_session_url"].endswith("session_x") and len(calls) == 1
    assert calls[0][1]["Authorization"] == "Bearer tok" and calls[0][2] == {"text": "hola"}


def test_app_wakes_ai_with_snapshot_and_runs_mailbox(tmp_path, monkeypatch):
    app = make_app(tmp_path, monkeypatch)
    assert app.watch_prepare(NOW) is None                   # primera vez: solo marca el punto de partida
    loss(app.ledger, "market_maker_v4", NOW + 30)
    why, text = app.watch_prepare(NOW + 60)
    assert "market_maker_v4 perdió" in why and "SUCESOS" in text and "ACCIONES PERMITIDAS" in text
    assert len(text) <= W.PAYLOAD_MAX
    msg = app.watch_record(why, {"claude_code_session_url": "https://claude.ai/code/s"}, None, NOW + 60)
    assert "claude.ai/code/s" in msg

    t = NOW + 120
    acts = {"acciones": [
        {"id": "a001", "ts": iso(t), "accion": "pausar", "objetivo": "market_maker_v4", "motivo": "racha de stops"},
        {"id": "a002", "ts": iso(t), "accion": "pausar_moneda", "objetivo": "market_maker_v14",
         "moneda": "X-USDT-SWAP", "horas": 6, "motivo": "moneda rota"},
        {"id": "a003", "ts": iso(t), "accion": "borrar_todo", "objetivo": "market_maker_v4", "motivo": "x"},
        {"id": "a004", "ts": iso(t - 7 * 3600), "accion": "avisar", "motivo": "vieja"},
        {"id": "a005", "ts": iso(t), "accion": "pausar", "objetivo": "night_hour", "motivo": "x"},
        {"id": "a006", "ts": iso(t), "accion": "reanudar", "objetivo": "market_maker_v15", "motivo": "x"},
        {"id": "a007", "ts": iso(t), "accion": "pausar_moneda", "objetivo": "market_maker_v14",
         "moneda": "X-USDT-SWAP", "horas": 48, "motivo": "demasiado"},
        {"id": "a008", "ts": iso(t), "accion": "avisar", "motivo": "todo en orden"}]}
    out = app.mailbox_step(json.dumps(acts), t)
    assert app.mm4.paused and app.mm14.cooldown["X-USDT-SWAP"] == t + 6 * 3600
    assert sum("rechazada" in m for m in out) == 5 and any("todo en orden" in m for m in out)
    assert app.mailbox_step(json.dumps(acts), t + 60) == []  # cada acción una sola vez
    assert app.ledger.kv_get("market_maker_v4.paused") is True
    # /deshacer y la pausa sobrevive a un reinicio
    assert app.watcher_command("/deshacer a001") and not app.mm4.paused
    app.mailbox_step(json.dumps({"acciones": [{"id": "a009", "ts": iso(t), "accion": "pausar",
                                               "objetivo": "market_maker_v12", "motivo": "x"}]}), t)
    app2 = make_app(tmp_path, monkeypatch)
    assert app2.mm12.paused and not app2.mm4.paused
    # la pausa por moneda también sobrevive a un reinicio (antes se perdía: v11 en AXIS, 19-12-2026)
    assert "X-USDT-SWAP" not in app2.mm14.cooldown
    assert W.restore_coin_pauses(app2.strategies, app2.ledger, t + 60) == 1
    assert app2.mm14.cooldown["X-USDT-SWAP"] == t + 6 * 3600
    assert W.restore_coin_pauses(app2.strategies, app2.ledger, t + 7 * 3600) == 0  # caducada: se olvida
    assert app2.ledger.kv_get(W.COIN_PAUSES) == {}


def test_without_token_only_records(tmp_path, monkeypatch):
    app = make_app(tmp_path, monkeypatch, token=False)
    app.watch_prepare(NOW)
    loss(app.ledger, "market_maker_v4", NOW + 30)
    assert app.watch_prepare(NOW + 60) is None
    assert any("(sin token)" in e["message"] for e in app.ledger.events(5))


def test_paused_mm_does_not_open_but_manages_inventory(tmp_path):
    from tests.test_mm_v2 import X, q, setup
    from edge_lab.market import Trade

    ledger, market, scanner, mm = setup(tmp_path)
    mm.paused = True
    q(market, 100.0, 100.5, 1_000.0)
    mm.tick(1_000.0)
    assert not mm.orders.get(X)
    market.on_trade(Trade(X, 100.01, 1.0, "sell", 1_001.0))
    assert not mm.account.positions.get(X)


def test_restart_loop_alert(tmp_path):
    from edge_lab.ledger import Ledger
    from edge_lab.watcher import detect, record_boot
    led = Ledger(tmp_path / "l.sqlite")
    t0 = 1_800_000_000.0
    assert record_boot(led, t0, "aaa") is None                      # despliegue
    for k in range(1, 4):
        assert record_boot(led, t0 + 60 * k, "aaa") is None         # 3 reinicios: aún no
    msg = record_boot(led, t0 + 300, "aaa")                         # el 4.º
    assert msg and "4 veces" in msg
    assert record_boot(led, t0 + 360, "aaa") is None                # como mucho un aviso por hora
    ev = detect(led, t0, t0 + 400)
    assert any(e["kind"] == "reinicios" for e in ev)
    assert record_boot(led, t0 + 4000, "bbb") is None               # despliegue nuevo: cuenta de cero


def test_deploys_do_not_count_as_restarts(tmp_path):
    from edge_lab.ledger import Ledger
    from edge_lab.watcher import record_boot
    led = Ledger(tmp_path / "l.sqlite")
    t0 = 1_800_000_000.0
    assert all(record_boot(led, t0 + 60 * k, f"v{k}") is None for k in range(8))


def test_restore_coin_pauses_from_mailbox_history(tmp_path):
    """Las pausas puestas antes de que se guardaran aparte se recuperan del historial del buzón."""
    from types import SimpleNamespace

    from edge_lab.ledger import Ledger

    led = Ledger(tmp_path / "l.sqlite")
    t0 = NOW - 3600
    led.kv_set("watcher.done", {
        "a1": {"accion": "pausar_moneda", "objetivo": "mm", "moneda": "AXIS", "horas": 24, "ts": iso(t0), "result": "ok"},
        "a2": {"accion": "pausar_moneda", "objetivo": "mm", "moneda": "O", "horas": 24, "ts": iso(t0), "undone": True},
        "a3": {"accion": "pausar_moneda", "objetivo": "mm", "moneda": "X", "horas": 24, "ts": iso(t0),
               "result": "rechazada: vieja"},
        "a4": {"accion": "pausar_moneda", "objetivo": "mm", "moneda": "Y", "horas": 1, "ts": iso(t0 - 60)},
        "a5": {"accion": "avisar", "objetivo": "mm", "ts": iso(t0)},
    })
    s = SimpleNamespace(cooldown={})
    assert W.restore_coin_pauses({"mm": s}, led, NOW) == 1
    assert s.cooldown == {"AXIS": t0 + 24 * 3600}
    assert led.kv_get(W.COIN_PAUSES) == {"mm": {"AXIS": t0 + 24 * 3600}}


def test_coin_table_shows_each_strategy_per_coin(tmp_path):
    """El vigilante ve en qué estrategia gana o pierde cada moneda, para no pausarla a todas en bloque."""
    from edge_lab.ledger import Ledger

    led = Ledger(tmp_path / "l.sqlite")
    loss(led, "market_maker_v11", NOW - 100, -0.10, qty=1)
    loss(led, "market_maker_v10", NOW - 200, +0.02, qty=1)
    loss(led, "market_maker_v10", NOW - 8 * 86400, -0.5, qty=1)   # fuera de los 7 días
    loss(led, "grid", NOW - 100, -0.3, qty=1)                     # no es de microtransacciones
    t = W.coin_table(led, NOW)
    assert t[1] == "- X-USDT-SWAP: mm_v10 +0.02 (1) · mm_v11 -0.10 (1)"
    assert "RESULTADO POR MONEDA" in W.payload(led, {"strategies": {}}, [], NOW)
    assert W.coin_table(Ledger(tmp_path / "vacio.sqlite"), NOW) == []


def test_korea_tags_reach_the_watcher_summary(tmp_path):
    """Las etiquetas de Upbit y Bithumb de las monedas operadas en 24 h salen en el resumen del vigilante (§60)."""
    from edge_lab import korea
    from edge_lab.ledger import Ledger

    def rt(led, inst, ts):
        led.record_round_trip(strategy="market_maker_v10", inst=inst, day="d", status="closed", entry_ts=ts - 60,
                              exit_ts=ts, entry_px=1, exit_px=1, qty=1, gross_ret=0, net_ret=0, fees=0,
                              ideal_ret=None, note="")
    up = [{"market": "KRW-AXIS", "market_event": {"warning": True, "caution": {"TRADING_VOLUME_SOARING": True}}},
          {"market": "USDT-PEPE", "market_event": {"warning": False, "caution": {"GLOBAL_PRICE_DIFFERENCES": True}}},
          {"market": "KRW-BTC", "market_event": {"warning": False, "caution": {}}}]
    bt = [{"market": "KRW-O", "market_warning": "CAUTION"}, {"market": "KRW-BTC", "market_warning": "NONE"}]
    tags = korea.parse(up, bt)
    assert tags == {"AXIS": ["Upbit: en vigilancia", "Upbit: volumen disparado"],
                    "PEPE": ["Upbit: precio distinto del mundial"], "O": ["Bithumb: precaución"]}
    assert korea.base("O-USD_UM_XPERP-310620") == "O" and korea.base("PF_EGLDUSD") == "EGLD"
    led = Ledger(tmp_path / "l.sqlite")
    rt(led, "AXIS-USDT-SWAP", NOW - 3600)
    rt(led, "WOO-USDT-SWAP", NOW - 3600)
    led.kv_set(korea.KEY, {"ts": NOW - 1800, "tags": tags})
    out = korea.lines(led, NOW)
    assert out[0].startswith("ETIQUETAS DE COREA") and out[1:] == ["- AXIS: Upbit: en vigilancia, Upbit: volumen disparado"]
    assert "ETIQUETAS DE COREA" in W.payload(led, {"strategies": {}}, [], NOW)


def test_korea_changes_are_logged_after_the_first_read(tmp_path):
    """Cada etiqueta puesta o quitada queda apuntada con su hora (historial de Bithumb y Upbit hacia delante)."""
    import asyncio

    from edge_lab import korea
    from edge_lab.ledger import Ledger

    state = {"up": [{"market": "KRW-AXIS", "market_event": {"warning": True, "caution": {}}}],
             "bt": [{"market": "KRW-O", "market_warning": "NONE"}]}

    class R:
        def __init__(self, d):
            self.d = d

        def json(self):
            return self.d

    class Http:
        async def get(self, url, params=None, timeout=None):
            return R(state["up"] if "upbit" in url else state["bt"])

    led = Ledger(tmp_path / "l.sqlite")
    asyncio.run(korea.refresh(Http(), led, NOW))
    assert led.kv_get(korea.CHANGES) is None                     # primera lectura: no son cambios
    state["up"] = [{"market": "KRW-AXIS", "market_event": {"warning": False, "caution": {}}}]
    state["bt"] = [{"market": "KRW-O", "market_warning": "CAUTION"}]
    asyncio.run(korea.refresh(Http(), led, NOW + 1800))
    assert led.kv_get(korea.CHANGES) == [[NOW + 1800, "AXIS", "-", "Upbit: en vigilancia"],
                                         [NOW + 1800, "O", "+", "Bithumb: precaución"]]


def test_korea_records_new_markets_and_bithumb_notices(tmp_path):
    """Altas de mercados y avisos de Bithumb quedan grabados hacia delante (idea upbit-alta-corto-24h, §64)."""
    from edge_lab import korea
    from edge_lab.ledger import Ledger
    led = Ledger(tmp_path / "l.sqlite")
    assert korea.new_markets(led, [{"market": "KRW-BTC"}], [{"market": "KRW-BTC"}], NOW) == []  # primera lectura
    assert korea.new_markets(led, [{"market": "KRW-BTC"}], [], NOW + 1) == []  # lectura vacía: no son bajas ni altas
    got = korea.new_markets(led, [{"market": "KRW-BTC"}, {"market": "KRW-NEW"}],
                            [{"market": "KRW-BTC"}, {"market": "KRW-ZZ"}], NOW + 2)
    assert got == [[NOW + 2, "upbit", "KRW-NEW"]]  # Bithumb venía vacío en la lectura anterior
    got = korea.new_markets(led, [{"market": "KRW-BTC"}], [{"market": "KRW-BTC"}, {"market": "KRW-ZZ"}, {"market": "KRW-Q"}], NOW + 3)
    assert got == [[NOW + 3, "bithumb", "KRW-Q"]]
    assert len(led.kv_get(korea.NEW_MARKETS)) == 2
    n = [{"published_at": "2026-12-21 19:00:00", "title": "A", "categories": ["안내"], "pc_url": "u"}]
    assert korea.record_notices(led, n, NOW) == 1 and korea.record_notices(led, n, NOW + 60) == 0
    assert led.kv_get(korea.NOTICES)[0]["title"] == "A"


def test_apuntar_records_a_task_without_touching_anything(tmp_path):
    """La acción «apuntar» del vigilante solo guarda la tarea (para la lista única); no necesita estrategia."""
    from datetime import datetime, timezone

    from edge_lab.ledger import Ledger
    led = Ledger(tmp_path / "l.sqlite")
    a = {"id": "a050", "ts": datetime.fromtimestamp(NOW, timezone.utc).isoformat(), "accion": "apuntar",
         "motivo": "AXIS falla siempre a las 21 h: mirarlo"}
    assert W.check(a, {}, NOW) is None
    assert "tarea" in W.apply(a, {}, led, None, None, NOW)
    assert led.kv_get(W.TASKS) == [[NOW, "a050", "AXIS falla siempre a las 21 h: mirarlo"]]
    assert W.check({**a, "motivo": ""}, {}, NOW) == "sin motivo"


def test_macro_lines_show_us_high_impact_data():
    """El vigilante ve los datos de EE. UU. de alto impacto de las próximas 24 h (§65)."""
    st = {"news": {"upcoming": [
        {"event_ts": NOW + 3600, "country": "USD", "title": "CPI m/m", "impact": "High", "forecast": "0.3%", "previous": "0.2%"},
        {"event_ts": NOW + 7200, "country": "EUR", "title": "ECB", "impact": "High"},
        {"event_ts": NOW + 30 * 3600, "country": "USD", "title": "Non-Farm", "impact": "High"}]}}
    out = W.macro_lines(st, NOW)
    assert len(out) == 2 and "CPI m/m (previsto 0.3% · anterior 0.2%)" in out[1]
    assert W.macro_lines({}, NOW)[1] == "- ninguno"
    assert "DATOS DE EE. UU." in W.payload(__import__("edge_lab.ledger", fromlist=["Ledger"]).Ledger(":memory:"), st, [], NOW)


def test_steth_line_flags_stress(tmp_path):
    """El descuento de stETH frente a ETH sale en el aviso, con alerta por debajo de 0,995."""
    from edge_lab import korea
    from edge_lab.ledger import Ledger
    led = Ledger(tmp_path / "l.sqlite")
    assert korea.steth_lines(led, NOW) == []
    led.kv_set(korea.STETH_KEY, {"ts": NOW - 600, "px": 0.9987})
    assert korea.steth_lines(led, NOW)[0].endswith("normal")
    led.kv_set(korea.STETH_KEY, {"ts": NOW - 600, "px": 0.98})
    assert "TENSIÓN" in korea.steth_lines(led, NOW)[0]
    assert korea.steth_lines(led, NOW + 7 * 3600) == []  # dato viejo: no se enseña


def test_coin_table_always_shows_event_coins(tmp_path):
    """a096: la moneda del suceso que despierta al vigilante sale aunque no esté entre las 10 peores."""
    from edge_lab.ledger import Ledger

    led = Ledger(tmp_path / "l.sqlite")
    for k in range(12):
        led.record_round_trip(strategy="market_maker_v10", inst=f"C{k}-USDT-SWAP", day="d", status="closed",
                              entry_ts=NOW - 300, entry_px=1.0, exit_ts=NOW - 100, exit_px=1.0, qty=10.0,
                              gross_ret=-0.1, net_ret=-0.1 - k / 100, fees=0.0, ideal_ret=0.0, note="")
    led.record_round_trip(strategy="market_maker_v10", inst="O-USDT-SWAP", day="d", status="closed",
                          entry_ts=NOW - 300, entry_px=1.0, exit_ts=NOW - 100, exit_px=1.0, qty=10.0,
                          gross_ret=0.0, net_ret=+0.01, fees=0.0, ideal_ret=0.0, note="")
    assert not any("O-USDT-SWAP" in l for l in W.coin_table(led, NOW))
    ev = [{"kind": "perdida:x", "strategy": "x", "inst": "O-USDT-SWAP", "text": "x perdió en O-USDT-SWAP"}]
    t = W.coin_table(led, NOW, events=ev)
    assert len(t) == 12 and t[-1].startswith("- O-USDT-SWAP:")


def test_small_loss_in_dollars_does_not_wake(tmp_path):
    """a156 (29-12): −8 % de 1 $ son 0,08 $; con menos del 0,5 % de la cuenta no despierta, pero queda en el registro con su importe."""
    from edge_lab.ledger import Ledger

    led = Ledger(tmp_path / "l.sqlite")
    led.account("market_maker_v4", 100.0)
    loss(led, "market_maker_v4", NOW - 30, qty=1)
    assert W.detect(led, NOW - 60, NOW) == []
    assert any("no despierta" in e["message"] and "-0.08 $" in e["message"] for e in led.events(5))
    loss(led, "market_maker_v4", NOW - 20)
    ev = W.detect(led, NOW - 25, NOW)
    assert len(ev) == 1 and "-2.40 $" in ev[0]["text"] and "-2.4% de la cuenta" in ev[0]["text"]


def test_open_table_lists_open_micro_positions_worst_first():
    st = {"market_maker_v16_hl": {"open_positions": [{"inst": "HL:BANANA", "side": "short", "entry": 2.54, "price": 3.3,
                                                      "value": 25.0, "pnl": -7.0, "pnl_pct": -0.28}]},
          "market_maker_v16": {"open_positions": [{"inst": "AXIS-USDT-SWAP", "side": "long", "entry": 1.0, "price": 1.01,
                                                   "value": 10.0, "pnl": 0.1, "pnl_pct": 0.01}]},
          "trend": {"open_positions": [{"inst": "BTC-USDT", "pnl_pct": -0.5}]}}
    t = W.open_table(st)
    assert "HL:BANANA mm_v16_hl corto: -28.0%" in t[2] and "AXIS" in t[3] and not any("BTC" in l for l in t)
    assert W.open_table({}) == []
