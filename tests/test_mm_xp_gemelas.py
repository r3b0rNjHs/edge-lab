"""Las tres gemelas de las flaquezas del real (2-1-2027): tope por lado, pausa si BTC cae y aguantar solo lo propio."""
import asyncio

import pytest

from edge_lab.ledger import Ledger
from edge_lab.market import MarketState, Quote
from edge_lab.strategies.market_maker_v2 import (MMOrder, MarketMakerV16XPerp, MarketMakerV16XPerpBTC, MarketMakerV16XPerpCorte,
                                                 MarketMakerV16XPerpLado, MarketMakerV16XPerpLibro, MarketMakerV16XPerpPropio, SpreadScanner)

T0 = 1_797_000_000.0
X, Y = "A-USD_UM_XPERP-1", "B-USD_UM_XPERP-1"


class FakeRest:
    async def swap_specs(self):
        return {X: {"ct": 1.0, "tick": 0.01}, Y: {"ct": 1.0, "tick": 0.01}}

    async def swap_tickers(self):
        return [{"inst": i, "bid": 100.0, "ask": 100.2, "vol_usd": 10e6} for i in (X, Y)]


def make(tmp_path, cls, **kw):
    ledger, market = Ledger(tmp_path / "l.sqlite"), MarketState()
    sc = SpreadScanner(ledger)
    asyncio.run(sc.scan(FakeRest(), T0))
    return cls(ledger, market, sc, 100.0, 0.0002, 0.0005, **kw), market


@pytest.fixture
def both_sides(monkeypatch):
    """La v16_xp pone una compra y una venta de 0,3 (lo que hay debajo de la capa de cada gemela: aquí no se prueba)."""
    def quote(self, inst, q, orders, now):
        orders["buy"] = MMOrder("buy", q.bid, 0.3, now, queue=0.0)
        orders["sell"] = MMOrder("sell", q.ask, 0.3, now, queue=0.0)
    monkeypatch.setattr(MarketMakerV16XPerp, "_quote_flat", quote)


def hold(m, inst, qty, px):
    m.account.positions[inst] = qty
    m.account.cash -= qty * px
    m.last_prices[inst] = px
    m.inv[inst] = {"side": "long" if qty > 0 else "short", "qty": abs(qty), "entry_px": px, "entry_ts": T0, "fee": 0.0,
                   "target": px * (1.003 if qty > 0 else 0.997), "spread": 0.003}


def test_twins_are_v16_xp_and_wired():
    from edge_lab import compare, director, registry, summary
    for cls in (MarketMakerV16XPerpLado, MarketMakerV16XPerpBTC, MarketMakerV16XPerpPropio, MarketMakerV16XPerpCorte,
                MarketMakerV16XPerpLibro):
        assert issubclass(cls, MarketMakerV16XPerp) and cls.DEFAULT_CFG == MarketMakerV16XPerp.DEFAULT_CFG
        assert cls.name in compare.VERSIONS and cls.name in director.META and cls.name in summary.LABELS
        assert any(cls.name in v for v in vars(registry).values() if isinstance(v, dict))
    assert (MarketMakerV16XPerpLado.SIDE_CAP, MarketMakerV16XPerpBTC.BTC_DROP) == (0.5, -0.02)  # fijado antes de arrancar
    assert (MarketMakerV16XPerpPropio.OWN_MIN, MarketMakerV16XPerpPropio.BTC_MIN, MarketMakerV16XPerpPropio.MKT_SHARE) == (0.03, 0.015, 0.5)


def test_side_cap_trims_then_drops_buys_keeps_sells(tmp_path, both_sides):
    m, _ = make(tmp_path, MarketMakerV16XPerpLado)
    q = Quote(X, 100.0, 100.2, 1.0, 1.0, T0)
    o = {}
    m._quote_flat(X, q, o, T0)
    assert o["buy"].qty == 0.3 and o["sell"].qty == 0.3           # nada abierto: como la v16_xp
    hold(m, Y, 0.43, 100.0)                                       # 43 $ comprados; tope = 0,5 · 0,9 · 100 = 45 $
    o = {}
    m._quote_flat(X, q, o, T0)
    assert "buy" not in o and o["sell"].qty == 0.3                # caben 2 $ (< 1/4 del lote): sin compra; la venta sigue
    m.account.positions[Y], m.account.cash = 0.3, 100.0 - 30.0
    o = {}
    m._quote_flat(X, q, o, T0)
    assert o["buy"].qty == pytest.approx((0.5 * 0.9 * 100.0 - 30.0) / 100.1, rel=1e-3) and o["sell"].qty == 0.3  # recortada


def test_btc_pause_only_blocks_buys_and_needs_an_hour(tmp_path, both_sides):
    btc = {"px": 50_000.0}
    m, _ = make(tmp_path, MarketMakerV16XPerpBTC, btc_source=lambda: btc["px"])
    q = Quote(X, 100.0, 100.2, 1.0, 1.0, T0)
    m._btc_note(T0)
    o = {}
    m._quote_flat(X, q, o, T0)
    assert "buy" in o and m.counters["btc.sin_datos_secs"] == 1  # sin una hora de BTC: como la v16_xp
    for k in range(62):
        btc["px"] = 50_000.0 * (1 - 0.03 * k / 61)
        m._btc_note(T0 + 60 * k)
    t = T0 + 60 * 61
    assert m.btc_ret_1h(t) == pytest.approx(-0.0295, abs=1e-3)
    o = {}
    m._quote_flat(X, q, o, t)
    assert "buy" not in o and "sell" in o and m.counters["btc.pausa_compra_secs"] == 1
    btc["px"] = 50_000.0
    m._btc_note(t + 1)
    o = {}
    m._quote_flat(X, q, o, t + 1)
    assert "buy" in o                                              # BTC ya no cae en la hora: vuelve a comprar


