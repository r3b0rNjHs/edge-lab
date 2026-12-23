"""Familia «sucesos» como datos: validación, variantes (entrada, stop, plazo, cobertura, funding) y torneo."""
import time

from edge_lab.events import BTC, DAY, EventVariant, unlock_events, validate_params
from edge_lab.genome import admit, build_strategy, name_of, validate
from edge_lab.ledger import Ledger
from edge_lab.tournament import judge_event

T = 1_798_761_600
I = "AAA-USDT-SWAP"
UNLOCK = {"fuente": "desbloqueo", "lado": "corto", "umbral": 0.01, "grupo": "todos", "entrada_h": -168,
          "plazo_h": 216, "cubrir_btc": True, "stop": 0.2, "max_abiertas": 5}


def variant(tmp_path, params):
    v = EventVariant("suceso_s001", "t", "s", params, Ledger(tmp_path / "l.sqlite"), 100.0, 0.0005)
    v.st["born"] = T - 30 * DAY
    return v


def test_validate_params():
    assert validate_params(UNLOCK) == []
    assert any("contra" in e for e in validate_params({**UNLOCK, "lado": "contra"}))
    assert any("antes del suceso" in e for e in validate_params(
        {"fuente": "listado", "lado": "corto", "entrada_h": -1, "plazo_h": 4}))
    assert any("fuera de rango" in e for e in validate_params({**UNLOCK, "plazo_h": 5000}))
    assert any("no permitido" in e for e in validate_params({**UNLOCK, "codigo": "rm -rf"}))
    assert any("falta umbral" in e for e in validate_params(
        {"fuente": "funding", "lado": "contra", "entrada_h": 0, "plazo_h": 72}))


def test_genome_admits_event_variant_and_builds_it(tmp_path):
    v = {"id": "s001", "familia": "sucesos", "fecha": "2026-12-17", "idea": "x", "regla": "y", "params": UNLOCK}
    assert validate(v) == [] and validate({**v, "id": "g001"}) != []
    known, msgs = admit({}, [v], "2026-12-17")
    assert "s001" in known and known["s001"]["base"] is None and name_of("s001") == "suceso_s001"
    s = build_strategy(known["s001"], Ledger(tmp_path / "l.sqlite"), None, None, 100.0, 0.0002, 0.0005)
    assert isinstance(s, EventVariant) and s.source == "desbloqueo"


def test_unlock_short_hedged_enters_before_and_exits_at_term(tmp_path):
    s = variant(tmp_path, UNLOCK)
    ev = {"key": f"desbloqueo|AAA|{T}", "kind": "desbloqueo", "sym": "AAA", "t": T,
          "size": {"todos": 0.02, "insiders": 0.0, "otros": 0.02}}
    px = {I: 1.0, BTC: 100.0}
    s.process([ev], px, {}, T - 8 * DAY)
    assert s.st["open"] == {}
    s.process([ev], px, {}, T - 7 * DAY + 600)
    pos = s.st["open"][ev["key"]]
    assert pos["side"] == -1 and pos["btc_qty"] == 0.1
    s.process([ev], px, {I: (int(T - 6 * DAY), 0.001, 8.0), BTC: (int(T - 6 * DAY), 0.0, 8.0)}, T - 6 * DAY + 60)
    assert abs(pos["funding"] - 0.01) < 1e-9  # el corto cobra
    s.process([ev], {I: 0.9, BTC: 110.0}, {}, T + 2 * DAY + 700)
    trip = s.ledger.round_trips("suceso_s001")[0]
    assert abs(trip["gross_ret"] - 0.2) < 1e-9  # corto: la moneda cae un 10 %; largo en BTC: sube un 10 %
    assert abs(s.account.cash - (100 + trip["net_ret"] * 10)) < 0.01


def test_stop_and_filters(tmp_path):
    s = variant(tmp_path, {**UNLOCK, "grupo": "insiders", "cubrir_btc": False})
    ev = {"key": f"desbloqueo|AAA|{T}", "kind": "desbloqueo", "sym": "AAA", "t": T,
          "size": {"todos": 0.02, "insiders": 0.005, "otros": 0.015}}
    s.process([ev], {I: 1.0, BTC: 100.0}, {}, T - 7 * DAY + 60)
    assert s.st["open"] == {}  # los insiders no llegan al umbral
    s2 = variant(tmp_path / "b", {**UNLOCK, "cubrir_btc": False}) if (tmp_path / "b").mkdir() is None else None
    s2.process([ev], {I: 1.0, BTC: 100.0}, {}, T - 7 * DAY + 60)
    s2.process([ev], {I: 1.25, BTC: 100.0}, {}, T - 6 * DAY)
    trip = s2.ledger.round_trips("suceso_s001")[0]
    assert "stop" in trip["note"] and abs(trip["gross_ret"] + 0.25) < 1e-9


def test_funding_contra_and_late_listing(tmp_path):
    s = variant(tmp_path, {"fuente": "funding", "lado": "contra", "umbral": 0.002, "entrada_h": 0, "plazo_h": 72})
    s.process([{"key": "funding|AAA|1", "kind": "funding", "sym": "AAA", "t": T, "rate8": -0.003}],
              {I: 1.0}, {}, T + 60)
    assert list(s.st["open"].values())[0]["side"] == 1
    li = variant(tmp_path / "c", {"fuente": "listado", "lado": "corto", "entrada_h": 0, "plazo_h": 4}) \
        if (tmp_path / "c").mkdir() is None else None
    li.process([{"key": "listado|AAA|1", "kind": "listado", "sym": "AAA", "t": T, "tipo": "contado"}],
               {I: 1.0}, {}, T + 400)
    assert li.st["open"] == {} and li.st["missed"] == 1


