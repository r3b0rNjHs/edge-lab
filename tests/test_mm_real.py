import asyncio
import json

import pytest

from edge_lab.ledger import Ledger
from edge_lab.market import MarketState, Quote
from edge_lab.mm_real import MarketMakerV16XPerpReal, OkxMMBridge
from edge_lab.strategies.market_maker_v2 import MMOrder, SpreadScanner

X = "NOT-USD_UM_XPERP-310905"
T0 = 1_797_000_000.0


class FakeWS:
    def __init__(self):
        self.sent = []

    async def send(self, raw):
        self.sent.append(json.loads(raw))


def setup(tmp_path):
    ledger = Ledger(tmp_path / "l.sqlite")
    market = MarketState()
    s = MarketMakerV16XPerpReal(ledger, market, SpreadScanner(ledger), 10.0, 0.0002, 0.0005)
    b = OkxMMBridge(s, "demo", "k", "s", "p", tmp_path)
    b.inst[X] = {"id": X, "ct": 1.0, "lot": 1.0, "min": 1.0, "tick": 0.0001, "code": 42}
    b.back[X] = X
    b.lever_ok.add(X)
    b.ws = FakeWS()
    return ledger, market, s, b


def ops(b):
    out = [(m["op"], m["args"][0]) for m in b.ws.sent]
    b.ws.sent.clear()
    return out


def test_places_post_only_then_amends_then_cancels(tmp_path):
    _, _, s, b = setup(tmp_path)
    s.orders[X] = {"buy": MMOrder("buy", 0.0300, 10.0, T0, 0.0), "sell": MMOrder("sell", 0.0310, 10.0, T0, 0.0)}
    asyncio.run(b.sync())
    sent = ops(b)
    assert [o for o, _ in sent] == ["order", "order"]
    assert all(a["ordType"] == "post_only" and a["reduceOnly"] is False and a["instIdCode"] == 42 for _, a in sent)
    assert all(a["tag"] == "mm" and a["clOrdId"].startswith("mm") for _, a in sent)  # la etiqueta del cancel-all-after
    for _, a in sent:  # OKX acepta las dos
        b.on_message({"op": "order", "data": [{"clOrdId": a["clOrdId"], "ordId": "o" + a["side"], "sCode": "0"}]})
    s.orders[X]["buy"] = MMOrder("buy", 0.0301, 10.0, T0 + 1, 0.0)
    asyncio.run(b.sync())
    (op, a), = ops(b)
    assert op == "amend-order" and a["newPx"] == "0.0301" and a["cxlOnFail"] is True
    del s.orders[X]["sell"]
    asyncio.run(b.sync())
    assert [o for o, _ in ops(b)] == ["cancel-order"]


def test_rejected_post_only_is_dropped_and_retried(tmp_path):
    _, _, s, b = setup(tmp_path)
    s.orders[X] = {"buy": MMOrder("buy", 0.0300, 10.0, T0, 0.0)}
    asyncio.run(b.sync())
    (_, a), = ops(b)
    b.on_message({"op": "order", "data": [{"clOrdId": a["clOrdId"], "sCode": "51124", "sMsg": "would take"}]})
    assert not b.live
    asyncio.run(b.sync())
    assert [o for o, _ in ops(b)] == ["order"]


def test_real_fills_open_and_close_like_paper(tmp_path):
    ledger, _, s, b = setup(tmp_path)
    s.orders[X] = {"buy": MMOrder("buy", 0.0300, 10.0, T0, 0.0), "sell": MMOrder("sell", 0.0310, 10.0, T0, 0.0)}
    # OKX llena la compra a 0,0300 con 0,00006 $ de comisión
    b.on_order({"clOrdId": "mm1", "instId": X, "side": "buy", "fillSz": "10", "fillPx": "0.03", "fillFee": "-0.00006", "execType": "M",
                "fillTime": str(int(T0 * 1000)), "state": "filled"})
    assert s.account.positions[X] == pytest.approx(10.0)
    assert s.inv[X]["entry_px"] == pytest.approx(0.03) and s.inv[X]["target"] == pytest.approx(0.031)
    assert "sell" not in s.orders[X] and "buy" not in s.orders[X]  # la otra entrada se retira
    b.on_order({"clOrdId": "mm1", "instId": X, "side": "sell", "fillSz": "10", "fillPx": "0.031", "fillFee": "-0.000062", "execType": "M",
                "fillTime": str(int((T0 + 5) * 1000)), "state": "filled"})
    assert not s.account.positions.get(X)
    rt = ledger.round_trips(s.name)
    assert s.counters.get("opens") == 1 and len(rt) == 1
    assert rt[0]["fees"] == pytest.approx(0.000122) and rt[0]["exit_px"] == pytest.approx(0.031)  # las comisiones de OKX


