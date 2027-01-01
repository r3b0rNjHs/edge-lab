"""¿Hace el bot de dinero real lo mismo que su espejo en papel? (petición del usuario, 1-1-2027: «no me puedo fiar si papel != real»)

Se dan exactamente los mismos datos a los dos y se comparan sus decisiones. Los llenados del real se simulan con la misma regla
que usa el papel (se llena si el precio atraviesa la orden; la venta a mercado al cierre con el mismo deslizamiento), así que
cualquier diferencia que salga es de la lógica, no del mercado. Lo que el real hace distinto a propósito (redondear a contratos,
el saldo de OKX, el tope) está en docs/papel_vs_real.md.
"""
import random

import pytest

from edge_lab.ledger import Ledger
from edge_lab.market import MarketState, Quote
from edge_lab.mm_real import MarketMakerV16XPerpReal
from edge_lab.strategies.market_maker_v2 import MarketMakerV16XPerpEspejo, MMOrder, SpreadScanner
from edge_lab.strategies.wick_hunter import HOLD_MIN, SLIP, WickHunterXPerpEspejo
from edge_lab.wick_real import WickHunterXPerpReal

T0 = 1_800_000_000 - 1_800_000_000 % 60


def candles(seed: int, coins: list[str], minutes: int):
    rnd = random.Random(seed)
    px = {c: 100.0 * (1 + i) for i, c in enumerate(coins)}
    out = []
    for m in range(minutes):
        ts = T0 + 60 * m
        for c in coins:
            prev = px[c]
            close = prev * (1 + rnd.gauss(0, 0.004))
            low = min(prev, close) * (1 - abs(rnd.gauss(0, 0.003)))
            if rnd.random() < 0.02:  # una mecha: el mínimo se hunde un 3,2-6 % y el cierre rebota a medias
                low = prev * (1 - rnd.uniform(0.032, 0.06))
                close = prev * (1 - rnd.uniform(0.0, 0.03))
            px[c] = close
            out.append((ts, c, low, close))
    return out


