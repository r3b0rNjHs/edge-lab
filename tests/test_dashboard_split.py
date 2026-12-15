from edge_lab.ledger import Ledger


def test_open_cost_long_short_and_flip(tmp_path):
    led = Ledger(tmp_path / "l.sqlite")
    f = lambda side, q, px: led.record_fill("s", "X", side, q, px, 0.0, "maker", 0.0)
    f("buy", 1, 100); f("buy", 1, 110)          # largo 2 @ 105
    assert led.open_cost("s", "X") == (2, 105)
    f("sell", 1, 120)                            # reduce: el precio medio no cambia
    assert led.open_cost("s", "X") == (1, 105)
    f("sell", 3, 90)                             # da la vuelta: corto 2 @ 90
    assert led.open_cost("s", "X") == (-2, 90)
    f("buy", 2, 80)                              # cierra
    assert led.open_cost("s", "X") == (0.0, 0.0)
