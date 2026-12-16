"""B4.3 nine-transition Monte Carlo. Read only the legacy incidence arrays, never observed RR."""
from __future__ import annotations

import sys
from collections import defaultdict
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np

from scripts.m2_b3 import Row, check, sha256_file
from scripts.m2_b4_fit import B3, PLAN, finish, verify_input
from scripts.m2_b35_inference import restricted_p
from scripts.m2_calibration_study import save_rows
from statistics.two_way_fixed_effects import fit_two_way_fe, two_way_demean, wild_cluster_bootstrap

EFFECTS = np.array(PLAN["effects"])
CASES = ("independent", "adjacent", "ma3", "shared", "sparse")
GROUPS = {"contiguous": ((0, 1, 2), (3, 4, 5), (6, 7, 8)), "gap": ((0, 1), (3, 4), (6, 7, 8))}
T975 = {2: 4.302652729749, 8: 2.306004135204}
check(PLAN["alpha"] == .05, "Critical values require the diagnostic 5% design")


def incidence() -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    folder = B3 / "inference"
    verify_input(folder, PLAN["simulation_sha256"])
    with np.load(folder / "incidence.npz") as z:
        q, t, head = (z[k] for k in ("query", "time", "head"))
    check((len(q), len(set(q)), len(set(t))) == (23492, 6294, 9) and
          np.array_equal(np.unique(t), np.arange(9)) and len(set(zip(q, t))) == len(q), "Incidence mismatch")
    return q, t, head


def within(x: np.ndarray, q: np.ndarray, t: np.ndarray) -> np.ndarray:
    """Absorb query effects, then solve the small time normal equations on this subset."""
    levels = np.unique(t)
    check(len(levels) >= 2, "Fewer than two periods")
    counts = np.bincount(q)
    n = np.maximum(counts, 1)
    xt = x - (np.bincount(q, weights=x)/n)[q]
    dummies = (t[:, None] == levels[1:]).astype(float)
    for col in dummies.T:
        col -= (np.bincount(q, weights=col)/n)[q]
    return xt - dummies @ np.linalg.solve(dummies.T @ dummies, dummies.T @ xt)


def slope(x: np.ndarray, y: np.ndarray, q: np.ndarray, t: np.ndarray, take: np.ndarray) -> np.ndarray:
    xx = within(x[take], q[take], t[take])
    if xx @ xx <= 1e-12:
        return np.full(y.shape[1], np.nan)
    return (xx @ y[take])/(xx @ xx)


def decision(beta: np.ndarray, se: np.ndarray, nulls: np.ndarray, df: int) -> np.ndarray:
    good = np.isfinite(beta+se) & (se > 1e-12)
    return np.where(good, (abs(beta-nulls) > T975[df]*se).astype(float), np.nan)


def methods(x: np.ndarray, y: np.ndarray, q: np.ndarray, t: np.ndarray, effects: np.ndarray,
            seed: int, validate: bool = False) -> dict[str, np.ndarray]:
    nulls = np.stack((np.zeros_like(effects), effects))
    xw, yw = two_way_demean(x, y, q, t)
    xx = xw@xw
    if xx <= 1e-12:
        return {k: np.full_like(nulls, np.nan) for k in ("webb", "cv3j", *GROUPS)}
    beta = (xw@yw)/xx
    # Recompute FE after each deletion. CV3J centers at the average of the delete-one estimates.
    leave = np.stack([slope(x, y, q, t, t != j) for j in range(9)])
    se = np.sqrt((8/9)*((leave-leave.mean(axis=0))**2).sum(axis=0))
    result = {"cv3j": decision(beta, se, nulls, 8)}
    for name, groups in GROUPS.items():
        b = np.stack([slope(x, y, q, t, np.isin(t, g)) for g in groups])
        result[name] = decision(b.mean(axis=0), b.std(axis=0, ddof=1)/np.sqrt(3), nulls, 2)

    xg = xw[:, None]*(t[:, None] == np.arange(9))
    _, projected = two_way_demean(x, xg, q, t)
    res = np.column_stack([yw, yw-xw[:, None]*effects])
    h = np.stack([res[t==j].T @ projected[t==j] for j in range(9)], axis=2)
    points = np.sign([-1., -1., -1., 1., 1., 1.])*np.sqrt([1.5, 1., .5, .5, 1., 1.5])
    v = np.random.default_rng(seed).choice(points, size=(PLAN["draws"], 9))
    p = restricted_p(h, (xg**2).sum(axis=0), v).reshape(2, -1)
    result["webb"] = (p <= PLAN["alpha"]).astype(float)
    if validate:
        np.testing.assert_allclose(within(x, q, t), xw, atol=1e-10)
        for j in (0, len(effects)-1):
            for k in range(2):
                m = fit_two_way_fe(y[:, j]-nulls[k, j]*x, x, q, t)
                direct = wild_cluster_bootstrap(m, t, n_draws=PLAN["draws"], seed=seed)
                np.testing.assert_allclose(p[k, j], direct, rtol=0, atol=1e-14)
        for j in range(9):
            keep = t != j
            xr, yr = two_way_demean(x[keep], y[keep], q[keep], t[keep])
            np.testing.assert_allclose(leave[j], (xr@yr)/(xr@xr), atol=1e-10)
    return result


