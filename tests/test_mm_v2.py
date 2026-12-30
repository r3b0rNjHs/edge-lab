import asyncio

import pytest

from edge_lab.ledger import Ledger
from edge_lab.market import MarketState, Quote, Trade
from edge_lab.strategies.market_maker_v2 import MarketMakerV2, SpreadScanner, inner_spread_bp

X = "XYZ-USDT-SWAP"
T0 = 1_797_000_000.0
FEE_M, FEE_T = 0.0002, 0.0005


class FakeRest:
    def __init__(self, tickers, specs):
        self.tickers, self.specs = tickers, specs

    async def swap_specs(self):
        return self.specs

    async def swap_tickers(self):
        return self.tickers


def setup(tmp_path, bid=100.0, ask=100.5, vol=10e6):
    ledger = Ledger(tmp_path / "l.sqlite")
    market = MarketState()
    scanner = SpreadScanner(ledger)
    rest = FakeRest([{"inst": X, "bid": bid, "ask": ask, "vol_usd": vol},
                     {"inst": "TIGHT-USDT-SWAP", "bid": 10.0, "ask": 10.001, "vol_usd": 1e9}],
                    {X: {"ct": 1.0, "tick": 0.01}, "TIGHT-USDT-SWAP": {"ct": 1.0, "tick": 0.001}})
    asyncio.run(scanner.scan(rest, T0))
    mm = MarketMakerV2(ledger, market, scanner, 100.0, FEE_M, FEE_T)
    return ledger, market, scanner, mm


def q(market, bid, ask, ts):
    market.on_quote(Quote(X, bid, ask, 1.0, 1.0, ts))


def test_inner_spread():
    assert inner_spread_bp(100.0, 100.5, 0.01) == pytest.approx(0.48 / 100.25 * 1e4)


def test_scanner_selects_by_rule_and_counts(tmp_path):
    ledger, _, scanner, _ = setup(tmp_path)
    assert scanner.selected == [X]  # la estrecha no pasa aunque tenga más volumen
    s = scanner.summary()
    assert s["scans"] == 1 and s["share_with_any"] == 1.0 and s["top"][0]["inst"] == X
    # poco volumen: no pasa
    _, _, sc2, _ = setup(tmp_path / "b", vol=1e6)
    assert sc2.selected == []


def test_quotes_one_tick_inside_and_takes_profit(tmp_path):
    ledger, market, scanner, mm = setup(tmp_path)
    q(market, 100.0, 100.5, T0)
    mm.tick(T0)
    o = mm.orders[X]
    assert o["buy"].px == pytest.approx(100.01) and o["sell"].px == pytest.approx(100.49)
    # alguien vende a 100.01: nos ejecuta (somos los primeros a ese precio)
    market.on_trade(Trade(X, 100.01, 1.0, "sell", T0 + 1))
    assert mm.account.positions[X] > 0
    assert mm.inv[X]["target"] == pytest.approx(100.49)
    # el precio cae un poco: la orden de cierre NO se mueve
    q(market, 99.9, 100.3, T0 + 2)
    mm.tick(T0 + 2)
    assert mm.orders[X]["sell"].px == pytest.approx(100.49)
    assert "buy" not in mm.orders[X]
    # una compra a 100.49 cierra con beneficio
    market.on_trade(Trade(X, 100.49, 1.0, "buy", T0 + 3))
    trip = ledger.round_trips("market_maker_v2")[0]
    assert trip["note"] == "long maker" and trip["net_ret"] > 0


def test_no_scratch_close(tmp_path):
    """Nunca se pone una orden de cierre que no cubra las comisiones (la v1 cerraba a cero y perdía)."""
    ledger, market, scanner, mm = setup(tmp_path)
    q(market, 100.0, 100.5, T0)
    mm.tick(T0)
    mm.orders[X]["sell"].px = 100.011  # forzamos una otra orden casi pegada
    market.on_trade(Trade(X, 100.01, 1.0, "sell", T0 + 1))
    assert mm.inv[X]["target"] >= 100.01 * (1 + 2 * FEE_M)