def test_stop_sends_market_reduce_only_and_books_on_fill(tmp_path):
    _, market, s, b = setup(tmp_path)
    b.on_order({"clOrdId": "mm1", "instId": X, "side": "buy", "fillSz": "10", "fillPx": "0.03", "fillFee": "-0.00006", "execType": "M",
                "fillTime": str(int(T0 * 1000)), "state": "filled"})
    q = Quote(X, 0.01, 0.0101, 1.0, 1.0, T0 + 10)  # −66 %: pasa el stop del 40 %
    s._manage_inventory(X, q, 10.0, s.orders.setdefault(X, {}), T0 + 10)
    asyncio.run(b.flush())
    (op, a), = ops(b)
    assert op == "order" and a["ordType"] == "market" and a["reduceOnly"] is True and a["side"] == "sell" and a["sz"] == "10"
    s._manage_inventory(X, q, 10.0, s.orders[X], T0 + 11)  # en camino: no se repite
    asyncio.run(b.flush())
    assert ops(b) == []
    assert s.account.positions[X] == pytest.approx(10.0)  # hasta que OKX confirme
    b.on_order({"clOrdId": "mm1", "instId": X, "side": "sell", "fillSz": "10", "fillPx": "0.01", "fillFee": "-0.00005", "execType": "T",
                "fillTime": str(int((T0 + 11) * 1000)), "state": "filled"})
    assert not s.account.positions.get(X) and X not in s.closing


def test_paper_trades_do_not_fill_the_real_twin(tmp_path):
    from edge_lab.market import Trade
    _, market, s, _ = setup(tmp_path)
    s.orders[X] = {"buy": MMOrder("buy", 0.0300, 10.0, T0, 0.0)}
    market.on_trade(Trade(X, 0.0290, 100.0, "sell", T0 + 1))
    assert not s.account.positions.get(X)


def test_stop_file_cancels_everything(tmp_path):
    _, _, s, b = setup(tmp_path)
    s.orders[X] = {"buy": MMOrder("buy", 0.0300, 10.0, T0, 0.0)}
    asyncio.run(b.sync())
    (_, a), = ops(b)
    b.on_message({"op": "order", "data": [{"clOrdId": a["clOrdId"], "ordId": "1", "sCode": "0"}]})
    (tmp_path / "PARAR").write_text("x")
    asyncio.run(b.sync())
    assert [o for o, _ in ops(b)] == ["cancel-order"]


def test_order_size_capped(tmp_path):
    _, _, s, b = setup(tmp_path)
    b.max_usd = 1.0
    s._lot_usd = lambda inst: 0.5  # lote del papel pequeño: manda el tope
    s.orders[X] = {"buy": MMOrder("buy", 0.03, 1000.0, T0, 0.0)}  # 30 $ pedidos (un fallo: 60 veces el lote)
    asyncio.run(b.sync())
    (_, a), = ops(b)
    assert float(a["sz"]) * 0.03 <= 1.0 + 1e-9


def test_position_mismatch_stops(tmp_path):
    _, _, s, b = setup(tmp_path)

    async def okx_pos():
        return {X: 50.0}
    b.okx_positions = okx_pos
    asyncio.run(b.reconcile(first=True))
    assert b.stopped and "no cuadra" in b.stopped


def test_real_mode_needs_director_approval(tmp_path):
    _, _, s, b = setup(tmp_path)
    b.mode = "real"
    asyncio.run(b.start_checks())
    assert b.stopped and "aprobación" in b.stopped


class FakeHttp:
    def __init__(self, rows):
        self.rows, self.calls = rows, []

    async def get(self, url, params=None, headers=None, timeout=None):
        self.calls.append((params, headers))
        rows = self.rows

        class R:
            def json(self):
                return {"code": "0", "data": rows}
        return R()


