from __future__ import annotations

import hashlib
from collections import Counter, defaultdict

import numpy as np
import pyarrow.parquet as pq
from locks import OUT, SEED, A, B, E, read

LABELS = ("0-2", "3-5", "6+")
ARMS = ("D", "DN", "DR", "DNR")
FAMILIES = ("retrain", "random", "degree")
Array = np.ndarray


def graph(ds: str) -> dict:
    root = E / "e1" / ds
    ids = read(root / "entities.json")
    rel = read(root / "relations.json")
    idx = {v: i for i, v in enumerate(ids)}
    n = len(ids)
    with np.load(A / f"{ds}.npz") as cache:
        g = dict(cache)
    tokens = [hashlib.sha256(v.encode()).hexdigest() for v in ids]
    assert np.array_equal(tokens, g["token"]) and len(set(tokens)) == n
    mapping = read(A / "roles.json")
    role = np.array([0 if h[0] < "8" else 1 if h[0] < "c" else 2 for h in tokens])
    assert mapping["block_roles"] == [0] * 8 + [1] * 4 + [2] * 4
    assert np.array_equal(role, [mapping["role_by_hash"][h] for h in tokens])
    assert np.bincount(role).tolist() == mapping["counts"][ds]
    table = pq.read_table(root / "edges.parquet")
    h, r, t = [
        np.array([m[v] for v in table[k].to_pylist()])
        for m, k in [(idx, "subject_id"), (rel, "relation_id"), (idx, "object_id")]
    ]
    adj = [set() for _ in ids]
    incident = [Counter() for _ in ids]
    direct = defaultdict(set)
    for i, k, j in zip(h.tolist(), r.tolist(), t.tolist(), strict=True):
        adj[i].add(j)
        adj[j].add(i)
        incident[i][k] += 1
        incident[j][k] += 1
        direct[i, j].add(k)
    assert sum(map(len, direct.values())) == len(h)
    d = np.bincount(np.r_[h, t], minlength=n)
    assert np.array_equal(d, g["d"]) and np.array_equal(
        np.digitize(d, [3, 6]), g["bucket"]
    )
    assert np.array_equal(g["u"], list(map(len, adj))) and np.array_equal(
        g["nr"], list(map(len, incident))
    )
    loops = np.bincount(h[h == t], minlength=n)
    reciprocal = np.zeros(n, int)
    edge = []
    for i, j in sorted({(min(i, j), max(i, j)) for i, j in direct if i != j}):
        a, b = direct.get((i, j), set()), direct.get((j, i), set())
        both = len(a & b)
        reciprocal[i] += both
        reciprocal[j] += both
        kind = 2 if both else 3 if a and b else int(len(a | b) > 1)
        edge.append((i, j, kind))
    z = np.load(E / "diagnostics_20261222" / f"{ds}.npy", mmap_mode="r")
    assert np.isfinite(z).all() and np.array_equal(z[:, :, 5], z[:, :, 0] > z[:, :, 1])
    g.update(
        ds=ds,
        ids=ids,
        rel=rel,
        role=role,
        adj=adj,
        inc=incident,
        h=h,
        t=t,
        loops=loops,
        recip=reciprocal,
        edge=np.array(edge),
        z=z,
    )
    return g


def partition(g: dict, active: Array) -> tuple[Array, dict]:
    left = set(np.flatnonzero(active).tolist())
    labels = np.full(len(active), -1)
    token = g["token"]
    k = 0
    for v in sorted(left, key=lambda i: (g["d"][i], token[i]), reverse=True):
        if v in left:
            members = [v] + sorted((g["adj"][v] & left) - {v}, key=token.__getitem__)[
                :49
            ]
            labels[members] = k
            left.difference_update(members)
            k += 1
    assert not left
    sizes = np.bincount(labels[active])
    assert sizes.min() > 0 and sizes.max() <= 50 and len(sizes) == k
    a, b = labels[g["h"]], labels[g["t"]]
    keep = (a >= 0) & (b >= 0)
    return labels, dict(
        K=k,
        K_eff=sizes.sum() ** 2 / (sizes @ sizes),
        sizes=np.quantile(sizes, [0, 0.5, 0.95, 1]),
        edges=keep.sum(),
        cut=(a[keep] != b[keep]).mean(),
        vertices=active.sum(),
    )


def weights(k: int) -> Array:
    rng = np.random.default_rng(SEED)
    w = np.empty((B, k), np.int16)
    for j in range(0, B, 64):
        draws = rng.integers(k, size=(64, k))
        w[j : j + 64] = [np.bincount(row, minlength=k) for row in draws]
    assert np.all(w.sum(axis=1) == k)
    return w


def blocks() -> Array:
    return np.random.default_rng(SEED).multinomial(16, [1 / 16] * 16, B)


def ratio(a: Array, b: Array) -> Array:
    return np.divide(
        a,
        b,
        where=b != 0,
        out=np.full(np.broadcast_shapes(np.shape(a), np.shape(b)), np.nan),
    )


def ci(x: Array, support: int | None = None) -> dict:
    y = x[np.isfinite(x)]
    ok = len(y) > 1
    if support is not None:
        assert len(x) == B
        ok = ok and len(y) >= 0.9 * B and support >= 10
    return dict(
        n_defined=len(y),
        n_undefined=len(x) - len(y),
        support=support,
        ci95=np.quantile(y, [0.025, 0.975]) if ok else None,
        se=y.std(ddof=1) if ok else None,
        flag=None
        if ok
        else "UNSTABLE_CLUSTER_SUPPORT"
        if support is not None
        else "UNDEFINED",
    )


def dual(block: Array, ego: Array, support: int) -> dict:
    x, y = ci(block), ci(ego, support)
    return dict(
        block=x,
        ego=y,
        max_se=max(x["se"], y["se"])
        if x["se"] is not None and y["se"] is not None
        else None,
    )


def design(g: dict, arm: str) -> Array:
    return np.column_stack([g[k] for k in arm])


def fit(x: Array, z: Array, role: Array, bucket: Array) -> tuple[Array, Array, dict]:
    train = role == 0
    keep = np.ptp(x[train], axis=0) > 0
    scale = x[train].std(axis=0)[keep]
    mean = x[train][:, keep].mean(axis=0)
    a = (x[:, keep] - mean) / scale
    y = z[:8, train].mean(axis=0)
    coef = np.linalg.solve(
        a[train].T @ a[train] + np.eye(len(mean)), a[train].T @ (y - y.mean())
    )
    pred = y.mean() + a @ coef
    cal = []
    for k in range(3):
        mask = (role == 1) & (bucket == k)
        assert mask.sum() >= 100
        v = (z[8:12, mask] - pred[mask]).ravel()
        order = (95 * (len(v) + 1) + 99) // 100
        offset = np.sort(v)[order - 1]
        iqr = np.ptp(np.quantile(v, [0.25, 0.75]))
        mad = 1.4826 * np.median(abs(v - np.median(v)))
        cal.append([offset, max(iqr, 1e-12), max(mad, 1e-12)])
    assert np.isfinite(pred).all() and np.isfinite(cal).all()
    return (
        pred,
        np.array(cal),
        dict(
            mean=mean,
            scale=scale,
            intercept=y.mean(),
            coef=coef,
            columns=np.flatnonzero(keep),
        ),
    )


def replay_data(ds: str) -> dict:
    with np.load(OUT / f"{ds}_replay.npz") as pack:
        return dict(pack)
