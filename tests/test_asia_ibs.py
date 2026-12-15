from datetime import datetime, time as dtime
from zoneinfo import ZoneInfo

from edge_lab.ledger import Ledger
from edge_lab.strategies import asia_overnight as A
from edge_lab.strategies import ibs as I
from edge_lab.strategies import world_overnight as W

NY = ZoneInfo("America/New_York")


def bar(day, tz, o, h, l, c):
    ts = datetime.combine(datetime.strptime(day, "%Y-%m-%d").date(), dtime(0, 0), ZoneInfo(tz)).timestamp()
    return (ts, o, h, l, c)


def test_asia_overnight_is_separate_account_and_uses_own_markets(tmp_path):
    led = Ledger(tmp_path / "l.sqlite")
    world = W.WorldOvernightStrategy(led, None, 100.0)
    asia = A.AsiaOvernightStrategy(led, None, 100.0)
    tz = "Asia/Seoul"
    bars = {"^KS11": [bar("2026-12-10", tz, 100, 101, 99, 100), bar("2026-12-11", tz, 100, 101, 99, 100)],
            "^GDAXI": []}
    now = W.local_ts("2026-12-11", (15, 30), tz) + W.PUBLISH_DELAY + 1
    asia.process(bars, now)
    world.process(bars, now)
    assert "^KS11" in asia.st["open"] and not world.st["open"]
    # la mitad del capital por mercado (dos mercados libres)
    assert abs(asia.st["open"]["^KS11"]["qty"] * 100 - 50 / (1 + A.AsiaOvernightStrategy.COST / 2)) < 1e-9
    bars["^KS11"].append(bar("2026-12-14", tz, 101, 101, 101, 101))
    asia.process(bars, W.local_ts("2026-12-14", (9, 0), tz) + W.PUBLISH_DELAY + 1)
    trips = led.round_trips("asia_overnight")
    assert len(trips) == 1 and abs(trips[0]["net_ret"] - (0.01 - 0.0002)) < 1e-12
    assert led.round_trips("world_overnight") == []


def test_ibs_buys_low_close_holds_while_low_and_sells(tmp_path):
    led = Ledger(tmp_path / "l.sqlite")
    s = I.IbsStrategy(led, None, 100.0)
    tz = "America/New_York"
    days = ["2026-12-07", "2026-12-08", "2026-12-09", "2026-12-10"]
    # IBS: 0.8 (nada), 0.1 (compra), 0.2 (sigue), 0.9 (vende)
    seq = [(100, 110, 90, 106), (100, 110, 90, 92), (100, 110, 90, 94), (100, 110, 90, 108)]
    bars = []
    for d, (o, h, l, c) in zip(days, seq):
        bars.append(bar(d, tz, o, h, l, c))
        t = I.close_ts(d)
        s.process({"QQQ": list(bars)}, t + 60)  # antes de publicarse: nada
        s.process({"QQQ": list(bars)}, t + I.PUBLISH_DELAY + 1)
        s.process({"QQQ": list(bars)}, t + I.PUBLISH_DELAY + 120)  # no repite
        if d == "2026-12-08":
            assert s.st["open"]["QQQ"]["px"] == 92
        if d == "2026-12-09":
            assert s.st["open"]["QQQ"]["day"] == "2026-12-08"
    trips = led.round_trips(I.NAME)
    assert len(trips) == 1 and abs(trips[0]["net_ret"] - (108 / 92 - 1 - 2 * I.COST_SIDE)) < 1e-12
    assert not s.st["open"]


def test_ibs_never_trades_stale_close(tmp_path):
    led = Ledger(tmp_path / "l.sqlite")
    s = I.IbsStrategy(led, None, 100.0)
    b = [bar("2026-12-11", "America/New_York", 100, 110, 90, 91)]
    s.process({"QQQ": b}, I.close_ts("2026-12-11") + I.MAX_AGE + 60)  # el lunes, con el cierre del viernes
    assert not s.st["open"]


def test_ibs_valuation_ignores_after_hours_glitch(tmp_path):
    led = Ledger(tmp_path / "l.sqlite")
    s = I.IbsStrategy(led, None, 100.0)
    tz = "America/New_York"
    d = "2026-12-14"
    t = I.close_ts(d)
    s.process({"QQQ": [bar(d, tz, 100, 110, 90, 92)]}, t + I.PUBLISH_DELAY + 1)
    assert s.st["open"]["QQQ"]["px"] == 92
    # de madrugada Yahoo devuelve otro cierre para el mismo día: se sigue valorando con el oficial
    s.process({"QQQ": [bar(d, tz, 100, 110, 90, 95)]}, t + 6 * 3600)
    assert s.prices()["QQQ"] == 92
    # vela del día siguiente antes de la apertura: se ignora; ya en sesión, cuenta
    nxt = [bar(d, tz, 100, 110, 90, 92), bar("2026-12-15", tz, 93, 93, 93, 93)]
    s.process({"QQQ": nxt}, I.close_ts("2026-12-15") - 8 * 3600)
    assert s.prices()["QQQ"] == 92
    s.process({"QQQ": nxt}, I.close_ts("2026-12-15") - 3600)
    assert s.prices()["QQQ"] == 93
