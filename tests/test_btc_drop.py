import math

from edge_lab.ledger import Ledger
from edge_lab.strategies.btc_drop import BtcDropHunter, BtcDropHunter240, beta_from


def _setup(tmp_path, cls=BtcDropHunter):
    led = Ledger(tmp_path / "l.sqlite")
    s = cls(led, None, 100.0, coins=["ETH", "SOL", "XRP"])
    s.st["beta"] = {"ETH": 1.0, "SOL": 1.5, "XRP": 1.0}
    return s


def _minute(s, ts, px):
    for coin, p in px.items():
        s.add_close(coin, ts, p)


def test_buys_only_the_ones_that_fall_more_than_their_beta_and_sells_at_60(tmp_path):
    s = _setup(tmp_path)
    t0 = 1_800_000_000 // 60 * 60
    _minute(s, t0, {"BTC": 100, "ETH": 100, "SOL": 100, "XRP": 100})
    t = t0 + 15 * 60
    # BTC −2 %; ETH −2,5 % (−0,5 % de más), SOL −4 % (con beta 1,5 le tocaba −3 %: −1 % de más), XRP −5 % (−3 % de más)
    _minute(s, t, {"BTC": 98, "ETH": 97.5, "SOL": 96, "XRP": 95})
    acts = s.process_minute(t, t)
    assert sorted(acts) == ["buy:SOL", "buy:XRP"]
    assert abs(s.st["open"]["XRP"]["w"] - 1 / 3) < 1e-9   # como mucho un tercio del capital por moneda
    # otra caída 10 min después: dentro de las 6 h, no cuenta
    _minute(s, t0 + 10 * 60, {"BTC": 100}); _minute(s, t + 10 * 60, {"BTC": 97})
    assert s.process_minute(t + 10 * 60, t + 600) == []
    _minute(s, t + 60 * 60, {"BTC": 99, "ETH": 99, "SOL": 99, "XRP": 99})
    assert sorted(s.process_minute(t + 3600, t + 3600)) == ["sell:SOL", "sell:XRP"]
    assert s.st["open"] == {} and s.account.positions.get("okx:XRP", 0) == 0


def test_no_event_if_btc_falls_less(tmp_path):
    s = _setup(tmp_path, BtcDropHunter240)
    t0 = 1_800_000_000 // 60 * 60
    _minute(s, t0, {"BTC": 100, "XRP": 100})
    _minute(s, t0 + 900, {"BTC": 98.6, "XRP": 90})
    assert s.process_minute(t0 + 900, t0 + 900) == [] and s.st["events"] == []


def test_beta_from_hours():
    btc, alt = {}, {}
    pb = pa = 100.0
    for h in range(700):
        r = 0.01 * math.sin(h * 1.7)
        pb *= math.exp(r); pa *= math.exp(2 * r)
        btc[h * 3600], alt[h * 3600] = pb, pa
    assert abs(beta_from(btc, alt) - 2.0) < 1e-6
    assert beta_from(btc, {k: v for k, v in alt.items() if k < 500 * 3600}) is None
