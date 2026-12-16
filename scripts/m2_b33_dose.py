"""B3.3 paired interventions. Keep every original target, even if its requested dose is infeasible."""
from __future__ import annotations

import json
import sys
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

import numpy as np

from scripts.m2_b3 import PLAN, ROOT, SEEDS, Row, binding, check, finish, graph, train
from scripts.m2_b32_growth import PARENT, old_fit, panel
from scripts.m2_calibration_study import AlignmentUnavailable, align, save_rows
from scripts.m2_dev_measure import reduce_pair
from scripts.m2_dev_pairs import PLAN as B2
from scripts.m2_dev_pairs import fit, sha256_file

GROWTH = ROOT / "outputs/m2_b3_20261213/growth"
GROWTH_HASH = "c7eb484ae3d7ffeaf76d56f6cb0b33e0bcd430db804a171ba2367c493fbf7295"


def augment(g: Row) -> Row:
    orig = list(map(tuple, g["triples"]))
    new = list(map(tuple, g["high"]))
    used = {i for i, (x, y) in enumerate(zip(orig, new)) if x != y}
    degree = dict(zip(g["entities"], g["degree"]))
    targets = {orig[i][2] for i in used}
    check(len(targets) == len(used), "Expected one original change per target")
    limit = {t: (degree[t]+1)//2 for t in sorted(targets)}
    got = Counter(targets)
    forbidden = set(orig) | set(new)
    # Spend at most one additional incident edge per target in each pass.
    while True:
        previous = len(used)
        for t in limit:
            if got[t] >= limit[t]:
                continue
            for i, (h, r, x) in enumerate(orig):
                if i in used or x != t or r not in B2["relations"]:
                    continue
                for j, (k, s, y) in enumerate(orig):
                    if j in used or r != s or len({h, k, x, y}) != 4:
                        continue
                    if y in targets and got[y] >= limit[y]:
                        continue
                    if h in targets or k in targets or (h, r, y) in forbidden or (k, s, x) in forbidden:
                        continue
                    new[i], new[j] = (h, r, y), (k, s, x)
                    forbidden.update((new[i], new[j]))
                    used.update((i, j))
                    got.update((x, y))
                    break
                if i in used:
                    break
        if len(used) == previous:
            break
    check(len(set(orig) - set(new)) == len(used) and graph(new)["degree"] == g["degree"], "Changed margins")
    check(Counter((r, t) for h, r, t in new) == Counter((r, t) for h, r, t in orig), "Changed relations")
    return dict(high=new, requested=limit, actual={t: got[t] for t in limit})


def intervention(job: tuple[str, Row, int]) -> tuple[str, int, np.ndarray]:
    arm, data, seed = job
    if arm == "permuted":
        return arm, seed, fit((data, "paired10", seed, (400,)))[2][400]
    return train((arm, graph(list(map(tuple, data["high"]))), seed, True, False, "dev"))[:3]


def run(out: Path) -> None:
    check(sha256_file(GROWTH / "manifest.json") == GROWTH_HASH, "Growth binding")
    parent = json.loads((GROWTH / "manifest.json").read_bytes())
    check(sha256_file(GROWTH / "weights.npz") == parent["artifacts"]["hashes"]["weights.npz"], "Growth weights")
    out.mkdir(parents=True, exist_ok=False)
    inputs = {s: old_fit(s) for s in ("T01", "T02")}
    plans = {s: augment(g) for s, g in inputs.items()}
    (out / "plan.json").write_text(json.dumps(plans, sort_keys=True))
    details, log, results = [], [], []
    with ProcessPoolExecutor(max_workers=8) as pool, np.load(GROWTH / "weights.npz") as growth:
        for sid, g in inputs.items():
            plan = plans[sid]
            high = dict(g, high=plan["high"])
            jobs = [(a, data, seed) for a, data in (("permuted", high), ("id_one", g), ("id_half", high))
                    for seed in SEEDS]
            new = {f"{a}_{s}": v for a, s, v in pool.map(intervention, jobs)}
            with np.load(PARENT / f"{sid}.npz") as old:
                mats = {k: np.stack([old[f"{k}_{s}_400"] for s in SEEDS])
                        for k in ("eval0", "both", "cal0", "cal1", "paired10")}
            base = "base" if sid == "T01" else "observed"
            mats["id"] = np.stack([growth[f"id_{base}_{s}"] for s in SEEDS])
            for k in ("permuted", "id_one", "id_half"):
                mats[k] = np.stack([new[f"{k}_{s}"] for s in SEEDS])
            buckets, folds = panel(g, B2["study"] + sid)
            raw = dict(folds=folds, buckets=buckets, **new)
            for k, a, b in [("ref", "cal0", "cal1"), ("before", "eval0", "both"),
                            ("one", "eval0", "paired10"), ("half", "eval0", "permuted"),
                            ("id_before", "id", "id"), ("id_one", "id", "id_one"), ("id_half", "id", "id_half")]:
                audit: list[Row] = []
                try:
                    raw[k], _ = align(mats[a], mats[b], folds, audit)
                except AlignmentUnavailable as exc:
                    results.append(dict(sid=sid, contrast=k, status="UNAVAILABLE", reason=str(exc)))
                finally:
                    log.extend(dict(sid=sid, contrast=k, **e) for e in audit)
            np.savez(out / f"{sid}.npz", **raw)
            for label, prefix in (("paired3", ""), ("within6", ""), ("id_within6", "id_")):
                if not all(prefix+k in raw for k in ("before", "one", "half")) or label == "paired3" and "ref" not in raw:
                    results.append(dict(sid=sid, method=label, status="UNAVAILABLE"))
                    continue
                ref = np.median(raw["ref"][:, :3], axis=1) if label == "paired3" else None
                scores = [reduce_pair(raw[prefix+k], ref, buckets) for k in ("before", "one", "half")]
                for b in range(3):
                    idx = [i for i, e in enumerate(g["entities"]) if e in plan["actual"] and buckets[i] == b]
                    check(bool(idx), "Empty target stratum")
                    for i in idx:
                        t = g["entities"][i]
                        details.append(dict(sid=sid, method=label, bucket=b, entity=t, degree=g["degree"][i],
                                            requested=plan["requested"][t], achieved=plan["actual"][t],
                                            **{f"{k}_{metric}": float(sc[metric][i])
                                               for k, sc in zip(("before", "one", "half"), scores)
                                               for metric in ("delta", "r", "sed", "q_call", "sed_call")}))
                    for dose, sc in zip(("one", "half"), scores[1:]):
                        flags, old_flags = (s["q_call"][idx] for s in (sc, scores[0]))
                        results.append(dict(sid=sid, method=label, bucket=b, status="MEASURED", dose=dose, n=len(idx),
                                            q=int(flags.sum()), new=int((flags & ~old_flags).sum()),
                                            lost=int((~flags & old_flags).sum()), zeros=int((sc["sed"][idx] == 0).sum()),
                                            **{metric: float(sc[metric][idx].mean()) for metric in ("delta", "r", "sed")}))
            print(sid, "complete", flush=True)
    save_rows(out / "rates.csv", results)
    save_rows(out / "details.csv", details)
    save_rows(out / "folds.csv", log)
    finish(out, "B3.3", "scripts/m2_b33_dose.py", [inputs, plans], parent_fit=PLAN["fit_parent"],
           growth=GROWTH_HASH, extra_files=["scripts/m2_b32_growth.py"], **binding(list(inputs.values())))


if __name__ == "__main__":
    run(Path(sys.argv[1]))
