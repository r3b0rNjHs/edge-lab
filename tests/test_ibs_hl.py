from datetime import datetime, time as dtime

from edge_lab.ledger import Ledger
from edge_lab.market import MarketState
from edge_lab.strategies import ibs_hl as H

NY = H.NY


def t(day, hh, mm, ss=0):
    return datetime.combine(datetime.strptime(day, "%Y-%m-%d").date(), dtime(hh, mm, ss), NY).timestamp()


def test_next_decision_skips_weekend():
    fri_after = t("2026-12-11", 16, 0)
    assert H.next_decision(fri_after) == t("2026-12-14", 15, 58, 30)
    assert H.next_decision(t("2026-12-14", 10, 0)) == t("2026-12-14", 15, 58, 30)


def test_session_ibs_uses_today_and_rejects_stale():
    bars = [(t("2026-12-11", 15, 0), 1, 1, 1, 1),  # ayer: se ignora
            (t("2026-12-14", 9, 30), 100, 110, 99, 105), (t("2026-12-14", 15, 57), 101, 102, 90, 92)]
    day, x = H.session_ibs(bars, t("2026-12-14", 15, 58, 30))
    assert day == "2026-12-14" and abs(x - (92 - 90) / (110 - 90)) < 1e-12
    assert H.session_ibs(bars, t("2026-12-14", 16, 30)) is None  # datos de hace > 5 min (cierre anticipado)


def test_apply_buys_at_ask_sells_at_bid_with_fees_and_funding(tmp_path):
    led = Ledger(tmp_path / "l.sqlite")
    s = H.IbsHlStrategy(led, MarketState(), None, None, 100.0)
    s.apply("2026-12-14", 0.1, 99.9, 100.0, H.FEE_GROWTH, t("2026-12-14", 15, 58, 30))
    assert s.st["open"]["px"] == 100.0
    s.apply("2026-12-15", 0.2, 100.4, 100.5, H.FEE_GROWTH, t("2026-12-15", 15, 58, 30))  # sigue comprado
    assert s.st["open"]["day"] == "2026-12-14"
    s.apply("2026-12-16", 0.8, 102.0, 102.1, H.FEE_GROWTH, t("2026-12-16", 15, 58, 30), funding_rate=0.0004)
    trip = led.round_trips(H.NAME)[0]
    assert abs(trip["net_ret"] - (0.02 - 2 * H.FEE_GROWTH - 0.0004)) < 1e-12
    assert s.st["open"] is None and s.account.cash < 100 * 1.02 and s.account.cash > 101.5
    s.record_official([(t("2026-12-14", 0, 0), 100, 110, 90, 91), (t("2026-12-15", 0, 0), 100, 110, 90, 108)], today="2026-12-17")
    n, agree = s.agreement()
    assert n == 2 and agree == 0.5


def test_korea_variant_has_own_account_and_market(tmp_path):
    led = Ledger(tmp_path / "l.sqlite")
    ndx = H.IbsHlStrategy(led, MarketState(), None, None, 100.0)
    kor = H.IbsHlKoreaStrategy(led, MarketState(), None, None, 100.0)
    assert kor.apply("2026-12-14", 0.1, 132.9, 133.0, H.FEE_GROWTH, t("2026-12-14", 15, 58, 30)) == "buy"
    assert ndx.st["open"] is None and kor.st["open"]["px"] == 133.0
    assert "HL:xyz:EWY" in kor.account.positions and not ndx.account.positions
    assert kor.summary(0)["title"] == "📊 IBS Corea en Hyperliquid"


def test_intel_variant_uses_its_own_threshold(tmp_path):
    led = Ledger(tmp_path / "l.sqlite")
    s = H.IbsHlIntelStrategy(led, MarketState(), None, None, 100.0)
    assert s.apply("2026-12-14", 0.15, 19.9, 20.0, H.FEE_GROWTH, t("2026-12-14", 15, 58, 30)) is None
    assert s.apply("2026-12-15", 0.05, 19.9, 20.0, H.FEE_GROWTH, t("2026-12-15", 15, 58, 30)) == "buy"
    assert s.apply("2026-12-16", 0.12, 20.4, 20.5, H.FEE_GROWTH, t("2026-12-16", 15, 58, 30)) == "sell"
    assert "HL:xyz:INTC" not in s.account.positions and led.round_trips("ibs_hl_intc")


