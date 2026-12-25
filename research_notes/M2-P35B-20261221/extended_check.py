"""Post-run CPU audit only. Read immutable GPU results and write a separate receipt."""

from __future__ import annotations

import csv
import json
import sys
import time
from typing import Any

import classify as cl
import numpy as np
import pairs_run as s
from run import sha, write_json


def main(token: str) -> None:
    tic = time.perf_counter()
    manifest = s.AN / "manifest.json"
    assert __debug__ and sha(manifest) == token
    meta = json.loads(manifest.read_bytes())
    assert meta["inputs"]["hashes"] == s.hashes()
    for name, h in meta["artifacts"]["hashes"].items():
        path = s.Path(name)
        assert path.resolve().is_relative_to(s.OUT.resolve()) and sha(path) == h
    with (s.AN / "metrics.csv").open(encoding="utf8") as f:
        rows = list(csv.DictReader(f))
    dest = s.OUT / "extended_cpu"
    dest.mkdir()
    results = []
    n = 49152
    y = np.repeat([1.0, 0.0], n)
    lab = np.repeat([1.0, 0.0], 384)

    def auc_by_rep(sc: np.ndarray) -> np.ndarray:
        return np.array(
            [
                cl.auroc_fast(lab, x.ravel())
                for x in sc.reshape(2, 128, 384).transpose(1, 0, 2)
            ]
        )

    for size in s.SIZES:
        # Independent assembly from pair-level records, streaming one context file at a time.
        means = np.empty((4, 2 * n, 12, 17))
        for i, file in enumerate(sorted(s.RAW.glob("chunk*.npz"))):
            with np.load(file, allow_pickle=False) as pack:
                raw = pack[str(size)].reshape(6144, 6, 12, 18)
                total = np.zeros((6144, 12, 17))
                for j in range(6):
                    total += raw[:, j, :, :17]
                    if j + 1 in s.K:
                        means[s.K.index(j + 1), 6144 * i : 6144 * (i + 1)] = total / (
                            j + 1
                        )
        for pos, regime in enumerate(("uniform40", "pooled81"), 1):
            with np.load(
                s.AN / f"scores_{size}_{regime}.npz", allow_pickle=False
            ) as gpu:
                for domain_idx, domain in enumerate(s.DOMAINS):
                    for ik, k in enumerate(s.K):

                        def relevant(row: dict[str, str]) -> bool:
                            if row["size"] != str(size) or row["regime"] != regime:
                                return False
                            source = (
                                "matched" if row["fit"] == "transfer" else row["domain"]
                            )
                            count = 1 if row["fit"] == "frozen1" else int(row["k"])
                            return source == domain and count == k

                        tasks = [row for row in rows if relevant(row)]
                        tr = np.concatenate(
                            [
                                means[ik, :n, 3 * domain_idx + offset]
                                for offset in (pos, 0)
                            ]
                        )
                        tests = []
                        for row in tasks:
                            j = s.K.index(int(row["k"]))
                            col = 3 * s.DOMAINS.index(row["domain"])
                            tests.extend([means[j, n:, col + pos], means[j, n:, col]])
                        # Reference CPU model: direct NumPy kernel, not the GPU normal equations.
                        x, z = cl.standardize_fit_apply(tr, np.vstack([tr[n:], *tests]))
                        indices = np.linspace(0, n - 1, 128, dtype=int)
                        centers = x[np.r_[indices + n, indices]]

                        def kernel(v: np.ndarray) -> np.ndarray:
                            return np.exp((-1.0 / 17) * cl._sq_dists(v, centers))

                        design = kernel(x)
                        matrix = design.T @ design + 0.01 * np.eye(256)
                        w = np.linalg.solve(matrix, design.T @ y)
                        condition = float(np.linalg.cond(matrix))
                        prediction = np.concatenate(
                            [kernel(part) @ w for part in np.split(z, len(z) // n)]
                        )
                        cut = float(np.quantile(prediction[:n], 0.95, method="linear"))
                        for row, pred in zip(
                            tasks, np.split(prediction[n:], len(tasks)), strict=True
                        ):
                            name = "__".join([row["fit"], row["domain"], row["k"]])
                            saved = gpu[name]
                            delta = np.abs(saved - pred)
                            ref_auc = auc_by_rep(pred)
                            diff = np.abs(ref_auc - auc_by_rep(saved))
                            info: dict[str, Any] = dict(
                                size=size,
                                regime=regime,
                                task=name,
                                condition=condition,
                                max_error=float(delta.max()),
                                over_1e_minus8=int((delta > 1.0e-8).sum()),
                                cut_error=abs(cut - float(row["cut"])),
                                flags_changed=int(
                                    ((saved > float(row["cut"])) != (pred > cut)).sum()
                                ),
                                reps_changed=int(np.count_nonzero(diff)),
                                max_rep_delta=float(diff.max()),
                                auc_delta=float(ref_auc.mean()) - float(row["auc"]),
                                pooled_delta=cl.auroc_fast(y, pred)
                                - float(row["pooled_auc"]),
                            )
                            results.append(info)
                    print(size, regime, domain, len(results), flush=True)
        del means
    assert len(results) == 160
    cl.write_csv(dest / "cpu_vs_gpu.csv", results)
    receipt = dict(
        scope="supplementary, after registration",
        manifest=token,
        check_sha256=sha(s.D / "extended_check.py"),
        csv_sha256=sha(dest / "cpu_vs_gpu.csv"),
        models=64,
        rows=len(results),
        scores=2 * n * len(results),
        max_score_error=max(x["max_error"] for x in results),
        over_tolerance=sum(x["over_1e_minus8"] for x in results),
        flags_changed=sum(x["flags_changed"] for x in results),
        reps_changed=sum(x["reps_changed"] for x in results),
        max_mean_auc_error=max(abs(x["auc_delta"]) for x in results),
        max_pooled_auc_error=max(abs(x["pooled_delta"]) for x in results),
        seconds=time.perf_counter() - tic,
        finished=s.now(),
    )
    write_json(dest / "receipt.json", receipt)
    print(receipt)


if __name__ == "__main__":
    main(sys.argv[1])