def test_unlock_events_groups():
    d = {"gecko_id": "aaa", "supplyMetrics": {"maxSupply": 1000}, "categories": {"insiders": ["Team"]},
         "metadata": {"events": [
             {"unlockType": "cliff", "timestamp": T - 300 * DAY, "noOfTokens": [100]},
             {"unlockType": "cliff", "timestamp": T + 5 * DAY, "noOfTokens": [20],
              "description": "A cliff of {tokens[0]} tokens was unlocked from Team on {timestamp}",
              "category": "Uncategorized"},
             {"unlockType": "cliff", "timestamp": T + 5 * DAY + 9, "noOfTokens": [10], "category": "farming"}]}}
    ev = unlock_events(d, {"aaa": "AAA"}, {}, {I}, T)
    assert len(ev) == 1 and ev[0]["size"] == {"todos": 0.03, "insiders": 0.02, "otros": 0.01}


def test_tournament_event_rules(tmp_path):
    led = Ledger(tmp_path / "l.sqlite")
    day0 = "2026-12-01"
    v = {"id": "s001", "familia": "sucesos", "admitted_day": day0, "base": None}
    start = time.mktime(time.strptime(day0, "%Y-%m-%d")) - time.timezone
    st, why, _ = judge_event(led, v, False, 1, start + 3 * DAY)
    assert st == "viva" and "midiendo" in why
    for i in range(40):
        t = start + i * DAY // 2
        led.record_round_trip(strategy="suceso_s001", inst=I, day=time.strftime("%Y-%m-%d", time.gmtime(t)),
                              status="closed", entry_ts=t, exit_ts=t + 3600, entry_px=1, exit_px=1, qty=1,
                              gross_ret=0.03, net_ret=0.02 + 0.001 * (i % 3), fees=0, ideal_ret=0.03, note="")
    st, why, _ = judge_event(led, v, False, 1, start + 21 * DAY)
    assert st == "ganadora", why
    assert judge_event(led, v, True, 1, start + 21 * DAY)[0] == "retirada"


def test_limit_entry_and_exit(tmp_path):
    p = {"fuente": "desbloqueo", "lado": "corto", "umbral": 0.01, "entrada_h": -168, "plazo_h": 24,
         "orden": "limite", "espera_limite_h": 2}
    assert validate_params(p) == []
    s = variant(tmp_path, p)
    ev = {"key": f"desbloqueo|AAA|{T}", "kind": "desbloqueo", "sym": "AAA", "t": T,
          "size": {"todos": 0.02, "insiders": 0.0, "otros": 0.02}}
    e0 = T - 7 * DAY + 60
    s.process([ev], {I: 1.0}, {}, e0)
    assert s.st["open"] == {} and ev["key"] in s.st["pending"]
    s.process([ev], {I: 1.0003}, {}, e0 + 60)  # toca el precio pero no lo atraviesa: no cuenta
    assert s.st["open"] == {}
    s.process([ev], {I: 1.001}, {}, e0 + 120)  # lo atraviesa: venta límite a 1,0 con comisión maker
    pos = s.st["open"][ev["key"]]
    assert pos["px"] == 1.0 and pos["in_cost"] == 0.0002
    s.process([ev], {I: 0.95}, {}, e0 + 120 + 24 * 3600)  # plazo: pone la compra límite a 0,95
    assert ev["key"] in s.st["open"]
    s.process([ev], {I: 0.94}, {}, e0 + 180 + 24 * 3600)
    trip = s.ledger.round_trips("suceso_s001")[0]
    assert abs(trip["gross_ret"] - 0.05) < 1e-9 and abs(trip["fees"] - 0.004) < 1e-9


def test_limit_entry_expires(tmp_path):
    p = {"fuente": "listado", "lado": "corto", "entrada_h": 0, "plazo_h": 4, "orden": "limite",
         "espera_limite_h": 0.5}
    s = variant(tmp_path, p)
    ev = {"key": "listado|AAA|1", "kind": "listado", "sym": "AAA", "t": T, "tipo": "contado"}
    s.process([ev], {I: 1.0}, {}, T + 60)
    s.process([ev], {I: 0.9}, {}, T + 1900)  # se va en contra y caduca sin ejecutarse
    assert s.st["open"] == {} and s.st["pending"] == {} and s.st["missed"] == 1


def test_volatility_sizing_and_daily_loss(tmp_path):
    p = {**UNLOCK, "cubrir_btc": False, "stop": None, "tamano": "volatilidad", "perdida_dia_max": 0.01}
    assert validate_params(p) == []
    s = variant(tmp_path, p)
    evs = [{"key": f"desbloqueo|{c}|{T}", "kind": "desbloqueo", "sym": c, "t": T,
            "size": {"todos": 0.02, "insiders": 0.0, "otros": 0.02}} for c in ("AAA", "BBB", "CCC")]
    now = T - 7 * DAY + 60
    assert s.due(evs, now) == {"AAA-USDT-SWAP", "BBB-USDT-SWAP", "CCC-USDT-SWAP"}
    vols = {"AAA-USDT-SWAP": (0, 0.08), "BBB-USDT-SWAP": (0, 0.01)}  # CCC sin dato: no entra
    px = {"AAA-USDT-SWAP": 1.0, "BBB-USDT-SWAP": 1.0, "CCC-USDT-SWAP": 1.0}
    s.process(evs[:1], px, {}, now, vols)
    assert abs(s.st["open"][evs[0]["key"]]["qty"] - 5.0) < 1e-9  # 10 $ × 4 % / 8 % = 5 $
    s.process(evs[2:], px, {}, now, vols)
    assert evs[2]["key"] not in s.st["open"]
    s.process(evs[1:2], {**px, "AAA-USDT-SWAP": 1.5}, {}, now + 60, vols)  # el corto en AAA pierde 2,5 $ ese día
    assert evs[1]["key"] not in s.st["open"]  # límite de pérdida diaria: ya no abre