def test_reversal_z_matches_scanner_rule():
    import numpy as np
    import pandas as pd
    from research.scanner.strategies import reversal
    rng = np.random.default_rng(1)
    closes = list(100 * np.cumprod(1 + rng.normal(0, 0.02, 60)))
    df = pd.DataFrame({"close": closes}, index=pd.date_range("2026-01-01", periods=60))
    r = df.close.pct_change()
    z_pd = (r / r.rolling(20).std()).iloc[-1]
    assert abs(H.reversal_z(closes[:-1], closes[-1]) - z_pd) < 1e-9
    assert (z_pd < -1.5) == bool(reversal(df, 1.5, "largo").iloc[-1])
    assert H.reversal_z(closes[:5], closes[5]) is None  # sin 20 sesiones previas


class FakeYahoo:
    def __init__(self, minute, daily):
        self.minute, self.daily = minute, daily

    async def bars(self, sym, interval, rng):
        return self.minute if interval == "1m" else self.daily


def test_tesla_live_signal_buys_after_big_drop(tmp_path):
    import asyncio
    days = [d for d in (f"2026-11-{k:02d}" for k in range(1, 31)) if datetime.strptime(d, "%Y-%m-%d").weekday() < 5]
    daily = [(t(d, 9, 30), 0, 0, 0, 400 + (i % 2)) for i, d in enumerate(days[-21:])]  # oscila ±0,25 %
    now = t("2026-12-14", 15, 58, 30)
    minute = [(t("2026-12-14", 9, 30), 400, 401, 380, 381), (t("2026-12-14", 15, 57), 381, 381, 380, 380.5)]
    led = Ledger(tmp_path / "l.sqlite")
    s = H.ReversalHlTeslaStrategy(led, MarketState(), FakeYahoo(minute, daily), None, 100.0)
    day, z = asyncio.run(s.live_signal(now))
    assert day == "2026-12-14" and z < -1.5 and s.wants(z)
    assert s.apply(day, z, 380.4, 380.6, H.FEE_GROWTH, now) == "buy"
    assert s.summary(0)["signal"]["15:58"]["name"] == "caída en σ"


def test_semis_variant_trades_xyz_smh(tmp_path):
    led = Ledger(tmp_path / "l.sqlite")
    s = H.IbsHlSemisStrategy(led, MarketState(), None, None, 100.0)
    assert s.apply("2026-12-17", 0.35, 460.0, 460.3, H.FEE_GROWTH, t("2026-12-17", 15, 58, 30)) is None
    assert s.apply("2026-12-18", 0.2, 455.0, 455.3, H.FEE_GROWTH, t("2026-12-18", 15, 58, 30)) == "buy"
    assert "HL:xyz:SMH" in s.account.positions
    assert s.summary(0)["title"] == "📊 IBS semiconductores en Hyperliquid"


def test_vix_ratio_and_vix_strategy(tmp_path):
    assert H.vix_ratio([20.0] * 9, 22.0) == 22.0 / ((20 * 9 + 22) / 10)
    assert H.vix_ratio([20.0] * 5, 22.0) is None
    led = Ledger(tmp_path / "l.sqlite")
    s = H.VixHlSoxlStrategy(led, MarketState(), None, None, 100.0)
    assert not s.wants(1.05) and s.wants(1.15)
    assert s.apply("2026-12-18", 1.15, 99.9, 100.0, H.FEE_GROWTH, t("2026-12-18", 15, 58, 30)) == "buy"
    assert "HL:xyz:SOXL" in s.account.positions
    bars = [(t(f"2026-12-{d:02d}", 16, 0, 0), 0, 0, 0, 20.0 if d < 17 else 25.0) for d in range(1, 18)]
    sig = s.official_signals(bars)
    assert s.wants(sig["2026-12-17"]) and not s.wants(sig["2026-12-16"])


