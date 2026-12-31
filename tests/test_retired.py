"""Contratos retirados (instrumento-retirado, 31-12-2026): INIT desapareció de OKX con posiciones dentro."""
import asyncio

from edge_lab.ledger import Ledger
from edge_lab.market import MarketState
from edge_lab.retired import RetiredWatch, hl_rows, okx_rows, venue_of
from edge_lab.strategies.market_maker_v2 import MarketMakerV16, SpreadScanner

T0 = 1_797_000_000.0
X = "INIT-USDT-SWAP"


class FakeRest:
    async def swap_specs(self):
        return {X: {"ct": 1.0, "tick": 0.0001}}

    async def swap_tickers(self):
        return [{"inst": X, "bid": 0.2, "ask": 0.2002, "vol_usd": 10e6}]


def mm(tmp_path):
    ledger, market = Ledger(tmp_path / "l.sqlite"), MarketState()
    sc = SpreadScanner(ledger)
    asyncio.run(sc.scan(FakeRest(), T0))
    m = MarketMakerV16(ledger, market, sc, 100.0, 0.0002, 0.0005)
    m.account.positions[X] = -10.0
    m.account.cash += 10.0 * 0.2
    m.inv[X] = {"side": "short", "qty": 10.0, "entry_px": 0.2, "entry_ts": T0, "fee": 0.0, "target": 0.199, "spread": 0.003}
    ledger.record_fill(m.name, X, "sell", 10.0, 0.2, 0.0, "maker", T0)
    return ledger, m


def test_parsers():
    live, exp = okx_rows([{"instId": "A-USDT-SWAP", "state": "live", "expTime": ""},
                          {"instId": "B-USDT-SWAP", "state": "live", "expTime": "1797100000000"},
                          {"instId": "C-USDT-SWAP", "state": "expired"}])
    assert live == {"A-USDT-SWAP", "B-USDT-SWAP"} and exp == {"B-USDT-SWAP": 1797100000.0}
    assert hl_rows({"": [{"name": "INIT"}, {"name": "OLD", "isDelisted": True}], "xyz": [{"name": "xyz:EWY"}]}) == {"HL:INIT", "HL:xyz:EWY"}
    assert venue_of(X) == "okx_swap" and venue_of("HL:xyz:EWY") == "hl" and venue_of("ACU-USD_UM_XPERP-310822") == "xperp"
    assert venue_of("PF_XMRUSD") is None


def test_retired_contract_is_closed_at_last_known_price(tmp_path):
    ledger, m = mm(tmp_path)
    w = RetiredWatch(ledger)
    assert m.prices() == {}  # sin precio: así estaba INIT tras el reinicio
    done = w.check({m.name: m}, {"okx_swap": {"BTC-USDT-SWAP"}}, {}, T0 + 3600)
    assert done and done[0]["px"] == 0.2 and done[0]["why"] == "retirado"  # el de la última ejecución apuntada
    assert not m.account.positions.get(X) and X not in m.inv
    trip = ledger.round_trips(m.name)[0]
    assert "retirado" in trip["note"] and trip["exit_px"] == 0.2
    assert m.prices() == {}  # ya no falta ningún precio: el freno y el capital vuelven a funcionar


def test_site_that_did_not_answer_closes_nothing(tmp_path):
    ledger, m = mm(tmp_path)
    assert RetiredWatch(ledger).check({m.name: m}, {}, {}, T0) == []
    assert m.account.positions[X] == -10.0


def test_announced_retirement_blocks_opening_and_closes_one_hour_before(tmp_path):
    ledger, m = mm(tmp_path)
    w = RetiredWatch(ledger)
    exp = {X: T0 + 10 * 3600, "NEW-USDT-SWAP": T0 + 20 * 3600}
    assert w.check({m.name: m}, {"okx_swap": {X, "NEW-USDT-SWAP"}}, exp, T0) == []  # quedan 10 h: aún no cierra
    assert m.cooldown["NEW-USDT-SWAP"] >= T0 + 20 * 3600 and m.cooldown[X] >= T0 + 10 * 3600
    done = w.check({m.name: m}, {"okx_swap": {X}}, exp, T0 + 9.5 * 3600, quote=lambda i: 0.21)
    assert done and done[0]["why"] == "retirada próxima" and done[0]["px"] == 0.21


def test_price_is_kept_on_disk_and_stale_warns(tmp_path):
    ledger, m = mm(tmp_path)
    m.last_prices[X] = 0.25
    w = RetiredWatch(ledger)
    w.remember({m.name: m}, T0)
    assert RetiredWatch(ledger).price(X) == 0.25  # tras un reinicio, desde disco
    m.last_prices.clear()
    assert w.stale({m.name: m}, T0) == []
    assert w.stale({m.name: m}, T0 + 3700) == [m.name]
    assert w.stale({m.name: m}, T0 + 7200) == []  # avisa una vez


def test_funding_extreme_closes_retired_buy(tmp_path):
    from edge_lab.strategies.funding_extreme import FundingExtremeStrategy
    ledger = Ledger(tmp_path / "l.sqlite")
    f = FundingExtremeStrategy(ledger, None, 100.0, 0.0005)
    f._open(X, int(T0), 1, 0.2, -0.01, T0)
    assert X in f.account.positions
    done = RetiredWatch(ledger).check({"funding_extreme": f}, {"okx_swap": {"BTC-USDT-SWAP"}}, {}, T0 + 60)
    assert done and X not in f.st["open"] and not f.account.positions.get(X)
