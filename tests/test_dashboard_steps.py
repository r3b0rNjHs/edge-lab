from edge_lab.dashboard import _clean, run_steps


def test_run_steps_returns_generator_value():
    def gen():
        yield
        yield
        return {"a": 1}
    assert run_steps(gen()) == {"a": 1}


def test_clean_by_parts_equals_clean_whole():
    nan = float("nan")
    state = {"strategies": {"x": {"v": nan, "l": [1.0, float("inf")]}, "y": {"v": 2.0}}, "lab": {"z": [nan]}}
    by_parts = {k: ({n: _clean(b) for n, b in v.items()} if k == "strategies" else _clean(v)) for k, v in state.items()}
    assert by_parts == _clean(state)
