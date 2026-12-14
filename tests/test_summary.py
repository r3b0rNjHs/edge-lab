from datetime import datetime
from zoneinfo import ZoneInfo

from edge_lab.ledger import Ledger
from edge_lab.summary import build_summary, next_run

CAN = ZoneInfo("Atlantic/Canary")


def ts(y, mo, d, h, mi=0):
    return datetime(y, mo, d, h, mi, tzinfo=CAN).timestamp()


def test_next_run_local_time_and_dst():
    assert next_run(ts(2026, 12, 14, 8, 30), 9) == ts(2026, 12, 14, 9)
    assert next_run(ts(2026, 12, 14, 9, 0), 9) == ts(2026, 12, 15, 9)
    # cambio al horario de verano (29-03-2026): sigue siendo a las 9:00 locales
    assert next_run(ts(2026, 3, 28, 12), 9) == ts(2026, 3, 29, 9)
    assert datetime.fromtimestamp(next_run(ts(2026, 3, 28, 12), 9), CAN).hour == 9


def make_state():
    return {
        "feed": {"connected": True, "last_message_age": 1.0},
        "recorder": {"days_stored": 3, "disk_mb": 12.5},
        "strategies": {
            "night_hour": {"equity": 101.0, "return": 0.01, "max_drawdown": -0.02,
                           "criteria": [{"label": "≥ 40 días operados", "ok": False, "value": 3, "fmt": "num"},
                                        {"label": "Gana después de comisiones", "ok": True, "value": 0.01}]},
            "trend": {"equity": 100.0, "return": 0.0, "max_drawdown": 0.0, "criteria": []},
        },
    }


def test_daily_and_weekly_summary():
    ledger = Ledger(":memory:")
    now = ts(2026, 12, 15, 9)
    ledger.record_equity("night_hour", now - 86400 + 10, 100.0, 100.0, 0.0)
    ledger.record_round_trip(strategy="night_hour", inst="BTC-USDT-SWAP", day="2026-12-14", status="closed",
                             entry_ts=now - 7200, exit_ts=now - 3600, net_ret=0.004)
    ledger.event("error", "feed", "sin datos de mercado desde hace 6 min", now - 100)
    daily = build_summary(make_state(), ledger, now)
    assert "Resumen diario" in daily and "15/12/2026" in daily
    assert "🌙 Hora mágica: 101.00 $ (+1.00% total, +1.00% en el periodo)" in daily
    assert "1 operaciones, 1 ganadoras" in daily and "reglas 1/2" in daily
    assert "1 errores" in daily
    assert daily.index("Hora mágica") < daily.index("Tendencia")  # ordenado por rentabilidad
    weekly = build_summary(make_state(), ledger, now, weekly=True)
    assert "Resumen semanal" in weekly and "⏳ ≥ 40 días operados: 3" in weekly
    assert "✅ Gana después de comisiones: +1.00%" in weekly
