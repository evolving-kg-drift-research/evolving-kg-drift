"""Independent numerical cross-check on pinned Dev arrays, no training."""

from __future__ import annotations

import json
from collections import Counter
from hashlib import sha256
from typing import Any

import numpy as np
import pyarrow.parquet as pq

from demo import ROOT, inputs, require


def distances(x: np.ndarray, y: np.ndarray, folds: np.ndarray) -> np.ndarray:
    require(x.shape == y.shape == (3, len(folds), 64), "shape")
    result = np.empty((3, len(folds)))
    for k in range(5):
        test = folds == k
        left = x - x[:, ~test].mean(axis=1, keepdims=True)
        right = y - y[:, ~test].mean(axis=1, keepdims=True)
        u, s, vt = np.linalg.svd(right[:, ~test].transpose(0, 2, 1) @ left[:, ~test])
        require(
            bool(np.all(s[:, -1] > s[:, 0] * np.finfo(float).eps * (~test).sum())),
            "rank",
        )
        a, b = left[:, test], right[:, test] @ (u @ vt)
        cosine = (a * b).sum(2) / (
            np.linalg.norm(a, axis=2) * np.linalg.norm(b, axis=2)
        )
        result[:, test] = 1 - np.clip(cosine, -1, 1)
    return np.median(result, axis=0)


def verify(
    data: Any, buckets: np.ndarray, folds: np.ndarray, ref: dict[str, Any]
) -> None:
    cal = np.array(
        [distances(data[f"{j}_base"], data[f"{j}_growth"], folds) for j in range(6)]
    )
    centers, scales, cutoffs = np.empty((3, len(folds)))
    # Only the three archived Dev populations. Compute leave-ID-out by chunks.
    groups = np.zeros_like(buckets) if len(folds) == 296 else (buckets > 0).astype(int)
    for g in np.unique(groups):
        ids = np.flatnonzero(groups == g)
        require(len(ids) > 50, "support")
        for start in range(0, len(ids), 32):
            batch = ids[start : start + 32]
            matrix = np.broadcast_to(ids, (len(batch), len(ids)))
            others = matrix[matrix != batch[:, None]].reshape(len(batch), -1)
            sample = cal.T[others].reshape(len(batch), -1)
            centers[batch] = np.median(sample, axis=1)
            scales[batch] = np.median(abs(sample - centers[batch, None]), axis=1)
            idx = (95 * sample.shape[1] + 99) // 100 - 1
            cutoffs[batch] = np.partition(sample, idx, axis=1)[:, idx]
    require(bool(np.all(scales >= 1e-12)), "MAD")
    for arm in ("growth", "positive"):
        delta = distances(data["6_base"], data["6_" + arm], folds)
        excess = delta - centers
        sed = np.maximum(0, excess) / (1.4826 * scales + 1e-4)
        saved = data[arm]
        np.testing.assert_allclose(
            np.column_stack((delta, excess, sed, cutoffs)),
            saved[:, :4],
            rtol=0,
            atol=1e-9,
        )
        np.testing.assert_array_equal(delta > cutoffs, saved[:, 4])
    tiers = np.array(json.loads(data["meta"].item())["tiers"])
    neg, pos = data["growth"], data["positive"]
    for k in (-1, 0, 1, 2):
        mask = buckets >= 0 if k < 0 else buckets == k
        target = mask & (tiers == "direct_target")
        other = mask & (tiers != "direct_target") & (tiers != "direct_head")
        gap = pos[target, 2, None] - pos[other, 2]
        auc = ((gap > 0).sum() + 0.5 * (gap == 0).sum()) / gap.size
        value, n = ref[f"auc/{k}"]
        require(
            n is None and abs(value - auc) <= np.finfo(float).eps,
            f"AUROC {value} {auc}",
        )
        for label, v in (
            ("sens", pos[target, 4]),
            ("cal", neg[mask, 4]),
            ("before", neg[target, 4]),
            ("sed2", pos[target, 2] >= 2),
        ):
            require(ref[f"{label}/{k}"] == [v.mean(), len(v)], label)
    far = pos[tiers == "far_isolated", 4]
    require(ref["far"] == [far.mean() if len(far) else None, len(far)], "far")


def main() -> None:
    files = inputs()
    folder = "outputs/b1_dev_screen_20261215_v1/"
    hashes = json.loads(files[folder + "manifest.json"].read_bytes())["artifacts"][
        "hashes"
    ]
    blocks = json.loads(files[folder + "blocks.json"].read_bytes())
    total = count = 0
    for start, end in (("T01", "T02"), ("T02", "T03"), ("T05", "T06")):
        path = files[
            f"outputs/m1_prod_dryrun_20261210/snapshots/{start}/snapshot_edges.parquet"
        ]
        rows = pq.read_table(path, columns=["subject_id", "object_id"]).to_pylist()
        degree = Counter(x for row in rows for x in row.values())
        ids = sorted(degree)
        buckets = np.digitize([degree[i] for i in ids], [3, 6])
        folds = np.empty(len(ids), dtype=int)
        for b in range(3):
            indices = np.flatnonzero(buckets == b)
            keys = [
                sha256(f"s5-fold|{start}->{end}|{ids[i]}".encode()).digest()
                for i in indices
            ]
            folds[indices[np.argsort(keys)]] = np.arange(len(indices)) % 5
        for name, ref in blocks.items():
            if not name.startswith(start + "_"):
                continue
            f = ROOT / folder / name
            require(sha256(f.read_bytes()).hexdigest() == hashes[name], name)
            with np.load(f, allow_pickle=False) as data:
                verify(data, buckets, folds, ref)
            total += len(ids)
            count += 1
        print(start, count, total, flush=True)
    require(count == len(blocks) == 192, "coverage")
    print(
        f"OK {count} blocks, {count * 8 * 3 * 5} fits, {2 * total} flags, {count * 21} metrics"
    )


if __name__ == "__main__":
    main()