def test_baba_trend_filter():
    s = H.IbsHlBabaStrategy.__new__(H.IbsHlBabaStrategy)
    assert s.filtered(0.1, [100.0] * 199, 110.0) == 0.1   # sobre la media: vale el IBS
    assert s.filtered(0.1, [100.0] * 199, 90.0) == 1.0    # bajo la media: no compra
    assert s.filtered(0.1, [100.0] * 50, 110.0) is None   # sin historia suficiente


def test_earnings_guard_skips_entry_but_not_exit(tmp_path):
    import asyncio
    led = Ledger(tmp_path / "l.sqlite")
    s = H.IbsHlIntelStrategy(led, None, None, None, 100.0)
    now = t("2027-01-28", 15, 58, 30)

    class Y:
        async def earnings_dates(self, sym):
            return [t("2027-01-28", 12, 0, 0)]
    s.yahoo = Y()
    assert asyncio.run(s.earnings_soon(now)) == "2027-01-28"
    assert asyncio.run(s.earnings_soon(t("2027-01-27", 15, 58, 30))) == "2027-01-28"  # la sesión siguiente también
    assert asyncio.run(s.earnings_soon(t("2027-01-20", 15, 58, 30))) is None
    assert s.apply("2027-01-28", 0.05, 19.9, 20.0, H.FEE_GROWTH, now, earnings="2027-01-28") is None
    assert s.st["open"] is None and s.st["earnings_skips"]
    assert s.apply("2027-01-29", 0.05, 19.9, 20.0, H.FEE_GROWTH, t("2027-01-29", 15, 58, 30)) == "buy"
    assert s.apply("2027-01-30", 0.5, 20.4, 20.5, H.FEE_GROWTH, t("2027-01-30", 15, 58, 30), earnings="2027-01-30") == "sell"


def test_earnings_guard_off_for_etfs_and_on_failure(tmp_path):
    import asyncio
    led = Ledger(tmp_path / "l.sqlite")
    q = H.IbsHlStrategy(led, None, None, None, 100.0)
    assert asyncio.run(q.earnings_soon(t("2027-01-28", 15, 58, 30))) is None  # QQQ no tiene resultados

    class Bad:
        async def earnings_dates(self, sym):
            raise RuntimeError("sin red")
    s = H.IbsHlIntelStrategy(led, None, None, None, 100.0)
    s.yahoo = Bad()
    assert asyncio.run(s.earnings_soon(t("2027-01-28", 15, 58, 30))) is None and s.st["earnings_err"] == 1


def test_vol_nervous_compares_today_with_last_year():
    import random
    rnd = random.Random(1)
    px = [100.0]
    for k in range(300):  # un año tranquilo y luego 20 días movidos
        px.append(px[-1] * (1 + rnd.gauss(0, 0.005 if k < 280 else 0.03)))
    assert H.vol_nervous(px[:-1], px[-1])[0] is True
    calm = [100.0 * (1 + 0.0001 * (k % 3)) for k in range(300)]
    assert H.vol_nervous(calm[:-1], calm[-1])[0] in (False, True)
    assert H.vol_nervous(px[:100], px[100]) is None  # sin un año de historia


def test_vol_twins_skip_entry_when_calm_but_still_sell(tmp_path):
    led = Ledger(tmp_path / "l.sqlite")
    assert len(H.VOL_TWINS) == 7 and all(c.NAME.endswith("_vol") and c.VOL_FILTER for c in H.VOL_TWINS)
    s = H.VOL_TWINS[0](led, MarketState(), None, None, 100.0)
    assert s.NAME == "ibs_hl_vol" and not H.IbsHlStrategy.VOL_FILTER
    s.apply("2026-12-14", 0.1, 99.9, 100.0, H.FEE_GROWTH, t("2026-12-14", 15, 58, 30), calm="vol 1 % ≤ 2 %")
    assert s.st["open"] is None and s.st["calm_skips"] == [["2026-12-14", 0.1]]
    s.apply("2026-12-15", 0.1, 99.9, 100.0, H.FEE_GROWTH, t("2026-12-15", 15, 58, 30))
    assert s.st["open"] is not None
    s.apply("2026-12-16", 0.9, 101.0, 101.1, H.FEE_GROWTH, t("2026-12-16", 15, 58, 30), calm="da igual al vender")
    assert s.st["open"] is None and len(led.round_trips("ibs_hl_vol")) == 1
