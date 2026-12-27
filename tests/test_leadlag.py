"""Tests de edge_lab/leadlag.py (grabadora Binance frente a OKX; sin conectar todavía)."""
import gzip

from edge_lab import leadlag as L


def test_base_and_pick():
    assert L.base_of("1000PEPEUSDT") == "PEPE" and L.base_of("SOLUSDT") == "SOL" and L.base_of("1000000MOGUSDT") == "MOG"
    bn = [{"symbol": f"{c}USDT"} for c in ["BTC", "ETH", "SOL"] + [f"C{i}" for i in range(40)]] + [{"symbol": "1000PEPEUSDT"}]
    okx = [{"instId": f"C{i}-USDT-SWAP", "volCcy24h": "1", "last": str(1000 - i)} for i in range(40)]
    okx += [{"instId": "BTC-USDT-SWAP", "volCcy24h": "1", "last": "9999"}, {"instId": "PEPE-USDT-SWAP", "volCcy24h": "1", "last": "995.5"}]
    got = L.pick(bn, okx)
    assert list(got)[:3] == ["BTC", "ETH", "SOL"]
    rest = list(got)[3:]
    assert len(rest) == L.TAKE and "C0" not in rest  # se saltan las 20 primeras
    assert "C19" in rest  # PEPE (puesto 6) ocupa un hueco de las 20 primeras
    assert got["ETH"]["okx"] == "ETH-USDT-SWAP"


def test_messages_snapshot_and_file(tmp_path):
    r = L.LeadLagRecorder(tmp_path)
    r.coins = {"WOO": {"bn": "WOOUSDT", "okx": "WOO-USDT-SWAP"}}
    r.on_bn({"data": {"s": "WOOUSDT", "b": "0.1", "a": "0.1001", "T": 5}}, {"WOOUSDT": "WOO"})
    assert r.snapshot(1) == []  # falta OKX
    r.on_ok({"arg": {"instId": "WOO-USDT-SWAP"}, "data": [{"bids": [["0.0999", "1"]], "asks": [["0.1", "1"]], "ts": "7"}]},
            {"WOO-USDT-SWAP": "WOO"})
    rows = r.snapshot(10)
    assert rows == ["10,WOO,0.1,0.1001,5,0.0999,0.1,7\n"]
    assert r.snapshot(11) == []  # sin cambios, no se repite
    f = r.path_for(0)
    r.dir.mkdir(parents=True, exist_ok=True)
    with gzip.open(f, "at") as g:
        g.write(L.HEADER)
        g.writelines(rows)
    assert gzip.open(f, "rt").read().splitlines()[1].startswith("10,WOO")
    old = r.dir / "2000-01-01.csv.gz"
    old.write_bytes(b"")
    r.prune(10 * 86400 * 365 * 30)
    assert not old.exists()


def test_refresh_adds_micro_coins_on_binance(tmp_path):
    r = L.LeadLagRecorder(tmp_path, extra=lambda: {"CRML-USDT-SWAP", "OKXONLY-USDT-SWAP", "BTC-USDT-SWAP", "X-USDT"})
    r.fixed = {"BTC": {"bn": "BTCUSDT", "okx": "BTC-USDT-SWAP"}}
    r.bn_syms = {"BTC": "BTCUSDT", "CRML": "CRMLUSDT"}
    assert r.refresh() and r.gen == 1
    assert r.coins == {"BTC": {"bn": "BTCUSDT", "okx": "BTC-USDT-SWAP"}, "CRML": {"bn": "CRMLUSDT", "okx": "CRML-USDT-SWAP"}}
    assert not r.refresh() and r.gen == 1  # sin cambios, no reconecta
