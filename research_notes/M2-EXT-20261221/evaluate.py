"""Score validated checkpoints. E2 records timings and numerical parity only."""

from __future__ import annotations

import argparse
from collections import Counter
import json
from pathlib import Path
import time
from typing import Any

import numpy as np

from external import (
    a,
    ARMS,
    SETS,
    OUT,
    Graph,
    controls,
    dump,
    require,
    sha,
    read_checkpoint,
    score,
)
from execute import (
    catalog,
    validate_manifest,
    sources,
    batches,
    binding,
    finish,
    payload_hash,
    PILOT,
)
from prepare import load


def measure(
    values: list[float], den: list[int], lo: float, hi: float, *, auc: bool = False
) -> Graph:
    result = dict(mean=None, lo=None, hi=None, state="INCONCLUSIVE")
    if len(values) != 16 or not np.isfinite(values).all():
        return result
    x = np.asarray(values)[None, :, None]
    result["mean"] = float(x.mean())
    if auc:
        ci = a.block_t_ci(x, lo=lo, hi=hi)
    else:
        if len(den) != 16 or min(den) <= 0 or len(set(den)) != 1:
            return result
        ci = a.korn_graubard_wilson_ci(
            x, np.array([den[0]]), lo=lo, hi=hi, floor_deff_one=True
        )
    if ci["valid"].item():
        lower, upper = ci["left"].item(), ci["right"].item()
        result.update(lo=lower, hi=upper)
        if lower >= lo and (auc or upper <= hi):
            result["state"] = "PASS"
        elif upper < lo or lower > hi:
            result["state"] = "CLEAR_FAIL"
    return result


def read_models(
    folder: Path,
    pin: str,
    ds: str,
    label: str,
    rows: list[Any],
    trial: int,
    epochs: int,
) -> tuple[Graph, Graph]:
    dest = folder / f"{ds}-{label}-{trial}"
    rec = json.loads(dest.with_suffix(".receipt").read_bytes())
    require(sha(dest.with_suffix(".json")) == rec["checkpoint"], "checkpoint mismatch")
    arrays = read_checkpoint(dest, binding(pin, ds, label, trial))
    require(
        payload_hash(arrays) == rec["payload"] and len(arrays) == len(rows) * 9,
        "archive mismatch",
    )
    tables = {}
    for i, (b, arm, g) in enumerate(rows):
        for key, shape in (
            ("e", (len(g["entities"]), 64)),
            ("r", (len(g["relations"]), 64)),
            ("loss", (epochs,)),
        ):
            for j in range(3):
                arr = arrays[f"{key}_{i * 3 + j}"]
                require(
                    arr.shape == shape
                    and arr.dtype == np.float64
                    and np.isfinite(arr).all(),
                    "bad weights",
                )
        tables[b, arm] = np.stack([arrays[f"e_{3 * i + j}"] for j in range(3)])
    return tables, rec


def verify_score(out: Graph, buckets: np.ndarray) -> None:
    """Independent direct quantiles on a fixed subsample without outcome selection."""
    mg = a.cf.merged_groups(Counter(map(int, buckets)), 50)
    for b in range(3):
        ix = np.flatnonzero(buckets == b)
        require(len(ix) > 0, "empty bucket")
        for i in ix[np.linspace(0, len(ix) - 1, min(32, len(ix)), dtype=int)]:
            mask = np.isin(buckets, mg[b])
            mask[i] = False
            x = out["within6"][mask]
            q = np.quantile(x, 0.95, method="inverted_cdf")
            r = out["delta"][i] - np.median(x)
            mad = np.median(np.abs(x - np.median(x)))
            require(
                r == out["r"][i]
                and q == out["q95"][i]
                and float(max(0.0, r) / (1.4826 * mad + 0.0001)) == out["sed_plus"][i]
                and (out["delta"][i] > q) == out["q_call"][i],
                "direct LTO parity",
            )