def block(job: tuple[int, np.ndarray, np.ndarray, np.ndarray]) -> list[Row]:
    i, q, t, head = job
    seed = PLAN["simulation_seed"]
    rng = np.random.default_rng([seed, i])

    def signs(*shape: int) -> np.ndarray:
        return rng.choice([-1., 1.], size=shape)

    h = signs(int(head.max()+1), 10)
    x = (h[head, t]+h[head, t+1]+np.sqrt(2)*signs(len(q)))/2
    base = .03*(signs(int(q.max()+1))[q]+signs(9)[t])
    noise = signs(*h.shape)[head, t+1]
    u = signs(12)
    adjacent = (u[t]+u[t+1])/np.sqrt(2)
    long = sum(u[t+k] for k in range(4))/2
    sparse = (rng.random(len(q)) < .1)*(1+x/2)/np.sqrt(.115)
    coin = rng.random(len(q))
    shocks = [signs(9)[t], adjacent, long, adjacent, adjacent]
    bootstrap = int(np.random.default_rng([seed, i, 8]).integers(1, 2**31))
    rows = []
    for z, indices in ((x, range(4)), (sparse, range(4, 5))):
        y = []
        for j in indices:
            nuisance = h[head, t+1] if CASES[j] == "shared" else noise
            for effect in EFFECTS:
                prob = .5+(base+.025*nuisance+(.01*shocks[j]+effect)*z)/.9
                check(bool(((prob > 0) & (prob < 1)).all()), "Invalid rank mixture")
                y.append(np.where(coin < prob, 1., .1))
        effects = np.tile(EFFECTS, len(indices))
        results = methods(z, np.column_stack(y), q, t, effects, bootstrap, i == 0)
        for name, tests in results.items():
            for k, (r, c) in enumerate(tests.T):
                rows.append(dict(block=i, scenario=CASES[indices[k//len(EFFECTS)]], effect=effects[k], method=name,
                                 reject_zero=r, cover=1-c, available=int(np.isfinite(r+c))))
    return rows


def recurring_mask(q: np.ndarray, idx: np.ndarray) -> np.ndarray:
    return idx & (np.bincount(q[idx], minlength=int(q.max())+1)[q] >= 2)


def run(out: Path) -> None:
    q, t, head = incidence()
    out.mkdir(parents=True, exist_ok=False)
    groups = []
    for name, partitions in GROUPS.items():
        for g in partitions:
            idx = np.isin(t, g)
            repeated = recurring_mask(q, idx)
            groups.append(dict(method=name, periods="-".join(str(k+1) for k in g),
                               n=int(repeated.sum()), queries=len(np.unique(q[repeated]))))
    save_rows(out / "groups.csv", groups)
    with ProcessPoolExecutor(max_workers=5) as pool:
        runs = pool.map(block, [(i, q, t, head) for i in range(PLAN["blocks"])])
        rows = []
        for i, res in enumerate(runs):
            rows.extend(res)
            if (i+1) % 48 == 0:
                print(i+1, "blocks", flush=True)
    save_rows(out / "blocks.csv", rows)
    by_cell = defaultdict(list)
    for r in rows:
        by_cell[r["scenario"], r["effect"], r["method"]].append(r)
    summary = []
    for (scenario, effect, method), cell in by_cell.items():
        check(len(cell) == PLAN["blocks"], "Lost simulation rows")
        used = [r for r in cell if r["available"]]
        result = dict(scenario=scenario, effect=effect, method=method, n=len(used), missing=len(cell)-len(used))
        for k in ("reject_zero", "cover"):
            arr = np.array([r[k] for r in used])
            result[k] = arr.mean() if len(arr) else None
            result[k+"_mcse"] = arr.std(ddof=1)/np.sqrt(len(arr)) if len(arr) > 1 else None
        summary.append(result)
    save_rows(out / "summary.csv", summary)
    parent = B3 / "inference/incidence.npz"
    finish(out, "simulation", ["scripts/m2_b35_inference.py", "scripts/m2_b35_panel.py",
                               "src/statistics/two_way_fixed_effects.py", "scripts/m2_b4_inference.py"],
           [PLAN, sha256_file(parent)], query_hash=sha256_file(parent), parent=PLAN["simulation_sha256"])


if __name__ == "__main__":
    run(Path(sys.argv[1]))
