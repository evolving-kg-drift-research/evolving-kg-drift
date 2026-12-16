"""B3.1 — Dev invariance checks before any growth comparison."""
from __future__ import annotations

import sys
from pathlib import Path

import numpy as np

from scripts.m2_b3 import SEEDS, SplitStream, binding, check, finish, graph, make_model, train, vector
from scripts.m2_calibration_study import align, save_rows, unit
from scripts.m2_dev_pairs import source


def run(out: Path) -> None:
    out.mkdir(parents=True, exist_ok=False)
    a, b = (graph(source(s)[0]) for s in ("T01", "T02"))
    rows = []
    for seed in SEEDS:
        for keyed in (False, True):
            first, second = (make_model(g, seed, keyed, "dev") for g in (a, b))
            for k, attr in [("entities", "get_entity_embedding"), ("relations", "get_relation_embedding")]:
                ids = sorted(set(a[k]) & set(b[k]))
                n = sum(getattr(first, attr)(e) == getattr(second, attr)(e) for e in ids)
                check(n == (len(ids) if keyed else (1 if k == "entities" else 0)), "Unexpected ID comparison")
                rows.append(dict(seed=seed, keyed=keyed, kind=k, persistent=len(ids), identical=n))
        job = ("id", a, seed, True, True, "dev")
        left = train(job, epochs=2)
        right = train(job, reverse=True, epochs=2)
        for x, y in zip(left[2:], right[2:]):
            np.testing.assert_array_equal(x, y)
        check(vector(seed, "dev", "entity", "X") != vector(seed, "dev", "relation", "X"), "Collision")
        for name in ("a", "n", "z"):
            before = graph([("g", "g", "u"), ("u", "u", "g")])
            after = graph(before["triples"] + [(name, name, "u")])
            old, new = (make_model(g, seed, True, "dev") for g in (before, after))
            for e in ("g", "u"):
                check(old.get_entity_embedding(e) == new.get_entity_embedding(e) and
                      old.get_relation_embedding(e) == new.get_relation_embedding(e), "Insert changed old ID")
        x1, x2 = (SplitStream(seed, "dev", list(range(10))) for _ in range(2))
        for _ in range(50):
            check(x1.random() == x2.random() and x1.randint(0, 9) == x2.randint(0, 9), "Stream dependence")
            for _ in range(7):
                x2.randint(0, 9)
    rng = np.random.default_rng(13)
    x = unit(rng.normal(size=(3, 320, 64)))
    y = x @ np.linalg.qr(rng.normal(size=(64, 64)))[0] + rng.normal(size=(3, 1, 64))
    folds = np.arange(320) % 5
    rigid, _ = align(x, y, folds)
    check(float(rigid[:, :3].max()) < 1e-12, "Rigid transform")
    y[:, 0] += 0.1
    moved, _ = align(x, y, folds)
    check(bool((moved[0, :3] > rigid[0, :3]).all()), "Missed planted change")
    np.savez(out / "rigid.npz", rigid=rigid, moved=moved)
    save_rows(out / "identity.csv", rows)
    finish(out, "B3.1", "scripts/m2_b31_identity.py", [a, b], **binding([a, b]))


if __name__ == "__main__":
    run(Path(sys.argv[1]))