def cell_rows(
    ds: str,
    block: int,
    arm: str,
    out: Graph,
    buckets: np.ndarray,
    tiers: np.ndarray | None,
) -> list[Graph]:
    result = []
    for b in (-1, 0, 1, 2):
        mask = buckets == b if b >= 0 else np.ones(len(buckets), bool)
        target = mask.copy()
        if tiers is not None:
            target &= tiers == "direct_target"
        v = out["delta"][target]
        require(v.size > 0, "empty group")
        row = dict(
            dataset=ds,
            block=block,
            arm=arm,
            bucket=b,
            n=len(v),
            rate=float(out["q_call"][target].mean()),
            delta=float(v.mean()),
            quartiles=np.quantile(v, [0.25, 0.5, 0.75]).tolist(),
            median_r=float(np.median(out["r"][target])),
            mean_q95=float(out["q95"][target].mean()),
            sed2=float(out["sed2_call"][target].mean()),
        )
        if tiers is not None:
            other = mask & ~np.isin(tiers, ["direct_target", "direct_head"])
            require(
                int(target.sum()) == (12 if b == -1 else 4) and other.any(),
                "target count",
            )
            scores = out["sed_plus"]
            row.update(
                n_control=int(other.sum()),
                auc=a.compute_auroc(scores[target], scores[other]),
                tpr5=a.compute_tpr_at_fpr5(scores[target], scores[other]),
            )
            row["propagation"] = {}
            for key in (
                "direct_target",
                "direct_head",
                "hop_1_2",
                "shared_relation_far",
                "far_isolated",
            ):
                sel = (tiers == key) & mask
                row["propagation"][key] = dict(
                    n=int(sel.sum()), flags=int(out["q_call"][sel].sum())
                )
        result.append(row)
    return result


def summarize(rows: list[Graph]) -> Graph:
    main = {}
    far = {}
    noise = {}
    for ds in SETS:

        def select(arm: str, b: int, dataset: str = ds) -> list[Graph]:
            r = sorted(
                (
                    x
                    for x in rows
                    if x["dataset"] == dataset and x["arm"] == arm and x["bucket"] == b
                ),
                key=lambda x: x["block"],
            )
            require(
                [x["block"] for x in r] == list(range(16)),
                "incomplete or duplicate block",
            )
            return r

        means = np.array(
            [[x["delta"] for x in select("retrain", b)] for b in (0, 1, 2)]
        )
        diff = means[0] - means[2]
        half = float(a.block_t_ci(diff[None, :, None])["width"].item() / 2)
        noise[ds] = dict(
            ordered=int(np.all(means[:-1] > means[1:], axis=0).sum()),
            means=means.mean(1).tolist(),
            difference=float(diff.mean()),
            ci95=[float(diff.mean() - half), float(diff.mean() + half)]
            if half > 0
            else None,
        )
        for arm in ARMS[1:]:
            for b in (-1, 0, 1, 2):
                r = select(arm, b)
                key = f"{ds}/{arm}/{b}"
                rates = [x["rate"] for x in r]
                den = [x["n"] for x in r]
                if not arm.startswith("iv_"):
                    if b >= 0:
                        main[key + "/calibration"] = measure(rates, den, 0.02, 0.09)
                else:
                    if b in (-1, 2):
                        main[key + "/sensitivity"] = measure(
                            rates, den, 0.5 if b == -1 else 0.3, 1
                        )
                    if b >= 0:
                        main[key + "/auroc"] = measure(
                            [x["auc"] for x in r], [], 0.75, 1, auc=True
                        )
                    control = [x["propagation"]["far_isolated"] for x in r]
                    far[key] = measure(
                        [x["flags"] / x["n"] for x in control if x["n"]],
                        [x["n"] for x in control],
                        0,
                        0.09,
                    )
    require(len(main) == 57, "cell inventory")
    return dict(
        main=main,
        far=far,
        noise=noise,
        counts=Counter(x["state"] for x in main.values()),
        certification=False,
    )


