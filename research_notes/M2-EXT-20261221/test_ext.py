"""Engineering tests only. Run with the GPU.7 dependency environment."""

from __future__ import annotations

import tempfile
import unittest
from pathlib import Path
import numpy as np
import external as ext
import run_a1_screening as a


class ExternalTests(unittest.TestCase):
    def test_target_shortfall(self) -> None:
        graph = ext.graph(
            [("h" + str(i), "r", "t" + str(d)) for d in (1, 3, 6) for i in range(d)]
        )
        growth, _, _ = a.build_synthetic_extension_graph(
            graph, 6, {"r": 6}, skew=False, ext_domain="unit", prefix="syn"
        )
        iv, meta = a.build_50pct_intervention_graph(
            graph, growth, {"r": 6}, tid="unit", family="random", block=0
        )
        self.assertEqual(len(meta["targets"]), 3)
        with self.assertRaisesRegex(ValueError, "INFEASIBLE"):
            ext.validate_targets(graph, growth, iv, meta)

    def test_edges(self) -> None:
        self.assertEqual(
            ext.allocate({"z": 1, "a": 1, "m": 1}), {"a": 1, "m": 0, "z": 0}
        )
        with self.assertRaises(ValueError):
            ext.graph([("x", "r", "y")] * 2)
        with self.assertRaises(ValueError):
            ext.graph([("x", "", "y")])

    def test_lto(self) -> None:
        rng = np.random.default_rng(101)
        for n in [51, 52, 53, 54, 117, 256]:
            for x in [
                rng.random(n),
                rng.integers(0, 6, n).astype(float),
                np.arange(n, dtype=float),
            ]:
                d = rng.random(n)
                b = np.zeros(n, dtype=int)
                out = ext.lto(d, x, b)
                slow = a.cf.entity_scores(d, x, b, 50, 1e-4)
                np.testing.assert_array_equal(out["r"], slow["signed_excess"])
                np.testing.assert_array_equal(out["sed_plus"], slow["sed_plus"])
                for i in range(n):
                    ref = np.delete(x, i)
                    self.assertEqual(
                        out["q95"][i], np.quantile(ref, 0.95, method="inverted_cdf")
                    )
        q = ext.lto(np.zeros(51), np.arange(51.0), np.zeros(51))["q95"]
        self.assertFalse(ext.lto(q, np.arange(51.0), np.zeros(51))["q_call"].any())
        for x in (np.zeros(51), np.arange(50.0), np.full(51, np.nan)):
            with self.assertRaises(ValueError):
                ext.lto(x, x, np.zeros(len(x)))

    def test_receipt(self) -> None:
        with tempfile.TemporaryDirectory() as d:
            dest = Path(d) / "block"
            ext.write_checkpoint(dest, "a", {"x": np.arange(4)})
            np.testing.assert_array_equal(
                ext.read_checkpoint(dest, "a")["x"], np.arange(4)
            )
            with self.assertRaises(ValueError):
                ext.read_checkpoint(dest, "b")
            with self.assertRaises(FileExistsError):
                ext.write_checkpoint(dest, "a", {"x": np.arange(2)})
            with dest.with_suffix(".npz").open("ab") as f:
                f.write(b"corrupt")
            with self.assertRaises(ValueError):
                ext.read_checkpoint(dest, "a")


if __name__ == "__main__":
    unittest.main()
