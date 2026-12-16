"""B3 Dev-only checks on deliberately small graphs."""
from __future__ import annotations

import numpy as np
import pytest

from scripts.m2_b3 import SplitStream, graph, make_model, train, vector


def test_initialization_uses_only_identity_and_seed() -> None:
    base = graph([("k", "k", "u"), ("u", "k", "w")])
    larger = graph([("a", "a", "k"), *base["triples"]])
    a, b = [make_model(g, 13, True, "dev") for g in (base, larger)]
    assert a.get_entity_embedding("k") == b.get_entity_embedding("k")
    assert a.get_relation_embedding("k") == b.get_relation_embedding("k")
    assert a.get_entity_embedding("k") != a.get_relation_embedding("k")
    assert vector(37, "dev", "entity", "k") != a.get_entity_embedding("k")
    with pytest.raises(ValueError, match="seed"):
        vector(42, "dev", "entity", "k")


def test_seed_replay_is_invariant_to_row_permutation() -> None:
    g = graph([("k", "k", "u"), ("u", "k", "w"), ("w", "x", "t")])
    job = ("replay", g, 13, True, True, "dev")
    a, b = [train(job, reverse=rev, epochs=3) for rev in (True, False)]
    for left, right in zip(a[2:], b[2:]):
        np.testing.assert_array_equal(left, right)


def test_draw_retries_do_not_perturb_other_slots() -> None:
    a, b = [SplitStream(37, "dev", list(range(7))) for _ in range(2)]
    for _ in range(40):
        assert a.random() == b.random() and a.randint(0, 6) == b.randint(0, 6)
        for _ in range(99):
            b.randint(0, 6)
        x, y = list(range(24)), list(range(24))
        a.shuffle(x)
        b.shuffle(y)
        assert x == y
    with pytest.raises(ValueError):
        a.randint(0, 7)


def test_intervention_accepts_json_and_keeps_infeasible_targets() -> None:
    import json

    from scripts.m2_b33_dose import augment

    data = graph([("p", "works_at", "x"), ("q", "works_at", "y"), ("z", "other", "x"),
                  ("w", "other", "x")])
    data["high"] = [("p", "works_at", "y"), ("q", "works_at", "x"), *data["triples"][2:]]
    new = augment(json.loads(json.dumps(data)))
    assert new["requested"] == {"x": 2, "y": 1}
    assert new["actual"] == {"x": 1, "y": 1}
    assert new["high"] == data["high"]


def test_block_uncertainty_uses_differences_and_excludes_pilot() -> None:
    from scripts.m2_b34_calibrate import permutations, summary

    data = []
    for block, (x, y) in enumerate([(1., 0.), (.1, .2), (.3, .6)]):
        for method, v in (("within6", x), ("paired3", y)):
            data.append(dict(stage="pilot" if not block else "evaluation", scenario="s", group="all", n=100,
                             bucket=-1, treatment="zero", block=block, method=method,
                             q=v, new=v, lost=v, sed2=v, zeros=v, mean_sed=v))
    result = next(r for r in summary(data) if r["metric"] == "q" and r["stage"] == "evaluation")
    assert result["blocks"] == 2
    np.testing.assert_allclose([result["difference"], result["paired_mcse"]], [.2, .1])
    with pytest.raises(ValueError, match="Duplicate"):
        summary(data + data[:1])
    draws = [tuple(p) for i in range(2) for p in permutations(i, 24).values()]
    assert all(sorted(p) == list(range(24)) for p in draws)
    assert len(set(draws)) == 8


def test_matched_recurring_population_detects_lost_pair() -> None:
    from scripts.m2_b35_panel import identical_rows

    q = np.array(["one", "one", "two", "two", "single"])
    z = np.ones((len(q), 3))
    np.testing.assert_array_equal(identical_rows(q, z), [True]*4 + [False])
    z[1, 1] = np.nan
    with pytest.raises(ValueError, match="Non-identical"):
        identical_rows(q, z)


def test_vectorized_wcb_agrees_with_project_runner() -> None:
    from scripts.m2_b35_inference import CASES, EFFECTS, trials

    rng = np.random.default_rng(37)
    q = np.repeat(np.arange(30), 9)
    t = np.tile(np.arange(9), 30)
    keep = (q + t) % 4 != 0
    x = rng.normal(size=len(q))
    y = rng.random((len(q), len(CASES)*len(EFFECTS)))
    p = trials(x[keep], y[keep], q[keep], t[keep], seed=13, validate=True)
    assert p.shape == (2, y.shape[1])
    assert ((0 < p) & (p <= 1)).all()
    np.testing.assert_array_equal(p[0, ::len(EFFECTS)], p[1, ::len(EFFECTS)])
