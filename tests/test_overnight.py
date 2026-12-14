import pytest

from edge_lab.ledger import Ledger
from edge_lab.strategies.overnight import COST, LEGS, OvernightStrategy, at


def bars_for(days, px_close, px_open, sym_scale=1.0):
    """Velas de 9:30 (apertura px_open[d]) y 15:55 (cierre px_close[d]) para cada día."""
    out = []
    for d in days:
        out.append((at(d, 9, 30), px_open[d] * sym_scale, 0, 0, px_open[d] * sym_scale))
        out.append((at(d, 15, 55), px_close[d] * sym_scale, 0, 0, px_close[d] * sym_scale))
    return out


def all_bars(days, close, open_, fut_open=None):
    b = {}
    for sym, (_, etf) in LEGS.items():
        b[sym] = bars_for(days, close, fut_open or open_)
        b[etf] = bars_for(days, close, open_, 0.1)
    return b


def make(tmp_path):
    return OvernightStrategy(Ledger(tmp_path / "l.sqlite"), yahoo=None, capital=100.0)


FRI, MON = "2026-12-11", "2026-12-14"


def test_buys_at_close_sells_at_next_open(tmp_path):
    s = make(tmp_path)
    close = {FRI: 100.0, MON: 103.0}
    open_ = {FRI: 99.0, MON: 101.0}
    s.process(all_bars([FRI], close, open_), at(FRI, 16, 30))
    assert s.st["open"]["day"] == FRI and len(s.account.positions) == 3
    # el lunes a las 9:40 aún no está publicada la vela: no vende
    s.process(all_bars([FRI, MON], close, open_), at(MON, 9, 40))
    assert s.st["open"] is not None
    s.process(all_bars([FRI, MON], close, open_), at(MON, 10, 0))
    trips = s.ledger.round_trips("overnight")
    assert len(trips) == 3
    assert trips[0]["net_ret"] == pytest.approx(0.01 - COST)
    assert trips[0]["ideal_ret"] == pytest.approx(0.01)  # referencia ETF
    assert not s.account.positions
    assert s.account.cash == pytest.approx(100 * 1.01 - 100 * COST, rel=1e-6)
    # el lunes al cierre vuelve a comprar
    s.process(all_bars([FRI, MON], close, open_), at(MON, 16, 30))
    assert s.st["open"]["day"] == MON


def test_contract_roll_uses_reference(tmp_path):
    s = make(tmp_path)
    close = {FRI: 100.0, MON: 100.0}
    open_ = {FRI: 100.0, MON: 100.5}
    fut_open = {FRI: 100.0, MON: 98.0}  # salto por cambio de contrato
    s.process(all_bars([FRI], close, open_, fut_open), at(FRI, 16, 30))
    s.process(all_bars([FRI, MON], close, open_, fut_open), at(MON, 10, 0))
    t = s.ledger.round_trips("overnight")[0]
    assert t["gross_ret"] == pytest.approx(0.005)
    assert "cambio de contrato" in t["note"]


def test_no_double_entry_same_day(tmp_path):
    s = make(tmp_path)
    close, open_ = {FRI: 100.0}, {FRI: 100.0}
    s.process(all_bars([FRI], close, open_), at(FRI, 16, 30))
    s.process(all_bars([FRI], close, open_), at(FRI, 17, 0))
    assert len(s.ledger.fills("overnight")) == 3


def test_summary(tmp_path):
    s = make(tmp_path)
    close = {FRI: 100.0, MON: 100.0}
    open_ = {FRI: 100.0, MON: 101.0}
    s.process(all_bars([FRI], close, open_), at(FRI, 16, 30))
    s.process(all_bars([FRI, MON], close, open_), at(MON, 10, 0))
    out = s.summary(at(MON, 10, 0))
    assert out["nights"] == 1 and out["tracking"] == pytest.approx(0.0)
    assert set(out["by_inst"]) == {"MNQ", "M2K", "MGC"}
