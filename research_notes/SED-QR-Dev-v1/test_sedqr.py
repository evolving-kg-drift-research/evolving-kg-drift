from __future__ import annotations
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parent))
import sedqr as s  # noqa: E402
import numpy as np  # noqa: E402


def test_parity():
    names = [f"id{i:03}" for i in range(72)]
    graphs = []
    for n in (41, 72, 72, 72):
        g = dict(
            entities=names[:n],
            relations={"r": 0, "s": 1},
            triples=[(names[i], "r", names[(i + 1) % n]) for i in range(n)]
            + [(names[0], "s", names[0]), (names[1], "s", names[2])],
        )
        graphs.append(g)
    raw = s.train(graphs, 13, "parity")
    for i in (0, 1):
        _, _, e, r = s.a.train_worker(("test", graphs[i], 13, "parity"))
        np.testing.assert_array_equal(raw[i][0], e)
        np.testing.assert_array_equal(raw[i][1], r)
    np.testing.assert_array_equal(raw[1][0], raw[3][0])


def test_qr_exclusion():
    d = np.tile(np.arange(1, 10), 12)
    x = np.random.default_rng(8).uniform(0.01, 0.7, (6, len(d)))
    mask = np.ones_like(x, dtype=bool)
    mask[:4, 3:20] = False
    u = s.qr(x, d, mask)
    x[~mask] = 100
    np.testing.assert_array_equal(u, s.qr(x, d, mask))
    x[:, 2] = 1
    assert u[2] == s.qr(x, d, mask)[2]


def test_threshold():
    delta = np.array([0.25, 0.5, 0.75])
    f, sc = s.flags(
        delta,
        np.full(3, 0.1),
        np.full(3, 0.075),
        np.full(3, 0.2),
        np.full(3, 0.25),
        np.full(3, 0.5),
    )
    assert f.tolist() == [
        [True, True, False, False],
        [True, True, True, False],
        [True, True, True, True],
    ]
    assert sc[1, -1] == 1.0


def test_masks():
    ids = [str(i) for i in range(100)]
    g = dict(entities=ids, triples=[(i, "r", str((int(i) + 1) % 100)) for i in ids])
    new, m = s.rewire(g, ids, "example")
    assert len(set(new["triples"])) == 100 and m.count(1) == 10
    diffs = set(g["triples"]) ^ set(new["triples"])
    assert {i for i, v in zip(ids, m) if v} == {k for h, _, t in diffs for k in (h, t)}
