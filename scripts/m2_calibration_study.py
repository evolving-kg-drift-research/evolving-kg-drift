"""Dev study only. Compare the same delta against four LTO references with known truth."""
from __future__ import annotations

import argparse
import csv
import json
import sys
from collections import defaultdict
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from typing import Any

import numpy as np

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from scripts.m2_graph_controls import (  # noqa: E402
    CFG, DESIGN, DESIGN_PATH, ROOT, SEEDS, fixture, sha256_file, sha256_json, write_manifest,
)
from drift import crossfit as cf  # noqa: E402

AL = CFG["alignment"]
NULL = CFG["null_and_drift"]
DIM = CFG["backbone"]["dimension"]
PAIRS = tuple((SEEDS.index(a), SEEDS.index(b)) for a, b in NULL["pairs"])
K = AL["cross_fit_folds"]
GATES = {key: AL[key] for key in ("max_orthogonality_error", "min_rank_fraction", "max_gap",
                                  "max_relative_holdout_residual", "require_all_folds_valid")}
DIAGNOSTICS = ("rank_fraction", "orthogonality_error", "fit_rel_frob", "hold_rel_frob", "gap")
Row = dict[str, Any]


class AlignmentUnavailable(ValueError):
    """No distance or score can be handed off when a required comparison fails."""


def align(a: np.ndarray, b: np.ndarray, folds: np.ndarray, audit: list[Row] | None = None) -> tuple[np.ndarray, np.ndarray]:
    """Ordered columns time(13,37,101), within A(13/37,13/101,37/101), within B(same order)."""
    if (a.shape != b.shape or a.shape != (3, len(folds), DIM) or not np.isfinite(a).all()
            or not np.isfinite(b).all() or len(folds) - np.bincount(folds).max() <= DIM):
        raise ValueError("Invalid three-seed input, nonfinite weights or undersized fit")
    comparisons = list(zip(a, b)) + [(x[i], x[j]) for x in (a, b) for i, j in PAIRS]
    columns, diagnostics, failures = [], [], []
    for index, (left, right) in enumerate(comparisons):
        dist, diag = cf.crossfit_distances(left, right, folds, K, **GATES)
        if audit is not None:
            for d in diag:
                audit.append({"pair": index, "fold": d["fold"], "valid": d["valid"], "reason": d["reason"],
                              **{key: d.get(key) for key in DIAGNOSTICS}})
        if len(diag) != K or not all(d["valid"] for d in diag) or not np.isfinite(dist).all():
            reasons = [d["reason"] for d in diag if not d["valid"]]
            failures.append(f"Unavailable comparison {index}: {reasons or 'nonfinite distance'}")
            continue
        columns.append(dist)
        diagnostics.append([[d[k] for k in DIAGNOSTICS] for d in diag])
    if failures:
        raise AlignmentUnavailable(", ".join(failures))
    return np.column_stack(columns), np.asarray(diagnostics)


def lto(delta: np.ndarray, noise: np.ndarray, buckets: np.ndarray, verify: bool = False) -> Row:
    """Vectorized equivalent for complete balanced strata, with no sparse-group fallback."""
    if not np.isfinite(delta).all() or not np.isfinite(noise).all():
        raise ValueError("Incomplete comparison")
    center, mad, q95 = (np.empty(len(noise)) for _ in range(3))
    for group in np.unique(buckets):
        ids = np.flatnonzero(buckets == group)
        n = len(ids)
        if n - 1 < NULL["support_minimum"]:
            raise ValueError("Insufficient reference support after LTO")
        peers = np.broadcast_to(noise[ids], (n, n))[~np.eye(n, dtype=bool)].reshape(n, n-1)
        center[ids] = np.median(peers, axis=1)
        mad[ids] = np.median(np.abs(peers - center[ids, None]), axis=1)
        q95[ids] = np.quantile(peers, DESIGN["q"], axis=1, method=DESIGN["quantile"])
    if np.any(mad < NULL["mad_threshold"]):
        raise ValueError("Degenerate reference MAD")
    signed = delta - center
    sed = np.maximum(0, signed) / (cf.MAD_FACTOR * mad + NULL["mad_epsilon"])
    if verify:
        actual = cf.entity_scores(delta, noise, buckets, NULL["support_minimum"],
                                  NULL["mad_epsilon"], mad_threshold=NULL["mad_threshold"])
        for key, value in (("reference_median", center), ("reference_mad", mad),
                           ("signed_excess", signed), ("sed_plus", sed)):
            np.testing.assert_allclose(value, actual[key], atol=1e-13, rtol=1e-12)
    return {"center": center, "mad": mad, "q95": q95, "r": signed, "sed": sed,
            "sed_call": sed >= NULL["detection_call"], "q_call": delta > q95}


def unit(x: np.ndarray) -> np.ndarray:
    return x / np.linalg.norm(x, axis=-1, keepdims=True)


