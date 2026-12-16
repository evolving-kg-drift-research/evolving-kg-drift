"""Dev B3.5 — coverage stress test on the exposed panel design. No H1 decisions."""
from __future__ import annotations

import json
import sys
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np

from scripts.m2_b3 import PLAN, ROOT, Row, check, finish, sha256_json
from scripts.m2_b35_panel import DEPS, dev_panel, save_rows
from statistics.two_way_fixed_effects import fit_two_way_fe, two_way_demean, wild_cluster_bootstrap

SPEC = "research_notes/M2-B3-20261213/simulation.json"
DESIGN = json.loads((ROOT / SPEC).read_bytes())
DRAWS = DESIGN["webb_draws"]
EFFECTS = DESIGN["effects"]
CASES = ("independent_slope", "adjacent_slope", "shared_noise")


def restricted_p(h: np.ndarray, s: np.ndarray, v: np.ndarray) -> np.ndarray:
    """Single-regressor restricted WCB. The common CRV1 correction cancels in the t comparison."""
    # h[c,g,k] = (M_FE X_g)' (Y_c)_k by self-adjoint projection. c indexes null residual vectors.
    z = h.sum(axis=2)
    xx = s.sum()
    beta = z.sum(axis=1)/xx
    se = np.linalg.norm(z-beta[:, None]*s, axis=1)/xx
    check(bool((se > 1e-12).all()), "Degenerate observed cluster variance")
    zb = h @ v.T
    bb = zb.sum(axis=1)/xx
    seb = np.linalg.norm(zb-s[None, :, None]*bb[:, None, :], axis=1)/xx
    check(bool((seb > 1e-12).all()), "Degenerate bootstrap variance")
    return (1+(np.abs(bb/seb) >= np.abs(beta/se)[:, None]).sum(axis=1))/(1+len(v))


def trials(x: np.ndarray, y: np.ndarray, q: np.ndarray, t: np.ndarray, seed: int, validate: bool) -> np.ndarray:
    n = int(t.max()) + 1
    xw, yw = two_way_demean(x, y, q, t)
    xg = xw[:, None]*(t[:, None] == np.arange(n))
    _, projected = two_way_demean(x, xg, q, t)
    s = (xg**2).sum(axis=0)
    residuals = np.column_stack([yw, yw-xw[:, None]*np.tile(EFFECTS, len(CASES))])
    h = np.stack([residuals[t == k].T @ projected[t == k] for k in range(n)], axis=2)
    points = np.sign([-1., -1., -1., 1., 1., 1.])*np.sqrt([1.5, 1., .5, .5, 1., 1.5])
    v = np.random.default_rng(seed).choice(points, size=(DRAWS, n))
    p = restricted_p(h, s, v)
    if validate:
        for j in (0, len(EFFECTS)+2, y.shape[1]-1):
            for null in (0., EFFECTS[j % len(EFFECTS)]):
                fit = fit_two_way_fe(y[:, j]-null*x, x, q, t)
                reference = wild_cluster_bootstrap(fit, t, n_draws=DRAWS, seed=seed)
                np.testing.assert_allclose(p[j+(y.shape[1] if null else 0)], reference, atol=1e-14)
    return p.reshape(2, -1)


def simulation(job: tuple[int, np.ndarray, np.ndarray, np.ndarray]) -> list[Row]:
    i, q, t, head = job
    seed = DESIGN["seed"]
    rng = np.random.default_rng([seed, i])
    nt, nh = int(t.max())+1, int(head.max())+1

    def signs(*shape: int) -> np.ndarray:
        return rng.choice([-1., 1.], size=shape)

    h = signs(nh, nt+1)
    x = (h[head, t]+h[head, t+1]+np.sqrt(2)*signs(len(q)))/2
    base = .03*signs(int(q.max())+1)[q] + .03*signs(nt)[t]
    noise = signs(nh, nt+1)[head, t+1]
    u = signs(nt+1)
    adjacent = (u[t]+u[t+1])/np.sqrt(2)
    coin = rng.random(len(q))
    y = []
    for slope, nuisance in [(signs(nt)[t], noise), (adjacent, noise), (adjacent, h[head, t+1])]:
        for effect in EFFECTS:
            prob = .5+(base+.025*nuisance+(.01*slope+effect)*x)/.9
            check(bool(((prob > 0) & (prob < 1)).all()), "RR mixture")
            y.append(np.where(coin < prob, 1., .1))
    bootstrap_seed = int(np.random.default_rng([seed, i, 2]).integers(1, 2**31))
    p0, ptrue = trials(x, np.column_stack(y), q, t, bootstrap_seed, validate=i == 0)
    return [dict(block=i, scenario=CASES[j//len(EFFECTS)], effect=EFFECTS[j % len(EFFECTS)],
                 p_zero=a, p_generating=b) for j, (a, b) in enumerate(zip(p0, ptrue))]


def run(out: Path) -> None:
    check(DESIGN["blocks"] == PLAN["simulation_blocks"] and DRAWS == PLAN["webb_draws_dev"]
          and EFFECTS == PLAN["simulation_rr_effects"] and DESIGN["nominal_alpha"] == PLAN["alpha_diagnostic"]
          and DESIGN["seed"] == PLAN["simulation_seed"], "Inconsistent simulation")
    names, periods, _, source = dev_panel()
    q, t, head = (np.unique(keys, return_inverse=True)[1] for keys in
                  (names, periods, [p.split("|")[0] for p in names]))
    check((len(q), len(set(q)), len(set(t))) == (23492, 6294, 9), "Panel mismatch")
    out.mkdir(parents=True, exist_ok=False)
    np.savez(out / "incidence.npz", query=q, time=t, head=head)
    with ProcessPoolExecutor(max_workers=5) as pool:
        results = pool.map(simulation, [(i, q, t, head) for i in range(DESIGN["blocks"])])
        rows = [r for block in results for r in block]
    save_rows(out / "blocks.csv", rows)
    summary = []
    for scenario in CASES:
        for effect in EFFECTS:
            cell = [r for r in rows if r["scenario"] == scenario and r["effect"] == effect]
            check(len(cell) == DESIGN["blocks"], "Missing block")
            alpha = DESIGN["nominal_alpha"]
            reject = np.array([r["p_zero"] <= alpha for r in cell])
            cover = np.array([r["p_generating"] > alpha for r in cell])
            summary.append(dict(scenario=scenario, effect=effect, n=len(cell), rejection=reject.mean(),
                                rejection_mcse=reject.std(ddof=1)/np.sqrt(len(cell)), coverage=cover.mean(),
                                coverage_mcse=cover.std(ddof=1)/np.sqrt(len(cell))))
    save_rows(out / "summary.csv", summary)
    finish(out, "B3.5-simulation", "scripts/m2_b35_inference.py", [source, DESIGN],
           query_hash=sha256_json(list(zip(names.tolist(), periods.tolist()))), old_manifest=PLAN["panel_parent"],
           extra_files=DEPS+["scripts/m2_b35_panel.py", SPEC])


if __name__ == "__main__":
    run(Path(sys.argv[1]))