def test_coinbase_source_variant(tmp_path):
    p = {"fuente": "coinbase", "lado": "largo", "entrada_h": 0, "plazo_h": 1}
    assert validate_params(p) == []
    s = variant(tmp_path, p)
    s.process([{"key": "coinbase|AAA|1", "kind": "coinbase", "sym": "AAA", "t": T}], {I: 1.0}, {}, T + 30)
    assert list(s.st["open"].values())[0]["side"] == 1


def test_parse_bybit_titles():
    from edge_lab.events import parse_bybit
    assert parse_bybit("New Listing: FOOUSDT Perpetual Contract, with up to 25x leverage") == ("perpetuo", ["FOO"])
    assert parse_bybit("New Spot Listing: BAR/USDT") == ("contado", ["BAR"])
    assert parse_bybit("Baz Token (BAZ) is now available on Bybit Spot!") == ("contado", ["BAZ"])
    assert parse_bybit("Bybit Will Delist XYZUSDT Perpetual Contract")[0] is None
    assert parse_bybit("Maintenance notice") == (None, [])
    # títulos reales del 17-12-2026
    assert parse_bybit("New listing: Listing of IVVUSDT on Bybit TradFi Perpetual on Dec 17, 2026, 11:00AM UTC")[0] is None
    assert parse_bybit("New listing: XPDUSDT TradFi Perpetual Contract, with up to 100x leverage")[0] is None
    assert parse_bybit("Bybit to List Global Dollar (USDG) on Spot")[0] is None
    assert parse_bybit("Bybit to List Foo Network (FOO) on Spot") == ("contado", ["FOO"])
    assert parse_bybit("Bybit to convert PREDICTUSDT Pre-Market Perpetual Contract to Standard Perpetual Contract")[0] is None
    assert parse_bybit("4 New Assets Available on Margin Trading, Crypto Loans, BNPL, Institutional Loan")[0] is None


def test_bybit_source_first_read_only_records(tmp_path):
    import asyncio

    from edge_lab.events import EventHub

    class R:
        def __init__(self, d):
            self.d = d

        def json(self):
            return self.d

    items = [{"title": "New Listing: OLDUSDT Perpetual Contract", "publishTime": 1_000}]

    class Http:
        async def get(self, url, **kw):
            if "okx" in url:
                return R({"data": []})
            return R({"retCode": 0, "result": {"list": list(items)}})

    hub = EventHub(Ledger(tmp_path / "l.sqlite"), Http())
    assert asyncio.run(hub.step(T, {"bybit"}, set())) == []
    items.insert(0, {"title": "New Listing: NEWUSDT Perpetual Contract", "publishTime": T * 1000})
    ev = asyncio.run(hub.step(T + 60, {"bybit"}, set()))
    assert [(e["kind"], e["sym"], e["tipo"]) for e in ev] == [("bybit", "NEW", "perpetuo")]
    p = {"fuente": "bybit", "lado": "largo", "tipo_listado": "perpetuo", "entrada_h": 0, "plazo_h": 4}
    assert validate_params(p) == []
    s = variant(tmp_path, p)
    s.process(ev, {"NEW-USDT-SWAP": 1.0}, {}, T + 60)
    assert len(s.st["open"]) == 1