def test_demo_translates_to_its_own_xperp(tmp_path):
    _, _, s, b = setup(tmp_path)
    demo_id = "NOT-USD_UM_XPERP-311010"
    b.inst.clear(), b.back.clear(), b.lever_ok.clear()

    async def rest(method, path, params=None, body=None):
        b.rest_calls.append((path, body))
        return [{}]
    b.rest_calls = []
    b.rest = rest
    b.http = FakeHttp([{"instId": "NOT-USD_UM-270129", "ctVal": "1", "lotSz": "1", "minSz": "1", "tickSz": "0.0001", "instIdCode": "5"},
                       {"instId": demo_id, "ctVal": "1", "lotSz": "1", "minSz": "1", "tickSz": "0.0001", "instIdCode": "77"},
                       {"instId": "BTC-USD_UM_XPERP-310328", "ctVal": "0.0001", "lotSz": "1", "minSz": "1", "tickSz": "0.1"}])
    s.orders[X] = {"buy": MMOrder("buy", 0.0300, 10.0, T0, 0.0)}
    asyncio.run(b.sync())
    (_, a), = ops(b)
    assert a["instId"] == demo_id and a["instIdCode"] == 77
    assert b.rest_calls == [("account/set-leverage", {"instId": demo_id, "lever": "1", "mgnMode": "isolated"})]
    assert b.http.calls[0][1] == {"x-simulated-trading": "1"}
    # el llenado llega con el id del modo de prueba y se apunta en la moneda de la estrategia
    b.on_order({"instId": demo_id, "side": "buy", "fillSz": "10", "fillPx": "0.03", "fillFee": "-0.00006", "execType": "M",
                "fillTime": str(int(T0 * 1000)), "state": "filled", "clOrdId": a["clOrdId"]})
    assert s.account.positions[X] == pytest.approx(10.0)


def test_coin_missing_in_demo_is_skipped(tmp_path):
    _, _, s, b = setup(tmp_path)
    b.inst.clear(), b.back.clear()
    b.http = FakeHttp([])
    s.orders[X] = {"buy": MMOrder("buy", 0.0300, 10.0, T0, 0.0)}
    asyncio.run(b.sync())
    assert ops(b) == [] and b.counts.get("sin_contrato") == 1


def test_summary_shows_bridge(tmp_path):
    _, _, s, b = setup(tmp_path)
    out = s.summary(T0)
    assert out["okx"]["modo"] == "demo" and out["okx"]["puestas"] == 0


def test_capital_change_before_any_trade(tmp_path):
    ledger, market, s, _ = setup(tmp_path)  # creada con 10 $
    s2 = MarketMakerV16XPerpReal(ledger, market, SpreadScanner(ledger), 100.0, 0.0002, 0.0005)
    assert s2.account.start_capital == 100.0 and s2.account.cash == 100.0


def test_no_order_without_leverage_1(tmp_path):
    _, _, s, b = setup(tmp_path)
    b.lever_ok.clear()

    async def rest(method, path, params=None, body=None):
        raise RuntimeError("OKX account/set-leverage: no")
    b.rest = rest
    s.orders[X] = {"buy": MMOrder("buy", 0.0300, 10.0, T0, 0.0)}
    asyncio.run(b.sync())
    assert ops(b) == [] and b.counts.get("sin_apalancamiento_1x") == 1


def test_amend_after_partial_sends_total_size(tmp_path):
    _, _, s, b = setup(tmp_path)
    s.account.positions[X] = 10.0  # una orden de cierre de 10
    s.orders[X] = {"sell": MMOrder("sell", 0.0310, 10.0, T0, 0.0)}
    asyncio.run(b.sync())
    (_, a), = ops(b)
    b.on_message({"op": "order", "data": [{"clOrdId": a["clOrdId"], "ordId": "1", "sCode": "0"}]})
    b.live[X]["sell"]["sz"], b.live[X]["sell"]["filled"] = 6.0, 4.0  # OKX ya ha llenado 4
    s.orders[X]["sell"] = MMOrder("sell", 0.0309, 6.0, T0 + 1, 0.0)
    asyncio.run(b.sync())
    (op, a), = ops(b)
    assert op == "amend-order" and a["newSz"] == "10"


def test_market_close_splits_and_reports_rejection(tmp_path):
    _, _, s, b = setup(tmp_path)
    b.inst[X]["max_mkt"] = 4.0
    b.market_close(X, 10 * b.inst[X]["ct"], "stop")
    asyncio.run(b.flush())
    sent = [a for op, a in ops(b) if op == "order"]
    assert [float(a["sz"]) for a in sent] == [4.0, 4.0, 2.0] and all(a["reduceOnly"] for a in sent)
    b.on_message({"op": "order", "data": [{"clOrdId": sent[0]["clOrdId"], "sCode": "51202", "sMsg": "too big"}]})
    assert b.counts.get("rechazo_cierre.51202") == 1 and "stop" in b.last_error[1]


class FakeResp:
    def __init__(self, data):
        self._d = data

    def json(self):
        return self._d


class FakeHTTP:
    def __init__(self, by_state):
        self.by_state = by_state

    async def get(self, url, params=None, headers=None, timeout=None):
        return FakeResp({"code": "0", "data": self.by_state.get((params or {}).get("state"), [])})


