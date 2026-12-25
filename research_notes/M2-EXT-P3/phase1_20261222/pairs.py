"""Disjoint structural strata and matched controls. No diagonal pairs."""

from __future__ import annotations

from collections import Counter

import numpy as np
from core import FAMILIES, Array, blocks, dual, graph, partition, ratio, weights
from locks import DATA, OUT, SEED, B, put
from scipy.sparse import csr_matrix
from scipy.stats import rankdata

NAMES = (
    "single",
    "multi_same_dir",
    "recip_same",
    "recip_diff",
    "hop2_low",
    "hop2_mid",
    "hop2_high",
    "far_no_rel",
    "far_shared_rel",
)


def quota(counts: Array, n: int) -> Array:
    x = n * counts / counts.sum()
    k = np.floor(x).astype(int)
    k[np.argsort(k - x, kind="stable")[: n - k.sum()]] += 1
    return k


def sample(g: dict) -> tuple[Array, dict]:
    rng = np.random.default_rng(SEED)
    n = len(g["d"])
    a, b = g["h"], g["t"]
    adj = csr_matrix((np.ones(2 * len(a)), (np.r_[a, b], np.r_[b, a])), shape=(n, n))
    adj.data[:] = 1
    pool = [[] for _ in range(3)]
    for lo in range(0, n, 256):
        part = adj[lo : lo + 256]
        co = (part @ adj).tocoo()
        i, j = co.row + lo, co.col
        ok = i < j
        i, j, val = i[ok], j[ok], co.data[ok]
        ok = np.asarray(adj[i, j]).ravel() == 0
        i, j, val = i[ok], j[ok], val[ok]
        cls = np.digitize(val / (g["u"][i] + g["u"][j] - val), [0.1, 0.3], right=True)
        for k in range(3):
            pool[k].append((i[cls == k].astype(np.int64) * n + j[cls == k]))
    pool = [np.concatenate(q) for q in pool]
    sizes = np.array(list(map(len, pool)))
    assert sizes.sum() >= 50000
    counts = np.zeros(3, int)
    while counts.sum() < 50000:
        counts += np.minimum(
            sizes - counts, quota((sizes > counts).astype(int), 50000 - counts.sum())
        )
    rows = [g["edge"]]
    for k, arr in enumerate(pool):
        draw = rng.choice(np.sort(arr), counts[k], replace=False)
        rows.append(np.column_stack((draw // n, draw % n, np.full(len(draw), 4 + k))))
    bucket = g["bucket"]

    def code(i: Array, j: Array) -> Array:
        return np.minimum(bucket[i], bucket[j]) * 3 + np.maximum(bucket[i], bucket[j])

    edge_counts = np.bincount(code(*g["edge"].T[:2]), minlength=9)
    controls = quota(edge_counts, 50000)
    for k, size in enumerate(controls):
        if not size:
            continue
        x, y = np.flatnonzero(bucket == k // 3), np.flatnonzero(bucket == k % 3)
        used = set()
        items = []
        for i, j in zip(
            rng.choice(x, 10 * size + 100), rng.choice(y, 10 * size + 100), strict=True
        ):
            i, j = sorted((int(i), int(j)))
            if (
                i == j
                or (i, j) in used
                or j in g["adj"][i]
                or not g["adj"][i].isdisjoint(g["adj"][j])
            ):
                continue
            used.add((i, j))
            items.append((i, j, 7 + int(bool(g["inc"][i].keys() & g["inc"][j].keys()))))
            if len(items) == size:
                break
        assert len(items) == size
        rows.append(np.array(items))
    pairs = np.vstack(rows)
    assert len(pairs) == len(g["edge"]) + 100000
    return pairs, dict(
        edges=edge_counts, controls=controls, hop2_universe=sizes, hop2_sample=counts
    )


def structure(g: dict, pairs: Array) -> Array:
    vec = np.sqrt([sum(v * v for v in x.values()) for x in g["inc"]])

    def values(i: int, j: int) -> tuple:
        x, y = g["adj"][i], g["adj"][j]
        p, q = g["inc"][i], g["inc"][j]
        both = p.keys() & q.keys()
        return (
            len(x & y) / len(x | y),
            len(both) / len(p.keys() | q.keys()),
            sum(p[r] * q[r] for r in both) / (vec[i] * vec[j]),
        )

    return np.array([values(i, j) for i, j, _ in pairs])


def block_pearson(z: Array, i: Array, j: Array, groups: list[Array]) -> Array:
    # The fitted value for entity i is constant across blocks, and cancels exactly.
    w = blocks() / 16
    z = np.ascontiguousarray((z - z.mean(axis=0)).T)
    result = np.zeros((B, len(groups)))
    for start in range(0, len(i), 1400):
        a, b = i[start : start + 1400], j[start : start + 1400]
        x, y = z[a], z[b]
        gx = np.column_stack([v[start : start + len(a)] for v in groups])
        products = np.vstack([x, y, x * x, y * y, x * y])
        for t in range(0, B, 64):
            u, v, s, r, c = np.split(products @ w[t : t + 64].T, 5)
            c -= u * v
            s -= u * u
            r -= v * v
            s *= r
            np.sqrt(s, out=s)
            c /= s
            result[t : t + 64] += c.T @ gx
    assert np.isfinite(result).all()
    return result


def rowdot(z: Array, i: Array, j: Array) -> tuple:
    x = z - z.mean(axis=0)
    sd = np.linalg.norm(x, axis=0)
    assert sd.min() > 0
    cov = np.einsum("ij,ij->j", x[:, i], x[:, j])
    return cov / (sd[i] * sd[j]), cov / 15


def run(ds: str) -> None:
    g = graph(ds)
    labels, meta = partition(g, g["d"] > 0)
    pairs, sampling = sample(g)
    i, j, kind = pairs.T
    shape = structure(g, pairs)
    within = labels[i] == labels[j]
    assert not within[kind >= 7].any()
    u = weights(meta["K"])
    bucket = g["bucket"]
    code = 3 * np.minimum(bucket[i], bucket[j]) + np.maximum(bucket[i], bucket[j])
    refs = {name: kind == k for k, name in enumerate(NAMES)}
    refs.update(edge=kind < 4, far=kind >= 7, hop2=(kind >= 4) & (kind < 7))
    group = {name: mask / mask.sum() for name, mask in refs.items() if mask.any()}
    # Post-stratify the non-edge/no-relation control to each exposed bucket-pair mix.
    for name in ("edge", "hop2_high", "far_shared_rel"):
        exp = refs[name]
        ref = refs["far_no_rel"]
        dist = np.bincount(code[exp], minlength=9) / exp.sum()
        size = np.bincount(code[ref], minlength=9)
        assert np.all(size[dist > 0] > 0)
        group["matched_" + name] = ref * dist[code] / np.maximum(size[code], 1)
    arrays = dict(pairs=pairs, structure=shape, cluster=labels)
    out = dict(
        cluster=meta,
        sampling=sampling,
        pair_columns=["i", "j", "stratum"],
        structure=["jaccard_nei", "shared_rel_jaccard", "cos_rel_profile"],
        strata=NAMES,
        counts=dict(Counter(kind.tolist())),
        channels={},
    )
    for t, family in enumerate(FAMILIES):
        z = g["z"][:, t, 0]
        pear, cov = rowdot(z, i, j)
        spear = rowdot(rankdata(z, axis=0), i, j)[0]
        arrays[family] = np.column_stack([pear, spear, cov])
        bs = block_pearson(z, i, j, list(group.values()))
        details = {}
        for col, (name, v) in enumerate(group.items()):
            m = within & (v > 0)
            c = labels[i[m]]
            support = len(np.unique(c))
            ego = np.full(B, np.nan)
            if support:
                den = np.bincount(c, v[m], minlength=meta["K"])
                num = np.bincount(c, v[m] * pear[m], minlength=meta["K"])
                keep = den > 0
                val = u[:, keep] @ np.column_stack([num[keep], den[keep]])
                ego = ratio(*val.T)
            details[name] = dict(
                n=(v > 0).sum(),
                structure=v @ shape,
                pearson=v @ pear,
                spearman=v @ spear,
                covariance=v @ cov,
                within=m.sum(),
                within_pearson=np.average(pear[m], weights=v[m]) if m.any() else None,
                **dual(bs[:, col], ego, support),
            )
        for name in ("edge", "hop2_high", "far_shared_rel"):
            comp = "matched_" + name
            diff = group[name] - group[comp]
            block = bs[:, list(group).index(name)] - bs[:, list(group).index(comp)]
            details["contrast_" + name] = dict(
                pearson=diff @ pear,
                spearman=diff @ spear,
                covariance=diff @ cov,
                **dual(block, np.full(B, np.nan), 0),
            )
        out["channels"][family] = details
        print(ds, family, details["contrast_edge"], flush=True)
    put(ds + "_pairs_v2.json", out)
    if (OUT / f"{ds}_pairs.npz").exists():
        with np.load(OUT / f"{ds}_pairs.npz") as original:
            assert all(np.array_equal(original[k], v) for k, v in arrays.items())
        return
    with (OUT / f"{ds}_pairs.npz").open("xb") as stream:
        np.savez_compressed(stream, **arrays)


if __name__ == "__main__":
    for ds in DATA:
        run(ds)