def test_no_quotes_when_spread_too_tight(tmp_path):
    ledger, market, scanner, mm = setup(tmp_path)
    q(market, 100.0, 100.05, T0)  # 5 pb: no deja margen
    mm.tick(T0)
    assert not mm.orders[X]


def test_requotes_when_outbid_and_keeps_when_joined(tmp_path):
    ledger, market, scanner, mm = setup(tmp_path)
    q(market, 100.0, 100.5, T0)
    mm.tick(T0)
    placed = mm.orders[X]["buy"].placed_ts
    q(market, 100.01, 100.5, T0 + 1)  # otros se suman a nuestro precio: seguimos primeros
    mm.tick(T0 + 1)
    assert mm.orders[X]["buy"].placed_ts == placed
    q(market, 100.05, 100.5, T0 + 2)  # nos superan: recolocamos un tick por delante
    mm.tick(T0 + 2)
    assert mm.orders[X]["buy"].px == pytest.approx(100.06)


def test_stop_and_cooldown(tmp_path):
    ledger, market, scanner, mm = setup(tmp_path)
    q(market, 100.0, 100.5, T0)
    mm.tick(T0)
    market.on_trade(Trade(X, 100.01, 1.0, "sell", T0 + 1))
    q(market, 98.5, 99.0, T0 + 2)  # −1,5 %: salta el stop del 1 %
    mm.tick(T0 + 2)
    trip = ledger.round_trips("market_maker_v2")[0]
    assert trip["note"] == "long taker-stop" and trip["net_ret"] < 0
    assert not mm.account.positions
    q(market, 98.5, 99.0, T0 + 10)
    mm.tick(T0 + 10)
    assert not mm.orders[X]  # pausa de 5 min tras perder
    q(market, 98.5, 99.0, T0 + 400)
    mm.tick(T0 + 400)
    assert "buy" in mm.orders[X]


def test_timeout_exit(tmp_path):
    ledger, market, scanner, mm = setup(tmp_path)
    q(market, 100.0, 100.5, T0)
    mm.tick(T0)
    market.on_trade(Trade(X, 100.49, 1.0, "buy", T0 + 1))  # vendemos (corto)
    assert mm.account.positions[X] < 0
    q(market, 100.0, 100.5, T0 + 700)
    mm.tick(T0 + 700)
    assert ledger.round_trips("market_maker_v2")[0]["note"] == "short taker-timeout"


def test_wanted_keeps_instruments_with_position(tmp_path):
    ledger, market, scanner, mm = setup(tmp_path)
    q(market, 100.0, 100.5, T0)
    mm.tick(T0)
    market.on_trade(Trade(X, 100.01, 1.0, "sell", T0 + 1))
    scanner.selected = []  # deja de cumplir la regla
    assert X in mm.wanted()  # pero seguimos necesitando sus datos para cerrar


def test_kill_switch_ignores_missing_prices(tmp_path):
    ledger, market, scanner, mm = setup(tmp_path)
    mm.account.positions["OTHER-USDT-SWAP"] = 1000.0
    mm.tick(T0)
    assert not mm.halted


