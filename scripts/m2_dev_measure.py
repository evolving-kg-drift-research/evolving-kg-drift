"""Read the M2-B2 research checkpoints only. Never call M3 or M4."""
from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from scripts.m2_calibration_study import K, NULL, AlignmentUnavailable, align, cf, lto, save_rows  # noqa: E402
from scripts.m2_dev_pairs import (  # noqa: E402
    DESIGN_PATH, PLAN, ROOT, SEEDS, Row, check, manifest, prepare, sha256_file, sha256_json,
)

CONTRASTS = {
    "sham": ("base", "sham"), "initialization": ("base", "init"),
    "negative": ("base", "negative"), "remap": ("base", "both"), "order": ("base", "order"),
    "fixed5": ("base", "fixed5"), "fixed10": ("base", "fixed10"),
    "calibrate": ("cal0", "cal1"), "placebo": ("eval0", "both"),
    "paired5": ("eval0", "paired5"), "paired10": ("eval0", "paired10"),
}


def roles(data: Row, dose: int) -> dict[str, np.ndarray]:
    before = {tuple(e) for e in data["triples"]}
    after = {tuple(e) for e in data["low" if dose == 5 else "high"]}
    heads = {h for h, _, _ in before ^ after}
    tails = {t for _, _, t in before ^ after}
    check(not heads & tails and len(tails) == len(before - after), "Ambiguous exposure")
    target = np.array([e in tails for e in data["entities"]])
    touched = np.array([e in heads for e in data["entities"]])
    return {"target": target, "touched": touched, "remote": ~(target | touched)}


def groups(buckets: np.ndarray) -> np.ndarray:
    counts = {int(b): int((buckets == b).sum()) for b in np.unique(buckets)}
    merged = cf.merged_groups(counts, NULL["support_minimum"])
    return np.array([min(merged[int(b)]) for b in buckets])


def reduce_pair(dist: np.ndarray, ref: np.ndarray | None, buckets: np.ndarray) -> Row:
    check(dist.shape == (len(buckets), 9) and np.isfinite(dist).all(), "Incomplete pair matrix")
    delta = np.median(dist[:, :3], axis=1)
    noise = np.median(dist[:, 3:], axis=1) if ref is None else ref
    result = lto(delta, noise, groups(buckets))
    native = cf.entity_scores(delta, noise, buckets, NULL["support_minimum"],
                              NULL["mad_epsilon"], mad_threshold=NULL["mad_threshold"])
    np.testing.assert_allclose(result["sed"], native["sed_plus"], atol=1e-13)
    return {**result, "delta": delta}


def summarize(pair: Row, base: Row | None, buckets: np.ndarray, data: Row, **labels: object) -> list[Row]:
    arm = str(labels["arm"])
    masks = {"all": np.ones(len(buckets), dtype=bool)}
    if arm.endswith(("5", "10")):
        masks.update(roles(data, 5 if arm.endswith("5") else 10))
    output = []
    for group, mask in masks.items():
        for b in (-1, 0, 1, 2):
            select = mask if b == -1 else mask & (buckets == b)
            n = int(select.sum())
            row = dict(labels, group=group, bucket=b, n=n, status="MEASURED" if n else "EMPTY")
            if n:
                for key in ("delta", "r", "sed"):
                    row[key] = float(pair[key][select].mean())
                for key in ("q_call", "sed_call"):
                    flags = pair[key][select]
                    row[key] = int(flags.sum())
                    if base is not None:
                        old = base[key][select]
                        row[key + "_before"] = int(old.sum())
                        row[key + "_new"] = int((flags & ~old).sum())
                        row[key + "_lost"] = int((old & ~flags).sum())
                if base is not None:
                    row["delta_change"] = float((pair["delta"] - base["delta"])[select].mean())
            output.append(row)
    return output


def run(fit_dir: Path, out: Path) -> None:
    upstream = fit_dir / "manifest.json"
    meta = json.loads(upstream.read_bytes())
    check(meta["scope"] == PLAN["scope"] and not meta["scientific_certification"]
          and meta["inputs"]["design_sha256"] == sha256_file(DESIGN_PATH), "Unexpected fit manifest")
    for name, digest in meta["code"].items():
        check(sha256_file(ROOT / name) == digest, f"Training source changed: {name}")
    snapshots = []
    for sid in PLAN["snapshots"]:
        for suffix in ("json", "npz"):
            name = f"{sid}.{suffix}"
            check(sha256_file(fit_dir / name) == meta["artifacts"]["hashes"][name], f"Changed: {name}")
        data = json.loads((fit_dir / f"{sid}.json").read_bytes())
        check(sha256_json(data) == sha256_json(prepare(sid)), "Changed graph or mapping")
        snapshots.append(data)
    check(sha256_json(snapshots) == meta["inputs"]["data_hash"], "Source binding changed")
    out.mkdir(parents=True, exist_ok=False)
    results: list[Row] = []
    logs: list[Row] = []
    for data in snapshots:
        sid = data["sid"]
        buckets = np.array([cf.degree_bucket(d) for d in data["degree"]])
        folds = cf.stratified_folds(data["entities"], buckets.tolist(), PLAN["study"] + sid, K)
        raw = {"folds": folds, "buckets": buckets, "groups": groups(buckets)}
        with np.load(fit_dir / f"{sid}.npz") as weights:
            for ep in PLAN["epochs"]:
                matrices = {arm: np.stack([weights[f"{arm}_{s}_{ep}"] for s in SEEDS])
                            for arm in sorted({a for pair in CONTRASTS.values() for a in pair})}
                check(np.array_equal(matrices["base"], matrices["sham"]), "Sham changed weights")
                controls: dict[tuple[str, str], Row] = {}
                reference = None
                for arm, (a, b) in CONTRASTS.items():
                    labels = dict(sid=sid, epoch=ep, arm=arm)
                    audit: list[Row] = []
                    try:
                        d, _ = align(matrices[a], matrices[b], folds, audit)
                    except AlignmentUnavailable as exc:
                        results.append(dict(labels, status="UNAVAILABLE", reason=str(exc)))
                        continue
                    finally:
                        logs.extend(dict(labels, **entry) for entry in audit)
                    raw[f"{ep}_{arm}"] = d
                    if arm == "calibrate":
                        reference = np.median(d[:, :3], axis=1)
                        continue
                    matched = arm == "placebo" or arm.startswith("paired")
                    for method in (("within6", "paired3") if matched else ("within6",)):
                        if method == "paired3" and reference is None:
                            results.append(dict(labels, method=method, status="MISSING_REFERENCE"))
                            continue
                        ref = reference if method == "paired3" else None
                        pair = reduce_pair(d, ref, buckets)
                        base = controls.get(("placebo" if matched else "sham", method))
                        results.extend(summarize(pair, base, buckets, data, method=method, **labels))
                        if arm in ("sham", "placebo"):
                            controls[(arm, method)] = pair
        np.savez(out / f"{sid}_measurements.npz", **raw)
    save_rows(out / "rates.csv", results)
    save_rows(out / "folds.csv", logs)
    manifest(out, ["scripts/m2_dev_measure.py", "scripts/m2_dev_pairs.py", "scripts/m2_calibration_study.py",
                   "scripts/m2_graph_controls.py", "src/drift/crossfit.py"],
             {**meta["inputs"], "fit_manifest_sha256": sha256_file(upstream)}, contrasts=CONTRASTS)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("fit", type=Path)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    run(args.fit, args.output)
