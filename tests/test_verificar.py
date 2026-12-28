"""El verificador fijo (research/verificar.py) llama empate a lo que no se repite y pierde a lo que pierde claramente."""
import importlib.util
import pickle
import random
from pathlib import Path

spec = importlib.util.spec_from_file_location("verificar", Path(__file__).resolve().parents[1] / "research" / "verificar.py")
V = importlib.util.module_from_spec(spec)
spec.loader.exec_module(V)


def _pkl(tmp, name, tramo, edge, seed):
    rng = random.Random(seed)
    out, eq = {}, {}
    t0 = 1_780_000_000 + tramo * 60 * 86400
    for ph in range(4):
        trips = []
        for d in range(50):
            for k in range(4):
                usd = rng.gauss(0.05 + edge, 0.3)
                trips.append((t0 + d * 86400 + k * 3600 + ph, usd / 30, 0, "maker", f"C{k}", usd, 60, None, "long", 30))
        out[ph * 15] = trips
        eq[ph * 15] = 100 + sum(t[5] for t in trips)
    p = tmp / f"{name}{tramo}.pkl"
    pickle.dump((name, out, None, eq), open(p, "wb"))
    return str(p)


def _run(tmp, capsys, edge, same_seed):
    a = ",".join(_pkl(tmp, "a", i, 0.0, i) for i in range(4))
    b = ",".join(_pkl(tmp, "b", i, edge, i if same_seed else 100 + i) for i in range(4))
    V.main("base:" + a, "var:" + b)
    return capsys.readouterr().out


def test_clear_loss_is_pierde(tmp_path, capsys):
    assert "VEREDICTO: PIERDE" in _run(tmp_path, capsys, -0.2, True)


def test_noise_is_empata(tmp_path, capsys):
    out = _run(tmp_path, capsys, 0.0, False)
    assert "VEREDICTO: EMPATA" in out and "A papel" in out


def test_identical_is_sin_efecto(tmp_path, capsys):
    a = ",".join(_pkl(tmp_path, "a", i, 0.0, i) for i in range(4))
    V.main("base:" + a, "var:" + a)
    assert "SIN EFECTO" in capsys.readouterr().out
