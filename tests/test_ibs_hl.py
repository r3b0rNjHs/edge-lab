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