def feed(m, market, mids, t0, btc, btcs):
    for k, (mid, b) in enumerate(zip(mids, btcs)):
        btc["px"] = b
        market.on_quote(Quote(X, mid - 0.05, mid + 0.05, 1.0, 1.0, t0 + k))
        m.tick(t0 + k)


def test_propio_closes_when_btc_explains_the_fall_holds_when_own(tmp_path):
    btc = {"px": 50_000.0}
    m, market = make(tmp_path, MarketMakerV16XPerpPropio, btc_source=lambda: btc["px"])
    m._btc_note(T0)
    hold(m, X, 0.3, 100.0)
    m.on_entry(X, 1, T0)
    assert m.inv[X]["btc0"] == 50_000.0
    feed(m, market, [96.0] * 3, T0 + 1, btc, [48_500.0] * 3)      # −4 % la moneda, −3 % BTC: es del mercado → cierra
    assert not m.account.positions.get(X) and m.counters["taker.mercado"] == 1

    (tmp_path / "b").mkdir()
    btc["px"] = 50_000.0
    m, market = make(tmp_path / "b", MarketMakerV16XPerpPropio, btc_source=lambda: btc["px"])
    m._btc_note(T0)
    hold(m, X, 0.3, 100.0)
    m.on_entry(X, 1, T0)
    feed(m, market, [90.0] * 3, T0 + 1, btc, [49_000.0] * 3)      # −10 % la moneda, −2 % BTC: es suya → aguanta
    assert m.account.positions.get(X, 0.0) > 0 and "taker.mercado" not in m.counters

    (tmp_path / "c").mkdir()
    btc["px"] = 50_000.0
    m, market = make(tmp_path / "c", MarketMakerV16XPerpPropio, btc_source=lambda: btc["px"])
    m._btc_note(T0)
    hold(m, X, -0.3, 100.0)
    m.on_entry(X, -1, T0)
    feed(m, market, [104.0] * 3, T0 + 1, btc, [51_500.0] * 3)     # vendidos: la moneda +4 % y BTC +3 % → cierra
    assert not m.account.positions.get(X)


def test_propio_without_entry_btc_behaves_like_v16_xp(tmp_path):
    btc = {"px": 48_000.0}
    m, market = make(tmp_path, MarketMakerV16XPerpPropio, btc_source=lambda: btc["px"])
    hold(m, X, 0.3, 100.0)                                         # abierta antes de arrancar: sin «btc0»
    feed(m, market, [96.0] * 3, T0 + 1, btc, [46_000.0] * 3)
    assert m.account.positions.get(X, 0.0) > 0 and "taker.mercado" not in m.counters


def test_corte_looks_once_at_60s(tmp_path):
    btc = {"px": 50_000.0}
    m, market = make(tmp_path, MarketMakerV16XPerpCorte)
    hold(m, X, 0.3, 100.0)
    feed(m, market, [99.8] * 59, T0 + 1, btc, [0] * 59)          # −20 pb antes del minuto: no mira todavía
    assert m.account.positions.get(X, 0.0) > 0 and not m.inv[X].get("corte_visto")
    feed(m, market, [99.7] * 3, T0 + 60, btc, [0] * 3)           # al minuto, cerrar daría 99,65: −35 pb → corta
    assert not m.account.positions.get(X) and m.counters["taker.corte60"] == 1

    (tmp_path / "b").mkdir()
    m, market = make(tmp_path / "b", MarketMakerV16XPerpCorte)
    hold(m, X, 0.3, 100.0)
    feed(m, market, [99.9] * 62, T0 + 1, btc, [0] * 62)           # al minuto −15 pb: sigue
    assert m.inv[X]["corte_visto"] and m.account.positions.get(X, 0.0) > 0
    feed(m, market, [99.0] * 30, T0 + 63, btc, [0] * 30)          # luego cae más: ya no corta (solo mira una vez)
    assert m.account.positions.get(X, 0.0) > 0 and "taker.corte60" not in m.counters


def test_libro_drops_the_side_with_the_book_against(tmp_path, both_sides):
    m, _ = make(tmp_path, MarketMakerV16XPerpLibro)
    assert MarketMakerV16XPerpLibro.IMB_MIN == 0.945  # fijado antes de arrancar
    for bsz, asz, left in ((1.0, 1.0, {"buy", "sell"}), (1.0, 99.0, {"sell"}), (99.0, 1.0, {"buy"}), (1.0, 30.0, {"buy", "sell"})):
        o = {}
        m._quote_flat(X, Quote(X, 100.0, 100.2, bsz, asz, T0), o, T0)
        assert set(o) == left, (bsz, asz)
    o = {}
    m._quote_flat(X, Quote(X, 100.0, 100.2, 0.0, 0.0, T0), o, T0)  # sin tamaños: como la v16_xp
    assert set(o) == {"buy", "sell"} and m.counters["libro.sin_tamano_secs"] == 1
