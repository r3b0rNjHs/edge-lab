"""El hook de memoria (.claude/hooks/memoria.py): que no se pierda lo que dice el usuario (02-01-2027)."""
import importlib.util
import json
from pathlib import Path

P = Path(__file__).resolve().parents[1] / ".claude" / "hooks" / "memoria.py"


def _load(tmp_path, monkeypatch):
    monkeypatch.setenv("CLAUDE_PROJECT_DIR", str(tmp_path))
    spec = importlib.util.spec_from_file_location("memoria", P)
    m = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(m)
    (tmp_path / ".claude").mkdir()
    (tmp_path / "docs").mkdir()
    (tmp_path / "docs" / "lo_que_vale.md").write_text("## 5. ❓ Decides tú\n| a | b |\n## 6. otra\nno\n")
    return m


def test_prompt_logs_locally_without_secrets_and_reminds(tmp_path, monkeypatch):
    m = _load(tmp_path, monkeypatch)
    out = m.prompt({"prompt": "déjalo así; EDGE_OKX_API_KEY=abcd1234 y ghp_" + "a" * 36})
    text = (tmp_path / ".claude" / "diario.local.md").read_text()
    assert "déjalo así" in text and "abcd1234" not in text and "a" * 36 not in text
    assert "EN ESTE TURNO" in out and "§0" in out


def test_start_shows_decisions_and_recent_messages_after_compact(tmp_path, monkeypatch):
    m = _load(tmp_path, monkeypatch)
    m.prompt({"prompt": "primero"})
    m.prompt({"prompt": "segundo"})
    fresh, compact = m.start("startup"), m.start("compact")
    assert "Decides tú" in fresh and "otra" not in fresh and "segundo" not in fresh
    assert "segundo" in compact and "primero" in compact


def test_stop_blocks_once(tmp_path, monkeypatch):
    m = _load(tmp_path, monkeypatch)
    monkeypatch.setattr(m, "_git", lambda *a: " M docs/lo_que_vale.md")
    assert m.stop({})["decision"] == "block" and "docs/lo_que_vale.md" in m.stop({})["reason"]
    assert m.stop({"stop_hook_active": True}) is None
    monkeypatch.setattr(m, "_git", lambda *a: "")
    assert m.stop({}) is None


def test_hooks_are_registered_and_diary_is_ignored():
    root = P.parents[2]
    hooks = json.loads((root / ".claude" / "settings.json").read_text())["hooks"]
    for ev in ("SessionStart", "PreCompact", "UserPromptSubmit", "Stop", "PreToolUse"):
        assert ev in hooks
    assert ".claude/diario.local.md" in (root / ".gitignore").read_text()
