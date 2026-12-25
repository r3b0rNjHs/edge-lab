import re
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

from edge_lab.reviews import REVIEWS, split, summary_lines, table


def ts(y, m, d, h=9):
    return datetime(y, m, d, h, tzinfo=ZoneInfo("Atlantic/Canary")).timestamp()


def test_roadmap_calendar_matches_code():
    text = Path(__file__).resolve().parents[1].joinpath("ROADMAP.md").read_text()
    sec = text.split("## Calendario de revisiones", 1)[1].split("\n## ", 1)[0]
    dates = re.findall(r"^\| (\d{2}-\d{2}-\d{4}) \|", sec, re.M)
    assert dates == [f"{d:%d-%m-%Y}" for d, _, _ in REVIEWS]


def test_reviews_sorted():
    assert [r[0] for r in REVIEWS] == sorted(r[0] for r in REVIEWS)


def test_split_late_due_soon():
    late, due, soon = split(ts(2027, 1, 14))
    assert any("v2" in r[1] for r in late)
    assert len(due) == 2 and any("sombra" in r[1] for r in due)  # el arbitraje pasó al 22-01 (reinicio del 23-12)
    assert any("Liquidaciones" in r[1] for r in soon) and all(r[0].month == 1 for r in soon)
    lines = "\n".join(summary_lines(ts(2027, 1, 14)))
    assert "ATRASADA" in lines and "HOY" in lines


def test_quiet_period_shows_next():
    lines = summary_lines(ts(2026, 12, 10))
    from edge_lab.reviews import REVIEWS
    assert len(lines) == 1 and "Próxima revisión" in lines[0] and REVIEWS[0][1][:30] in lines[0]
    assert "📌" in table(ts(2027, 1, 23))