def simulate(block: int, scenario: list[Any], buckets: np.ndarray, target: np.ndarray):
    """Same latent geometry and innovations for paired zero/weak/strong contrasts in a block."""
    _, rho, ratio, family = scenario
    n = len(buckets)
    latent = np.random.default_rng([DESIGN["simulation_seed"], block])
    base = unit(latent.normal(size=(n, DIM)))
    tangent = latent.normal(size=(n, DIM))
    tangent = unit(tangent - np.sum(tangent * base, axis=1, keepdims=True) * base)
    scale = np.asarray(DESIGN["noise_norm"])[buckets, None] / np.sqrt(DIM)
    rotations = [np.linalg.qr(latent.normal(size=(DIM, DIM)))[0] for _ in range(6)]

    def draw(stream: int) -> tuple[np.ndarray, np.ndarray]:
        left, right = [], []
        for seed in SEEDS:
            rng = np.random.default_rng([DESIGN["simulation_seed"], block, stream, seed])
            size = (2, n, DIM)
            x, y = rng.normal(size=size) if family == "gaussian" else rng.standard_t(4, size=size) / np.sqrt(2)
            left.append(scale * x)
            right.append(scale * ratio * (rho * x + np.sqrt(1-rho**2) * y))
        return np.stack(left), np.stack(right)

    for stream, angles in [(1, [0]), (2, DESIGN["angles_rad"])]:
        x, y = draw(stream)
        a = unit(base + x) @ np.stack(rotations[:3])
        for angle in angles:
            shifted = base.copy()
            shifted[target] = (np.cos(angle) * base + np.sin(angle) * tangent)[target]
            b = unit(shifted + y) @ np.stack(rotations[3:])
            yield angle, a, b


def scores(dist: np.ndarray, buckets: np.ndarray, paired: np.ndarray | None, verify: bool) -> dict[str, Row]:
    if dist.shape != (len(buckets), 9) or not np.isfinite(dist).all():
        raise ValueError("All nine distances required")
    delta = np.median(dist[:, :3], axis=1)
    left = np.median(dist[:, 3:6], axis=1)
    right = np.median(dist[:, 6:], axis=1)
    refs = {"within6": np.median(dist[:, 3:], axis=1), "left3": left, "right3": right}
    if paired is not None:
        refs["paired3"] = paired
    results = {k: lto(delta, v, buckets, verify) for k, v in refs.items()}
    fwd, rev = lto(left, right, buckets), lto(right, left, buckets)
    pseudo = (fwd["sed"] + rev["sed"]) / 2
    if verify:
        actual = cf.symmetrized_pseudo_drift(left, right, buckets, NULL["support_minimum"], NULL["mad_epsilon"])
        np.testing.assert_allclose(pseudo, actual["sed_plus_symmetrized"], atol=1e-13)
    results["within6"].update(pseudo=pseudo, pseudo_call=pseudo >= NULL["detection_call"],
                               pseudo_r=(fwd["r"] + rev["r"]) / 2)
    return results


def fractions(results: dict[str, Row], groups: dict[str, np.ndarray], **labels: Any) -> list[Row]:
    rows = []
    for method, metrics in results.items():
        for group, mask in groups.items():
            if not np.any(mask):
                continue
            row = dict(labels, method=method, group=group, n=int(mask.sum()))
            for key in ("sed_call", "q_call", "r", "sed", "pseudo_call", "pseudo_r", "pseudo"):
                if key in metrics:
                    row[key] = float(metrics[key][mask].mean())
            rows.append(row)
    return rows


def summarize(rows: list[Row]) -> list[Row]:
    """Independent unit = one full block, paired differences computed before uncertainty."""
    groups = defaultdict(list)
    for row in rows:
        groups[row["scenario"], row["angle"], row["method"], row["group"]].append(row)
    summary = []
    for (scenario, angle, method, group), entries in groups.items():
        if [e["block"] for e in entries] != list(range(DESIGN["blocks"])):
            raise ValueError("Missing or duplicate simulation blocks")
        out = dict(scenario=scenario, angle=angle, method=method, group=group,
                   blocks=len(entries), n_per_block=entries[0]["n"])
        for name in ("sed_call", "q_call", "r", "sed", "pseudo_call", "pseudo_r", "pseudo"):
            if name not in entries[0]:
                continue
            values = np.array([e[name] for e in entries])
            out[name] = float(values.mean())
            out[name + "_mcse"] = float(values.std(ddof=1) / np.sqrt(len(values)))
            if name in ("sed_call", "q_call"):
                for label, ref in (("minus_within6", groups[scenario, angle, "within6", group]),
                                   ("minus_zero", groups[scenario, 0, method, group])):
                    diffs = values - np.array([e[name] for e in ref])
                    out[name + "_" + label] = float(diffs.mean())
                    out[name + "_" + label + "_mcse"] = float(diffs.std(ddof=1) / np.sqrt(len(diffs)))
        summary.append(out)
    return summary


def save_rows(path: Path, rows: list[Row]) -> None:
    with path.open("x", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=list(dict.fromkeys(k for r in rows for k in r)))
        writer.writeheader()
        writer.writerows(rows)


