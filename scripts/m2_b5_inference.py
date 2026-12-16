"""B5.3 part 1. Synthetic RR only. Input restricted to three hashed incidence arrays."""
from __future__ import annotations

import csv
import hashlib
import json
import os
import platform
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from typing import Iterator

import numpy as np

from kg_pipeline.hashing import get_git_info, utc_now_iso

ROOT = Path(__file__).resolve().parents[1]
NOTES = ROOT/"research_notes/M2-B5-20261213"
PLAN = json.loads((NOTES/"design.json").read_bytes())
B3 = ROOT/"outputs/m2_b3_20261213/inference"
EFFECTS = np.array(PLAN["effects"])
LAGS = PLAN["lags"]
TESTS = ["cv3j", "im3", "im4", "webb", "fb1", "dwb1", "fb2", "dwb2"]
# Component slopes AA, AB, BA, pseudo AB and pseudo BA.
COMB = np.array([[1, 0, 0, 0, 0], [0, .5, .5, 0, 0], [0, 0, 0, .5, .5],
                 [0, .5, .5, -.5, -.5]])
WEBB = np.array([-1., -1., -1., 1., 1., 1.])*np.sqrt([1.5, 1., .5, .5, 1., 1.5])


def require(ok: bool, reason: str) -> None:
    if not ok:
        raise ValueError(reason)


