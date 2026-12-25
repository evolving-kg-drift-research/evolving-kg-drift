"""Independent reconstruction from saved embeddings. No access to downstream outcomes."""

from __future__ import annotations

import hashlib
import json
import math
from collections import Counter
from itertools import product
from pathlib import Path
from typing import Any

import numpy as np
from gpu73 import _import_role, load_t01_t02_t03_specs
from lab9 import ROOT, OUT, check, sha, registration

HERE = Path(__file__).resolve().parent
SRC = ROOT / "reports/figures_c" / OUT.name
CPU = ROOT / "outputs/role48_dev_20261220_v1"
GROUPS = list(product(("T01", "T02"), ("degree", "random"), ("A", "B")))
METHODS = ("B1", "equal_mass", "QR", "EB", "EB_group")
EPS = 1e-6
DIAGS = []


def hash_json(x: Any) -> str:
    return hashlib.sha256(
        json.dumps(
            x, sort_keys=True, ensure_ascii=False, separators=(",", ":")
        ).encode()
    ).hexdigest()


def read(path: Path) -> dict:
    return json.loads(path.read_bytes())


def verify_inputs() -> tuple:
    header = registration()
    m = read(OUT / "manifest.json")
    s = read(SRC / "manifest.json")
    check(
        sha(SRC / "manifest.json")
        == "e66da2f1bbed9530b83cb3b50e322e7c1e43c6556baaaab2f1330d161e988ed4",
        "analysis pin",
    )
    check(
        m["completed"] == 16128
        and m["inputs"] == header["inputs"]
        and m["mode"] == "fresh",
        "binding",
    )
    check(
        s["inputs"]["training_manifest"] == sha(OUT / "manifest.json")
        and s["inputs"]["registration_pin"] == sha(OUT / "registration.json"),
        "chain",
    )
    for name, field in [
        ("M2-ROLE48-20261220/analysis.py", "locked_analysis_py"),
        ("M2-GPU12-20261220/analysis_gpu.py", "analysis_gpu"),
    ]:
        check(
            s["inputs"][field] == sha(ROOT / "research_notes" / name), "analysis code"
        )
    for folder, manifest, n in [(OUT, m, 770), (SRC, s, 6)]:
        hashes = manifest["artifacts"]["hashes"]
        check(len(hashes) == n, "artifact count")
        for f, h in hashes.items():
            check(Path(f).name == f and sha(folder / f) == h, f)
    specs, info, old = load_t01_t02_t03_specs()
    check(
        header["schedule"] == old["schedule"] and len(header["schedule"]) == 384,
        "identical schedules",
    )
    check(
        header["config"]
        == read(ROOT / "research_notes/M2-ROLE48-20261220/design.json"),
        "design",
    )
    return header, specs, info


def folds_for(names: list, b: np.ndarray, salt: str) -> np.ndarray:
    folds = np.full(len(names), -1)
    for k in range(3):
        indices = sorted(
            np.flatnonzero(b == k),
            key=lambda i: hashlib.sha256(
                f"s5-fold|{salt}|{names[i]}".encode()
            ).digest(),
        )
        folds[indices] = np.arange(len(indices)) % 5
    check((folds >= 0).all(), "fold")
    return folds


def aligned(x: np.ndarray, y: np.ndarray, folds: np.ndarray) -> np.ndarray:
    delta = np.empty(x.shape[:2])
    for s in range(3):
        for k in range(5):
            test = folds == k
            a = x[s] - x[s, ~test].mean(0)
            b = y[s] - y[s, ~test].mean(0)
            u, sig, v = np.linalg.svd(b[~test].T @ a[~test], full_matrices=False)
            q = u @ v
            rank = (
                sig > sig.max() * max(a[~test].shape) * np.finfo(float).eps
            ).sum() / 64
            orth = np.linalg.norm(q.T @ q - np.eye(64)) / 64
            fit = np.linalg.norm(b[~test] @ q - a[~test]) / np.linalg.norm(a[~test])
            xx, yy = a[test], b[test] @ q
            hold = np.linalg.norm(yy - xx) / np.linalg.norm(xx)
            check(
                rank >= 0.9 and orth <= 1e-6 and hold <= 1.50 and hold - fit <= 0.65,
                "alignment",
            )
            DIAGS.append((rank, orth, hold, hold - fit))
            nx, ny = np.linalg.norm(xx, axis=1), np.linalg.norm(yy, axis=1)
            check(min(nx.min(), ny.min()) >= 1e-12, "norm")
            delta[s, test] = 1 - np.clip(
                ((xx / nx[:, None]) * (yy / ny[:, None])).sum(1), -1, 1
            )
    return np.sort(delta, axis=0)[1]