def test_hyperliquid_exchange_prices_fees_and_hourly_funding(tmp_path):
    import asyncio

    from edge_lab.events import HL_TAKER, EventHub

    class R:
        def __init__(self, d):
            self.d = d

        def json(self):
            return self.d

        def raise_for_status(self):
            pass

    meta = {"universe": [{"name": "AAA"}, {"name": "BTC"}, {"name": "kPEPE"}]}
    ctxs = [{"markPx": "2.0", "midPx": "2.0", "funding": "0.0001"},
            {"markPx": "100000", "midPx": "100000", "funding": "0.00001"},
            {"markPx": "0.01", "midPx": "0.01", "funding": "0.0002"}]

    class Http:
        async def get(self, url, **kw):
            return R({"data": []})

        async def post(self, url, json=None, **kw):
            return R([meta, ctxs])

    hub = EventHub(Ledger(tmp_path / "h.sqlite"), Http())
    asyncio.run(hub.step(T, set(), {"HL:AAA"}, hl=True))
    assert hub.prices["HL:AAA"] == 2.0 and abs(hub.prices["HL:PEPE"] - 0.00001) < 1e-15
    assert hub.funding["HL:AAA"] == (T // 3600 * 3600, 0.0001, 1.0)

    p = {"fuente": "coinbase", "lado": "largo", "entrada_h": 0, "plazo_h": 2, "exchange": "hyperliquid"}
    assert validate_params(p) == []
    s = variant(tmp_path, p)
    assert s.fee == HL_TAKER and s.watch() == set()
    s.process([{"key": "coinbase|AAA|1", "kind": "coinbase", "sym": "AAA", "t": T}], hub.prices, hub.funding, T + 30)
    pos = list(s.st["open"].values())[0]
    assert pos["px"] == 2.0 and "HL:AAA" in s.account.positions and s.watch() == {"HL:AAA"}
    s.process([], {"HL:AAA": 2.0}, {"HL:AAA": (T + 3600, 0.0001, 1.0)}, T + 3700)
    assert abs(pos["funding"] + 10.0 * 0.0001) < 1e-9  # el largo paga una hora de funding
    s.process([], {"HL:AAA": 2.2}, {}, T + 2 * 3600 + 60)
    assert not s.st["open"]


def test_parse_bybit_old_formats():
    from edge_lab.events import parse_bybit
    assert parse_bybit("Bybit to List RLTM on Spot") == ("contado", ["RLTM"])
    assert parse_bybit("Coming Soon: WLKN/USDT Listing") == ("contado", ["WLKN"])
    assert parse_bybit("🔥 New IDUSDT Contract") == ("perpetuo", ["ID"])
    assert parse_bybit("Bybit Will Launch IGUUSDT Perpetual Contract With up to 25x") == ("perpetuo", ["IGU"])
    assert parse_bybit("New Listing: WUSDT Perpetual Contract") == ("perpetuo", ["W"])
    assert parse_bybit("New Arrivals: SOL3L/USDT and SOL3S/USDT Leveraged Tokens")[0] is None
    assert parse_bybit("Now Live: Nulink (NLK) on Bybit Web3 IDO")[0] is None
    assert parse_bybit("New Listing: USDE/USDT")[0] is None


def test_parse_upbit_titles():
    from edge_lab.events import parse_upbit
    assert parse_upbit("클러스터프로토콜(CP) 신규 거래지원 안내 (KRW, BTC, USDT 마켓)") == ["CP"]
    assert parse_upbit("바이프로스트(BFC) KRW, USDT 마켓 디지털 자산 추가") == ["BFC"]
    assert parse_upbit("헤미(HEMI), 유즈리스(USELESS) 신규 거래지원 안내 (BTC, USDT 마켓) (헤미(HEMI) 거래지원 취소 안내)") \
        == ["HEMI", "USELESS"]
    assert parse_upbit("페이팔유에스디(PYUSD), 제이피와이코인(JPYC) 신규 거래지원 안내 (KRW, BTC, USDT 마켓)") == []
    assert parse_upbit("신세틱스(SNX) 거래지원 종료 안내 (9/28 15:00)") == []


def test_upbit_source_polls_and_backs_off(tmp_path):
    import asyncio

    from edge_lab.events import UPBIT_BACKOFF, EventHub

    class R:
        def __init__(self, d, code=200):
            self.d, self.status_code = d, code

        def json(self):
            return self.d

    notices = [{"id": 1, "title": "낫코인(NOT) 신규 거래지원 안내", "first_listed_at": "2026-12-17T16:50:00+09:00"}]
    state = {"code": 200}

    class Http:
        async def get(self, url, **kw):
            if "okx" in url:
                return R({"data": []})
            return R({"data": {"notices": list(notices)}}, state["code"])

    hub = EventHub(Ledger(tmp_path / "l.sqlite"), Http())
    assert asyncio.run(hub.step(T, {"upbit"}, set())) == []          # primera lectura: solo apunta
    notices.insert(0, {"id": 2, "title": "버블맵스(BMT) KRW 마켓 디지털 자산 추가",
                       "first_listed_at": "2026-12-17T20:00:00+09:00"})
    assert asyncio.run(hub.step(T + 60, {"upbit"}, set())) == []     # todavía no toca (cada 2 min)
    ev = asyncio.run(hub.step(T + 130, {"upbit"}, set()))
    assert [(e["kind"], e["sym"], e["krw"]) for e in ev] == [("upbit", "BMT", True)]
    assert ev[0]["t"] == 1797505200.0  # 20:00 de Seúl = 11:00 UTC
    state["code"] = 429
    asyncio.run(hub.step(T + 300, {"upbit"}, set()))
    assert hub.st["upbit_next"] == T + 300 + UPBIT_BACKOFF
    p = {"fuente": "upbit", "lado": "largo", "entrada_h": 0, "plazo_h": 1, "exchange": "hyperliquid"}
    assert validate_params(p) == []


def test_flow_filter_skips_entry_against_recent_move(tmp_path):
    """Filtro de flujo (docs/flujo_corto_plazo.md, paso 1): no corta una moneda que viene subiendo fuerte."""
    p = {**UNLOCK, "flujo_h": 72, "flujo_contra_max": 0.10}
    assert validate_params(p) == []
    assert any("juntos" in e for e in validate_params({**UNLOCK, "flujo_h": 72}))
    ev = {"key": f"desbloqueo|AAA|{T}", "kind": "desbloqueo", "sym": "AAA", "t": T,
          "size": {"todos": 0.02, "insiders": 0.0, "otros": 0.02}}
    px = {I: 1.0, BTC: 100.0}
    now = T - 7 * DAY + 600
    s = variant(tmp_path, p)
    assert s.due([ev], now) == {I}  # pide el flujo aunque el tamaño sea fijo
    s.process([ev], px, {}, now, moves={(I, 72): 0.15})  # +15 % en 72 h: en contra de un corto
    assert s.st["open"] == {} and s.st["filtered"] == 1 and s.summary(now)["filtered"] == 1
    s2 = variant(tmp_path / "b", p)
    s2.process([ev], px, {}, now, moves={(I, 72): -0.05})  # a favor: entra
    assert ev["key"] in s2.st["open"]
    s3 = variant(tmp_path / "c", p)
    s3.process([ev], px, {}, now, moves={})  # sin dato: entra
    assert ev["key"] in s3.st["open"]


def test_okx_eea_spot_buys_at_ask_sells_at_bid_long_only(tmp_path):
    """Contado de OKX Europe (idea listado-contado-okx-eea): par en USDC, paga el spread real y las comisiones de contado."""
    import asyncio

    from edge_lab.events import EEA_TAKER, SLIP, EventHub

    class R:
        def __init__(self, d):
            self.d = d

        def json(self):
            return self.d

    class Http:
        async def get(self, url, **kw):
            if "eea.okx.com" in url:
                return R({"data": [{"instId": "AAA-USDC", "bidPx": "0.99", "askPx": "1.01"},
                                   {"instId": "AAA-USDT", "bidPx": "1.0", "askPx": "1.0001"},
                                   {"instId": "BAD-USDC", "bidPx": "", "askPx": "1"}]})
            return R({"data": []})

    hub = EventHub(Ledger(tmp_path / "h.sqlite"), Http())
    asyncio.run(hub.step(T, set(), set(), eea=True))
    assert hub.prices["EEA:AAA-USDC"] == 1.0 and hub.prices["EEA:AAA-USDC@ask"] == 1.01
    assert "EEA:AAA-USDT" not in hub.prices and "EEA:BAD-USDC" not in hub.prices

    p = {"fuente": "upbit", "lado": "largo", "entrada_h": 0, "plazo_h": 1, "exchange": "okx_eea_contado"}
    assert validate_params(p) == []
    assert validate_params({**p, "lado": "corto"}) and validate_params({**p, "cubrir_btc": True})
    s = variant(tmp_path, p)
    assert s.fee == EEA_TAKER and not s.account.allow_short
    s.process([{"key": "upbit|AAA|1", "kind": "upbit", "sym": "AAA", "t": T}], hub.prices, hub.funding, T + 30)
    pos = list(s.st["open"].values())[0]
    assert pos["px"] == 1.01 and "EEA:AAA-USDC" in s.account.positions  # compra al ask
    s.process([], {"EEA:AAA-USDC": 1.05, "EEA:AAA-USDC@bid": 1.04, "EEA:AAA-USDC@ask": 1.06}, {}, T + 3700)
    trip = s.ledger.round_trips(s.name)[0]
    assert abs(trip["exit_px"] - 1.04) < 1e-12  # vende al bid
    assert abs(trip["net_ret"] - (1.04 / 1.01 - 1 - 2 * (EEA_TAKER + SLIP))) < 2e-3
    # una moneda sin par en USDC no se opera: cuenta como perdida
    s.process([{"key": "upbit|ZZZ|2", "kind": "upbit", "sym": "ZZZ", "t": T + 3800}], hub.prices, {}, T + 3830)
    assert s.st["missed"] == 1


def test_upbit_risk_notices_are_their_own_type():
    """Upbit «moneda de riesgo» (유의 종목 지정) llega con tipo «riesgo» y solo la quieren las variantes de riesgo (§53)."""
    from edge_lab.events import parse_upbit, parse_upbit_risk
    assert parse_upbit_risk("에이프코인(APE) 거래 유의 종목 지정 안내") == ["APE"]
    assert parse_upbit_risk("카바(KAVA) 거래 유의 종목 지정 기간 연장 안내") == []
    assert parse_upbit_risk("멀티버스엑스(EGLD) 거래 유의 종목 지정 해제 안내") == []
    assert parse_upbit_risk("시빅(CVC), 레이(REI) 거래 유의 종목 지정 안내") == ["CVC", "REI"]
    assert parse_upbit("에이프코인(APE) 거래 유의 종목 지정 안내") == []
    assert validate_params({"fuente": "upbit", "tipo_upbit": "riesgo", "lado": "corto", "entrada_h": 0,
                            "plazo_h": 24, "exchange": "hyperliquid"}) == []
    assert validate_params({"fuente": "upbit", "tipo_upbit": "otro", "lado": "corto", "entrada_h": 0,
                            "plazo_h": 24}) != []
    risk = {"kind": "upbit", "tipo": "riesgo", "sym": "APE"}
    alta = {"kind": "upbit", "tipo": "alta", "sym": "BMT"}
    old = {"kind": "upbit", "sym": "BMT"}  # sucesos guardados antes del 21-12: eran altas
    w = EventVariant.wants
    class S:
        p = {"fuente": "upbit", "tipo_upbit": "riesgo", "lado": "corto"}
    class A:
        p = {"fuente": "upbit", "lado": "largo"}
    assert w(S, risk) == -1 and w(S, alta) is None and w(S, old) is None
    assert w(A, alta) == 1 and w(A, old) == 1 and w(A, risk) is None


def test_bithumb_source_only_new_krw_markets_upbit_lacks(tmp_path):
    """Fuente bithumb (§64): mercado KRW nuevo en Bithumb que Upbit no tiene; la primera lectura solo apunta."""
    import asyncio

    from edge_lab.events import EventHub

    class R:
        def __init__(self, d):
            self.d = d

        def json(self):
            return self.d

    bt = [{"market": "KRW-BTC"}, {"market": "BTC-ETH"}]
    up = [{"market": "KRW-BTC"}, {"market": "USDT-OLD"}]

    class Http:
        async def get(self, url, **kw):
            if "bithumb" in url:
                return R(list(bt))
            if "upbit" in url:
                return R(list(up))
            return R({"data": []})

    hub = EventHub(Ledger(tmp_path / "l.sqlite"), Http())
    assert asyncio.run(hub.step(T, {"bithumb"}, set())) == []
    bt += [{"market": "KRW-NEW"}, {"market": "KRW-OLD"}, {"market": "KRW-USDC"}]
    ev = asyncio.run(hub.step(T + 60, {"bithumb"}, set()))
    assert [(e["kind"], e["sym"]) for e in ev] == [("bithumb", "NEW")]
    again = asyncio.run(hub.step(T + 120, {"bithumb"}, set()))
    assert [e["key"] for e in again] == [ev[0]["key"]]  # se reentrega el mismo (misma clave), no uno nuevo
    p = {"fuente": "bithumb", "lado": "corto", "entrada_h": 1, "plazo_h": 23, "stop": 0.3, "exchange": "hyperliquid"}
    assert validate_params(p) == []


def test_upbit_market_list_is_a_second_source_and_dedupes(tmp_path):
    """Upbit (22-12): si la API de avisos da 429, la lista oficial de mercados detecta altas y «en vigilancia»;
    el mismo suceso no cuenta dos veces."""
    import asyncio

    from edge_lab.events import EventHub

    class R:
        def __init__(self, d, code=200):
            self.d, self.status_code = d, code

        def json(self):
            return self.d

    mk = [{"market": "KRW-AXS", "market_event": {"warning": False}}]

    class Http:
        async def get(self, url, **kw):
            if "api-manager" in url:
                return R({}, 429)
            if "api.upbit.com" in url:
                return R([dict(m) for m in mk])
            return R({"data": []})

    hub = EventHub(Ledger(tmp_path / "l.sqlite"), Http())
    assert asyncio.run(hub.step(T, {"upbit"}, set())) == []
    mk.append({"market": "KRW-NEW", "market_event": {"warning": False}})
    mk[0] = {"market": "KRW-AXS", "market_event": {"warning": True}}
    ev = asyncio.run(hub.step(T + 61, {"upbit"}, set()))
    assert sorted((e["sym"], e["tipo"]) for e in ev) == [("AXS", "riesgo"), ("NEW", "alta")]
    assert all(e["t"] == T + 61 for e in ev)
    mk.pop()  # NEW desaparece y vuelve: no es un alta nueva en 72 h
    asyncio.run(hub.step(T + 122, {"upbit"}, set()))
    mk.append({"market": "KRW-NEW", "market_event": {"warning": False}})
    assert {e["key"] for e in asyncio.run(hub.step(T + 183, {"upbit"}, set()))} <= {e["key"] for e in ev}
    p = {"fuente": "upbit", "tipo_upbit": "riesgo", "lado": "corto", "entrada_h": 0, "plazo_h": 24}
    s = variant(tmp_path, p)
    assert s.wants(ev[0] if ev[0]["tipo"] == "riesgo" else ev[1]) == -1


def test_delayed_entry_sees_the_event_at_its_hour(tmp_path):
    """22-12: un suceso salía una sola vez y una variante con entrada_h 1 (s010, s011) no llegaba a entrar.
    El centro lo reentrega durante 26 h y la variante entra a su hora, una sola vez."""
    import asyncio

    from edge_lab.events import EventHub

    class R:
        def __init__(self, d):
            self.d = d

        def json(self):
            return self.d

    bt = [{"market": "KRW-BTC"}]

    class Http:
        async def get(self, url, **kw):
            if "bithumb" in url:
                return R(list(bt))
            if "upbit" in url:
                return R([])
            return R({"data": [{"instId": "NEW-USDT-SWAP", "last": "1.0", "volCcy24h": "1e7"},
                               {"instId": "BTC-USDT-SWAP", "last": "60000", "volCcy24h": "1e9"}]})

    led = Ledger(tmp_path / "l.sqlite")
    hub = EventHub(led, Http())
    asyncio.run(hub.step(T, {"bithumb"}, set()))
    bt.append({"market": "KRW-NEW"})
    s = EventVariant("suceso_s011", "t", "s", {"fuente": "bithumb", "lado": "corto", "entrada_h": 1, "plazo_h": 23},
                     led, 100.0, 0.0005)
    for k in range(0, 70):
        now = T + 60 + k * 60
        s.process(asyncio.run(hub.step(now, {"bithumb"}, set())), hub.prices, hub.funding, now)
    assert len(s.st["open"]) == 1 and s.st["missed"] == 0
    for k in range(70, 200):
        now = T + 60 + k * 60
        s.process(asyncio.run(hub.step(now, {"bithumb"}, set())), hub.prices, hub.funding, now)
    assert len(s.st["open"]) == 1  # no vuelve a entrar con la reentrega
    after = asyncio.run(hub.step(T + 27 * 3600, {"bithumb"}, set()))
    assert after == []  # pasadas 26 h se olvida


def test_prima_premiums_daily_snapshot_and_source(tmp_path):
    """§73: prima frente a la de BTC (cancela el won); foto diaria a las 15:00 UTC; la fuente «prima» avisa de un
    subidón ≥ +10 % desde < +5 % el día anterior, una vez por moneda cada 7 días; el vigilante ve la euforia."""
    import asyncio

    from edge_lab import korea
    from edge_lab.events import EventHub

    assert korea.premiums({"BTC": 100.0, "XRP": 2.2, "USDT": 1.5, "ZZZ": 5.0}, {"BTC": 1.0, "XRP": 0.02}) == {"XRP": 0.1}
    assert korea.premiums({"BTC": 100.0, "QNT": 190.0}, {"BTC": 1.0, "QNT": 1.0}) == {}   # +90 %: otro QNT

    class R:
        def __init__(self, d):
            self.d = d

        def json(self):
            return self.d

    krw = {"BTC": 100.0, "XRP": 2.0}
    cb = {"BTC": 1.0, "XRP": 0.02}

    class Http:
        async def get(self, url, **kw):
            if "ticker" in url and "bithumb" in url:
                ms = kw["params"]["markets"].split(",")
                return R([{"market": m, "trade_price": krw[m[4:]]} for m in ms if m[4:] in krw])
            if "coinbase" in url:
                return R({"products": [{"base_currency_id": k, "quote_currency_id": "USD", "status": "online",
                                        "price": str(v), "volume_24h": "5"} for k, v in cb.items()]})
            return R({"data": [{"instId": "BTC-USDT-SWAP", "last": "1", "volCcy24h": "9"},
                               {"instId": "XRP-USDT-SWAP", "last": "0.02", "volCcy24h": "9"},
                               {"instId": "DEAD-USDT-SWAP", "last": "1", "volCcy24h": "0"}]})

    led = Ledger(tmp_path / "l.sqlite")
    day0 = 20000 * 86400
    mk = ["KRW-BTC", "KRW-XRP"]
    st = asyncio.run(korea.refresh_prima(Http(), led, day0 + 14 * 3600, mk))
    assert "day" not in st and st["now"] == {"XRP": 0.0}          # antes de las 15:00: sin foto
    asyncio.run(korea.refresh_prima(Http(), led, day0 + 15 * 3600 + 60, mk))
    krw["XRP"] = 2.4                                               # +20 % al día siguiente
    st = asyncio.run(korea.refresh_prima(Http(), led, day0 + 86400 + 15 * 3600 + 60, mk))
    assert st["prev"] == {"XRP": 0.0} and st["prem"] == {"XRP": 0.2}
    assert "XRP +20%" in korea.prima_lines(led, day0 + 86400 + 15 * 3600 + 120)[0]
    hub = EventHub(led, Http())
    now = day0 + 86400 + 15 * 3600 + 120
    ev = [e for e in asyncio.run(hub.step(now, {"prima"}, set())) if e["kind"] == "prima"]
    assert [(e["sym"], e["prem"]) for e in ev] == [("XRP", 0.2)]
    again = asyncio.run(hub.step(now + 60, {"prima"}, set()))
    assert [e["key"] for e in again] == [ev[0]["key"]]             # reentrega, no suceso nuevo
    p = {"fuente": "prima", "lado": "corto", "umbral": 0.10, "entrada_h": 1, "plazo_h": 72}
    assert validate_params(p) == []
    assert validate_params({**p, "umbral": 0.05}) != []
    s = EventVariant("suceso_s012", "t", "s", p, led, 100.0, 0.0005)
    assert s.wants(ev[0]) == -1 and s.wants({**ev[0], "prem": 0.09}) is None


def test_one_position_per_coin(tmp_path):
    """22-12: cada liquidación de funding es un suceso nuevo; la variante no apila posiciones en la misma moneda."""
    p = {"fuente": "funding", "lado": "contra", "umbral": 0.002, "entrada_h": 0, "plazo_h": 72, "max_abiertas": 10}
    s = EventVariant("suceso_s005", "t", "s", p, Ledger(tmp_path / "l.sqlite"), 100.0, 0.0005)
    px = {"O-USDT-SWAP": 1.0, "X-USDT-SWAP": 2.0, BTC: 60000.0}
    evs = [{"key": f"funding|O-USDT-SWAP|{T + h * 3600}", "kind": "funding", "sym": "O", "t": T + h * 3600,
            "rate8": -0.01} for h in range(4)]
    for k, e in enumerate(evs):
        s.process([e], px, {}, e["t"] + 30)
    s.process([{"key": f"funding|X-USDT-SWAP|{T}", "kind": "funding", "sym": "X", "t": T + 3 * 3600, "rate8": 0.01}],
              px, {}, T + 3 * 3600 + 40)
    assert sorted(x["sym"] for x in s.st["open"].values()) == ["O", "X"]
    assert s.st["dup"] == 3 and s.st["missed"] == 0


def test_prima_coinbase_plaza(tmp_path):
    """§75: la prima de Coinbase (foto a las 00:00 UTC, subidón ≥ +5 % desde < +2 %) con su propia plaza; s012 no la ve."""
    import asyncio

    from edge_lab import korea
    from edge_lab.events import EventHub

    class R:
        def __init__(self, d):
            self.d = d

        def json(self):
            return self.d

    cb = {"BTC": 1.0, "SOL": 0.5}

    class Http:
        async def get(self, url, **kw):
            if "bithumb" in url:
                return R([])
            if "coinbase" in url:
                return R({"products": [{"base_currency_id": k, "quote_currency_id": "USD", "status": "online",
                                        "price": str(v), "volume_24h": "5"} for k, v in cb.items()]
                          + [{"base_currency_id": "SOL", "quote_currency_id": "EUR", "status": "online", "price": "9"}]})
            return R({"data": [{"instId": "BTC-USDT-SWAP", "last": "1", "volCcy24h": "9"},
                               {"instId": "SOL-USDT-SWAP", "last": "0.5", "volCcy24h": "9"}]})

    led = Ledger(tmp_path / "l.sqlite")
    day0 = 20000 * 86400
    asyncio.run(korea.refresh_prima(Http(), led, day0 + 60, []))
    cb["SOL"] = 0.53                                                  # +6 % al día siguiente
    asyncio.run(korea.refresh_prima(Http(), led, day0 + 86400 + 60, []))
    st = led.kv_get("coinbase.prima")
    assert st["prev"] == {"SOL": 0.0} and abs(st["prem"]["SOL"] - 0.06) < 1e-9
    assert any("EUFORIA EN COINBASE" in x and "SOL +6%" in x for x in korea.prima_lines(led, day0 + 86400 + 120))
    hub = EventHub(led, Http())
    ev = [e for e in asyncio.run(hub.step(day0 + 86400 + 120, {"prima"}, set())) if e["kind"] == "prima"]
    assert [(e["sym"], e["plaza"], e["key"].split("|")[0]) for e in ev] == [("SOL", "coinbase", "prima-cb")]
    p = {"fuente": "prima", "plaza": "coinbase", "lado": "corto", "umbral": 0.05, "entrada_h": 1, "plazo_h": 24}
    assert validate_params(p) == [] and validate_params({**p, "umbral": 0.03}) != []
    assert validate_params({**p, "plaza": "bithumb"}) != []                 # en Bithumb el mínimo es 0,10
    s14 = EventVariant("suceso_s015", "t", "s", p, led, 100.0, 0.0005)
    s12 = EventVariant("suceso_s012", "t", "s", {"fuente": "prima", "lado": "corto", "umbral": 0.10, "entrada_h": 1,
                                                 "plazo_h": 72}, led, 100.0, 0.0005)
    assert s14.wants(ev[0]) == -1 and s12.wants(ev[0]) is None


def test_prima_survives_bad_rows(tmp_path):
    """23-12: un lote de Bithumb que falla o un precio vacío no tumban la prima (ni la de Coinbase)."""
    import asyncio

    from edge_lab import korea

    class R:
        def __init__(self, d):
            self.d = d

        def json(self):
            return self.d

    class Http:
        async def get(self, url, **kw):
            if "bithumb" in url:
                ms = kw["params"]["markets"].split(",")
                if "KRW-BAD" in ms:
                    raise RuntimeError("404")
                return R([{"market": m, "trade_price": {"KRW-BTC": 100.0, "KRW-XRP": 2.0}.get(m)} for m in ms])
            if "coinbase" in url:
                return R({"products": [{"base_currency_id": "BTC", "quote_currency_id": "USD", "status": "online",
                                        "price": "1", "volume_24h": "5"},
                                       {"base_currency_id": "XRP", "quote_currency_id": "USD", "status": "online",
                                        "price": None, "volume_24h": "5"}]})
            return R({"data": [{"instId": "BTC-USDT-SWAP", "last": "1", "volCcy24h": "9"},
                               {"instId": "XRP-USDT-SWAP", "last": "0.02", "volCcy24h": None}]})

    led = Ledger(tmp_path / "l.sqlite")
    mk = ["KRW-BTC", "KRW-XRP", "KRW-NULL"] + [f"KRW-Z{i}" for i in range(97)] + ["KRW-BAD"]
    asyncio.run(korea.refresh_prima(Http(), led, 20000 * 86400 + 16 * 3600, mk))
    assert led.kv_get("korea.prima")["ts"] and led.kv_get("coinbase.prima")["ts"]


def test_retail_filter_enters_only_when_accounts_are_long(tmp_path):
    """Filtro de posición (§94): entra solo si el ratio de cuentas de OKX está por encima de su mediana; sin dato, no."""
    p = {**UNLOCK, "minoristas": 1.0}
    assert validate_params(p) == []
    ev = {"key": f"desbloqueo|AAA|{T}", "kind": "desbloqueo", "sym": "AAA", "t": T,
          "size": {"todos": 0.02, "insiders": 0.0, "otros": 0.02}}
    px = {I: 1.0, "BTC-USDT-SWAP": 100.0}
    now = T - 7 * 86400 + 600
    s = variant(tmp_path, p)
    assert s.due([ev], now) == {I}
    s.process([ev], px, {}, now, retail={I: (0, 0.9)})
    assert s.st["open"] == {} and s.st["filtered"] == 1
    s2 = variant(tmp_path / "b", p)
    s2.process([ev], px, {}, now, retail={I: (0, 1.2)})
    assert ev["key"] in s2.st["open"]
    s3 = variant(tmp_path / "c", p)
    s3.process([ev], px, {}, now, retail={})
    assert s3.st["open"] == {} and s3.summary(now)["no_data"] == 1


def test_retail_ratio_uses_closed_days_only(tmp_path):
    import asyncio

    from edge_lab.events import EventHub
    from edge_lab.ledger import Ledger

    hub = EventHub(Ledger(tmp_path / "l.sqlite"), None)
    day0 = (T // 86400) * 86400
    rows = [[str((day0 - k * 86400) * 1000), "9.0" if k == 0 else ("2.0" if k == 1 else "1.0")] for k in range(0, 35)]

    async def fake(url, **params):
        return {"data": rows}
    hub._get = fake
    q = asyncio.run(hub.retail_ratio(I, T + 3600))
    assert abs(q - 2.0) < 1e-9          # ayer 2,0 frente a una mediana de 1,0; el día en curso (9,0) no cuenta
    assert hub.retail[I][1] == q
