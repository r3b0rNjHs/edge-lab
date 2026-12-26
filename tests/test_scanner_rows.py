from edge_lab.ledger import Ledger
from edge_lab.strategies.market_maker_v2 import SpreadScanner


def test_scan_rows_records_wide_spreads(tmp_path):
    sc = SpreadScanner(Ledger(tmp_path / "l.sqlite"))
    sc.specs = {"A-USDT-SWAP": {"tick": 0.0001}, "B-USDT-SWAP": {"tick": 0.0001}, "C-USDT-SWAP": {"tick": 0.0001}}
    sc.last_tickers = [{"inst": "A-USDT-SWAP", "bid": 1.0, "ask": 1.002, "vol_usd": 9e6},   # 20 pb, cumple
                       {"inst": "B-USDT-SWAP", "bid": 1.0, "ask": 1.0009, "vol_usd": 1e5},  # 9 pb, poco volumen
                       {"inst": "C-USDT-SWAP", "bid": 1.0, "ask": 1.0003, "vol_usd": 9e6}]  # 3 pb: no se graba
    sc.evaluate(sc.last_tickers, 1_800_000_037)
    rows = sc.scan_rows(1_800_000_037)
    assert [(r[1], r[6]) for r in rows] == [("A-USDT-SWAP", 1), ("B-USDT-SWAP", 0)]
    assert rows[0][0] % 60 == 37  # la fase del escáner queda en ts
