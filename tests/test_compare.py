from edge_lab.compare import account, report, window
from edge_lab.ledger import Ledger

T0 = 1_766_000_000.0


def fill(ledger, name, start, slope, trips):
    for i in range(0, 101):
        ledger.record_equity(name, start + i * 600, 100 * (1 + slope * i), 0, 0)
    for k, r in enumerate(trips):
        ledger.record_round_trip(strategy=name, inst="X-USDT-SWAP", day="d", status="closed",
                                 entry_ts=start + k * 600, exit_ts=start + k * 600 + 60, net_ret=r)


def test_expectations_and_windows(tmp_path):
    db = tmp_path / "l.sqlite"
    led = Ledger(db)
    fill(led, "market_maker_v4", T0, 0.0003, [0.001] * 50)
    fill(led, "market_maker_v6", T0, 0.0002, [0.001] * 40)
    fill(led, "market_maker_v5", T0, -0.0001, [-0.001] * 40)
    fill(led, "market_maker_v7", T0 + 3000, 0.0003, [0.001] * 30)
    fill(led, "market_maker_v10", T0 + 6000, 0.00075, [0.001] * 20)
    assert window(led, ["market_maker_v4", "market_maker_v7"], T0 + 60000) == (T0 + 3000, T0 + 60000)
    acc = account(led, "market_maker_v5", T0, T0 + 60000)
    assert acc["ret"] < 0 and acc["dd"] < 0
    led.close()
    out = "\n".join(report(db, T0 + 60000, cutoff=T0 + 30000))
    assert "v4 > v6 > v5" in out and "✅ se cumple" in out.split("-- 3.")[0]
    assert "v4 (pausa) / v7 (sin)" in out and "v5 (pausa) / v8 (sin)" in out and "⏳" in out
    sec4 = out.split("-- 4.")[1].split("-- 5.")[0]
    assert "mismo % por operación: ✅" in sec4 and "rentabilidad ×1,5-4: ✅" in sec4
    assert "antes" in out.split("-- 5.")[1]
