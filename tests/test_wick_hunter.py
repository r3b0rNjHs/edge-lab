from edge_lab.ledger import Ledger
from edge_lab.strategies import wick_hunter as W


def test_buys_only_when_low_goes_below_limit_and_sells_after_60_min(tmp_path):
    led = Ledger(tmp_path / "l.sqlite")
    s = W.WickHunter(led, None, 100.0, coins=["BTC"])
    t0 = 1_800_000_000 - 1_800_000_000 % 60
    assert s.process("BTC", t0, 99.0, 100.0, t0 + 63) is None  # primer minuto: no hay cierre anterior
    assert s.process("BTC", t0 + 60, 97.0, 98.0, t0 + 123) is None  # toca −3 % exacto: no se llena
    assert s.process("BTC", t0 + 120, 95.0, 96.0, t0 + 183) == "buy"  # 98 × 0,97 = 95,06 > 95
    op = s.st["open"]["BTC"]
    assert abs(op["px"] - 95.06) < 1e-9 and abs(op["qty"] * op["px"] - 10.0) < 1e-6  # 10 % del capital
    for m in range(1, 60):
        assert s.process("BTC", t0 + 120 + 60 * m, 96.0, 97.0, t0 + 183 + 60 * m) is None
    assert s.process("BTC", t0 + 120 + 3600, 99.0, 100.0, t0 + 3783) == "sell"
    trip = led.round_trips("cazar_mechas")[0]
    assert abs(trip["net_ret"] - (100 * (1 - W.SLIP) / 95.06 - 1 - s.MAKER - s.TAKER)) < 1e-12
    assert "BTC" not in s.st["open"] and s.account.positions == {}


def test_notional_never_above_capital_and_gap_blocks_entry(tmp_path):
    led = Ledger(tmp_path / "l.sqlite")
    coins = [f"C{i}" for i in range(12)]
    s = W.WickHunter(led, None, 100.0, coins=coins)
    t0 = 1_800_000_000 - 1_800_000_000 % 60
    for c in coins:
        s.process(c, t0, 99.0, 100.0, t0)
    s.process("C0", t0 + 180, 50.0, 60.0, t0)  # falta el minuto de en medio: no compra
    assert "C0" not in s.st["open"]
    for c in coins[1:]:
        s.process(c, t0 + 60, 90.0, 95.0, t0 + 63)
    assert len(s.st["open"]) == 10  # 10 × 10 %: la 11.ª ya no cabe
    assert s.account.cash >= -1e-9


def test_size_variants_half_and_brake(tmp_path):
    led = Ledger(tmp_path / "l.sqlite")
    half = W.WickHunterXPerpHalf(led, None, 100.0, coins=["A"])
    brake = W.WickHunterXPerpBrake(led, None, 100.0, coins=[f"C{i}" for i in range(8)])
    t0 = 1_800_000_000 - 1_800_000_000 % 60
    half.process("A", t0, 99.0, 100.0, t0)
    assert half.process("A", t0 + 60, 90.0, 95.0, t0 + 63) == "buy"
    assert abs(half.st["open"]["A"]["qty"] * half.st["open"]["A"]["px"] - 5.0) < 1e-6
    for i in range(8):
        brake.process(f"C{i}", t0, 99.0, 100.0, t0)
    acts = [brake.process(f"C{i}", t0 + 60, 90.0, 95.0, t0 + 63) for i in range(8)]
    assert acts.count("buy") == 5 and brake.st["braked"] == 3


def test_ladder_buys_more_in_deeper_wicks_and_sells_each_tier(tmp_path):
    led = Ledger(tmp_path / "l.sqlite")
    lad = W.WickHunterXPerpLadder(led, None, 100.0, coins=["A"])
    t0 = 1_800_000_000 - 1_800_000_000 % 60
    lad.process("A", t0, 99.0, 100.0, t0)
    assert lad.process("A", t0 + 60, 96.0, 97.0, t0 + 63) == "buy"  # solo −3 %
    lad.process("A", t0 + 120, 96.5, 97.0, t0 + 123)
    assert lad.process("A", t0 + 180, 88.0, 90.0, t0 + 183) == "buy,buy"  # −5 % y −8 % del cierre anterior (97); −3 % ya ocupado
    ws = sorted(round(o["w"], 2) for o in lad.st["open"].values())
    assert ws == [0.05, 0.1, 0.2]
    acts = [lad.process("A", t0 + 60 * m, 95.0, 96.0, t0 + 60 * m + 3) for m in range(4, 70)]
    assert ",".join(a for a in acts if a).split(",").count("sell") == 3 and not lad.st["open"]


def _lever(tmp_path):
    led = Ledger(tmp_path / "l.sqlite")
    return W.WickHunterXPerpLever(led, None, 100.0, coins=["BTC", "A", "B"])


def test_lever_buys_3x_in_calm_and_1x_when_btc_falls(tmp_path):
    lv = _lever(tmp_path)
    t0 = 1_800_000_000 - 1_800_000_000 % 60
    for m in range(20):  # BTC tranquilo
        lv.process("BTC", t0 + 60 * m, 100.0, 100.0, t0 + 60 * m)
        lv.process("A", t0 + 60 * m, 100.0, 100.0, t0 + 60 * m)
    t = t0 + 60 * 20
    lv.process("BTC", t, 100.0, 100.0, t)
    assert lv.process("A", t, 90.0, 95.0, t + 3) == "buy"
    op = lv.st["open"]["A"]
    assert op["L"] == 3 and abs(op["margin"] - 50.0) < 1e-6 and abs(op["qty"] * op["px"] - 150.0) < 1e-6
    # B: otra moneda tuvo mecha hace < 30 min → sin calma → 1×, con el margen que queda
    lv.process("B", t, 100.0, 100.0, t)
    assert lv.process("B", t + 60, 90.0, 95.0, t + 63) == "buy"
    assert lv.st["open"]["B"]["L"] == 1 and 45.0 < lv.st["open"]["B"]["margin"] <= 50.0  # el que queda, valorado a precio de ahora


def test_lever_liquidation_loses_the_margin(tmp_path):
    lv = _lever(tmp_path)
    t0 = 1_800_000_000 - 1_800_000_000 % 60
    for m in range(20):
        lv.process("BTC", t0 + 60 * m, 100.0, 100.0, t0 + 60 * m)
        lv.process("A", t0 + 60 * m, 100.0, 100.0, t0 + 60 * m)
    t = t0 + 60 * 20
    lv.process("BTC", t, 100.0, 100.0, t)
    lv.process("A", t, 96.0, 97.0, t + 3)  # compra a 97 con 3×
    px = lv.st["open"]["A"]["px"]
    assert lv.process("A", t + 60, px * 0.66, px * 0.7, t + 63) == "sell"
    assert lv.st["liqs"] == 1 and not lv.st["open"]
    assert 48.0 < lv.equity() < 51.0  # se pierde el margen (50) y poco más en comisiones


def test_lever_ratchet_sets_aside_half_of_the_gain(tmp_path):
    lv = _lever(tmp_path)
    lv.account.cash = 250.0  # el capital que se opera ya pasó de 2 × 100
    t0 = 1_800_000_000 - 1_800_000_000 % 60
    lv.process("A", t0, 100.0, 100.0, t0)
    lv.process("A", t0 + 60, 90.0, 95.0, t0 + 63)
    assert abs(lv.st["safe"] - 75.0) < 1e-6 and abs(lv.st["base"] - 175.0) < 1e-6
    assert lv.st["open"]["A"]["L"] == 1  # sin datos de BTC, sin calma
