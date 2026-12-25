"""Score immutable Dev blocks and compute registered paired cluster intervals."""

from __future__ import annotations
import csv
import itertools
import json
import subprocess
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from typing import Any
import sedqr as s
import numpy as np
from verify_b1 import oracle

REPORT = s.ROOT / "reports/sedqr_dev128_20261225_v1"
SCORES = s.OUT.parent / (s.OUT.name + "_scores")
GROUPS = ("0-2", "3-5", "6+", "all", "1", "2")
CELLS = list(dict.fromkeys(k[:3] for k in s.KEYS))
NBOOT = 19999


def subset(d: np.ndarray, group: str) -> np.ndarray:
    return {
        "0-2": d <= 2,
        "3-5": (d >= 3) & (d <= 5),
        "6+": d >= 6,
        "all": d >= 0,
        "1": d == 1,
        "2": d == 2,
    }[group]


def check_qr(
    d: np.ndarray, cal: np.ndarray, mask: np.ndarray, pred: np.ndarray
) -> None:
    # Verify first-order optimality independently on each held-out fold.
    import hashlib

    x = np.log1p(d)
    b = np.digitize(d, [3, 6])
    X = np.stack(
        (
            np.ones_like(x),
            x,
            np.maximum(x - np.log(4), 0),
            np.maximum(x - np.log(7), 0),
            b == 1,
            b == 2,
        ),
        axis=1,
    )
    f = np.zeros(len(d), int)
    for g in range(3):
        indices = sorted(
            np.flatnonzero(b == g),
            key=lambda i: hashlib.sha256(f"B22-qr-{i}".encode()).digest(),
        )
        for k, i in enumerate(indices):
            f[i] = k % 5
    for fold in range(5):
        keep = (f != fold) & mask.any(0)
        A = X[keep]
        y = np.log(cal[:, keep] + 1e-6)
        w = mask[:, keep]
        beta = np.zeros(6)
        beta[0] = np.quantile(y[w], 0.95)
        reg = np.diag([0.0] + [0.001] * 5)

        def objective(v: np.ndarray) -> float:
            r = (y - A @ v)[w]
            return float(
                (np.logaddexp(0.95 * r / 0.01, -0.05 * r / 0.01) * 0.01).mean()
                + v @ reg @ v / 2
            )

        for _ in range(100):
            z = (y - A @ beta) / 0.01
            p = 1 / (1 + np.exp(np.clip(z, -700, 700)))
            grad = A.T @ ((p - 0.95) * w).sum(0) / w.sum() + reg @ beta
            if np.linalg.norm(grad, np.inf) < 1e-8:
                break
            H = (A.T * ((p * (1 - p) * w).sum(0) / (0.01 * w.sum()))) @ A + reg
            step = np.linalg.solve(H, grad)
            rate = 1.0
            while (
                objective(beta - rate * step)
                > objective(beta) - 1e-4 * rate * grad @ step
            ):
                rate /= 2
                s.check(rate > 1e-12, "independent solver")
            beta -= rate * step
        else:
            raise ValueError("independent QR convergence")
        np.testing.assert_allclose(
            np.exp(X[f == fold] @ beta) - 1e-6, pred[f == fold], rtol=0, atol=1e-7
        )


