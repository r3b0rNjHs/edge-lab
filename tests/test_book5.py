import sqlite3
import time

from edge_lab.feed import _inst_args, parse_ws_message
from edge_lab.market import MarketState, Quote
from edge_lab.recorder import MarketRecorder


def test_books5_parsed_into_depth5():
    st = MarketState()
    msg = {"arg": {"channel": "books5", "instId": "X-USDT-SWAP"},
           "data": [{"bids": [["1.0", "2", "0", "1"], ["0.9", "3", "0", "1"]], "asks": [["1.1", "5", "0", "1"]]}]}
    parse_ws_message(msg, st)
    b, a, ts = st.depth5["X-USDT-SWAP"]
    assert (b, a) == (5.0, 5.0) and abs(ts - time.time()) < 5


def test_dynamic_instruments_subscribe_books5():
    assert {"channel": "books5", "instId": "X-USDT-SWAP"} in _inst_args(["X-USDT-SWAP"])


def test_recorder_writes_book5(tmp_path):
    st = MarketState()
    now = time.time()
    st.on_quote(Quote("X-USDT-SWAP", 1.0, 1.1, 2.0, 5.0, now))
    st.depth5["X-USDT-SWAP"] = (7.0, 9.0, now)
    st.depth5["OLD-USDT-SWAP"] = (1.0, 1.0, now - 60)
    rec = MarketRecorder(st, tmp_path, (), extra=lambda: {"X-USDT-SWAP", "OLD-USDT-SWAP"})
    rec.sample_quotes(now)
    rec.flush(now)
    day = next(tmp_path.glob("*.sqlite"))
    rows = sqlite3.connect(day).execute("SELECT inst, bid5_sz, ask5_sz FROM book5_1s").fetchall()
    assert rows == [("X-USDT-SWAP", 7.0, 9.0)]


def test_recorder_writes_other_markets_too(tmp_path):
    st, xp = MarketState(), MarketState()
    now = time.time()
    X = "LIT-USD_UM_XPERP-310704"
    xp.on_quote(Quote(X, 2.0, 2.1, 3.0, 4.0, now))
    xp.depth5[X] = (30.0, 40.0, now)
    rec = MarketRecorder(st, tmp_path, ())
    rec.extra_states.append((xp, lambda: {X}))
    rec.sample_quotes(now)
    rec.flush(now)
    c = sqlite3.connect(next(tmp_path.glob("*.sqlite")))
    assert c.execute("SELECT inst, bid5_sz, ask5_sz FROM book5_1s").fetchall() == [(X, 30.0, 40.0)]
    assert c.execute("SELECT inst, bid, ask FROM bbo_1s").fetchall() == [(X, 2.0, 2.1)]


def test_recorder_writes_other_markets_trades(tmp_path):
    from edge_lab.market import Trade
    st, xp = MarketState(), MarketState()
    now = float(int(time.time()))
    X, Y = "LIT-USD_UM_XPERP-310704", "OTRA-USD_UM_XPERP-1"
    rec = MarketRecorder(st, tmp_path, ())
    rec.add_extra(xp, lambda: {X})
    xp.on_trade(Trade(X, 2.0, 5.0, "buy", now - 2))
    xp.on_trade(Trade(X, 2.2, 1.0, "sell", now - 2))
    xp.on_trade(Trade(Y, 9.0, 1.0, "buy", now - 2))  # no pedida: no se graba
    rec.close_seconds(now)
    rec.flush(now)
    c = sqlite3.connect(next(tmp_path.glob("*.sqlite")))
    assert c.execute("SELECT inst, buy_vol, sell_vol, n FROM trades_1s").fetchall() == [(X, 5.0, 1.0, 2)]
