from datetime import datetime, time as dtime
from zoneinfo import ZoneInfo

from edge_lab.ledger import Ledger
from edge_lab.strategies import rsi2 as R
from edge_lab.strategies import world_overnight as W


def day_bar(day, tz, o, c):
    ts = datetime.combine(datetime.strptime(day, "%Y-%m-%d").date(), dtime(0, 0), ZoneInfo(tz)).timestamp()
    return (ts, o, max(o, c), min(o, c), c)


def test_world_overnight_buys_close_sells_next_open(tmp_path):
    led = Ledger(tmp_path / "l.sqlite")
    s = W.WorldOvernightStrategy(led, None, 100.0)
    tz = "Europe/Berlin"
    bars = {"^GDAXI": [day_bar("2026-12-10", tz, 100, 101), day_bar("2026-12-11", tz, 101, 102)]}
    # antes del cierre + retraso: nada
    s.process(bars, W.local_ts("2026-12-11", (17, 30), tz) + 60)
    assert not s.st["open"]
    now = W.local_ts("2026-12-11", (17, 30), tz) + W.PUBLISH_DELAY + 1
    s.process(bars, now)
    assert s.st["open"]["^GDAXI"]["px"] == 102 and s.st["open"]["^GDAXI"]["day"] == "2026-12-11"
    s.process(bars, now + 600)  # no repite
    assert len(led.round_trips(W.NAME)) == 0
    bars["^GDAXI"].append(day_bar("2026-12-14", tz, 103, 103.5))
    s.process(bars, W.local_ts("2026-12-14", (9, 0), tz) + W.PUBLISH_DELAY + 1)
    trips = led.round_trips(W.NAME)
    assert len(trips) == 1 and abs(trips[0]["gross_ret"] - (103 / 102 - 1)) < 1e-12
    assert "^GDAXI" not in s.st["open"]
    assert abs(trips[0]["net_ret"] - (103 / 102 - 1 - W.COST)) < 1e-12


def test_rsi2_enters_on_dip_in_uptrend_and_exits(tmp_path):
    led = Ledger(tmp_path / "l.sqlite")
    s = R.Rsi2Strategy(led, None, 100.0)
    ny = ZoneInfo("America/New_York")
    from datetime import date, timedelta
    d0 = date(2026, 1, 1)
    closes = [100 + i * 0.5 for i in range(220)] + [205, 200]  # tendencia alcista y dos días de caída
    bars = []
    for i, c in enumerate(closes):
        d = d0 + timedelta(days=i)
        bars.append((datetime.combine(d, dtime(0, 0), ny).timestamp(), c, c, c, c))
    last = d0 + timedelta(days=len(closes) - 1)
    now = datetime.combine(last, dtime(16, 0), ny).timestamp() + R.PUBLISH_DELAY + 1
    s.process(bars, now)
    assert s.st["open"] and s.st["open"]["px"] == 200
    for k, c in enumerate([206, 212]):
        d = last + timedelta(days=k + 1)
        bars.append((datetime.combine(d, dtime(0, 0), ny).timestamp(), c, c, c, c))
        s.process(bars, datetime.combine(d, dtime(16, 0), ny).timestamp() + R.PUBLISH_DELAY + 1)
    trips = led.round_trips(R.NAME)
    assert len(trips) == 1 and trips[0]["net_ret"] > 0 and s.st["open"] is None


def test_world_overnight_does_not_book_past_nights(tmp_path):
    led = Ledger(tmp_path / "l.sqlite")
    s = W.WorldOvernightStrategy(led, None, 100.0)
    tz = "Asia/Tokyo"
    bars = {"^N225": [day_bar("2026-12-11", tz, 100, 101)]}  # la vela de hoy aún sin cierre (Yahoo)
    s.process(bars, W.local_ts("2026-12-14", (12, 0), tz))  # lunes a mediodía: la noche del viernes ya pasó
    assert not s.st["open"]
