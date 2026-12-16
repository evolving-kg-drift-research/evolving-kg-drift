"""B5.1a planning. No model and no observed score panel is loaded."""
from __future__ import annotations

import csv
import json
import os
import platform
import sys
from collections import defaultdict
from pathlib import Path

import numpy as np

from kg_pipeline.hashing import get_git_info, sha256_file, sha256_json, utc_now_iso

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[3]
P = json.loads((HERE/"plan.json").read_bytes())
B4 = ROOT/"outputs/m2_b4_20261213/scores/detection_blocks.csv"
STRUCT = ROOT/"outputs/m2_b51_preflight_20261213/feasibility.json"
T975 = {12: 2.20098516, 16: 2.13144955, 24: 2.06865761, 48: 2.01174051, 96: 1.985251}
T95 = {8: 1.859548, 11: 1.795885}
Row = dict[str, object]


def check(ok: bool, message: str) -> None:
    if not ok:
        raise ValueError(message)


def write(path: Path, rows: list[Row]) -> None:
    with path.open("x", newline="", encoding="utf8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)


def iccs() -> list[Row]:
    cells: dict[tuple, list[float]] = defaultdict(list)
    with B4.open(encoding="utf8") as f:
        for r in csv.DictReader(f):
            if r["method"] in ("growth", "growth50") and r["group"].startswith("degree"):
                cells[r["tid"], r["method"], r["group"], int(r["n"])].append(float(r["q_before"]))
    results = []
    for (tid, method, group, n), vals in cells.items():
        check(len(vals) == 6, "B4 count")
        p = np.mean(vals)
        moment = (n*np.var(vals, ddof=1)/(p*(1-p))-1)/(n-1) if 0 < p < 1 else ""
        results.append(dict(pair=tid, method=method, group=group, n=n, mean=p, moment=moment))
    return results


def interval(x: np.ndarray) -> dict[str, np.ndarray]:
    m = x.shape[1]
    center = x.mean(axis=1)
    sd = x.std(axis=1, ddof=1)
    half = T975[m]*sd/np.sqrt(m)
    left, right = center-half, center+half
    lo, hi = P["band"]
    valid = sd > 1e-12
    return dict(inside=valid & (left >= lo) & (right <= hi), outside=valid & ((right < lo) | (left > hi)),
                width=2*half, valid=valid, point=(center >= lo) & (center <= hi), left=left, right=right)


def precision() -> list[Row]:
    n = np.asarray(P["development_hubs"])
    reps = P["replications"]
    result = []
    for j, rho in enumerate(P["icc"]):
        for k, p in enumerate(P["rates"]):
            screen = {}
            for m in P["screen_blocks"]+P["decision_blocks"]:
                rng = np.random.default_rng([P["seed"], 1, j, k, m])
                size = (reps, m, len(n))
                shape = 1/rho-1 if rho else 0
                prob = rng.beta(p*shape, (1-p)*shape, size) if rho else p
                x = rng.binomial(n, prob, size=size)/n
                s = interval(np.concatenate([x, x.mean(axis=2, keepdims=True)], axis=2))
                if m in P["screen_blocks"]:
                    screen[m] = s["outside"].any(axis=1)
                for i, label in enumerate(["T01", "T02", "T05", "equal"]):
                    inside = s["inside"][:, i]
                    cover = s["valid"][:, i] & (s["left"][:, i] <= p) & (p <= s["right"][:, i])
                    result.append(dict(icc=rho, truth=p, m=m, group=label, valid=s["valid"][:, i].mean(),
                                       coverage=cover.mean(), mean_width=s["width"][:, i].mean(),
                                       point=s["point"][:, i].mean(), passed=inside.mean(),
                                       outside=s["outside"][:, i].mean(), gate="", screen=""))
                if m in P["screen_blocks"]:
                    continue
                strict = s["inside"][:, :3].all(axis=1)
                # Only for cost comparison. Never promote this modified rule to the registered D6.
                main = s["inside"][:, 2:].all(axis=1)
                alt = main & s["point"][:, :2].all(axis=1) & s["valid"][:, :2].all(axis=1)
                for first, stop in screen.items():
                    for gate, event in (("all_three", strict), ("main_and_mean", main), ("earlier_points", alt)):
                        result.append(dict(icc=rho, truth=p, m=m, group="joint", valid="", coverage="",
                                           mean_width="", point="", passed=(event & ~stop).mean(),
                                           outside=stop.mean(), gate=gate, screen=first))
    return result


def eb() -> list[Row]:
    out = []
    for b in P["calibration"]:
        for skew in (False, True):
            rng = np.random.default_rng([P["seed"], 2, b, int(skew)])
            n = P["replications"]*10
            e = rng.normal(size=(n, b+1))
            if skew:
                e = (np.exp(.6*e)-np.exp(.18))/np.sqrt(np.exp(.36)*np.expm1(.36))
            y = rng.normal(scale=.5, size=(n, 1))+e
            cal, new = y[:, :-1], y[:, -1]
            raw = cal.var(axis=1, ddof=1)
            d0 = P["fixed_df"]
            smooth = (d0+(b-1)*raw)/(d0+b-1)
            for method, var, crit in (("raw_normal", raw, 1.644854), ("moderated_t", smooth, T95[d0+b-1])):
                w = .25/(.25+var/b)
                q95 = w*cal.mean(axis=1)+crit*np.sqrt(var*(1+w/b))
                rejection = new > q95
                out.append(dict(B=b, skew=int(skew), method=method, n=n, rate=rejection.mean(),
                                low_var_rate=rejection[raw <= np.quantile(raw, .1)].mean()))
    return out


def budget() -> list[Row]:
    # B4 reference: 12 left and 18 right trajectories per seed in each of two pairs.
    scale = 440/(3*(12*(291+586)+18*(460+698)))/3600
    out = []
    for first in P["screen_blocks"]:
        for m in P["decision_blocks"]:
            for b in P["calibration"]:
                for arms in (1, 3):
                    for mode in ("fresh", "conditional"):
                        runs, hours = 0, 0.
                        for left, right in ((291, 586), (586, 874), (1456, 1727)):
                            cal = b*((first+m) if mode == "fresh" else 2)
                            total = first+m
                            runs += 12*(2*cal+(2+arms)*total)
                            hours += 12*scale*((left+right)*cal+(left+right*(1+arms))*total)
                        out.append(dict(screen=first, decision=m, B=b, interventions=arms, mode=mode,
                                        trains=runs, machine_hours=round(hours, 2)))
    return out


def run(out: Path) -> None:
    check(sha256_file(B4) == P["b4"] and sha256_file(STRUCT) == P["parent"], "Input")
    sizes = [r["strata"][2]["n"] for r in json.loads(STRUCT.read_bytes())["transitions"]]
    check(sizes == P["development_hubs"], "Hub populations")
    commit, dirty = get_git_info(ROOT)
    check(commit != "unknown", "Git")
    out.mkdir(exist_ok=False, parents=True)
    for name, fn in (("icc", iccs), ("precision", precision), ("eb", eb), ("cost", budget)):
        rows = fn()
        write(out/(name+".csv"), rows)
        print(name, len(rows), flush=True)
    code = {p.relative_to(ROOT).as_posix(): sha256_file(p) for p in
            (Path(__file__), HERE/"plan.json", HERE.parents[1]/"D6-D10.md", ROOT/"src/kg_pipeline/hashing.py")}
    manifest = dict(experiment_id=out.name, protocol_version="v1-draft", seed=P["seed"], scientific_certification=False,
                    git=dict(commit=commit, dirty_state=dirty), code=code, scope=P["scope"],
                    inputs=dict(data_hash=sha256_json([P["b4"], P["parent"]]), config_hash=sha256_json(P),
                                snapshot_hash=None, entity_map_hash=None, relation_map_hash=None, query_hash=None),
                    environment=dict(python=platform.python_version(), numpy=np.__version__, os=platform.platform()),
                    hardware=dict(cpu=platform.machine(), ram=os.sysconf("SC_PAGE_SIZE")*os.sysconf("SC_PHYS_PAGES")),
                    artifacts=dict(hashes={p.name: sha256_file(p) for p in sorted(out.iterdir())}),
                    access=dict(state="dev", actor_or_runner=Path(__file__).name, timestamp=utc_now_iso()))
    with (out/"manifest.json").open("x") as f:
        json.dump(manifest, f, indent=2)


if __name__ == "__main__":
    run(Path(sys.argv[1]))
