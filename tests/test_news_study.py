import sys
from pathlib import Path

import numpy as np
import pandas as pd

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "research"))
import news_study as N  # noqa: E402

T0 = 1_797_000_000 // 86400 * 86400  # medianoche UTC


def write_cache(cache: Path, inst: str, closes: dict[int, float]) -> None:
    cache.mkdir(parents=True, exist_ok=True)
    pd.Series(closes, dtype=float).rename("c").to_frame().to_csv(cache / f"{inst}.csv")


def test_reaction_enters_next_minute_and_measures_before():
    idx = np.arange(T0, T0 + 6 * 3600, 60)
    c = pd.Series(100.0, index=idx)
    t = T0 + 2 * 3600 + 30            # visto a mitad de minuto
    start = T0 + 2 * 3600 + 60
    c[start + 3600] = 101.0
    c[start - 3600] = 99.0
    r = N.reaction(c, t)
    assert abs(r["1 h"] - 0.01) < 1e-12 and abs(r["antes 1 h"] - (100 / 99 - 1)) < 1e-12


def test_fresh_and_ticker_events():
    news = pd.DataFrame([
        {"seen_ts": 1000.0, "pub_ts": None, "source": "binance", "kind": "listing", "title": "Binance Will List Foo (FOO)", "assets": "", "tags": ""},
        {"seen_ts": 9000.0, "pub_ts": None, "source": "binance", "kind": "listing", "title": "Binance Will List Bar (BAR)", "assets": "", "tags": "listing"},
        {"seen_ts": 9000.0, "pub_ts": 1000.0, "source": "decrypt", "kind": "news", "title": "old hack", "assets": "ETH", "tags": "hack"},
        {"seen_ts": 9000.0, "pub_ts": 8900.0, "source": "decrypt", "kind": "news", "title": "Solana exploit", "assets": "SOL,USDT", "tags": "hack"},
        {"seen_ts": 9100.0, "pub_ts": 9000.0, "source": "theblock", "kind": "news", "title": "Solana exploit", "assets": "SOL", "tags": "hack"},
    ])
    fr = N.fresh(news)
    assert list(fr["title"]) == ["Binance Will List Bar (BAR)", "Solana exploit", "Solana exploit"]
    ev = N.coin_events(fr)
    assert set(zip(ev["coin"], ev["family"])) == {("BAR", "binance-listing"), ("SOL", "hack")}  # repetida = una


def test_directional_rule():
    rng = np.random.default_rng(0)
    df = pd.DataFrame({"t": np.arange(60.0), "1 h": -0.02 + rng.normal(0, 0.005, 60)})
    assert N.directional(df, -1)["ok"] and not N.directional(df, +1)["ok"]
    assert not N.directional(df.head(10), -1)["ok"]  # pocos casos


def test_macro_detects_bigger_moves(tmp_path):
    cache = tmp_path / "c"
    days = 40
    idx = np.arange(T0 - days * 86400, T0 + 86400, 60)
    rng = np.random.default_rng(1)
    events = [T0 - d * 86400 + 13.5 * 3600 for d in range(1, 31, 2)]  # 15 datos a las 13:30
    for coin in N.MAJORS:
        px = 100 * np.exp(np.cumsum(rng.normal(0, 0.0003, len(idx))))
        s = pd.Series(px, index=idx)
        for e in events:
            k = int(e) + 5 * 60
            s[s.index >= k] *= 1.01   # salto del 1 % tras el dato
        write_cache(cache, f"{coin}-USDT-SWAP", s.to_dict())
    cal = pd.DataFrame({"event_ts": events, "country": "USD", "title": "CPI m/m", "impact": "High"})
    out = "\n".join(N.macro(cal, T0 + 86400, cache))
    assert "✅ se cumple" in out
    calm = "\n".join(N.macro(cal.assign(event_ts=cal["event_ts"] + 6 * 3600), T0 + 86400, cache))
    assert "❌" in calm
