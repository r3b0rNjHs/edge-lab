import math
import sqlite3
from datetime import datetime, timezone

from edge_lab.feed import parse_ws_message
from edge_lab.market import Liquidation, MarketState, Quote, Trade
from edge_lab.metrics import max_drawdown, trade_stats
from edge_lab.recorder import MarketRecorder

INST = "BTC-USDT-SWAP"
T0 = datetime(2026, 12, 14, 12, tzinfo=timezone.utc).timestamp()


def test_recorder_aggregates_trades_per_second(tmp_path):
    m = MarketState()
    rec = MarketRecorder(m, tmp_path, (INST,))
    m.on_trade(Trade(INST, 100, 1, "buy", T0 + 0.1))
    m.on_trade(Trade(INST, 102, 3, "sell", T0 + 0.5))
    m.on_trade(Trade(INST, 101, 1, "buy", T0 + 1.2))
    m.on_quote(Quote(INST, 100, 101, 2, 3, T0))
    rec.sample_quotes(T0 + 1)
    m.on_liquidation(Liquidation(INST, "sell", "long", 99, 5, T0))
    rec.flush(T0 + 1.5)  # el segundo T0+1 sigue abierto
    db = sqlite3.connect(tmp_path / "2026-12-14.sqlite")
    rows = db.execute("SELECT ts, buy_vol, sell_vol, n, vwap, hi, lo FROM trades_1s").fetchall()
    assert rows == [(int(T0), 1.0, 3.0, 2, (100 + 306) / 4, 102.0, 100.0)]
    assert db.execute("SELECT COUNT(*) FROM bbo_1s").fetchone()[0] == 1
    assert db.execute("SELECT COUNT(*) FROM liquidations").fetchone()[0] == 1
    rec.flush(T0 + 3)
    assert db.execute("SELECT COUNT(*) FROM trades_1s").fetchone()[0] == 2


def test_recorder_purges_old_files(tmp_path):
    rec = MarketRecorder(MarketState(), tmp_path, (INST,), retention_days=30)
    (tmp_path / "2026-01-01.sqlite").write_bytes(b"")
    (tmp_path / "2026-12-10.sqlite").write_bytes(b"")
    assert rec.purge_old(T0) == ["2026-01-01.sqlite"]


def test_parse_ws_messages():
    m = MarketState()
    got = []
    m.subscribe_trades(got.append)
    parse_ws_message({"arg": {"channel": "bbo-tbt", "instId": INST},
                      "data": [{"bids": [["100.5", "2", "0", "1"]], "asks": [["100.6", "3", "0", "1"]], "ts": "1"}]}, m)
    parse_ws_message({"arg": {"channel": "trades", "instId": INST},
                      "data": [{"instId": INST, "tradeId": "7", "px": "100.6", "sz": "0.5", "side": "buy",
                                "ts": "1797244079115"}]}, m)
    assert m.quotes[INST].bid == 100.5 and m.quotes[INST].ask == 100.6
    assert got[0].px == 100.6 and got[0].side == "buy"


def test_metrics():
    assert max_drawdown([100, 120, 90, 130]) == -0.25
    s = trade_stats([0.02, -0.01, 0.03, -0.01])
    assert s["win_rate"] == 0.5
    assert s["profit_factor"] == 2.5
    assert math.isclose(s["total_return"], 1.02 * 0.99 * 1.03 * 0.99 - 1)
    assert trade_stats([])["n"] == 0


def test_recorder_writes_okx_open_interest(tmp_path):
    """oi_5m (29-12): el bucle de interés abierto deja filas (ts, inst, oi, oi_ccy, oi_usd) en el archivo del día."""
    rec = MarketRecorder(MarketState(), tmp_path, (INST,))
    rec.add_rows("oi_5m", [(int(T0), INST, 5e6, 1e4, 5e8)])
    rec.flush(T0 + 1)
    db = sqlite3.connect(tmp_path / "2026-12-14.sqlite")
    assert db.execute("SELECT inst, oi_usd FROM oi_5m").fetchall() == [(INST, 5e8)]


def test_okx_open_interest_parses_rows():
    import asyncio
    from edge_lab.okx import OkxRest

    class R(OkxRest):
        def __init__(self):
            pass

        async def get(self, path, params=None, retries=3):
            assert path == "/api/v5/public/open-interest" and params == {"instType": "SWAP"}
            return [{"instId": INST, "oi": "10", "oiCcy": "0.1", "oiUsd": "9000", "ts": "1"}, {"instId": "X-USDT-SWAP", "oi": ""}]

    rows = asyncio.run(R().open_interest())
    assert rows[0] == (INST, 10.0, 0.1, 9000.0) and math.isnan(rows[1][3])
