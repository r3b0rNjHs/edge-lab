import asyncio
import time

from edge_lab import hyperliquid as hl
from edge_lab.market import MarketState
from edge_lab.news import NewsRecorder, parse_rss, tag
from edge_lab.recorder import MarketRecorder

RSS = """<?xml version="1.0"?><rss><channel>
<item><title>Bitcoin ETF inflows hit record as Fed signals rate cut</title><link>https://x/1</link>
<pubDate>Mon, 14 Dec 2026 10:00:00 GMT</pubDate><description>&lt;p&gt;BTC rallies&lt;/p&gt;</description></item>
<item><title>Exchange hacked: $40M stolen in Solana exploit</title><link>https://x/2</link></item>
</channel></rss>"""


def test_tagging():
    assets, tags = tag("Bitcoin ETF inflows hit record as Fed signals rate cut")
    assert "BTC" in assets.split(",")
    assert {"macro", "regulation", "etf_flows"} <= set(tags.split(","))
    assets, tags = tag("Exchange hacked: $40M stolen in Solana exploit")
    assert assets == "SOL" and tags.startswith("hack")


def test_news_store_dedup_and_calendar(tmp_path):
    rec = NewsRecorder(tmp_path / "news.sqlite")
    items = parse_rss(RSS, "test")
    assert items[0]["pub_ts"] and items[0]["summary"] == "BTC rallies"
    now = time.time()
    assert rec.add(items, now) == 2
    assert rec.add(items, now + 60) == 0  # no se repiten
    rec._calendar([{"title": "CPI m/m", "country": "USD", "date": "2030-01-01T08:30:00-05:00", "impact": "High",
                    "forecast": "0.3%", "previous": "0.2%"}], now)
    ev_ts = rec.conn.execute("select event_ts from calendar").fetchone()[0]
    assert rec.upcoming(ev_ts - 3600)[0]["title"] == "CPI m/m"
    assert rec.stats(now + 60)["total"] == 2
    asyncio.run(rec.close())


def test_hl_ws_parsing_and_latency():
    st = MarketState()
    now_ms = time.time() * 1000
    hl.parse_ws({"channel": "bbo", "data": {"coin": "xyz:GOLD", "time": now_ms,
                 "bbo": [{"px": "4000.1", "sz": "2"}, {"px": "4000.5", "sz": "1"}]}}, st)
    q = st.quote("HL:xyz:GOLD", max_age=5)
    assert q and q.bid == 4000.1 and q.ask == 4000.5
    hl.parse_ws({"channel": "trades", "data": [{"coin": "BTC", "side": "A", "px": "90000", "sz": "0.1",
                                                 "time": now_ms - 200, "tid": 1}]}, st)
    assert "HL" in st.venue_lags and len(st.trade_lags) == 0  # el retraso de OKX no se mezcla


def test_radar_summary_and_recorder(tmp_path):
    rows = [{"coin": "A", "mark": 110, "prev": 100, "funding": 0.0001, "vlm": 1e6},
            {"coin": "B", "mark": 50, "prev": 50, "funding": -0.0005, "vlm": 2e6},
            {"coin": "C", "mark": 1, "prev": 2, "funding": 0.01, "vlm": 10}]
    s = hl.radar_summary(rows, 5e5)
    assert s["liquid"] == 2 and s["movers"][0]["coin"] == "A" and s["funding"][0]["coin"] == "B"
    rec = MarketRecorder(MarketState(), tmp_path, ())
    rec.add_rows("hl_ctx_1m", [(int(time.time()), "A", 110, 110, 110, 0.0001, 5, 1e6, 109.9, 110.1)])
    assert rec.flush() == 1


def test_purge_for_space_keeps_recent(tmp_path, monkeypatch):
    rec = MarketRecorder(MarketState(), tmp_path, ())
    for d in range(1, 41):
        (tmp_path / f"2026-01-{d:02d}.sqlite" if d <= 31 else tmp_path / f"2026-02-{d - 31:02d}.sqlite").write_text("x")
    free = iter([1.0] * 100)
    monkeypatch.setattr(rec, "free_gb", lambda: next(free))
    removed = rec.purge_for_space(8, keep_days=30)
    assert len(removed) == 10 and removed[0] == "2026-01-01.sqlite"
    assert len(list(tmp_path.glob("*.sqlite"))) == 30