def test_maintenance_pauses_orders_but_not_closes(tmp_path):
    _, _, s, b = setup(tmp_path)
    now = T0
    soon = [{"serviceType": "5", "env": "2", "begin": str(int((now + 300) * 1000)), "end": str(int((now + 1200) * 1000)),
             "title": "Trading service upgrade", "state": "scheduled"}]
    b.http = FakeHTTP({"scheduled": soon})
    asyncio.run(b.maintenance(now))
    assert b.maint and "Trading service" in b.maint
    s.orders[X] = {"buy": MMOrder("buy", 0.0300, 10.0, T0, 0.0)}
    asyncio.run(b.sync())
    assert not ops(b)  # sin órdenes nuevas
    b.market_close(X, 5.0, "stop")
    asyncio.run(b.flush())
    assert [op for op, _ in ops(b)] == ["order"]  # el cierre a mercado sí sale
    b.http = FakeHTTP({"scheduled": [dict(soon[0], env="1")]})  # uno del dinero real no afecta a la cuenta de prueba
    asyncio.run(b.maintenance(now))
    assert b.maint is None


def test_entry_needs_free_usdc(tmp_path):
    _, _, s, b = setup(tmp_path)
    b.usdc = {"eq": 5.0, "avail": 0.2}
    s.orders[X] = {"buy": MMOrder("buy", 0.0300, 10.0, T0, 0.0)}  # 0,30 $ de entrada
    asyncio.run(b.sync())
    assert not ops(b) and b.counts.get("sin_saldo")
    b.usdc["avail"] = 5.0
    asyncio.run(b.sync())
    assert [op for op, _ in ops(b)] == ["order"]


def test_fills_of_foreign_orders_are_ignored(tmp_path):
    _, _, s, b = setup(tmp_path)
    b.on_order({"clOrdId": "enp17991", "instId": X, "side": "buy", "fillSz": "10", "fillPx": "0.03", "fillFee": "-0.00006",
                "execType": "M", "fillTime": str(int(T0 * 1000)), "state": "filled"})  # un ensayo en la misma cuenta
    b.on_order({"clOrdId": "", "instId": X, "side": "buy", "fillSz": "5", "fillPx": "0.03", "fillFee": "0",
                "execType": "T", "fillTime": str(int(T0 * 1000)), "state": "filled"})  # una orden puesta a mano
    assert not s.account.positions.get(X) and b.counts.get("llenados_ajenos") == 2


def test_one_off_cleanup_resets_the_ledger(tmp_path):
    ledger, market, s, b = setup(tmp_path)
    b.on_order({"clOrdId": "mm1", "instId": X, "side": "buy", "fillSz": "10", "fillPx": "0.03", "fillFee": "-0.00006",
                "execType": "M", "fillTime": str(int(T0 * 1000)), "state": "filled"})
    s._save() if hasattr(s, "_save") else ledger.save_account(s.account)
    ledger.kv_set(f"{s.name}.limpiezas", [])
    s2 = MarketMakerV16XPerpReal(ledger, market, SpreadScanner(ledger), 10.0, 0.0002, 0.0005)
    assert not s2.account.positions.get(X) and s2.account.cash == 10.0 and not s2.inv
    assert not ledger.conn.execute("SELECT 1 FROM fills WHERE strategy=?", (s2.name,)).fetchone()
    s3 = MarketMakerV16XPerpReal(ledger, market, SpreadScanner(ledger), 10.0, 0.0002, 0.0005)  # una sola vez
    assert ledger.kv_get(f"{s3.name}.limpiezas") == ["2026-12-30-ensayos"]


def test_order_cap_follows_the_paper_lot(tmp_path):
    _, _, s, b = setup(tmp_path)
    b.max_usd = 35.0
    s._lot_usd = lambda inst: 50.0  # el papel ha crecido: su lote es de 50 $
    assert b.cap_usd(X) == 60.0
    s._lot_usd = lambda inst: 10.0
    assert b.cap_usd(X) == 35.0


def test_positions_of_the_other_bot_are_ignored(tmp_path):
    """31-12, 19:49: la v16 de prueba se paró por la posición del ensayo de cazar mechas en la misma cuenta."""
    _, _, s, b = setup(tmp_path)

    async def rest(method, path, params=None, body=None):
        return [{"instId": X, "pos": "210"}]
    b.rest = rest
    b.others = lambda: {X}
    asyncio.run(b.reconcile())
    asyncio.run(b.reconcile())
    assert b.stopped is None
    s.orders[X] = {"buy": MMOrder("buy", 0.0300, 10.0, T0, 0.0)}
    asyncio.run(b.sync())
    assert ops(b) == [] and b.counts.get("ocupada")
    b.others = lambda: set()
    asyncio.run(b.reconcile())
    asyncio.run(b.reconcile())
    assert b.stopped and "no cuadra" in b.stopped


