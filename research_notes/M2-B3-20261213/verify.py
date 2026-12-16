"""Read-only B3 result checks, independent of the measurement scripts."""
from __future__ import annotations

import csv
import hashlib
import json
import sys
from pathlib import Path

import numpy as np

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]


def verify(ok: bool, label: str) -> None:
    if not ok:
        raise ValueError(label)


def digest(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def rows(p: Path) -> list[dict]:
    with p.open(encoding="utf-8") as f:
        return list(csv.DictReader(f))


def check_manifest(folder: Path) -> None:
    m = json.loads((folder / "manifest.json").read_bytes())
    verify(m["access"]["state"] == "dev" and not m["scientific_certification"], "Scope")
    verify(m["training_seeds"] == [13, 37, 101], "Seed mismatch")
    verify(m["inputs"]["design_sha256"] == digest(HERE / "design.json"), "Design")
    verify(m["inputs"]["backbone_sha256"] == digest(ROOT / "configs/prod_m2_m3_m4_v1.yaml"), "Config")
    for root, hashes in ((ROOT, m["code"]), (folder, m["artifacts"]["hashes"])):
        for name, h in hashes.items():
            path = root / name
            actual = digest(path)
            if name == "scripts/m2_b34_fit.py" and h == "5c5486aef40e4e7f5d7a04c3910987790de60c19804ed3cc3ec7eaaff639543b":
                # The initial training and simulation preceded removal of one unused import.
                source = path.read_bytes().replace(b"SEEDS, binding, check", b"SEEDS, Row, binding, check")
                actual = hashlib.sha256(source).hexdigest()
            verify(actual == h, name)


def check_growth(folder: Path) -> None:
    data = json.loads((folder / "graphs.json").read_bytes())
    g = data["graphs"]
    verify(len(data["swaps"]) == 12 and g["apart"]["degree"] == g["joined"]["degree"], "Dose")
    old = set(g["base"]["entities"])
    changed = set(map(tuple, g["apart"]["triples"])) ^ set(map(tuple, g["joined"]["triples"]))
    verify(len(changed) == 48, "Changed edges")
    verify(all((a in old) == (b in old) for a, _, b in g["apart"]["triples"]), "Disjoint")
    folds = rows(folder / "folds.csv")
    verify(len({(r["label"], r["pair"], r["fold"]) for r in folds}) == len(folds) == 16*45, "Coverage")
    with np.load(folder / "distances.npz") as raw:
        for r in rows(folder / "rates.csv"):
            label = r["label"]
            if r["status"] == "UNAVAILABLE":
                verify(label not in raw, label)
            elif r["group"] == "all":
                d = raw[label]
                verify(d.shape == (296, 9) and np.isfinite(d).all(), label)
                delta = np.sort(d[:, :3])[:, 1]
                noise = np.median(d[:, 3:], axis=1)
                table = np.array([np.sort(np.delete(noise, i)) for i in range(len(noise))])
                center = table[:, 147]
                mad = np.median(abs(table-center[:, None]), axis=1)
                sed = np.maximum(0, delta-center)/(1.4826*mad+1e-4)
                np.testing.assert_allclose([delta.mean(), (delta-center).mean(), sed.mean()],
                                           [float(r[k]) for k in ("delta", "r", "sed")])
                verify(np.sum(delta > table[:, 280]) == int(r["q"]), label)


def check_dose(folder: Path) -> None:
    plans = json.loads((folder / "plan.json").read_bytes())
    all_rows = rows(folder / "details.csv")
    verify(len(all_rows) == 3*(30+58), "Target inventory")
    for sid, plan in plans.items():
        g = json.loads((ROOT / "outputs/m2_b2_20261212/fit" / f"{sid}.json").read_bytes())
        orig = set(map(tuple, g["triples"]))
        removed = orig - set(map(tuple, plan["high"]))
        verify(orig - set(map(tuple, g["high"])) <= removed, "Non-nested dose")
        for t, count in plan["actual"].items():
            verify(sum(y == t for _, _, y in removed) == count <= plan["requested"][t], t)
        with np.load(folder / f"{sid}.npz") as raw:
            for r in all_rows:
                if r["sid"] != sid:
                    continue
                i = g["entities"].index(r["entity"])
                group = np.minimum(raw["buckets"], int(sid == "T02"))
                mask = (group == group[i]) & (np.arange(len(group)) != i)
                for dose in ("before", "one", "half"):
                    d = raw[("id_" if r["method"] == "id_within6" else "") + dose]
                    ref = raw["ref"][:, :3] if r["method"] == "paired3" else d[:, 3:]
                    peers = np.median(ref[mask], axis=1)
                    delta = np.median(d[i, :3])
                    excess = delta - np.median(peers)
                    mad = np.median(abs(peers-np.median(peers)))
                    q = np.sort(peers)[int(np.ceil(.95*len(peers)))-1]
                    sed = max(excess, 0)/(1.4826*mad+1e-4)
                    np.testing.assert_allclose([delta, excess, sed, float(delta > q), float(sed >= 2)],
                                               [float(r[f"{dose}_{k}"]) for k in ("delta", "r", "sed", "q_call", "sed_call")],
                                               atol=1e-12)


def flag_arrays(d: np.ndarray, ref: np.ndarray, groups: np.ndarray) -> tuple[np.ndarray, np.ndarray]:
    delta = np.sort(d[..., :3], axis=-1)[..., 1]
    hit = np.zeros_like(delta)
    sed = np.zeros_like(delta)
    for i, group in enumerate(groups):
        other = (groups == group) & (np.arange(len(groups)) != i)
        n = int(other.sum())
        verify(n >= 50, "LTO")
        peers = np.sort(ref[..., other], axis=-1)
        center = np.median(peers, axis=-1)
        mad = np.median(abs(peers-center[..., None]), axis=-1)
        verify(bool((mad >= 1e-12).all()), "MAD")
        hit[..., i] = delta[..., i] > peers[..., int(np.ceil(.95*n))-1]
        sed[..., i] = np.maximum(delta[..., i]-center, 0)/(1.4826*mad+1e-4)
    return hit, sed


def check_calibration(folder: Path, simulated: bool) -> None:
    records = rows(folder / "blocks.csv")
    cells = rows(folder / "summary.csv")
    verify(len(records) == (96*2*3*3*2 if simulated else 16*2*2*3*4), "Missing comparisons")
    for path in sorted(folder.glob("*.npz")):
        with np.load(path) as raw:
            target = raw["target"]
            buckets = raw["buckets"]
            if simulated:
                distances = raw["distances"]
                diag = raw["diagnostics"]
                verify(diag.shape == (96, 4, 9, 5, 5) and np.isfinite(diag).all()
                       and (diag[..., 0] >= .9).all() and (diag[..., 1] <= 1e-6).all()
                       and (diag[..., 3] <= 1.5).all() and (diag[..., 4] <= .65).all(), "Simulation folds")
                names = ("zero", "weak", "strong")
                scenario = path.stem.split("_")[1]
                groups = buckets
            else:
                verify(len(rows(folder / "folds.csv")) == 2160, "Missing graph folds")
                distances = np.stack([np.stack([raw[f"{b}_{k}"] for k in ("ref", "zero", "high")]) for b in range(16)])
                names = ("zero", "high")
                scenario = "T01"
                groups = np.zeros(len(buckets))
            verify(bool(np.isfinite(distances).all()), "Nonfinite comparison")
            for method in ("paired3", "within6"):
                for j, name in enumerate(names, 1):
                    d = distances[:, j]
                    ref = np.median(distances[:, 0, :, :3] if method == "paired3" else d[:, :, 3:], axis=-1)
                    hit, sed = flag_arrays(d, ref, groups)
                    if j == 1:
                        old = hit
                    for r in records:
                        if (r["scenario"], r["method"], r["treatment"]) != (scenario, method, name):
                            continue
                        k, b = int(r["block"]), int(r["bucket"])
                        mask = {"target": target, "other": ~target, "all": np.ones_like(target)}[r["group"]]
                        if b >= 0:
                            mask = mask & (buckets == b)
                        verify(mask.sum() == int(r["n"]), "Stratum")
                        v, w, s = hit[k, mask], old[k, mask], sed[k, mask]
                        np.testing.assert_allclose([v.mean(), (v>w).mean(), (v<w).mean(), (s>=2).mean(),
                                                    (s==0).mean(), s.mean()],
                                                   [float(r[t]) for t in ("q", "new", "lost", "sed2", "zeros", "mean_sed")],
                                                   atol=1e-12)
    for c in cells:
        cell = [r for r in records if all(c[k] == r[k] for k in ("stage", "scenario", "group", "treatment", "bucket"))]
        a, b = (np.array([float(r[c["metric"]]) for r in cell if r["method"] == m]) for m in ("within6", "paired3"))
        verify(len(a) == len(b) == int(c["blocks"]), "Block count")
        np.testing.assert_allclose([a.mean(), b.mean(), (b-a).mean(), (b-a).std(ddof=1)/np.sqrt(len(a))],
                                   [float(c[k]) for k in ("within6", "paired3", "difference", "paired_mcse")], atol=1e-12)


def check_panel(folder: Path) -> None:
    sample = rows(folder / "replicas.csv")
    verify(len(sample) == 498 and len({(r["query"], r["tid"]) for r in sample}) == len(sample), "Paired rows")
    verify(len(rows(folder / "folds.csv")) == 180, "Replica folds")
    keys = sorted({r["query"] for r in sample})
    verify(len(keys) == 249, "Query count")
    by_key = {(r["query"], r["tid"]): r for r in sample}
    periods = sorted({r["tid"] for r in sample})
    verify(len(periods) == 2, "Expected two transitions")

    def residual(k: str) -> np.ndarray:
        a = np.array([[float(by_key[q, t][k]) for t in periods] for q in keys])
        return a - a.mean(1, keepdims=True) - a.mean(0, keepdims=True) + a.mean()

    for r in rows(folder / "covariance.csv"):
        x, y = [residual(f"replica_{s}_{r['metric']}") for s in "AB"]
        a, b = [residual(f"replica_{s}_rr") for s in "AB"]
        gap = .5*np.mean((x-y)*(a-b))
        np.testing.assert_allclose([np.mean(x*a+y*b)/2, np.mean(x*b+y*a)/2, gap],
                                   [float(r[k]) for k in ("same", "cross", "gap")], atol=1e-14)
    for r in rows(folder.parent / "recheck/raw_support.csv"):
        k = r["score"]
        changed = sum(by_key[q, periods[0]][k] != by_key[q, periods[1]][k] for q in keys)
        verify(changed == int(r["varying_raw"]), k)
    loto = rows(folder / "loto.csv")
    verify(len(loto) == 10 and int(loto[0]["n"]) == 23492 and int(loto[0]["queries"]) == 6294, "LOTO")
    old = ROOT / "outputs/m2_m3_m4_dryrun_20261210"
    plan = json.loads((HERE / "design.json").read_bytes())
    src = old / "prod_m2_m3_m4_manifest.json"
    verify(digest(src) == plan["panel_parent"], "Dev input manifest")
    verify(digest(old / "m4_qa_panel.parquet") ==
           json.loads(src.read_bytes())["artifacts"]["hashes"]["m4_qa_panel.parquet"], "Panel bytes")


def check_simulation(folder: Path) -> None:
    blocks = rows(folder / "blocks.csv")
    verify(len(blocks) == len({(r["block"], r["scenario"], r["effect"]) for r in blocks}) == 1440,
           "Simulation inventory")
    null = {(r["block"], r["scenario"]): float(r["p_zero"]) for r in blocks if float(r["effect"]) == 0}
    replay = rows(folder.parent / "recheck/replay.csv")
    verify(len(replay) == len(null) == 288 and all(float(r["p_small"]) == null[r["block"], r["scenario"]]
           and 0 < float(r["p_large"]) <= 1 for r in replay), "Direct WCB replay")
    for r in rows(folder / "summary.csv"):
        subset = [v for v in blocks if v["scenario"] == r["scenario"] and v["effect"] == r["effect"]]
        verify(len(subset) == 96, "Incomplete scenario")
        reject = np.array([float(v["p_zero"]) <= .05 for v in subset])
        cover = np.array([float(v["p_generating"]) > .05 for v in subset])
        for k, values in (("rejection", reject), ("coverage", cover)):
            np.testing.assert_allclose([values.mean(), values.std(ddof=1)/np.sqrt(len(values))],
                                       [float(r[k]), float(r[k+"_mcse"])], atol=1e-12)


def main(root: Path) -> None:
    parts = ("identity", "growth", "dose_r2", "calibration_fit", "calibration", "simulation",
             "replicas", "panel", "inference", "recheck", "runner_replay_default")
    for part in parts:
        check_manifest(root / part)
    for parent, child in (("calibration_fit", "calibration"), ("replicas", "panel")):
        m = json.loads((root / child / "manifest.json").read_bytes())
        verify(m["inputs"]["fit_manifest"] == digest(root / parent / "manifest.json"), "Parent linkage")
    verify(digest(root / "dose/plan.json") == digest(root / "dose_r2/plan.json"), "Dose changed after retry")
    check_growth(root / "growth")
    check_dose(root / "dose_r2")
    check_calibration(root / "calibration", False)
    check_calibration(root / "simulation", True)
    check_panel(root / "panel")
    check_simulation(root / "inference")
    replay = json.loads((root / "runner_replay_default/comparison.json").read_bytes())
    verify(replay["matched"] == 296 and len(replay["columns"]) == 18, "Archived parity")
    folds = replay["diagnostics"]["valid_folds_by_comparison"]
    verify(len(folds) == 9 and set(folds.values()) == {5}, "Strict replay folds")
    print("B3 Dev readback OK: eleven manifests, growth, paired dose, calibration, panel, WCB and runner replay.")


if __name__ == "__main__":
    main(Path(sys.argv[1]))