def test_v4_no_tight_stop_breakeven_after_30min_and_4h_max(tmp_path):
    from edge_lab.strategies.market_maker_v2 import MarketMakerV4
    ledger, market, scanner, _ = setup(tmp_path)
    mm = MarketMakerV4(ledger, market, scanner, 100.0, FEE_M, FEE_T)
    assert mm.name == "market_maker_v4" and mm.cfg.stop_bp == 1000
    q(market, 100.0, 100.5, T0)
    mm.tick(T0)
    market.on_trade(Trade(X, 100.01, 1.0, "sell", T0 + 1))  # entra largo a 100.01
    # cae un 5 %: con la v2/v3 saltaría el stop; la v4 aguanta
    q(market, 95.0, 95.2, T0 + 60)
    mm.tick(T0 + 60)
    assert mm.account.positions.get(X, 0) > 0 and not ledger.round_trips("market_maker_v4")
    # pasados 30 min el cierre baja al precio de empate
    q(market, 99.8, 100.2, T0 + 1900)
    mm.tick(T0 + 1900)
    even = 100.01 * (1 + 2.5 * FEE_M)
    assert mm.orders[X]["sell"].px == pytest.approx(even)
    market.on_trade(Trade(X, even + 0.01, 1.0, "buy", T0 + 1901))
    trip = ledger.round_trips("market_maker_v4")[0]
    assert trip["note"] == "long maker-empate" and trip["net_ret"] > 0


def test_v4_closes_at_market_after_4h_and_catastrophe_stop(tmp_path):
    from edge_lab.strategies.market_maker_v2 import MarketMakerV4
    ledger, market, scanner, _ = setup(tmp_path)
    mm = MarketMakerV4(ledger, market, scanner, 100.0, FEE_M, FEE_T)
    q(market, 100.0, 100.5, T0)
    mm.tick(T0)
    market.on_trade(Trade(X, 100.01, 1.0, "sell", T0 + 1))
    q(market, 98.0, 98.2, T0 + 4 * 3600 + 2)
    mm.tick(T0 + 4 * 3600 + 2)
    assert ledger.round_trips("market_maker_v4")[0]["note"] == "long taker-timeout"
    # nueva entrada y caída del 11 %: stop de catástrofe
    q(market, 100.0, 100.5, T0 + 99999)
    mm.cooldown.clear()
    mm.tick(T0 + 99999)
    market.on_trade(Trade(X, 100.01, 1.0, "sell", T0 + 100000))
    q(market, 89.0, 89.2, T0 + 100001)
    mm.tick(T0 + 100001)
    assert ledger.round_trips("market_maker_v4")[0]["note"] == "long taker-stop"


# Las clases de la v5 y la v8 se archivaron el 28-12; sus salidas (stop_on_mid, sin pausa) siguen en MMv2Config y se prueban así.
from edge_lab.strategies.market_maker_v2 import MarketMakerV4, MMv2Config  # noqa: E402


class StopOnMid(MarketMakerV4):  # la antigua v5
    name = "prueba_stop_medio"
    DEFAULT_CFG = MMv2Config(stop_bp=0.0, max_hold_secs=4 * 3600.0, breakeven_after_secs=1800.0, stop_on_mid=True)


class Stop20(MarketMakerV4):  # la antigua v6
    name = "prueba_stop_20"
    DEFAULT_CFG = MMv2Config(stop_bp=20.0, max_hold_secs=4 * 3600.0, breakeven_after_secs=1800.0)


class StopOnMidNoPause(MarketMakerV4):  # la antigua v8
    name = "prueba_sin_pausa"
    DEFAULT_CFG = MMv2Config(stop_bp=0.0, max_hold_secs=4 * 3600.0, breakeven_after_secs=1800.0, stop_on_mid=True,
                             cooldown_secs=0.0)


def test_v5_closes_at_first_negative_mid_and_v6_at_02pct(tmp_path):
    ledger, market, scanner, _ = setup(tmp_path)
    v5 = StopOnMid(ledger, market, scanner, 100.0, FEE_M, FEE_T)
    v6 = Stop20(ledger, market, scanner, 100.0, FEE_M, FEE_T)
    q(market, 100.0, 100.5, T0)
    v5.tick(T0); v6.tick(T0)
    market.on_trade(Trade(X, 100.01, 1.0, "sell", T0 + 1))  # las dos entran largas a 100.01
    # justo después el bid vuelve a 100.0 (< entrada) pero el medio (100.25) está a favor: ninguna cierra
    v5.tick(T0 + 2); v6.tick(T0 + 2)
    assert not ledger.round_trips("prueba_stop_medio") and not ledger.round_trips("prueba_stop_20")
    # el medio baja de la entrada (99.98 / 100.02 → 100.0): la v5 cierra; la v6 (bid −0,03 %) aguanta
    q(market, 99.98, 100.02, T0 + 30)
    v5.tick(T0 + 30); v6.tick(T0 + 30)
    assert ledger.round_trips("prueba_stop_medio")[0]["note"] == "long taker-stop"
    assert not ledger.round_trips("prueba_stop_20")
    # el bid cae más de un 0,2 %: la v6 cierra
    q(market, 99.7, 99.9, T0 + 60)
    v6.tick(T0 + 60)
    assert ledger.round_trips("prueba_stop_20")[0]["note"] == "long taker-stop"


