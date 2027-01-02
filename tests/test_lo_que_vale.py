"""docs/lo_que_vale.md: la foto corta que pidió el usuario (02-01-2027) existe y está enlazada donde se lee siempre."""
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]


def test_lo_que_vale_is_linked():
    assert (ROOT / "docs" / "lo_que_vale.md").exists()
    for f in ("CLAUDE.md", "ROADMAP.md", "docs/investigador/CONTEXTO.md"):
        assert "lo_que_vale.md" in (ROOT / f).read_text(), f