@pytest.mark.parametrize("seed", range(1, 41))
def test_wick_real_decides_exactly_like_its_mirror(tmp_path, seed):
    coins = ["A", "B", "C"]
    led = Ledger(tmp_path / "l.sqlite")
    real = WickHunterXPerpReal(led, None, 100.0, coins=coins)
    esp = WickHunterXPerpEspejo(led, None, 100.0, coins=coins)
    for ts, c, low, close in candles(seed, coins, 2000):
        inst = real.inst(c)
        o = real.orders.get(inst, {}).get("buy")
        if o is not None and low < o.px:  # la compra puesta tras el minuto anterior: se llena si el precio la atraviesa
            real.real_fill(inst, "buy", o.px, o.qty, o.qty * o.px * real.MAKER, False, ts + 30)
        if real.process(c, ts, low, close, ts + 63) == "sell":
            q = real.account.positions[inst]
            px = close * (1 - SLIP)
            real.real_fill(inst, "sell", px, q, q * px * real.TAKER, True, ts + 64)
        esp.process(c, ts, low, close, ts + 63)
    # minuto de la vela de la compra: el real apunta cuándo llenó OKX (dentro del minuto); el papel, cuándo lo procesó (al cerrarlo)
    a = [(t["inst"], t["entry_ts"] // 60, round(t["entry_px"], 9), t["exit_ts"] // 60, round(t["exit_px"], 9)) for t in led.round_trips(real.NAME)]
    b = [(t["inst"], (t["entry_ts"] - 63) // 60, round(t["entry_px"], 9), t["exit_ts"] // 60, round(t["exit_px"], 9)) for t in led.round_trips(esp.NAME)]
    assert len(b) >= 5, "la prueba necesita mechas"
    assert sorted(a) == sorted(b)  # mismas compras (moneda, minuto, precio) y mismas ventas (minuto, precio)
    qa = sorted((t["inst"], t["entry_ts"] // 60, t["qty"]) for t in led.round_trips(real.NAME))
    qb = sorted((t["inst"], (t["entry_ts"] - 63) // 60, t["qty"]) for t in led.round_trips(esp.NAME))
    for (_, _, x), (_, _, y) in zip(qa, qb):
        assert x == pytest.approx(y, rel=0.02)  # el tamaño: el real lo decide un minuto antes (con los precios de entonces)
    assert all((t["exit_ts"] - t["entry_ts"]) < (HOLD_MIN + 2) * 60 for t in led.round_trips(real.NAME))
    assert real.equity() == pytest.approx(esp.equity(), rel=0.01)


def test_wick_real_and_mirror_hold_the_same_way(tmp_path):
    coins = ["A"]
    led = Ledger(tmp_path / "l.sqlite")
    real = WickHunterXPerpReal(led, None, 100.0, coins=coins)
    esp = WickHunterXPerpEspejo(led, None, 100.0, coins=coins)
    real.hold = esp.hold = True
    for ts, c, low, close in candles(7, coins, 3000):
        o = real.orders.get(real.inst(c), {}).get("buy")
        assert o is None
        real.process(c, ts, low, close, ts + 63)
        esp.process(c, ts, low, close, ts + 63)
    assert not led.round_trips(real.NAME) and not led.round_trips(esp.NAME) and esp.st["fills"] == 0


X = "NOT-USD_UM_XPERP-310905"


def micro_pair(tmp_path):
    led, market = Ledger(tmp_path / "l.sqlite"), MarketState()
    scanner = SpreadScanner(led)  # el mismo escáner para los dos, como en app.py
    scanner.selected = [X]
    scanner.specs[X] = {"tick": 0.0001, "ct": 1.0}
    real = MarketMakerV16XPerpReal(led, market, scanner, 100.0, 0.0002, 0.0005)
    esp = MarketMakerV16XPerpEspejo(led, market, scanner, 100.0, 0.0002, 0.0005)
    esp.ORDER_LATENCY = 0.0  # la latencia simulada del papel no es una decisión: fuera para comparar decisiones
    return led, market, real, esp


def orders_of(s):
    return {side: (round(o.px, 10), round(o.qty, 6)) for side, o in (s.orders.get(X) or {}).items()}


def test_micro_real_quotes_exactly_like_its_mirror(tmp_path):
    led, market, real, esp = micro_pair(tmp_path)
    rnd = random.Random(3)
    mid, now, seen = 0.0300, 1_797_000_000.0, 0
    for _ in range(400):
        now += 1.0
        mid *= 1 + rnd.gauss(0, 0.0004)
        spread = mid * rnd.choice([0.002, 0.007, 0.012, 0.02, 0.03])  # de 2 a 10 ticks: unas veces cotiza y otras no
        market.quotes[X] = Quote(X, round(mid - spread / 2, 4), round(mid + spread / 2, 4), 100.0, 100.0, now)
        real.tick(now)
        esp.tick(now)
        assert orders_of(real) == orders_of(esp)
        seen += bool(orders_of(real))
    assert seen > 50  # ha cotizado de verdad


def test_micro_real_manages_a_position_exactly_like_its_mirror(tmp_path):
    led, market, real, esp = micro_pair(tmp_path)
    now = 1_797_000_000.0
    for k in range(90):  # un minuto y medio de precios: la micro mide la volatilidad antes de cotizar
        now += 1.0
        market.quotes[X] = Quote(X, 0.0300, 0.0306, 100.0, 100.0, now)
        real.tick(now)
        esp.tick(now)
        assert orders_of(real) == orders_of(esp)
    buy = real.orders[X]["buy"]
    qty, px = buy.qty, buy.px
    # la compra se llena en los dos al mismo precio y cantidad
    real.real_fill(X, "buy", px, qty, qty * px * 0.0002, False, now + 1)
    esp._fill(X, MMOrder("buy", px, qty, now, queue=0.0), now + 1, qty)
    assert real.account.positions[X] == pytest.approx(esp.account.positions[X])
    assert real.inv[X]["target"] == pytest.approx(esp.inv[X]["target"])
    # el precio se mueve: mismas órdenes de salida en cada momento
    closes = []
    real.bridge = type("B", (), {"market_close": lambda self, i, q, why: closes.append(why)})()
    for k in range(1, 7200, 5):  # la v16: objetivo, empate a los 30 min y stop del −40 %
        t = now + k
        m = 0.0303 * (1 - 0.0001 * k)  # cae poco a poco (−0,05 % cada 5 s) hasta pasar el stop
        market.quotes[X] = Quote(X, round(m - 0.00005, 5), round(m + 0.00005, 5), 100.0, 100.0, t)
        real.tick(t)
        esp.tick(t)
        if closes:
            break
        assert orders_of(real) == orders_of(esp)
    # el real manda el cierre a mercado en el mismo momento y por el mismo motivo en que el papel cierra
    assert closes, "el real no ha cerrado"
    assert not esp.account.positions.get(X)
    assert [k for k in esp.counters if k.startswith("taker.")] == [k for k in real.counters if k.startswith("taker.")]