def test_v7_to_v9_have_no_cooldown_after_a_loss(tmp_path):
    ledger, market, scanner, _ = setup(tmp_path)
    v5 = StopOnMid(ledger, market, scanner, 100.0, FEE_M, FEE_T)
    v8 = StopOnMidNoPause(ledger, market, scanner, 100.0, FEE_M, FEE_T)
    assert v8.cfg.stop_on_mid and v8.cfg.stop_bp == 0 and v8.cfg.cooldown_secs == 0
    q(market, 100.0, 100.5, T0)
    v5.tick(T0); v8.tick(T0)
    market.on_trade(Trade(X, 100.01, 1.0, "sell", T0 + 1))
    q(market, 99.98, 100.02, T0 + 30)  # medio en contra: las dos cierran con pérdida
    v5.tick(T0 + 30); v8.tick(T0 + 30)
    assert ledger.round_trips("prueba_stop_medio")[0]["net_ret"] < 0
    assert ledger.round_trips("prueba_sin_pausa")[0]["net_ret"] < 0
    q(market, 100.0, 100.5, T0 + 40)
    v5.tick(T0 + 40); v8.tick(T0 + 40)
    assert not v5.orders.get(X)  # v5: 5 min de pausa
    assert v8.orders[X]["buy"] and v8.orders[X]["sell"]  # v8: vuelve a cotizar al momento


def test_partial_fills_entry_keeps_what_filled_and_exit_accumulates(tmp_path):
    ledger, market, scanner, mm = setup(tmp_path)
    q(market, 100.0, 100.5, T0)
    mm.tick(T0)
    lot = mm.orders[X]["buy"].qty  # ~0,3 monedas (30 $ / 100)
    market.on_trade(Trade(X, 100.01, 0.1, "sell", T0 + 1))  # solo 0,1 a nuestro precio
    assert mm.account.positions[X] == pytest.approx(0.1) and "buy" not in mm.orders[X]
    assert lot > 0.1
    mm.tick(T0 + 2)
    target = mm.orders[X]["sell"].px
    market.on_trade(Trade(X, target, 0.04, "buy", T0 + 3))  # cierre parcial
    assert mm.account.positions[X] == pytest.approx(0.06) and not ledger.round_trips(mm.name)
    mm.tick(T0 + 4)
    assert mm.orders[X]["sell"].qty == pytest.approx(0.06)
    market.on_trade(Trade(X, target, 1.0, "buy", T0 + 5))  # el resto
    trip = ledger.round_trips(mm.name)[0]
    assert X not in mm.account.positions and trip["qty"] == pytest.approx(0.1)
    assert trip["exit_px"] == pytest.approx(target) and trip["note"] == "long maker"
    fees = 0.1 * 100.01 * FEE_M + 0.1 * target * FEE_M
    assert trip["net_ret"] == pytest.approx((0.1 * (target - 100.01) - fees) / (0.1 * 100.01))