def test_restricted_contract_is_not_asked_again(tmp_path):
    """31-12: 916 órdenes rechazadas en 3 min con 51155 («normativa local») en la cuenta de prueba."""
    _, _, s, b = setup(tmp_path)
    s.orders[X] = {"buy": MMOrder("buy", 0.0300, 10.0, T0, 0.0)}
    asyncio.run(b.sync())
    (_, a), = ops(b)
    b.on_message({"op": "order", "data": [{"clOrdId": a["clOrdId"], "sCode": "51155", "sMsg": "local compliance"}]})
    for _ in range(3):
        asyncio.run(b.sync())
    assert ops(b) == [] and X in b.blocked and X in b.summary()["bloqueadas"]
    # 1-1-2027: se guarda por moneda y sobrevive a un reinicio
    from edge_lab.mm_real import _RESTRICTED, coin_of, restricted_coins
    coin = coin_of(b.inst[X]["id"]) if X in b.inst else coin_of(X)
    assert coin in b.summary()["monedas_restringidas"]
    _RESTRICTED.clear()
    assert coin in restricted_coins(b.data_dir, b.mode)


def test_xperp_scanner_skips_restricted_coins(tmp_path):
    from edge_lab.ledger import Ledger
    from edge_lab.strategies.market_maker_v2 import XPerpScanner
    sc = XPerpScanner(Ledger(tmp_path / "l.sqlite"))
    sc.specs = {f"{c}-USD_UM_XPERP-310829": {"ct": 1.0, "tick": 0.001} for c in ("TRIA", "MINA")}
    sc.specs_ts = 1e12
    sc.excluded = {"TRIA": "51155"}
    seen = []
    sc.evaluate = lambda rows, now: seen.extend(r["inst"] for r in rows) or []

    class R:
        async def get(self, path, params):
            return [{"instId": i, "bidPx": "1", "askPx": "1.01", "volCcy24h": "1e7", "last": "1"} for i in sc.specs]
    asyncio.run(sc.scan(R(), 1e12))
    assert seen == ["MINA-USD_UM_XPERP-310829"]


def test_leverage_failure_waits_before_retrying(tmp_path):
    _, _, s, b = setup(tmp_path)
    b.lever_ok.clear()
    calls = []

    async def rest(method, path, params=None, body=None):
        calls.append(path)
        raise RuntimeError("Too Many Requests")
    b.rest = rest
    sp = b.inst[X]
    for _ in range(5):
        assert asyncio.run(b.ensure_lever_1(X, sp)) is False
    assert calls == ["account/set-leverage"]


def test_share_cap_blocks_entries_beyond_its_part_of_the_account(tmp_path):
    """1-1-2027: dos bots en la misma cuenta; cada uno usa como mucho su parte del USDC (aquí 50 % de 100 $)."""
    _, _, s, b = setup(tmp_path)
    b.share = 0.5
    b.usdc = {"eq": 100.0, "avail": 100.0}
    b.pos_usd = {"otra": 45.0}  # ya tiene 45 $ en una posición
    s.orders[X] = {"buy": MMOrder("buy", 0.0300, 300.0, T0, 0.0)}  # ~9 $: 45 + 9 > 50
    b.max_usd = 1000.0
    asyncio.run(b.sync())
    assert ops(b) == [] and b.counts.get("sin_cupo") == 1
    b.pos_usd = {}
    asyncio.run(b.sync())
    assert [op for op, _ in ops(b)] == ["order"]


def test_loss_limit_only_closes_then_stops(tmp_path):
    _, _, s, b = setup(tmp_path)  # capital 10 $
    b.max_loss_usd = 2.0
    s.account.positions[X] = 100.0
    s.account.cash = s.account.start_capital - 100.0 * 0.0300  # compró 100 a 0,03 (3 $)
    b.marks[X] = 0.0290  # pierde 0,10 $: sigue normal
    b.check_loss()
    assert b.winding is None
    b.marks[X] = 0.0005  # pierde 2,95 $: deja de abrir
    b.check_loss()
    assert b.winding and not b.stopped
    s.orders[X] = {"buy": MMOrder("buy", 0.0290, 10.0, T0, 0.0), "sell": MMOrder("sell", 0.0310, 100.0, T0, 0.0)}
    assert set(b.desired().get(X, {})) == {"sell"}  # solo la orden que cierra
    s.account.positions.clear()
    b.check_loss()
    assert b.stopped and "ya sin posiciones" in b.stopped


