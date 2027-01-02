"""Listados de Binance en papel: la primera vuelta no opera, entra en corto 4 h, apunta sombras y no entra tarde."""
from edge_lab.ledger import Ledger
from edge_lab.strategies.listing_binance import HOLD, ListingBinanceStrategy, parse_title

T = 1_797_494_400
I = "AAA-USDT-SWAP"
OLD = [("Binance Will List Old (OLD)", T - 86400)]


def strat(tmp_path):
    s = ListingBinanceStrategy(Ledger(tmp_path / "l.sqlite"), http=None, capital=100.0, taker_fee=0.0005)
    s.process(OLD, {"OLD-USDT-SWAP": 1.0}, T - 600)  # primera vuelta: solo mira
    return s


def test_parse_title():
    assert parse_title("Binance Will List Aaa (AAA) and Bbb (BBB) with Seed Tag") == ["AAA", "BBB"]
    assert parse_title("Binance Futures Will Launch USDⓈ-M AAAUSDT Perpetual Contract") == ["AAA"]
    assert parse_title("Binance Will Delist XYZ (XYZ)") == []


def test_first_run_does_not_trade(tmp_path):
    s = strat(tmp_path)
    assert s.st["open"] == {} and s.st["shadow"] == []


def test_short_4h_and_shadows(tmp_path):
    s = strat(tmp_path)
    s.process(OLD + [("Binance Will List Aaa (AAA)", T)], {I: 1.0}, T + 60)
    assert s.st["open"][I]["qty"] == 10.0 and len(s.st["shadow"]) == 3
    s.process(OLD + [("Binance Will List Aaa (AAA)", T)], {I: 1.1}, T + 60 + 3600)  # sombras de 15 min y 1 h
    assert {x["h"] for x in s.st["shadow_done"]} == {"15 min", "1 h"}
    s.process([], {I: 0.9}, T + 60 + HOLD)
    trip = s.ledger.round_trips("listing_binance")[0]
    assert abs(trip["gross_ret"] - 0.1) < 1e-9 and I not in s.st["open"]
    assert abs(s.account.cash - (100 + trip["net_ret"] * 10)) < 0.01
    tab = {(r["h"], r["lado"]): r for r in s.shadow_table()}
    assert tab[("4 h", "corto")]["n"] == 1 and tab[("4 h", "corto")]["media"] > 0.09


def test_late_or_missing_on_okx(tmp_path):
    s = strat(tmp_path)
    s.process(OLD + [("Binance Will List Aaa (AAA)", T)], {I: 1.0}, T + 400)  # visto tarde
    s.process(OLD + [("Binance Will List Zzz (ZZZ)", T + 500)], {I: 1.0}, T + 520)  # no está en OKX
    assert s.st["open"] == {} and s.st["skipped"] == 1


def test_counts_good_empty_and_failed_reads(tmp_path):
    import asyncio

    s = strat(tmp_path)
    answers = [[("Binance Will List Foo (FOO)", 1000.0)], [], RuntimeError("451 geo")]

    async def arts():
        a = answers.pop(0)
        if isinstance(a, Exception):
            raise a
        return a

    async def px():
        return {}
    s.articles, s.okx_prices = arts, px
    asyncio.run(s.step(1100.0))
    asyncio.run(s.step(1160.0))
    try:
        asyncio.run(s.step(1220.0))
    except RuntimeError:
        pass
    lec = s.summary(1300.0)["lectura"]
    assert (lec["bien"], lec["vacias"], lec["errores"]) == (1, 1, 1)
    assert lec["anuncio_mas_nuevo"] == 1000.0 and "451" in lec["ultimo_error"]