def test_partial_exit_then_stop_uses_average_exit_price(tmp_path):
    ledger, market, scanner, mm = setup(tmp_path)
    q(market, 100.0, 100.5, T0)
    mm.tick(T0)
    market.on_trade(Trade(X, 100.01, 0.2, "sell", T0 + 1))
    mm.tick(T0 + 2)
    target = mm.orders[X]["sell"].px
    market.on_trade(Trade(X, target, 0.1, "buy", T0 + 3))  # mitad en el objetivo
    q(market, 98.0, 98.2, T0 + 10)  # cae más del 1 %: stop de la v2 con la otra mitad
    mm.tick(T0 + 10)
    trip = ledger.round_trips(mm.name)[0]
    assert trip["note"] == "long taker-stop" and trip["qty"] == pytest.approx(0.2)
    assert trip["exit_px"] == pytest.approx((0.1 * target + 0.1 * 98.0) / 0.2)


def test_v10_sizes_with_all_capital_split_by_active_coins(tmp_path):
    from edge_lab.strategies.market_maker_v2 import MarketMakerV10
    ledger, market, scanner, _ = setup(tmp_path)
    v10 = MarketMakerV10(ledger, market, scanner, 100.0, FEE_M, FEE_T)
    assert scanner.selected == [X] or list(scanner.selected) == [X]
    assert v10._lot_usd(X) == pytest.approx(90.0)  # una moneda activa: 0,9 × 100
    scanner.selected = [X, "B-USDT-SWAP", "C-USDT-SWAP"]
    assert v10._lot_usd(X) == pytest.approx(30.0)  # tres: un tercio cada una
    # nunca más del capital en total: con 80 $ ya dentro de otra moneda, a esta solo le caben 10 $
    scanner.selected = [X]
    v10.account.positions["B-USDT-SWAP"] = 0.8
    market.on_quote(Quote("B-USDT-SWAP", 99.9, 100.1, 1.0, 1.0, T0))
    v10.account.cash = 100.0 - 80.0
    assert v10._lot_usd(X) == pytest.approx(10.0)


def test_capital_use_reports_share_of_capital_in_trades(tmp_path):
    ledger, market, scanner, mm = setup(tmp_path)
    t0 = float(ledger.conn.execute("SELECT created_ts FROM accounts WHERE strategy=?", (mm.name,)).fetchone()[0])
    ledger.record_round_trip(strategy=mm.name, inst=X, day="2026-12-16", status="closed", entry_ts=t0,
                             entry_px=100.0, exit_ts=t0 + 500, exit_px=100.1, qty=0.3, gross_ret=0.001,
                             net_ret=0.0006, fees=0.0, ideal_ret=0.001, note="long maker")
    u = mm.capital_use(t0 + 1000)  # 30 $ dentro la mitad del tiempo: 15 % de media
    assert u["avg_share"] == pytest.approx(0.15)


def test_scanner_candidates_are_near_misses_by_spread(tmp_path):
    ledger, market, scanner, _ = setup(tmp_path)
    scanner.specs = {f"C{i}": {"tick": 0.0001} for i in range(14)}
    tickers = [{"inst": f"C{i}", "bid": 1.0, "ask": 1.0 + (0.0002 + i * 0.0002), "vol_usd": 6e6} for i in range(14)]
    tickers.append({"inst": "C13", "bid": 1.0, "ask": 1.01, "vol_usd": 1e5})  # poco volumen: nunca candidata
    scanner.evaluate(tickers[:13] + tickers[14:], 0)
    assert len(scanner.candidates) <= 10
    # ordenadas por spread, todas con spread por dentro ≥ 6 pb
    sp = {t["inst"]: inner_spread_bp(t["bid"], t["ask"], 0.0001) for t in tickers[:13]}
    assert all(sp[i] >= 6 for i in scanner.candidates)
    assert scanner.candidates == sorted(scanner.candidates, key=lambda i: -sp[i])
    assert "C0" not in scanner.candidates and "C13" not in scanner.candidates