def sha(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def incidence() -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    require(sha(NOTES/"D6-D10.md") == PLAN["decisions_sha256"], "Decisions changed")
    lines = (ROOT/"decisions/decision_log.jsonl").read_bytes().splitlines()
    require(sum(hashlib.sha256(line).hexdigest() == PLAN["decision_line_sha256"] for line in lines) == 1,
            "Missing decision")
    require(sha(B3/"manifest.json") == PLAN["parent_manifest"], "Parent manifest")
    m = json.loads((B3/"manifest.json").read_bytes())
    require(m["access"]["state"] == "dev" and not m["scientific_certification"] and
            m["artifacts"]["hashes"]["incidence.npz"] == PLAN["incidence_sha256"] ==
            sha(B3/"incidence.npz"), "Dev incidence")
    with np.load(B3/"incidence.npz", allow_pickle=False) as data:
        require(sorted(data.files) == sorted(PLAN["allowed_arrays"]) == ["head", "query", "time"], "Columns")
        q, t, h = (data[k] for k in ("query", "time", "head"))
    require(len(q) == len(set(zip(q, t))) == 23492 and len(np.unique(q)) == 6294 and
            np.array_equal(np.unique(t), np.arange(9)), "Invalid panel")
    return q, t, h


class Projection:
    """Absorb weighted query means first, then the residualized period indicators."""

    def __init__(self, q: np.ndarray, t: np.ndarray, w: np.ndarray) -> None:
        self.q, self.w = q, w
        self.freq = np.bincount(q, weights=w)
        self.freq[self.freq == 0] = 1
        self.z = self.center((t[:, None] == np.unique(t)[1:]).astype(float))
        self.inv = np.linalg.inv(self.z.T @ (self.z*w[:, None]))

    def center(self, a: np.ndarray) -> np.ndarray:
        out = np.empty_like(a, dtype=float, order="F")
        for v, dst in zip(a.T, out.T):
            dst[:] = v - (np.bincount(self.q, weights=self.w*v)/self.freq)[self.q]
        return out

    def __call__(self, a: np.ndarray) -> np.ndarray:
        b = self.center(a)
        return b - self.z @ (self.inv @ (self.z.T @ (self.w[:, None]*b)))


def bartlett(n: int, lag: int) -> np.ndarray:
    return np.maximum(0., 1-abs(np.subtract.outer(np.arange(n), np.arange(n)))/(lag+1))


def critical_values() -> dict[int, float]:
    """Gaussian functional limit. Bartlett variance via zero-padded rolling sums of bridge increments."""
    cfg = PLAN["fixed_b"]
    n = cfg["grid"]
    require(n % 9 == 0 and cfg["draws"] % 500 == 0 and PLAN["alpha"] == .05, "Critical value grid")
    rng = np.random.default_rng([PLAN["seed"], cfg["domain"]])
    vals: dict[int, list[np.ndarray]] = {k: [] for k in LAGS}
    for _ in range(cfg["draws"]//500):
        x = rng.normal(size=(500, n))
        total = abs(x.sum(axis=1))
        bridge = np.cumsum(x-x.mean(axis=1, keepdims=True), axis=1)
        for k in LAGS:
            width = (k+1)*n//9
            p = np.pad(bridge, ((0, 0), (width, width-1)))
            se = np.sqrt(np.sum((p[:, width:]-p[:, :-width])**2, axis=1)/width)
            vals[k].append(total/se)
    return {k: float(np.quantile(np.concatenate(v), .95)) for k, v in vals.items()}


def multipliers(seed: int) -> dict[int, np.ndarray]:
    rng = np.random.default_rng(seed)
    v = {0: rng.choice(WEBB, (PLAN["draws"], 9))}
    for lag in LAGS:
        v[lag] = rng.normal(size=v[0].shape) @ np.linalg.cholesky(bartlett(9, lag)).T
    return v


def se(scores: np.ndarray, k: np.ndarray) -> np.ndarray:
    return np.sqrt(np.maximum(0., ((scores @ k)*scores).sum(axis=-1)))


def bootstrap_p(b: np.ndarray, s: np.ndarray, h: np.ndarray, comb: np.ndarray,
                null: np.ndarray, v: np.ndarray, k: np.ndarray, *, numerator: np.ndarray | None = None) -> np.ndarray:
    """Common draws for all component slopes. H maps multipliers to restricted cluster scores."""
    # b [component], s [component,time], H [component,time,time].
    observed = comb @ (h.sum(axis=2)-s*(b-null)[:, None])
    ref = se(observed, k)
    z = h @ v.T
    delta = z.sum(axis=1)
    score = (comb @ (z-s[:, :, None]*delta[:, None, :]).reshape(len(b), -1)).reshape(len(comb), 9, -1)
    scale = se(score.transpose(0, 2, 1), k)
    good = (ref > 1e-12) & (scale > 1e-12).all(axis=1) & np.isfinite(b).all()
    # Cross-multiply so undefined statistics never enter the comparison.
    numer = abs(comb @ (b-null)) if numerator is None else numerator
    extreme = abs(comb @ delta)*ref[:, None] >= numer[:, None]*scale
    return np.where(good, (1+extreme.sum(axis=1))/(1+len(v)), np.nan)


class Panel:
    def __init__(self, q: np.ndarray, t: np.ndarray, equal: bool = False) -> None:
        self.equal = equal
        self.w = 1/np.bincount(t)[t] if equal else np.ones(len(q))
        self.full = Projection(q, t, self.w)
        self.mask = t[:, None] == np.arange(9)
        self.idx = [np.flatnonzero(v) for v in self.mask.T]
        self.ix = np.array([0, 1] if equal else [0, 0, 1, 2, 3])
        self.iy = np.array([1, 0] if equal else [0, 1, 0, 1, 0])
        self.comb = np.array([[.5, .5]]) if equal else COMB
        self.sub = []
        for keep in [t != j for j in range(9)] + [
                np.isin(t+1, g) for groups in PLAN["groups"].values() for g in groups]:
            rows = np.flatnonzero(keep)
            self.sub.append((rows, Projection(q[rows], t[rows], self.w[rows])))

    def components(self, x: np.ndarray, y: np.ndarray) -> tuple[np.ndarray, ...]:
        n = len(x)
        xx = self.full(x)
        yy = self.full(y.reshape(n, -1)).reshape(y.shape)
        norm = np.sum(self.w[:, None]*xx**2, axis=0)
        require(bool((norm > 1e-12).all()), "Full FE design")
        xxn = xx/norm
        s = (self.mask.T @ (self.w[:, None]*xx*xxn)).T[self.ix]
        h = []
        for j, r in enumerate(self.ix):
            a = self.full(self.mask*xxn[:, r, None])*self.w[:, None]
            rhs = np.column_stack([yy[:, self.iy[j]], xx[:, r]])
            h.append(np.stack([rhs[g].T @ a[g] for g in self.idx], axis=2))
        matrices = np.stack(h)
        return matrices[:, :-1].sum(axis=(2, 3)), s, matrices[:, :-1], matrices[:, -1]

    def refits(self, x: np.ndarray, y: np.ndarray) -> np.ndarray:
        results = []
        for rows, proj in self.sub:
            z = proj(x[rows])
            wz = z*proj.w[:, None]
            norm = (wz*z).sum(axis=0)
            require(bool((norm > 1e-12).all()), "Subset FE design")
            slopes = (wz/norm).T @ y[rows].reshape(len(rows), -1)
            results.append(self.comb @ slopes.reshape(len(norm), 2, -1)[self.ix, self.iy])
        return np.stack(results)

    def estimate(self, x: np.ndarray, y: np.ndarray, draws: dict[int, np.ndarray],
                 crit: dict[int, float]) -> tuple[np.ndarray, np.ndarray]:
        b, s, h, hx = self.components(x, y)
        p = self.comb @ b
        subsets = self.refits(x, y)
        loo = subsets[:9]
        cv = np.sqrt((8/9)*np.sum((loo-loo.mean(axis=0))**2, axis=0))
        target = np.array([1, 1] if self.equal else [1, 1, 1, 0, 0])[:, None]*EFFECTS
        out = np.full((*p.shape, 2, len(TESTS)), np.nan)
        for k, null in enumerate([np.zeros_like(target), target]):
            diff = abs(p-self.comb @ null)
            out[:, :, k, 0] = np.where(cv > 1e-12, diff > cv*2.306004135204, np.nan)
            for j, (group, cutoff) in enumerate(((subsets[9:12], 4.302652729749),
                                                  (subsets[12:], 3.182446305284)), 1):
                sd = group.std(axis=0, ddof=1)/np.sqrt(len(group))
                out[:, :, k, j] = np.where(sd > 1e-12, abs(group.mean(axis=0)-self.comb @ null) > cutoff*sd,
                                            np.nan)
            for e in range(len(EFFECTS)):
                if k and e == 0:
                    out[:, e, k] = out[:, e, 0]
                    continue
                restricted = h[:, e]-null[:, e, None, None]*hx
                scores = self.comb @ (h[:, e].sum(axis=2)-s*b[:, e, None])
                for lag, v in draws.items():
                    kernel = bartlett(9, lag)
                    if lag:
                        scale = se(scores, kernel)
                        out[:, e, k, 2+lag*2] = np.where(scale > 1e-12, diff[:, e] > crit[lag]*scale, np.nan)
                    prob = bootstrap_p(b[:, e], s, restricted, self.comb, null[:, e], v, kernel)
                    if not self.equal:
                        centered = h[:, e]-b[:, e, None, None]*hx
                        prob[-1] = bootstrap_p(b[:, e], s, centered, self.comb[-1:], b[:, e], v, kernel,
                                               numerator=diff[-1:, e])[0]
                    out[:, e, k, 3+lag*2] = np.where(np.isfinite(prob), prob <= PLAN["alpha"], np.nan)
        return p, out


def unit(a: np.ndarray) -> np.ndarray:
    return a/np.sqrt(np.mean(a*a, axis=0))


def sample(i: int, q: np.ndarray, t: np.ndarray, head: np.ndarray, proj: Projection
           ) -> Iterator[tuple[np.ndarray, np.ndarray, np.ndarray]]:
    rng = np.random.default_rng([PLAN["seed"], i])
    n, nh = len(q), int(head.max()+1)

    def sign(*shape: int) -> np.ndarray:
        return rng.choice([-1., 1.], size=shape)

    h = sign(nh, 10, 3)
    noise = (h[head, t]+h[head, t+1]+np.sqrt(2)*sign(n, 3))/2
    z = unit(proj(noise))
    u = z[:, 1:]
    common = .55+.02*(sign(int(q.max()+1))[q]+sign(9)[t])
    clean = sign(nh, 10, 2)[head, t+1]
    shock = sign(12)
    coins = rng.random((n, 2, 1))
    selected = rng.choice(np.flatnonzero(np.bincount(q) == 9), 4, replace=False)
    hot = np.isin(q, selected)
    spike = np.where(hot, (-1.)**t, 0.)
    a = unit(proj(np.column_stack([spike, np.where(hot, 0., noise[:, 0]), rng.random(n)<.1])))
    heavy = unit(.75*a[:, 0]+np.sqrt(1-.75**2)*a[:, 1])
    for name in PLAN["scenarios"]:
        d = heavy if name.startswith("heavy") else a[:, 2] if name.startswith("sparse") else z[:, 0]
        rho = .5 if name.startswith("lowrho") else .8
        x = unit(np.sqrt(rho)*d[:, None]+np.sqrt(1-rho)*u)
        length = 4 if name.endswith("ma3") else 1 if name.endswith("iid") else 2
        s = sum(shock[t+k] for k in range(length))/np.sqrt(length)
        nuisance = clean if name.startswith("clean") else h[head, t+1, 1:]
        mean = common[:, None]+.025*nuisance
        if name.startswith("graph"):
            mean += .01*np.sign(d[:, None])
        basis = np.clip(d, -3, 3)
        basis /= np.sqrt(rho)*np.mean(d*basis)
        level = mean[:, :, None]+basis[:, None, None]*(EFFECTS+.01*s[:, None, None])
        require(bool(np.all((level > .1) & (level < 1.))), "Infeasible rank mixture")
        y = np.where(coins < (level-.1)/.9, 1., .1)
        energy = np.bincount(q, weights=x[:, 0]**2)
        diag = [np.mean(x[:, 0]*x[:, 1]), np.sort(energy)[-4:].sum()/energy.sum(),
                np.percentile(x[:, 0], 90)-np.percentile(x[:, 0], 10)]
        yield np.column_stack([x, u]), y, np.asarray(diag)


def chunk(job: tuple[int, dict[int, float]]) -> tuple[np.ndarray, ...]:
    start, crit = job
    q, t, head = incidence()
    base, equal = Panel(q, t), Panel(q, t, True)
    rows, coef, measures = [], [], []
    for i in range(start, start+10):
        v = multipliers(int(np.random.default_rng([PLAN["seed"], i, 1]).integers(1, 2**31)))
        for x, y, diag in sample(i, q, t, head, base.full):
            p, a = base.estimate(x, y, v, crit)
            r, b = equal.estimate(x[:, :2], y, v, crit)
            rows.append(np.concatenate([a, b]))
            coef.append(np.vstack([p, r]))
            measures.append(diag)
    return tuple(np.stack(v).reshape(10, len(PLAN["scenarios"]), *v[0].shape) for v in (rows, coef, measures))


def summarize(out: Path, tests: np.ndarray, coef: np.ndarray, measures: np.ndarray) -> None:
    with (out/"summary.csv").open("x", newline="", encoding="utf8") as f:
        writer = csv.writer(f)
        writer.writerow(["scenario", "pair", "effect", "method", "n", "missing", "mean_beta", "reject",
                         "mcse", "cover_reference", "rho", "top4", "spread"])
        for j, name in enumerate(PLAN["scenarios"]):
            for m, pair in enumerate(PLAN["pairs"]):
                for e, effect in enumerate(EFFECTS):
                    for k, method in enumerate(TESTS):
                        cell = tests[:, j, m, e, :, k]
                        good = np.isfinite(cell).all(axis=1)
                        used = cell[good]
                        n = len(used)
                        rate, miss = used.mean(axis=0) if n else (np.nan, np.nan)
                        writer.writerow([name, pair, effect, method, n, len(cell)-n, coef[:, j, m, e].mean(),
                                         rate, np.sqrt(rate*(1-rate)/(n-1)) if n > 1 else np.nan,
                                         1-miss, *measures[:, j].mean(axis=0)])


def run(out: Path) -> None:
    incidence()
    require(PLAN["blocks"] == 1000 and PLAN["effects"] == [0, -.02], "Screen design")
    code = [Path(__file__), ROOT/"src/kg_pipeline/hashing.py", ROOT/"src/statistics/two_way_fixed_effects.py"]
    before = {p.relative_to(ROOT).as_posix(): sha(p) for p in code}
    plan_hash = sha(NOTES/"design.json")
    commit, dirty = get_git_info(ROOT)
    require(commit != "unknown", "Git")
    out.mkdir(parents=True, exist_ok=False)
    crit = critical_values()
    print("Fixed-b critical values", crit, flush=True)
    results = []
    with ProcessPoolExecutor(max_workers=6) as pool:
        for i, result in enumerate(pool.map(chunk, [(j, crit) for j in range(0, PLAN["blocks"], 10)])):
            results.append(result)
            if (i+1) % 5 == 0:
                print(10*(i+1), flush=True)
    tests, coef, measures = (np.concatenate(v) for v in zip(*results))
    np.savez(out/"screen.npz", tests=tests, coef=coef, measures=measures)
    summarize(out, tests, coef, measures)
    incidence()
    require(sha(NOTES/"design.json") == plan_hash and all(sha(ROOT/p) == h for p, h in before.items()), "Changed")
    record = dict(experiment_id=PLAN["study"]+"-"+out.name, protocol_version="v1-draft",
                  scientific_certification=False, seed=PLAN["seed"], git=dict(commit=commit, dirty_state=dirty),
                  inputs=dict(data_hash=PLAN["incidence_sha256"], query_hash=PLAN["incidence_sha256"],
                              snapshot_hash=None, entity_map_hash=None, relation_map_hash=None, config_hash=plan_hash),
                  environment=dict(python=platform.python_version(), os=platform.platform(), numpy=np.__version__,
                                   threads={k: os.environ.get(k) for k in
                                            ("OPENBLAS_NUM_THREADS", "OMP_NUM_THREADS", "MKL_NUM_THREADS")}),
                  hardware=dict(cpu=platform.machine(), ram=os.sysconf("SC_PAGE_SIZE")*os.sysconf("SC_PHYS_PAGES")),
                  code=before, fixed_b=crit, methods=TESTS, scope=PLAN["scope"],
                  artifacts=dict(hashes={p.name: sha(p) for p in sorted(out.iterdir())}),
                  access=dict(state="dev", timestamp=utc_now_iso(), actor_or_runner="scripts/m2_b5_inference.py"))
    with (out/"manifest.json").open("x") as f:
        json.dump(record, f, indent=2, allow_nan=False)


if __name__ == "__main__":
    run(Path(sys.argv[1]))
