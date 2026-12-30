"""v11 (spread ≥ 0,10 %) y gemelo de la v10 en el contado de OKX Europe (ideas mm-v11-spread-10 y mm-v10-spot-eea)."""
import asyncio

import pytest

from edge_lab.ledger import Ledger
from edge_lab.market import MarketState, Quote, Trade
from edge_lab.strategies.market_maker_v2 import (MarketMakerV16Spot, SpotScanner,
                                                 SpreadScanner)

T0 = 1_797_000_000.0


class FakeRest:
    def __init__(self, tickers, specs):
        self.tickers, self.specs = tickers, specs

    async def swap_specs(self):
        return self.specs

    async def swap_tickers(self):
        return self.tickers


class FakeEea:
    async def get(self, path, params):
        if path.endswith("instruments"):
            return [{"instId": "MMT-USDT", "state": "live", "quoteCcy": "USDT", "tickSz": "0.0001"},
                    {"instId": "BTC-EUR", "state": "live", "quoteCcy": "EUR", "tickSz": "1"},
                    {"instId": "OLD-USDT", "state": "suspend", "quoteCcy": "USDT", "tickSz": "0.01"}]
        return [{"instId": "MMT-USDT", "bidPx": "1.0000", "askPx": "1.0020", "volCcy24h": "7000000", "last": "1.001"},
                {"instId": "BTC-EUR", "bidPx": "90000", "askPx": "90200", "volCcy24h": "9000000", "last": "90100"}]


def setup_spot(tmp_path):
    ledger = Ledger(tmp_path / "l.sqlite")
    market = MarketState()
    sc = SpotScanner(ledger)
    asyncio.run(sc.scan(FakeEea(), T0))
    mm = MarketMakerV16Spot(ledger, market, sc, 100.0, 0.0010, 0.0015)
    return ledger, market, sc, mm


def warm(market, mm, X, bid, ask):
    """La v16 mide su volatilidad con ~30 s de precios antes de poner órdenes."""
    for k in range(40, -1, -1):
        market.on_quote(Quote(X, bid, ask, 1.0, 1.0, T0 - k))
        mm.tick(T0 - k)


def test_spot_scanner_only_usdt_usdc_live_pairs(tmp_path):
    _, _, sc, _ = setup_spot(tmp_path)
    assert set(sc.specs) == {"MMT-USDT"} and sc.specs["MMT-USDT"]["ct"] == 1.0
    assert sc.selected == ["MMT-USDT"]


def test_spot_twin_only_buys_to_open_and_sells_at_v16_target(tmp_path):
    ledger, market, sc, mm = setup_spot(tmp_path)
    X = "MMT-USDT"
    warm(market, mm, X, 1.0000, 1.0020)
    assert set(mm.orders[X]) == {"buy"}  # nunca abre vendiendo
    assert mm.orders[X]["buy"].px == pytest.approx(1.0001)
    # una compra del mercado al otro lado del spread no nos ejecuta nada: en contado no se abre en corto
    market.on_trade(Trade(X, 1.0019, 1e6, "buy", T0 + 1))
    assert mm.account.positions.get(X, 0.0) == 0.0
    # alguien vende a 1.0001: compramos
    market.on_trade(Trade(X, 1.0001, 1e6, "sell", T0 + 2))
    assert mm.account.positions[X] > 0
    # objetivo: el de la v10 (ask − tick = 1.0019) salvo que no cubra 2,5 veces la comisión maker; aquí manda ese mínimo
    floor = 1.0001 * (1 + 2.5 * 0.0010)
    assert mm.inv[X]["target"] == pytest.approx(max(1.0019, floor))
    mm.tick(T0 + 3)
    assert mm.orders[X]["sell"].px == pytest.approx(max(1.0019, floor))
    market.on_trade(Trade(X, 1.0030, 1e6, "buy", T0 + 4))
    trip = ledger.round_trips("market_maker_v16_spot")[0]
    assert trip["note"] == "long maker" and trip["net_ret"] > 0


def test_spot_twin_target_uses_ask_when_spread_is_wide(tmp_path):
    ledger, market, sc, mm = setup_spot(tmp_path)
    X = "MMT-USDT"
    warm(market, mm, X, 1.0000, 1.0100)  # 1 %: el ask manda sobre el mínimo
    market.on_trade(Trade(X, 1.0001, 1e6, "sell", T0 + 1))
    assert mm.inv[X]["target"] == pytest.approx(1.0099)
    assert "sell" not in mm.orders[X] or mm.orders[X]["sell"].qty > 0  # la orden auxiliar no queda colgada


def test_director_has_no_real_module_for_spot():
    from edge_lab.director import real_executor
    assert real_executor("OKX Europe: contado (MiCA)") is None
    assert real_executor("OKX Europe: X-Perps (MiFID II)") == "OKX Europe"


def test_v22_scanner_accepts_10bp_that_v16_rejects(tmp_path):
    """v22 (mm-v16-spread-10): la v16 con su propio escáner de 10 pb, que sigue al principal sin llamar más a OKX."""
    from edge_lab.strategies.market_maker_v2 import LowSpreadScanner, MarketMakerV16, MarketMakerV22
    ledger = Ledger(tmp_path / "l.sqlite")
    rest = FakeRest([{"inst": "A-USDT-SWAP", "bid": 100.0, "ask": 100.13, "vol_usd": 10e6}],
                    {"A-USDT-SWAP": {"ct": 1.0, "tick": 0.01}})  # ≈ 11 pb por dentro
    main = SpreadScanner(ledger)
    asyncio.run(main.scan(rest, T0))
    low = LowSpreadScanner(ledger)
    assert main.selected == [] and low.follow(main, T0) == ["A-USDT-SWAP"]
    assert low.KEY != main.KEY and ledger.kv_get(low.KEY)["scans"] == 1
    mm = MarketMakerV22(ledger, MarketState(), low, 100.0, 0.0002, 0.0005)
    base = MarketMakerV16.DEFAULT_CFG
    assert mm.name == "market_maker_v22" and mm.cfg.min_inner_bp == 10.0
    assert (mm.cfg.stop_bp, mm.cfg.max_hold_secs, mm.cfg.lot_cap_frac, mm.cfg.vol_widen_k) == \
        (base.stop_bp, base.max_hold_secs, base.lot_cap_frac, base.vol_widen_k)