def test_v15_caps_the_lot_at_a_third_even_with_one_coin(tmp_path):
    from edge_lab.strategies.market_maker_v2 import MarketMakerV14, MarketMakerV15
    ledger, market, scanner, _ = setup(tmp_path)
    v14 = MarketMakerV14(ledger, market, scanner, 100.0, FEE_M, FEE_T)
    v15 = MarketMakerV15(ledger, market, scanner, 100.0, FEE_M, FEE_T)
    assert v14._lot_usd(X) == pytest.approx(90.0)  # una sola moneda: la v14 mete casi todo
    assert v15._lot_usd(X) == pytest.approx(30.0)  # la v15, como mucho 1/3 de 0,9 × 100
    scanner.selected = [X, "B-USDT-SWAP", "C-USDT-SWAP", "D-USDT-SWAP"]
    assert v15._lot_usd(X) == pytest.approx(22.5)  # con cuatro, el reparto ya queda por debajo del tope


def test_order_latency_new_order_waits(tmp_path):
    """29-12: una orden nueva solo vale desde ahora + ORDER_LATENCY (medido desde el VPS)."""
    ledger, market, scanner, mm = setup(tmp_path)
    q(market, 100.0, 100.5, T0)
    mm.tick(T0)
    lat = mm.ORDER_LATENCY
    assert lat > 0 and mm.orders[X]["buy"].placed_ts == pytest.approx(T0 + lat)
    mm.on_trade(Trade(X, 100.0, 1.0, "sell", T0 + lat / 2))  # antes de llegar al exchange: no nos llena
    assert not mm.account.positions.get(X)
    mm.on_trade(Trade(X, 100.0, 1.0, "sell", T0 + lat * 2))
    assert mm.account.positions.get(X, 0) > 0


def test_order_latency_cancelled_entry_can_still_fill(tmp_path):
    """Una entrada movida sigue viva hasta que llega la cancelación: la llena el mercado si cruza su precio."""
    ledger, market, scanner, mm = setup(tmp_path)
    q(market, 100.0, 100.5, T0)
    mm.tick(T0)
    old = mm.orders[X]["buy"]
    q(market, 99.5, 100.5, T0 + 1)  # el mercado se aleja: se recoloca la compra más abajo
    mm.tick(T0 + 1)
    assert mm.orders[X]["buy"] is not old
    mm.on_trade(Trade(X, old.px, 1.0, "sell", T0 + 1 + mm.ORDER_LATENCY / 2))
    assert mm.account.positions.get(X, 0) > 0 and mm.counters.get("ghost_fills") == 1


def test_order_latency_ghost_expires(tmp_path):
    ledger, market, scanner, mm = setup(tmp_path)
    q(market, 100.0, 100.5, T0)
    mm.tick(T0)
    old = mm.orders[X]["buy"]
    q(market, 99.5, 100.5, T0 + 1)
    mm.tick(T0 + 1)
    mm.on_trade(Trade(X, old.px, 1.0, "sell", T0 + 1 + mm.ORDER_LATENCY * 2))  # la cancelación ya llegó
    assert not mm.account.positions.get(X)


def test_loss_does_not_shorten_a_longer_pause(tmp_path):
    """a168 (30-12): una pérdida no puede acortar la pausa de moneda del vigilante con los 5 min normales."""
    ledger, market, scanner, mm = setup(tmp_path)
    q(market, 100.0, 100.5, T0)
    mm.tick(T0)
    market.on_trade(Trade(X, 100.01, 1.0, "sell", T0 + 1))
    mm.cooldown[X] = T0 + 24 * 3600  # el vigilante pausa la moneda con la posición abierta
    q(market, 98.5, 99.0, T0 + 2)  # salta el stop
    mm.tick(T0 + 2)
    assert ledger.round_trips("market_maker_v2")[0]["net_ret"] < 0
    assert mm.cooldown[X] == T0 + 24 * 3600
    q(market, 98.5, 99.0, T0 + 400)
    mm.tick(T0 + 400)
    assert not mm.orders[X]  # sigue en pausa pasados los 5 min
