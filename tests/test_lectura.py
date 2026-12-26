import json
import time
from pathlib import Path

from edge_lab.ledger import Ledger
from edge_lab.lectura import write


def test_lectura_reads_without_writing(tmp_path):
    db = tmp_path / "ledger.sqlite"
    led = Ledger(db)
    now = time.time()
    led.record_round_trip(strategy="market_maker_v14", inst="X-USDT-SWAP", day="d", status="closed", entry_ts=now - 600,
                          exit_ts=now - 60, entry_px=1.0, exit_px=1.01, qty=10, gross_ret=0.01, net_ret=0.0096,
                          fees=0.0004, ideal_ret=None, note="")
    led.record_round_trip(strategy="market_maker_v14", inst="X-USDT-SWAP", day="d", status="closed",
                          entry_ts=now - 9 * 86400, exit_ts=now - 8 * 86400, entry_px=1.0, exit_px=1.0, qty=1,
                          gross_ret=0.0, net_ret=0.0, fees=0.0, ideal_ret=None, note="")
    led.kv_set("market_maker_v14.counters", {"quoted_secs.X": 5})
    led.kv_set("secreto.otra_cosa", {"no": "sale"})
    led.event("warn", "market_maker_v14", "aviso de prueba")
    before = db.stat().st_mtime
    p = write(Path("."), db, tmp_path)
    d = json.loads(p.read_text())
    assert [t["inst"] for t in d["operaciones_72h"]] == ["X-USDT-SWAP"]  # solo las últimas 72 h
    assert d["kv"] == {"market_maker_v14.counters": {"quoted_secs.X": 5}}  # solo las claves de la lista
    assert d["eventos_24h"][0]["message"] == "aviso de prueba"
    assert db.stat().st_mtime == before and not (tmp_path / "lectura.tmp").exists()