def test_journal_writes_sent_orders_and_fills(tmp_path):
    _, _, s, b = setup(tmp_path)
    s.orders[X] = {"buy": MMOrder("buy", 0.0300, 10.0, T0, 0.0)}
    asyncio.run(b.sync())
    b.ws = None
    b._j("saldo", eq=100.0, avail=100.0)
    files = list(b.journal_dir.glob("*.jsonl"))
    assert files
    kinds = [json.loads(l)["k"] for l in files[0].read_text().splitlines()]
    assert "saldo" in kinds and "manda" in kinds


def test_start_mode_sets_aside_demo_records_when_going_real(tmp_path):
    from edge_lab.mm_real import start_mode
    ledger = Ledger(tmp_path / "l.sqlite")
    name = "market_maker_v16_xp_real"
    start_mode(ledger, name, "demo", 100.0)
    acc = ledger.account(name, 100.0)
    acc.positions["xp:DOGE"] = 5.0
    ledger.save_account(acc)
    ledger.conn.execute("INSERT INTO fills (ts, strategy, inst, side, qty) VALUES (1, ?, 'x', 'buy', 1)", (name,))
    ledger.kv_set(f"{name}.algo", 1)
    start_mode(ledger, name, "demo", 100.0)  # mismo modo: no toca nada
    assert ledger.conn.execute("SELECT COUNT(*) FROM fills WHERE strategy=?", (name,)).fetchone()[0] == 1
    start_mode(ledger, name, "real", 50.0)
    assert ledger.conn.execute("SELECT COUNT(*) FROM fills WHERE strategy=?", (name,)).fetchone()[0] == 0
    assert ledger.conn.execute("SELECT COUNT(*) FROM fills WHERE strategy=?", (f"{name}__demo",)).fetchone()[0] == 1
    assert ledger.kv_get(f"{name}.algo") is None
    fresh = ledger.account(name, 50.0)
    assert fresh.start_capital == 50.0 and not fresh.positions


def test_share_cap_counts_a_fresh_fill_before_reconcile(tmp_path):
    _, _, s, b = setup(tmp_path)
    b.share, b.max_usd = 0.5, 1000.0
    b.usdc = {"eq": 100.0, "avail": 100.0}
    s.account.positions["otra"] = 1500.0  # recién llenada a 0,03: 45 $, y el cuadre aún no ha traído su valor
    b.marks["otra"] = 0.03
    s.orders[X] = {"buy": MMOrder("buy", 0.0300, 300.0, T0, 0.0)}  # 9 $ más: 54 > 50
    asyncio.run(b.sync())
    assert ops(b) == [] and b.counts.get("sin_cupo") == 1


def test_amend_that_grows_an_entry_beyond_the_cap_cancels_it(tmp_path):
    _, _, s, b = setup(tmp_path)
    b.share, b.max_usd = 0.5, 1000.0
    b.usdc = {"eq": 100.0, "avail": 100.0}
    s.orders[X] = {"buy": MMOrder("buy", 0.0300, 1000.0, T0, 0.0)}  # 30 $
    asyncio.run(b.sync())
    (_, a), = ops(b)
    b.on_message({"op": "order", "data": [{"clOrdId": a["clOrdId"], "ordId": "1", "sCode": "0"}]})
    s.orders[X] = {"buy": MMOrder("buy", 0.0300, 2000.0, T0, 0.0)}  # crece a 60 $: no cabe en 50
    asyncio.run(b.sync())
    assert [op for op, _ in ops(b)] == ["cancel-order"] and b.counts.get("sin_cupo") == 1


def test_loss_stop_survives_a_restart(tmp_path):
    ledger, _, s, b = setup(tmp_path)
    b.max_loss_usd = 2.0
    s.account.positions[X] = 100.0
    s.account.cash = s.account.start_capital - 3.0
    b.marks[X] = 0.0005
    b.check_loss()
    assert b.winding
    b2 = OkxMMBridge(s, "demo", "k", "s", "p", tmp_path, max_loss_usd=2.0)

    async def no_rest(*a, **kw):
        return []
    b2.rest = no_rest
    asyncio.run(b2.start_checks())
    assert b2.winding and "antes de reiniciar" in b2.winding


