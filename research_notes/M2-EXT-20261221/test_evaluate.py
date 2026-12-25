"""Independent CPU checks for E1/E2/E3 contracts, no pilot training."""

from __future__ import annotations

import unittest
import numpy as np

import external as ext
import evaluate as ev
import engine
from external import a


class ScoringTests(unittest.TestCase):
    def test_score_matches_historical(self) -> None:
        rng = np.random.default_rng(101)
        n = 216
        b = np.repeat([0, 1, 2], [50, 66, 100])
        f = a.cf.stratified_folds([str(i) for i in range(n)], b.tolist(), "fixture", 5)
        g = a.merged_group_array(b)
        rel = rng.normal(size=(3, 4, 64))
        orig = rng.normal(size=(n, 64))
        left, right = (orig + rng.normal(scale=0.2, size=(3, n, 64)) for _ in range(2))
        oracle = a.align_and_score_within6(left, right, rel, rel, f, b, g)
        current, diag = ext.score(left, right, f, b)
        self.assertEqual(len(diag), 45)
        for key, value in current.items():
            np.testing.assert_array_equal(value, oracle[key])
        with self.assertRaises(ValueError):
            ext.score(left, np.zeros_like(right), f, b)
        with self.assertRaises(ValueError):
            ext.score(left, right[:2], f, b)

    def test_flags_ci(self) -> None:
        cases = [
            ([0.05] * 16, "INCONCLUSIVE"),
            ([0.05, 0.06] * 8, "PASS"),
            ([0.35, 0.36] * 8, "CLEAR_FAIL"),
            ([0.08, 0.10] * 8, "INCONCLUSIVE"),
        ]
        for vals, expected in cases:
            self.assertEqual(
                ev.measure(vals, [2000] * 16, 0.02, 0.09)["state"], expected
            )
        self.assertEqual(
            ev.measure([0.05, 0.06] * 8, [10, 20] * 8, 0.02, 0.09)["state"],
            "INCONCLUSIVE",
        )
        self.assertEqual(
            ev.measure([0.95, 0.99] * 8, [], 0.75, 1, auc=True)["state"], "PASS"
        )
        self.assertEqual(
            ev.measure([0.4, 0.49] * 8, [], 0.75, 1, auc=True)["state"], "CLEAR_FAIL"
        )

    def test_cells(self) -> None:
        tiers = np.tile(
            ["direct_target"] * 4 + ["direct_head"] + ["far_isolated"] * 55, 3
        )
        b = np.repeat([0, 1, 2], 60)
        rows = []
        for i in range(16):
            out = {
                "delta": np.arange(180) * 1.0,
                "r": np.zeros(180),
                "sed_plus": np.ones(180),
                "q_call": np.arange(180) % 20 == 0,
                "sed2_call": np.zeros(180, bool),
                "q95": np.ones(180),
            }
            for ds in ext.SETS:
                for arm in ext.ARMS[1:]:
                    iv = arm.startswith("iv_")
                    sub = ev.cell_rows(ds, i, arm, out, b, tiers if iv else None)
                    if iv:
                        self.assertTrue(
                            all(
                                r["auc"] == 0.5 and r["n_control"] == 55
                                for r in sub[1:]
                            )
                        )
                    rows.extend(sub)
        summary = ev.summarize(rows)
        self.assertEqual(summary["counts"], {"INCONCLUSIVE": 57})
        with self.assertRaises(ValueError):
            ev.summarize(rows[:-1])

    def test_capacity_and_order(self) -> None:
        with self.assertRaises(ValueError):
            engine.capacity(1, 1, 1, 100 * engine.MIB)
        g = ext.graph([("0001", "x", "0002"), ("0002", "x", "0001")])
        j = engine.job(g, 37, "unit")
        self.assertEqual(j.ids, ["0001", "0002"])
        full = engine.job(ext.graph([("a", "r", "a")]), 101, "singleton")
        self.assertTrue(all(slots[0, -1] == -1 for slots in engine.schedule(full, 3)))

    def test_direct_lto(self) -> None:
        for seed in a.SEEDS:
            rng = np.random.default_rng(seed)
            for n in [101, 102, 193, 513]:
                groups = rng.integers(0, 3, n)
                x = np.round(rng.random(n), 2)
                d = rng.random(n)
                out = ext.lto(d, x, a.merged_group_array(groups))
                ev.verify_score(out, groups)


if __name__ == "__main__":
    unittest.main()