def process(task: tuple[s.Key, s.Row, str]) -> list[s.Row]:
    key, specs, digest = task
    path = s.OUT / (s.name(key) + ".npz")
    s.check(s.sha256_file(path) == digest, "checkpoint hash")
    graphs, meta = s.plan(specs, key)
    base = graphs[0][0]
    with np.load(path, allow_pickle=False) as z:
        s.check(json.loads(str(z["meta"])) == meta and len(z.files) == 23, "inventory")
        raw = {k: z[k] for k in z.files if k != "meta"}
    s.c.unique_weights(raw)
    values = s.score(raw, meta, base)
    d = values["d"]
    b = np.digitize(d, [3, 6])
    masks = np.asarray(meta["masks"])
    tiers = np.asarray(meta["tiers"])
    # Reconstruct all untouched endpoints from the symmetric edge difference.
    for i, group in enumerate(graphs):
        changed = set(group[1]["triples"]) ^ set(group[2]["triples"])
        touched = {e for h, _, t in changed for e in (h, t)}
        s.check(
            all(
                (e in touched) == (v != 0)
                for e, v in zip(base["entities"], masks[i], strict=True)
            ),
            "touch mask",
        )
        s.check((masks[i] == 1).sum() == round(0.1 * len(d)), "target count")
    check_qr(d, values["cal"], np.ones_like(values["cal"], bool), values["q0"])
    check_qr(d, values["rew"], masks[:6] == 0, values["qu"])
    for arm in ("growth", "swap", "rw"):
        delta = values[arm + "_delta"]
        ref = oracle(delta, values["cal"], b)
        np.testing.assert_allclose(
            ref[:, 2], values[arm + "_scores"][:, 0], atol=1e-12, rtol=0
        )
        np.testing.assert_array_equal(
            values[arm + "_flags"],
            np.column_stack(
                (
                    ref[:, 2] >= 2,
                    ref[:, 4] == 1,
                    delta > values["q0"],
                    (delta > values["q0"]) & (delta > values["qu"]),
                )
            ),
        )
        np.testing.assert_array_equal(
            values[arm + "_scores"][:, 3] > 1, values[arm + "_flags"][:, 3]
        )
    with (SCORES / path.name).open("xb") as fp:
        np.savez(fp, **values, masks=masks, tiers=tiers)
    rows = []
    sid, fam, rep, k = key
    for group in GROUPS:
        g = subset(d, group)
        for arm in ("rw", "swap", "growth"):
            if arm == "rw":
                targets, untouched = masks[6] == 1, masks[6] == 0
            elif arm == "swap":
                targets, untouched = (
                    tiers == "direct_target",
                    ~np.isin(tiers, ["direct_target", "direct_head"]),
                )
            else:
                targets, untouched = np.zeros_like(g), g
            t, u = g & targets, g & untouched
            for method in range(4):
                flags = values[arm + "_flags"][:, method]
                sc = values[arm + "_scores"][:, method]
                auc = s.a.compute_auroc(sc[t], sc[u]) if t.any() and u.any() else None
                rows.append(
                    dict(
                        snapshot=sid,
                        family=fam,
                        replica=rep,
                        block=k,
                        arm=arm,
                        group=group,
                        method=f"M{method}",
                        tp=int(flags[t].sum()),
                        targets=int(t.sum()),
                        fp=int(flags[u].sum()),
                        untouched=int(u.sum()),
                        auc=auc,
                    )
                )
    return rows


def estimate(
    hits: np.ndarray, n: np.ndarray, draws: np.ndarray
) -> tuple[list[s.Row], np.ndarray]:
    """Equal weight among defined blocks per cell and equal weight between cells."""
    rates = np.divide(hits, n, out=np.full(n.shape, np.nan), where=n > 0)
    out = []
    samples = []
    means = []
    for i, (x, den, idx) in enumerate(zip(rates, n, draws, strict=True)):
        valid = x[np.isfinite(x)]
        m = float(valid.mean()) if len(valid) else None
        means.append(m)
        boot = x[idx]
        count = np.isfinite(boot).sum(1)
        vals = np.divide(
            np.nansum(boot, axis=1),
            count,
            out=np.full(len(idx), np.nan),
            where=count > 0,
        )
        samples.append(vals)
        lo = hi = None
        method = "unavailable"
        if len(valid) > 1 and valid.std(ddof=1) > 1e-12:
            if den.min() == den.max() and den.min() > 0:
                _, lo, hi = s.b1.interval(valid.tolist(), int(den[0]))
                method = "Wilson-KG"
            else:
                lo, hi = np.nanquantile(vals, [0.025, 0.975])
                method = "block-bootstrap"
        out.append(
            dict(
                rate=m,
                lo=lo,
                hi=hi,
                ci=method,
                blocks=len(valid),
                hits=int(hits[i].sum()),
                n=int(den.sum()),
                undefined_draws=int((count == 0).sum()),
            )
        )
    pooled = np.mean(samples, axis=0)
    lo = hi = point = None
    if None not in means:
        point = float(np.mean(means))
        if np.nanstd(pooled) > 1e-12:
            lo, hi = np.nanquantile(pooled, [0.025, 0.975])
    out.append(
        dict(
            rate=point,
            lo=lo,
            hi=hi,
            ci="stratified-block-bootstrap" if lo is not None else "unavailable",
            blocks=int((n > 0).sum()),
            hits=int(hits.sum()),
            n=int(n.sum()),
            undefined_draws=int(np.isnan(pooled).sum()),
        )
    )
    return out, pooled


def conservative_interval(
    rate: float | None, sizes: list[int]
) -> tuple[float | None, float | None]:
    """Supplement for constant observed rates only. Never used for pilot decisions."""
    if rate is None or min(sizes) == 0:
        return None, None
    # Each available block has weight 1 / (#strata * n_stratum).
    sum_sq = sum(1 / n for n in sizes) / len(sizes) ** 2
    h = float(np.sqrt(0.5 * np.log(40) * sum_sq))
    return max(0.0, rate - h), min(1.0, rate + h)