def test_cancel_own_only_cancels_its_tagged_orders(tmp_path):
    _, _, s, b = setup(tmp_path)
    calls = []

    async def rest(method, path, params=None, body=None):
        calls.append((method, path, body))
        if path == "trade/orders-pending":
            return [{"instId": "A", "ordId": "1", "clOrdId": b.prefix + "x1"}, {"instId": "B", "ordId": "2", "clOrdId": "otro"}]
        return []
    b.rest = rest
    assert asyncio.run(b.cancel_own("al apagarse")) == 1
    assert [c[2] for c in calls if c[1] == "trade/cancel-order"] == [{"instId": "A", "ordId": "1"}]


def test_no_balance_rejection_stops_asking_until_balance_is_read(tmp_path):
    """1-1-2027, real: con el saldo viejo la micro pidió 937 órdenes en un minuto que OKX rechazó por falta de saldo."""
    _, _, s, b = setup(tmp_path)
    b.usdc = {"eq": 105.0, "avail": 105.0}  # leído antes de que el otro bot apartara su parte
    s.orders[X] = {"buy": MMOrder("buy", 0.0300, 10.0, T0, 0.0)}
    asyncio.run(b.sync())
    (_, a), = ops(b)
    b.on_message({"op": "order", "data": [{"clOrdId": a["clOrdId"], "sCode": "51008", "sMsg": "Insufficient USDC"}]})
    assert b.usdc["avail"] == 0.0 and b.balance_due < float("inf")
    for _ in range(5):
        asyncio.run(b.sync())
    assert ops(b) == [] and b.counts.get("sin_saldo", 0) >= 1  # no vuelve a pedir hasta leer el saldo
    b.usdc = {"eq": 105.0, "avail": 60.0}  # saldo leído otra vez
    asyncio.run(b.sync())
    assert [o for o, _ in ops(b)] == ["order"]


# --- stop de respaldo en OKX (usuario, 1-1-2027) ---------------------------------------------------------------------------
def _long_10(b):
    b.on_order({"clOrdId": "mm1", "instId": X, "side": "buy", "fillSz": "10", "fillPx": "0.03", "fillFee": "-0.00006",
                "execType": "M", "fillTime": str(int(T0 * 1000)), "state": "filled"})


def _fake_rest(b, pending=(), history=(), fills=()):
    calls = []

    async def rest(method, path, params=None, body=None):
        calls.append((path, params, body))
        if path == "trade/order-algo":
            return [{"algoId": "A1", "sCode": "0"}]
        if path == "trade/orders-algo-pending":
            return list(pending)
        if path == "trade/orders-algo-history":
            return list(history)
        if path == "trade/fills":
            return [f for f in fills if f["ordId"] == params["ordId"]]
        return [{}]
    b.rest = rest
    return calls


def test_backup_stop_is_placed_moved_and_removed(tmp_path):
    _, _, s, b = setup(tmp_path)
    calls = _fake_rest(b)
    _long_10(b)
    asyncio.run(b.backup_sync())
    (path, _, body), = calls
    # largo a 0,03 con el stop del bot al 40 %: el de respaldo al 45 %, a mercado, por precio de marca, toda la posición
    assert path == "trade/order-algo"
    assert body["side"] == "sell" and body["ordType"] == "conditional" and body["closeFraction"] == "1"
    assert body["reduceOnly"] is True and body["cxlOnClosePos"] is True and body["tdMode"] == "isolated"
    assert body["slTriggerPx"] == "0.0165" and body["slOrdPx"] == "-1" and body["slTriggerPxType"] == "mark"
    assert body["algoClOrdId"].startswith("mmsl") and len(body["algoClOrdId"]) <= 32 and "sz" not in body
    calls.clear()
    asyncio.run(b.backup_sync())  # nada cambia: no se pide nada
    assert calls == []
    s.inv[X]["entry_px"] = 0.032  # la entrada se movió (se sumó a la posición)
    asyncio.run(b.backup_sync())
    (path, _, body), = calls
    assert path == "trade/amend-algos" and body["algoId"] == "A1" and body["newSlTriggerPx"] == "0.0176"
    calls.clear()
    s.account.positions[X] = 0.0
    s.inv.pop(X)
    asyncio.run(b.backup_sync())
    (path, _, body), = calls
    assert path == "trade/cancel-algos" and body == [{"instId": X, "algoId": "A1"}] and not b.backup


def test_backup_stop_for_short_is_above(tmp_path):
    _, _, s, b = setup(tmp_path)
    calls = _fake_rest(b)
    b.on_order({"clOrdId": "mm1", "instId": X, "side": "sell", "fillSz": "10", "fillPx": "0.03", "fillFee": "-0.00006",
                "execType": "M", "fillTime": str(int(T0 * 1000)), "state": "filled"})
    asyncio.run(b.backup_sync())
    (_, _, body), = calls
    assert body["side"] == "buy" and body["slTriggerPx"] == "0.0435"


