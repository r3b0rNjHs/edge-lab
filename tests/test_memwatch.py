from edge_lab import memwatch as M


class Box:
    def __init__(self):
        self.big = list(range(500))
        self.small = [1, 2]
        self.d = {"x": list(range(300)), "y": {"a": list(range(250))}}
        self.child = type("C", (), {})()
        self.child.q = list(range(1000))


def test_sizes_and_growth():
    b = Box()
    s = M.sizes(b)
    assert s["app.big"] == 500 and "app.small" not in s and s["app.child.q"] == 1000
    assert s["app.d[x]"] == 300 and s["app.d[y]*"] == 250
    st = M.merge(None, {"ts": 1, "rss": 100.0, "sizes": s})
    b.big += list(range(400))
    st = M.merge(st, {"ts": 2, "rss": 110.0, "sizes": M.sizes(b)})
    assert st["grew"]["app.big"] == 400 and len(st["series"]) == 2
    assert M.rss_mb() > 0


def test_trim_returns_memory():
    from edge_lab.memwatch import rss_mb, trim
    x = [bytearray(1000) for _ in range(100_000)]
    del x[:90_000]
    before = rss_mb()
    freed = trim()
    assert freed >= 0 and rss_mb() <= before