def analyze(folder: Path, result: Path, pin: str) -> None:
    result.mkdir()
    validate_manifest(folder)
    reg = json.loads((folder / "registration.json").read_bytes())
    require(
        sha(folder / "registration.json") == pin and reg["config"]["code"] == sources(),
        "input/code mismatch",
    )
    stage = reg["stage"]
    data = catalog()
    pilot = stage == "E2"
    require(pilot or stage == "E3", "wrong stage")
    rows = []
    timings = {}
    for ds in PILOT if pilot else SETS:
        base = load(OUT / "e1", ds, data["snapshots"][ds])
        domain = f"ext-v1|{stage}|{ds}"
        buckets = np.array([a.cf.degree_bucket(d) for d in base["degree"]])
        folds = a.cf.stratified_folds(base["entities"], buckets.tolist(), domain, 5)
        scoring = 0.0
        checks = 0
        for label, batch, targets in batches(ds, stage, base, data):
            tables, rec = read_models(
                folder, pin, ds, label, batch, 0, reg["config"]["epochs"]
            )
            require(rec["targets"] == targets, "intervention receipt")
            if pilot:
                replay = folder / f"{ds}-{label}-1"
                other = json.loads(replay.with_suffix(".receipt").read_bytes())
                require(
                    sha(replay.with_suffix(".npz"))
                    == sha((folder / f"{ds}-{label}-0").with_suffix(".npz"))
                    and other["payload"] == rec["payload"]
                    and [s["schedules"] for s in other["stats"]]
                    == [s["schedules"] for s in rec["stats"]],
                    "replay",
                )
                timings[ds, label] = [rec, other]
            if label == "size":
                del tables
                continue
            if label.endswith("base"):
                left = tables
            start = time.perf_counter()
            metadata = {}
            for b, arm, g in batch:
                if arm == "base":
                    continue
                index = {v: i for i, v in enumerate(g["entities"])}
                right = tables[b, arm][:, [index[v] for v in base["entities"]]]
                out, diag = score(left[b, "base"], right, folds, buckets)
                verify_score(out, buckets)
                checks += 1
                if not pilot:
                    tiers = None
                    if arm.startswith("iv_"):
                        if b not in metadata:
                            metadata[b] = controls(base, domain, b)[1]
                        meta = metadata[b][arm[3:]]
                        tiers = np.array(
                            [meta["tier_by_entity"][v] for v in base["entities"]]
                        )
                    rows.extend(cell_rows(ds, b, arm, out, buckets, tiers))
                    dump(result / f"{ds}_{b}_{arm}.json", diag)
            scoring += time.perf_counter() - start
            del tables
        if pilot and checks:
            require(checks == 10, "pilot coverage")
            timings[ds, "seconds"] = scoring
    if pilot:
        report = forecast(timings)
        dump(result / "review.json", report)
    if stage == "E3":
        dump(result / "rows.json", rows)
        dump(result / "summary.json", summarize(rows))
    finish(
        result,
        dict(
            reg,
            analysis=dict(
                source=sha(Path(__file__)), parent=sha(folder / "manifest.json")
            ),
        ),
    )


def forecast(timings: dict[Any, Any]) -> Graph:
    summary = {}
    for (ds, label), receipts in timings.items():
        if label == "seconds":
            summary.setdefault(ds, {})["scoring_s"] = receipts
            continue
        samples = []
        for r in receipts:
            stats = r["stats"]
            steps = sum(s["epochs"] * s["edges"] * s["models"] for s in stats)
            variable = sum(s["seconds"] - s["init_s"] for s in stats)
            samples.append(
                dict(
                    wall_s=r["seconds"],
                    steps=steps,
                    rate=steps / r["seconds"],
                    variable_s=variable,
                    wait_s=sum(s["host_wait_s"] for s in stats),
                    cuda_s=sum(s["cuda_s"] for s in stats),
                    peak_workspace=max(s["workspace"] for s in stats),
                    longest_launch=max(s["max_launch_s"] for s in stats),
                )
            )
        summary.setdefault(ds, {})[label] = samples
    for ds in SETS:
        # Two blocks per batch. Replay fixed setup once and scale epoch-dependent work by 400/20.
        summary[ds]["hours"] = [
            8
            * (
                summary[ds]["scoring_s"]
                + sum(
                    row["wall_s"] + 19 * row["variable_s"]
                    for row in [
                        summary[ds][label][trial] for label in ("00_base", "00_growth")
                    ]
                )
            )
            / 3600
            for trial in range(2)
        ]
    return dict(
        measurements=summary,
        hours=[sum(summary[ds]["hours"][i] for ds in SETS) for i in range(2)],
        limitations="Excludes input preparation, independent audit, pauses and failures. Two timing runs, not a confidence interval.",
    )


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("run")
    parser.add_argument("result")
    parser.add_argument("pin")
    args = parser.parse_args()
    require(args.run.isidentifier() and args.result.isidentifier(), "invalid run id")
    analyze(OUT / args.run, OUT / args.result, args.pin)