def scenario_blocks(out: Path, scenario: list[Any]) -> list[Row]:
    size = DESIGN["per_bucket"]
    buckets = np.repeat(np.arange(3), size)
    names = [f"entity-{i:03d}" for i in range(len(buckets))]
    folds = cf.stratified_folds(names, buckets.tolist(), DESIGN["study"], K)
    target = np.arange(len(buckets)) % 10 == 0
    groups = {"all": np.ones(len(buckets), bool), "target": target, "other": ~target}
    for bucket in range(3):
        groups[f"bucket{bucket}"] = buckets == bucket
        groups[f"target{bucket}"] = (buckets == bucket) & target
    rows, distances, diagnostics = [], [], []
    for block in range(DESIGN["blocks"]):
        series = simulate(block, scenario, buckets, target)
        _, a0, b0 = next(series)
        control, diag = align(a0, b0, folds)
        paired = np.median(control[:, :3], axis=1)
        distances.append(control)
        diagnostics.append(diag)
        for angle, a, b in series:
            dist, diag = align(a, b, folds)
            distances.append(dist)
            diagnostics.append(diag)
            results = scores(dist, buckets, paired, verify=block == 0)
            rows.extend(fractions(results, groups, scenario=scenario[0], block=block, angle=angle))
    np.savez(out / f"{scenario[0]}.npz", buckets=buckets, target=target, folds=folds,
             distances=np.stack(distances), diagnostics=np.stack(diagnostics))
    print(scenario[0], "completed", flush=True)
    return rows


def monte_carlo(out: Path) -> None:
    with ProcessPoolExecutor(max_workers=4) as pool:
        parts = [pool.submit(scenario_blocks, out, s) for s in DESIGN["scenarios"]]
        rows = [row for part in parts for row in part.result()]
    save_rows(out / "blocks.csv", rows)
    save_rows(out / "simulation.csv", summarize(rows))


def graph_study(graph: Path, out: Path) -> None:
    manifest = json.loads((graph / "manifest.json").read_bytes())
    if (manifest["inputs"]["design_sha256"] != sha256_file(DESIGN_PATH)
            or manifest["scope"] != "DEV_SYNTHETIC_ONLY" or tuple(manifest["training_seeds"]) != SEEDS):
        raise ValueError("Graph fixture not bound to this design")
    for name in ("graph.json", "embeddings.npz"):
        if sha256_file(graph / name) != manifest["artifacts"]["hashes"][name]:
            raise ValueError("Graph fixture changed")
    data = json.loads((graph / "graph.json").read_bytes())
    if sha256_json(data) != manifest["inputs"]["data_hash"]:
        raise ValueError("Graph input changed")
    before, _, targets, touched = fixture()
    names = data["entities"]
    degree = {e: 0 for e in names}
    for h, _, t in before:
        degree[h] += 1
        degree[t] += 1
    buckets = np.array([cf.degree_bucket(degree[e]) for e in names])
    folds = cf.stratified_folds(names, buckets.tolist(), DESIGN["study"], K)
    target = np.array([e in targets for e in names])
    neighbors = np.array([e in touched for e in names])
    groups = {"all": np.ones(len(buckets), bool), "target": target, "touched": neighbors,
              "remote": ~(target | neighbors)}
    for bucket in range(3):
        groups[f"target{bucket}"] = target & (buckets == bucket)
    rows, raw = [], {"folds": folds, "buckets": buckets, "target": target, "touched": neighbors}
    fold_log: list[Row] = []
    with np.load(graph / "embeddings.npz") as mats:
        for ep in DESIGN["graph"]["epochs"]:
            a = np.stack([mats[f"base_{ep}_{s}"] for s in SEEDS])
            for arm in DESIGN["graph"]["arms"]:
                b = np.stack([mats[f"{arm}_{ep}_{s}"] for s in SEEDS])
                audit: list[Row] = []
                try:
                    dist, diag = align(a, b, folds, audit)
                except AlignmentUnavailable as exc:
                    rows.append({"epoch": ep, "arm": arm, "status": "UNAVAILABLE", "reason": str(exc)})
                    continue
                finally:
                    fold_log.extend(dict(epoch=ep, arm=arm, **d) for d in audit)
                results = scores(dist, buckets, None, verify=True)
                rows.extend(fractions(results, groups, epoch=ep, arm=arm, status="MEASURED"))
                raw[f"{arm}_{ep}_dist"] = dist
                raw[f"{arm}_{ep}_diag"] = diag
    np.savez(out / "graph_measurements.npz", **raw)
    save_rows(out / "graph_folds.csv", fold_log)
    save_rows(out / "graph.csv", rows)


def main(out: Path, graph: Path) -> None:
    out.mkdir(parents=True, exist_ok=False)
    graph_study(graph, out)
    monte_carlo(out)
    write_manifest(out, [Path(__file__).resolve(), ROOT / "scripts/m2_graph_controls.py",
                         ROOT / "src/drift/crossfit.py"],
                   {"data_hash": sha256_json([sha256_file(graph / "manifest.json"), sha256_file(DESIGN_PATH)]),
                    "graph_manifest": sha256_file(graph / "manifest.json")})


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    parser.add_argument("graph", type=Path)
    args = parser.parse_args()
    main(args.output, args.graph)