def test_backup_stop_fill_closes_like_a_market_close(tmp_path):
    ledger, _, s, b = setup(tmp_path)
    _fake_rest(b)
    sent = []
    b.notify = sent.append
    _long_10(b)
    asyncio.run(b.backup_sync())
    cl = b.backup[X]["algoClOrdId"]
    # OKX dispara el stop: la orden a mercado llega por el canal de órdenes con el algoClOrdId nuestro y sin clOrdId
    for part in ("4", "6"):
        b.on_order({"clOrdId": "", "algoClOrdId": cl, "algoId": "A1", "instId": X, "side": "sell", "fillSz": part,
                    "fillPx": "0.0164", "fillFee": "-0.00005", "execType": "T", "fillTime": str(int((T0 + 60) * 1000)),
                    "state": "partially_filled" if part == "4" else "filled", "ordType": "market"})
    assert s.account.positions.get(X, 0.0) == 0.0 and X not in s.closing and not b.backup
    assert len(sent) == 1 and "stop de respaldo" in sent[0]  # un solo aviso por los dos trozos
    assert b.counts.get("llenados_ajenos") is None and b.counts["stop_respaldo.saltados"] == 1
    fills = ledger.conn.execute("SELECT note FROM fills WHERE strategy=?", (s.name,)).fetchall()
    assert [f["note"] for f in fills][-2:] == ["stop_respaldo", "stop_respaldo"]


def test_backup_recover_adopts_pending_and_applies_fills_once(tmp_path):
    _, _, s, b = setup(tmp_path)
    _long_10(b)
    t = int((T0 + 120) * 1000)
    _fake_rest(b, pending=[{"instId": X, "algoId": "A9", "algoClOrdId": "mmslviejo", "side": "sell", "slTriggerPx": "0.0165"},
                           {"instId": X, "algoId": "Z", "algoClOrdId": "", "side": "sell", "slTriggerPx": "0.02"}])  # uno a mano
    asyncio.run(b.backup_recover())  # el bot se reinicia con su stop puesto: lo recoge, no pone otro
    assert b.backup[X] == {"algoId": "A9", "algoClOrdId": "mmslviejo", "side": "sell", "px": pytest.approx(0.0165)}
    b.backup.clear()
    calls = _fake_rest(
        b, history=[{"instId": X, "algoClOrdId": "mmslsalto", "ordIdList": ["o7"], "triggerTime": str(t), "uTime": str(t)}],
        fills=[{"instId": X, "ordId": "o7", "side": "sell", "fillSz": "10", "fillPx": "0.0164", "fee": "-0.0001",
                "execType": "T", "ts": str(t)}])
    asyncio.run(b.backup_recover())
    assert s.account.positions.get(X, 0.0) == 0.0  # el cierre con el bot apagado, apuntado antes del cuadre
    _long_10(b)  # una posición nueva después
    asyncio.run(b.backup_recover())
    assert s.account.positions[X] == pytest.approx(10.0)  # el mismo cierre no se apunta dos veces
    assert ("trade/orders-algo-history", {"ordType": "conditional", "state": "effective", "instType": "FUTURES"}, None) in calls


def test_backup_recover_ignores_stop_from_a_previous_position(tmp_path):
    _, _, s, b = setup(tmp_path)
    _long_10(b)
    t = int((T0 - 3600) * 1000)  # saltó antes de que se abriera la posición de ahora
    _fake_rest(b, history=[{"instId": X, "algoClOrdId": "mmslantiguo", "ordIdList": ["o1"], "triggerTime": str(t)}],
               fills=[{"instId": X, "ordId": "o1", "side": "sell", "fillSz": "10", "fillPx": "0.02", "fee": "0",
                       "execType": "T", "ts": str(t)}])
    asyncio.run(b.backup_recover())
    assert s.account.positions[X] == pytest.approx(10.0)


def test_backup_stop_rejection_waits(tmp_path):
    _, _, s, b = setup(tmp_path)
    n = []

    async def rest(method, path, params=None, body=None):
        n.append(path)
        raise RuntimeError("OKX trade/order-algo: 51277 ya hay un TP/SL de toda la posición")
    b.rest = rest
    _long_10(b)
    asyncio.run(b.backup_sync())
    asyncio.run(b.backup_sync())
    assert n == ["trade/order-algo"] and b.counts["stop_respaldo.rechazo"] == 1 and "stop de respaldo" in b.last_error[1]