def eb(cal: np.ndarray, degree: np.ndarray) -> tuple:
    # Independent closed-form OLS slope with intercept, including constant degrees.
    x = np.log1p(degree)
    centered = x - x.mean()
    ss = centered @ centered

    def moments(y: np.ndarray) -> tuple:
        n = y.shape[0]
        u = y.mean(0)
        trend = u.mean() + (centered @ u / ss if ss > 1e-15 else 0.0) * centered
        noise = max(1e-12, y.var(axis=0, ddof=1).mean())
        between = max(0.0, (u - trend).var(ddof=2) - noise / n)
        w = between / (between + noise / n)
        return trend + w * (u - trend), np.sqrt(noise * (1 + w / n)), w

    loo = []
    for j in range(6):
        mu, sd, _ = moments(np.delete(cal, j, axis=0))
        loo.append((cal[j] - mu) / sd)
    mu, sd, w = moments(cal)
    z = np.array(loo)
    rank = math.ceil(0.95 * (z.size + 1)) - 1
    cutoff = np.partition(z.ravel(), rank)[rank]
    return mu + sd * cutoff, z, cutoff, w


def lto_flags(cal: np.ndarray, target: np.ndarray, b: np.ndarray) -> tuple:
    # delta > left Q95 iff weight strictly below delta reaches 95%.
    raw = np.zeros(len(b), bool)
    balanced = raw.copy()
    for pool in [[0, 1, 2]] if len(b) == 296 else [[0], [1, 2]]:
        ids = np.flatnonzero(np.isin(b, pool))
        check(len(ids) - 1 >= 50, "support")
        below = []
        sizes = []
        for k in pool:
            own = b[ids] == k
            ref = np.sort(cal[:, b == k].ravel())
            below.append(
                np.searchsorted(ref, target[ids], side="left")
                - own * (cal[:, ids] < target[ids]).sum(0)
            )
            sizes.append(len(ref) - 6 * own)
        sizes = np.stack(sizes)
        below = np.stack(below)
        raw[ids] = 100 * below.sum(0) >= 95 * sizes.sum(0)
        mass = np.prod(sizes, axis=0)
        balanced[ids] = 100 * (below * (mass // sizes)).sum(0) >= 95 * len(pool) * mass
    return raw, balanced


def qr_flags(
    y: np.ndarray, observed: np.ndarray, degree: np.ndarray, b: np.ndarray
) -> np.ndarray:
    x = np.log1p(degree)
    X = np.stack(
        [
            np.ones_like(x),
            x,
            np.maximum(x - np.log(4.0), 0),
            np.maximum(x - np.log(7.0), 0),
            b == 1,
            b == 2,
        ],
        axis=1,
    )
    fold = np.empty_like(b)
    for k in range(3):
        idx = sorted(
            np.flatnonzero(b == k),
            key=lambda i: hashlib.sha256(f"B22-qr-{i}".encode()).digest(),
        )
        fold[idx] = np.arange(len(idx)) % 5
    mask = np.zeros(len(x), bool)
    penalty = np.diag([0] + [0.001] * 5)
    for k in range(5):
        a = X[fold != k]
        z = y[:, fold != k].T
        coeff = np.zeros(6)
        coeff[0] = np.quantile(z, 0.95)

        def objective(c: np.ndarray) -> float:
            err = z - (a @ c)[:, None]
            return (
                0.95 * err + 0.01 * np.logaddexp(0, -100 * err)
            ).mean() + 0.5 * c @ penalty @ c

        for _ in range(60):
            prob = 1 / (
                1 + np.exp(np.clip((z - (a @ coeff)[:, None]) / 0.01, -700, 700))
            )
            grad = a.T @ (prob.mean(1) - 0.95) / len(a) + penalty @ coeff
            if abs(grad).max() < 1e-8:
                break
            hess = (
                a.T @ (((prob * (1 - prob)).mean(1) * 100)[:, None] * a) / len(a)
                + penalty
            )
            step = np.linalg.solve(hess, grad)
            eta = 1.0
            while objective(coeff - eta * step) > objective(coeff) - 0.0001 * eta * (
                grad @ step
            ):
                eta /= 2
                check(eta > 1e-12, "line search")
            coeff -= eta * step
        else:
            raise ValueError("quantile regression convergence")
        mask[fold == k] = observed[fold == k] > X[fold == k] @ coeff
    return mask


def rebuild() -> None:
    header, specs, info = verify_inputs()
    role = _import_role()
    seen = set()
    unique = set()
    cpu_models = 0
    details = {}
    means = np.empty((8, 48, 7, 3))
    hits = np.empty((8, 48, 7, 5, 3), int)
    with np.load(SRC / "observations.npz", allow_pickle=False) as stored:
        expected, mu = stored["hits"], stored["means"]
    print("Verified input chain", flush=True)
    for g, group in enumerate(GROUPS):
        sid = group[0]
        base, n, counts = specs[sid]
        names = base["entities"]
        degree = np.array(base["degree"])
        b = (degree >= 3).astype(int) + (degree >= 6).astype(int)
        folds = folds_for(names, b, sid + "->" + header["config"]["pairs"][sid])
        details["degree" + str(g)] = degree
        diagnostics = np.empty((48, 7, 3, 6))
        eb_hits = np.empty((48, 7, len(names)), bool)
        for i in range(48):
            key = (*group, i)
            label = role.name(key)
            jobs, meta = role.jobs(specs, key)
            check(header["schedule"][label] == hash_json(meta), "schedule")
            check(
                not seen.intersection(meta["domains"])
                and len(set(meta["domains"])) == 7,
                "RNG reuse",
            )
            seen.update(meta["domains"])
            for job, graph, seed, _ in jobs:
                if seed == 13 and job.endswith("growth"):
                    extra = set(graph["triples"]) - set(base["triples"])
                    nodes = {v for h, _, t in extra for v in (h, t)}
                    check(
                        len(extra) == sum(counts.values())
                        and len(graph["triples"]) == len(base["triples"]) + len(extra)
                        and set(base["triples"]) <= set(graph["triples"]),
                        "growth size",
                    )
                    check(
                        len(nodes) == n
                        and not nodes.intersection(names)
                        and all(h != t for h, _, t in extra)
                        and Counter(r for _, r, _ in extra) == Counter(counts),
                        "topology",
                    )
            receipt = read(OUT / (label + ".json"))
            check(
                receipt["sha256"] == sha(OUT / (label + ".npz"))
                and receipt["key"] == list(key)
                and receipt["config_hash"] == header["inputs"]["config_hash"],
                label,
            )
            check(
                receipt["backend"] == "cuda_gpu72"
                and [
                    receipt["vram_transfers"][k]
                    for k in ("weight_h2d", "weight_dtoh", "slot_h2d", "loss_dtoh")
                ]
                == [4, 4, 80, 2],
                "GPU counters",
            )
            check(
                [[j["label"], j["seed"]] for j in receipt["jobs"]] == meta["order"]
                and len(receipt["jobs"]) == 42,
                "jobs",
            )
            unique.update(j["entities"] for j in receipt["jobs"])
            if 48 * g + i < 157:
                other = read(CPU / (label + ".json"))
                check(
                    sha(CPU / (label + ".npz")) == other["sha256"] == receipt["sha256"],
                    "CPU npz",
                )
                for j, k in zip(receipt["jobs"], other["jobs"], strict=True):
                    check(
                        all(
                            j[f] == k[f]
                            for f in ("label", "seed", "entities", "relations")
                        ),
                        "CPU",
                    )
                    cpu_models += 1
            with np.load(OUT / (label + ".npz"), allow_pickle=False) as z:
                check(
                    json.loads(str(z["meta"])) == meta
                    and set(z.files) == set(meta["graphs"]) | {"meta"},
                    "meta",
                )
                matrices = {name: z[name] for name in meta["graphs"]}
            for j in receipt["jobs"]:
                table = matrices[j["label"]]
                check(
                    table.shape == (3, len(names), 64)
                    and table.dtype == np.float64
                    and np.isfinite(table).all(),
                    "shape",
                )
                if j["label"].endswith("base"):
                    check(
                        hashlib.sha256(
                            table[[13, 37, 101].index(j["seed"])].tobytes()
                        ).hexdigest()
                        == j["entities"],
                        "base digest",
                    )
            delta = np.array(
                [
                    aligned(matrices[f"{k}_base"], matrices[f"{k}_growth"], folds)
                    for k in range(7)
                ]
            )
            for j in range(7):
                cal = np.delete(delta, j, axis=0)
                y = np.log(cal + EPS)
                obs = np.log(delta[j] + EPS)
                q, resid, cut, w = eb(y, degree)
                eb_hits[i, j] = obs > q
                grouped = np.zeros(len(names), bool)
                for k in range(3):
                    take = b == k
                    groupq = eb(y[:, take], degree[take])[0]
                    grouped[take] = obs[take] > groupq
                    diagnostics[i, j, k] = [
                        (resid[:, take] > cut).mean(),
                        y[:, take].var(axis=0, ddof=1).mean(),
                        np.median(np.exp(q[take] - groupq)),
                        w,
                        np.median(obs[take] - q[take]),
                        cut,
                    ]
                flags = np.stack(
                    [
                        *lto_flags(cal, delta[j], b),
                        qr_flags(y, obs, degree, b),
                        obs > q,
                        grouped,
                    ]
                )
                for k in range(3):
                    means[g, i, j, k] = delta[j, b == k].mean()
                    hits[g, i, j, :, k] = flags[:, b == k].sum(axis=1)
                check(
                    np.array_equal(hits[g, i, j], expected[g, i, j]),
                    f"hits {label} {j} {hits[g, i, j] - expected[g, i, j]}",
                )
        details["diag" + str(g)] = diagnostics
        details["eb" + str(g)] = eb_hits
        print(group, "PASS", abs(means[g] - mu[g]).max(), flush=True)
    check(
        len(unique) == 16128
        and len(seen) == 2688
        and cpu_models == 6594
        and len(DIAGS) == 40320,
        "coverage",
    )
    check(abs(means - mu).max() < 1e-12, "means")
    with (HERE / "reconstructed.npz").open("xb") as f:
        np.savez_compressed(
            f, means=means, hits=hits, geometry=np.array(DIAGS), **details
        )
    print("PASS", len(unique), len(seen), cpu_models, len(DIAGS), flush=True)


if __name__ == "__main__":
    rebuild()