def tables(rows: list[s.Row]) -> tuple[list[s.Row], list[s.Row]]:
    rng = np.random.default_rng(25012026)
    draws = rng.integers(0, 16, (len(CELLS), NBOOT, 16))
    summary = []
    diffs = []
    for arm, group in itertools.product(("rw", "swap", "growth"), GROUPS):
        combined = {}
        for j in range(4):
            method = f"M{j}"
            data = [
                r
                for r in rows
                if (r["arm"], r["group"], r["method"]) == (arm, group, method)
            ]
            s.check(
                [(r["snapshot"], r["family"], r["replica"], r["block"]) for r in data]
                == s.KEYS,
                "block order",
            )
            estimates = [
                dict(
                    snapshot=sid,
                    family=fam,
                    replica=rep,
                    arm=arm,
                    group=group,
                    method=method,
                )
                for sid, fam, rep in CELLS + [("pooled", "all", "all")]
            ]
            for metric, hit, den in (
                ("tpr", "tp", "targets"),
                ("fpr", "fp", "untouched"),
            ):
                if arm == "growth" and metric == "tpr":
                    continue
                h, n = [
                    np.array([r[field] for r in data]).reshape(-1, 16)
                    for field in (hit, den)
                ]
                vals, pooled = estimate(h, n, draws)
                combined[j, metric] = (vals[-1]["rate"], pooled)
                for i, (r, v) in enumerate(zip(estimates, vals, strict=True)):
                    sizes = (
                        [v["blocks"]]
                        if i < len(CELLS)
                        else [t["blocks"] for t in vals[:-1]]
                    )
                    v["supplement_lo"], v["supplement_hi"] = (
                        conservative_interval(v["rate"], sizes)
                        if v["lo"] is None
                        else (None, None)
                    )
                    r.update({metric + "_" + k: x for k, x in v.items()})
            summary.extend(estimates)
        for metric in ("tpr", "fpr"):
            if (3, metric) not in combined:
                continue
            for ref in (0, 1, 2):
                x, u = combined[3, metric]
                y, v = combined[ref, metric]
                if x is None or y is None:
                    continue
                diff = u - v
                lo, hi = (
                    np.nanquantile(diff, [0.025, 0.975])
                    if np.nanstd(diff) > 1e-12
                    else (None, None)
                )
                diffs.append(
                    dict(
                        arm=arm,
                        group=group,
                        metric=metric,
                        comparison=f"M3-M{ref}",
                        difference=x - y,
                        lo=lo,
                        hi=hi,
                    )
                )
    return summary, diffs


def write_csv(path: Path, rows: list[dict[str, Any]]) -> None:
    with path.open("x", encoding="utf8", newline="") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)


def main() -> None:
    manifest = s.OUT / "manifest.json"
    header = json.loads(manifest.read_bytes())
    specs, binding = s.setup()
    s.check(
        header["access"]["state"] == "dev"
        and header["inputs"] == binding
        and header["trains"] == 8448,
        "source",
    )
    hashes = header["artifacts"]["hashes"]
    for f, h in hashes.items():
        if f.endswith(".json"):
            s.check(s.sha256_file(s.OUT / f) == h, "receipt")
    SCORES.mkdir(exist_ok=False)
    jobs = [(k, specs, hashes[s.name(k) + ".npz"]) for k in s.KEYS]
    rows = []
    with ProcessPoolExecutor(max_workers=5) as pool:
        for i, items in enumerate(pool.map(process, jobs), 1):
            rows.extend(items)
            if i % 16 == 0:
                print(i, flush=True)
    summary, diffs = tables(rows)
    REPORT.mkdir(exist_ok=False)
    write_csv(REPORT / "blocks.csv", rows)
    write_csv(REPORT / "estimates.csv", summary)
    write_csv(REPORT / "paired.csv", diffs)
    inputs = dict(
        binding,
        parent=s.sha256_file(manifest),
        analysis=s.sha256_file(Path(__file__)),
        oracle=s.sha256_file(s.MEAS / "verify_b1.py"),
    )
    inputs["config_hash"] = s.sha256_json(inputs)
    git = dict(
        commit=subprocess.check_output(
            ["git.exe", "rev-parse", "HEAD"], text=True
        ).strip(),
        dirty_state=bool(
            subprocess.check_output(["git.exe", "status", "--porcelain"]).strip()
        ),
    )
    report = dict(
        header,
        git=git,
        experiment_id=SCORES.name,
        inputs=inputs,
        access=dict(
            state="dev", timestamp=s.a.utc_now_iso(), actor_or_runner="summarize.py"
        ),
        artifacts=dict(
            hashes={
                p.relative_to(s.ROOT).as_posix(): s.sha256_file(p)
                for p in [*REPORT.glob("*.csv"), *SCORES.glob("*.npz")]
            }
        ),
    )
    report.pop("trains")
    report.pop("completed")
    report["hardware"] = dict(header["hardware"], workers=5)
    s.save(REPORT / "manifest.json", report)


if __name__ == "__main__":
    main()
