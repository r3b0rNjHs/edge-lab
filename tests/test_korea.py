"""Tests de edge_lab/korea.py (tokens de bolsa del fin de semana)."""
from edge_lab.ledger import Ledger


def test_weekend_tokens_from_friday_close(tmp_path):
    """§62: el vigilante ve cuánto se han movido los tokens de bolsa desde el cierre del viernes (solo fin de semana)."""
    import asyncio
    from datetime import datetime
    from zoneinfo import ZoneInfo

    from edge_lab import korea as K

    ny = ZoneInfo("America/New_York")
    fri = datetime(2026, 12, 18, 16, tzinfo=ny).timestamp()
    sat = datetime(2026, 12, 19, 12, tzinfo=ny).timestamp()
    tue = datetime(2026, 12, 22, 12, tzinfo=ny).timestamp()
    assert K.weekend_close(sat) == fri
    assert K.weekend_close(datetime(2026, 12, 21, 9, 0, tzinfo=ny).timestamp()) == fri
    assert K.weekend_close(datetime(2026, 12, 21, 9, 31, tzinfo=ny).timestamp()) is None
    assert K.weekend_close(tue) is None
    assert K.weekend_close(datetime(2026, 12, 18, 15, 59, tzinfo=ny).timestamp()) is None

    class R:
        def __init__(self, d):
            self.d = d

        def json(self):
            return self.d

    class Http:
        async def get(self, url, params=None, **kw):
            rows = [[str(int(sat * 1000)), "0", "0", "0", "103", "0"],
                    [str(int((fri - 3600) * 1000)), "0", "0", "0", "100", "0"]]
            return R({"data": rows})

    led = Ledger(tmp_path / "l.sqlite")
    assert asyncio.run(K.refresh_weekend(Http(), led, tue)) is None
    asyncio.run(K.refresh_weekend(Http(), led, sat))
    line = K.weekend_lines(led, sat + 60)[0]
    assert "QQQ +3.0%" in line and "SOXL +3.0%" in line
    assert K.weekend_lines(led, tue) == []


def test_weekend_close_holidays():
    from datetime import datetime
    from zoneinfo import ZoneInfo

    from edge_lab import korea as K
    ny = ZoneInfo("America/New_York")
    sat = datetime(2026, 12, 26, 12, 0, tzinfo=ny).timestamp()  # viernes 25-12 sin bolsa: vale el jueves a las 13:00
    assert K.weekend_close(sat) == datetime(2026, 12, 24, 13, 0, tzinfo=ny).timestamp()
    tue = datetime(2027, 1, 19, 9, 0, tzinfo=ny).timestamp()  # lunes 18-01 festivo: sigue cerrado el martes antes de abrir
    assert K.weekend_close(tue) == datetime(2027, 1, 15, 16, 0, tzinfo=ny).timestamp()
