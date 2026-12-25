"""Fixture only. Run directly from repository root in the isolated environment."""

from __future__ import annotations

import hashlib
import unittest

import numpy as np
import run_a1_screening as a1
from backend import Tables, schedule, train

SEEDS = (13, 37, 101)
GOLDEN = {
    1: "b0ca321f3a3dda0b2991a4c6b3ea4753034a365e37c0ad3f712930a7b03f6f87",
    10: "e27574892f88d8800653a4287d75578653532f1a163a0d937d5e960c211e2636",
    100: "3c2814c3487168832bf08269b8136627b0ff9e76f7d68512621b7561b1d2b4d0",
    400: "b1db3aee51f7fad2835d40835219bf03859dfc6e0b5282602bead20f77a86863",
}
DOMAIN = "gpu12-fixture-v1"
GRAPH = [(0, 0, 1), (1, 0, 2), (2, 1, 2), (3, 1, 4), (5, 0, 3), (4, 0, 5)]


def fixture(
    edges: list[tuple[int, int, int]], n: int, epochs: int, zero: bool = False
) -> tuple[Tables, Tables]:
    starts, ends = [], []
    for seed in SEEDS:
        entities = {f"e{i}": i for i in range(n)}
        relations = {"r0": 0, "r1": 1}
        cfg = a1.TransEConfig(
            dimension=64,
            margin=2.0,
            learning_rate=0.01,
            epochs=epochs,
            batch_size=1,
            seed=seed,
        )
        model = a1.TransEModel(entities, relations, cfg)
        model.entity_embeddings = [
            a1._id_vector(seed, DOMAIN, "entity", key) for key in entities
        ]
        model.relation_embeddings = [
            a1._id_vector(seed, DOMAIN, "relation", key) for key in relations
        ]
        if zero:
            model.entity_embeddings = [[0.0] * 64 for _ in entities]
            model.relation_embeddings = [[0.0] * 64 for _ in relations]
        slots = schedule(edges, n, epochs, a1.SplitStream(seed, DOMAIN, list(range(n))))
        starts.append(
            (
                np.array(model.entity_embeddings),
                np.array(model.relation_embeddings),
                slots,
            )
        )
        rng = a1.SplitStream(seed, DOMAIN, list(range(n)))
        losses = [model.train_epoch(edges, rng, set(edges)) for _ in range(epochs)]
        ends.append((model.entity_embeddings, model.relation_embeddings, losses))
    return tuple(np.stack(v) for v in zip(*starts, strict=True)), tuple(
        np.stack(v) for v in zip(*ends, strict=True)
    )


def digest(tables: Tables) -> str:
    return hashlib.sha256(b"".join(x.tobytes() for x in tables)).hexdigest()


class Parity(unittest.TestCase):
    def compare(self, inputs: Tables, expected: Tables) -> None:
        original = digest(inputs)
        for name in ("numba", "cuda"):
            for repeat in range(2):
                with self.subTest(backend=name, repeat=repeat):
                    result = train(*inputs, backend=name)
                    self.assertEqual(original, digest(inputs))
                    for actual, target in zip(result, expected, strict=True):
                        np.testing.assert_array_equal(
                            actual.view(np.uint64), target.view(np.uint64)
                        )

    def test_trajectory(self) -> None:
        self.assertEqual((a1.DIM, a1.LR, a1.MARGIN, a1.EPOCHS), (64, 0.01, 2.0, 400))
        for epochs in (1, 10, 100, 400):
            inputs, expected = fixture(GRAPH, 6, epochs)
            self.assertEqual(set(inputs[2][..., 3].flat), {0, 1})
            self.compare(inputs, expected)
            self.assertEqual(digest(expected), GOLDEN[epochs])
            print(epochs, digest(expected), flush=True)

    def test_saturated(self) -> None:
        inputs, expected = fixture(
            [(h, 0, t) for h in range(2) for t in range(2)], 2, 3
        )
        self.assertTrue((inputs[2][..., 4] == -1).all())
        self.assertTrue((expected[2] == 0).all())
        self.compare(inputs, expected)

    def test_zero_norm(self) -> None:
        self.compare(*fixture(GRAPH, 6, 2, True))

    def test_reject(self) -> None:
        (e, r, s), _ = fixture(GRAPH, 6, 1)
        with self.assertRaises(ValueError):
            train(e.astype(np.float32), r, s)
        with self.assertRaises(ValueError):
            train(e, r, s, backend="auto")
        e[0, 0, 0] = np.nan
        with self.assertRaises(ValueError):
            train(e, r, s)
        e[0, 0, 0] = 0
        s[0, 0, 0, 4] = 6
        with self.assertRaises(ValueError):
            train(e, r, s)


if __name__ == "__main__":
    unittest.main(verbosity=2)
