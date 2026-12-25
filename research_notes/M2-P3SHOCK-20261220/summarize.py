"""Read a complete registered P3 archive and summarize both branches."""

from __future__ import annotations

import csv
import json
import platform
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

import numpy as np
from p3sim import FILES, DIR, OUT, REPS, SEED, SHOCK, ID, N, JOBS, old

DEST = OUT.with_name(OUT.name + "_analysis")
PIN = "58eaa217c4929194cf65391b814eeb3f4e9e68f3075e416e9306ab2ccfb1b60b"
Row = dict[str, Any]
A = np.ndarray


def verify_inputs() -> tuple[Row, dict[str, str]]:
    path = OUT / "registration.json"
    meta = json.loads(path.read_bytes())
    reg = meta["config"]
    if old.digest(path) != PIN or reg["code"] != {str(p): old.digest(p) for p in FILES}:
        raise ValueError("pin mismatch")
    ref = OUT / "receipts.txt"
    rows = [line.split() for line in ref.read_text(encoding="utf8").splitlines()]
    if [(arm, int(i)) for arm, i, _ in rows] != JOBS:
        raise ValueError("jobs incomplete or out of order")
    hs = {str(OUT / f"{a}{int(i):03}.npz"): h for a, i, h in rows}
    if len(set(hs.values())) != len(JOBS):
        raise ValueError("duplicate archives")
    hs.update({str(path): PIN, str(ref): old.digest(ref)})
    if hs != {str(p): old.digest(p) for p in OUT.iterdir()}:
        raise ValueError("file hash mismatch")
    return meta, hs


def corr(x: A, y: A) -> A:
    a = x - x.mean(-1, keepdims=True)
    b = y - y.mean(-1, keepdims=True)
    denom = np.sqrt((a * a).sum(-1) * (b * b).sum(-1))
    return np.divide(
        (a * b).sum(-1), denom, out=np.full_like(denom, np.nan), where=denom > 1e-12
    )


def mean_se(x: A) -> tuple[float, float]:
    if not np.isfinite(x).all():
        raise ValueError("missing trial")
    return float(x.mean()), float(x.std(ddof=1) / np.sqrt(x.size))


def frac(x: A, y: A) -> A:
    return np.divide(x, y, out=np.full(y.shape, np.nan), where=y != 0)


def load_branch(kind: str) -> dict[str, A]:
    data: dict[str, list[A]] = {}
    for i in range(REPS[kind]):
        with np.load(OUT / f"{kind}{i:03}.npz", allow_pickle=False) as f:
            for name in f.files:
                data.setdefault(name, []).append(f[name])
    return {k: np.stack(v) for k, v in data.items()}


def evaluate(
    t: dict[str, list[Row]],
    data: dict[str, A],
    kind: str,
    method: str,
    index: int,
    arm: str,
) -> dict[str, A]:
    key = dict(branch=kind, method=method, arm=arm)
    n = REPS[kind]
    h = np.stack([data[method + str(g)][:, index] for g in range(8)], axis=1)
    if h.shape != (n, 8, 48, 3) or (h < 0).any() or (h > N[:, None, :]).any():
        raise ValueError("count range")
    x = h / N[:, None, :]
    ci = old.korn_graubard_wilson_ci(x.reshape(-1, 48, 3), np.tile(N, (n, 1)))
    ok, bad, lo, hi, valid = [
        ci[k].reshape(n, 8, 3) for k in ("inside", "outside", "left", "right", "valid")
    ]
    below = bad & (hi < 0.02)
    above = bad & (lo > 0.09)
    if not np.array_equal(below | above, bad):
        raise ValueError("interval status")
    sums = h.sum(2)
    p = x.mean(2)
    hub = sums[:, :, 2]
    flags = h[:, :, :, 2]
    blocks = (flags > 0).sum(2)
    top = np.argsort(-h[:, :, :, 0], axis=2, kind="stable")[:, :, :5]
    grabbed = np.take_along_axis(flags, top, axis=2).sum(2)
    concentration = frac(grabbed, hub)
    co = corr(h[:, :, :, 0], flags)
    fail = bad.sum((1, 2))
    inside = ok.sum((1, 2))
    under = below[:, :, 2].sum(1)
    gap = hub[:, 4] - hub[:, 5]
    first = hub[:, 0] <= 2
    high = hub[:, 4] >= 90
    second = hub[:, 5] <= 6
    both = below[:, 0, 2] & below[:, 5, 2]
    metrics = dict(
        inside=inside,
        uncertain=24 - inside - fail,
        fail=fail,
        any_fail=fail > 0,
        all_inside=inside == 24,
        hub_null=p[:, :, 2].mean(1),
        hub_under=under,
        hub_over=above[:, :, 2].sum(1),
        two_under=under >= 2,
        designated=both,
        exact_role=both & (fail == 2),
        gap_abs=np.abs(gap) >= 84,
        gap_signed=gap >= 84,
        low_A=first,
        high_A=high,
        low_B=second,
        triple=first & high & second,
        few_B=blocks[:, 5] <= 5,
        sparse_B=second & (blocks[:, 5] <= 5),
        top_share_A=(hub[:, 4] > 0) & (90 * grabbed[:, 4] >= 64 * hub[:, 4]),
        many_cluster_A=high & (90 * grabbed[:, 4] >= 64 * hub[:, 4]),
        valid_share_A=hub[:, 4] > 0,
        broad_gap_sparse=(np.abs(gap) >= 84) & (blocks[:, 5] <= 5),
        gap_points=gap / 1104,
        invalid=(~valid).sum((1, 2)),
    )
    clipped = sum(data["clipped" + str(g)][:, index] for g in range(8))
    metrics["clipped"] = clipped
    for g in range(8):
        for k in range(3):
            rates = p[:, g, k]
            t["cells"].append(
                dict(
                    **key,
                    g=g,
                    k=k,
                    N=N[g, k],
                    replicates=n,
                    inside=ok[:, g, k].sum(),
                    below=below[:, g, k].sum(),
                    above=above[:, g, k].sum(),
                    invalid=(~valid[:, g, k]).sum(),
                    mean=rates.mean(),
                    sd=rates.std(ddof=1),
                    q025=np.quantile(rates, 0.025),
                    q975=np.quantile(rates, 0.975),
                    block_sd=x[:, g, :, k].std(1, ddof=1).mean(),
                    nonzero=(h[:, g, :, k] > 0).sum(1).mean(),
                )
            )
        z = co[:, g]
        share = concentration[:, g]
        t["concentration"].append(
            dict(
                **key,
                g=g,
                valid_corr=np.isfinite(z).sum(),
                corr=np.nanmean(z),
                valid_share=np.isfinite(share).sum(),
                share=np.nanmean(share),
                fraction_at_role=np.nanmean(
                    np.where(np.isfinite(share), share >= 64 / 90, np.nan)
                ),
                blocks_mean=blocks[:, g].mean(),
                blocks_q025=np.quantile(blocks[:, g], 0.025),
                blocks_q975=np.quantile(blocks[:, g], 0.975),
            )
        )
        if kind == "shock":
            events = data["events" + str(g)][:, index]
            for c in [False, True]:
                for e in [False, True]:
                    take = (events[:, :, :6].any(2) == c) & (events[:, :, 6] == e)
                    t["shocks"].append(
                        dict(
                            **key,
                            g=g,
                            cal=int(c),
                            eval=int(e),
                            blocks=take.sum(),
                            high_hits=flags[:, g][take].sum(),
                            high_ids=take.sum() * N[g, 2],
                            low_hits=h[:, g, :, 0][take].sum(),
                            low_ids=take.sum() * N[g, 0],
                        )
                    )
        if method == "qr":
            fl = data["hub_flags" + str(g)][:, index]
            u = data["hub_u" + str(g)][:, index]
            if not np.array_equal(fl.sum(2), flags[:, g]):
                raise ValueError("ID mismatch")
            per_id = fl.sum(1)
            split = corr(fl[:, :24].sum(1), fl[:, 24:].sum(1))
            id_share = frac(per_id.max(1), hub[:, g])
            top_u = u.mean(1).max(1)
            qerr = data["q_error" + str(g)][:, index]
            t["ids"].append(
                dict(
                    **key,
                    g=g,
                    n=N[g, 2],
                    reps=n,
                    flagged=(per_id > 0).sum(1).mean(),
                    fraction_flagged=(per_id > 0).mean(),
                    max_hits=per_id.max(1).mean(),
                    max_share=np.nanmean(id_share),
                    valid_share=np.isfinite(id_share).sum(),
                    split=np.nanmean(split),
                    valid_split=np.isfinite(split).sum(),
                    peak_u_corr=float(corr(top_u, p[:, g, 2])),
                    q_error=qerr.mean(),
                    q_error_sd=qerr.mean(1).std(ddof=1),
                    peak_u=top_u.mean(),
                )
            )
    for r in range(n):
        t["trials"].append(
            dict(**key, r=r, **{k: float(v[r]) for k, v in metrics.items()})
        )
    row = key.copy()
    row["reps"] = n
    for k, v in metrics.items():
        row[k], row[k + "_se"] = mean_se(v)
    t["summary"].append(row)
    for j, part in enumerate([slice(0, n // 2), slice(n // 2, n)]):
        t["halves"].append(
            dict(
                **key,
                half=j,
                n=n // 2,
                **{k: v[part].mean() for k, v in metrics.items()},
            )
        )
    return metrics


def main() -> None:
    meta, hashes = verify_inputs()
    t: dict[str, list[Row]] = {
        k: []
        for k in (
            "trials",
            "summary",
            "paired",
            "cells",
            "concentration",
            "shocks",
            "ids",
            "halves",
        )
    }
    for kind, arms, methods in [
        ("shock", SHOCK, ["eb"]),
        ("id", ID, ["qr", "reference", "eb"]),
    ]:
        data = load_branch(kind)
        for m in methods:
            results = {
                arm: evaluate(t, data, kind, m, j, arm) for j, arm in enumerate(arms)
            }
            pairs = [(arm, arms[0]) for arm in arms[1:]]
            pairs += (
                [("cluster", "pulse"), ("strong_pulse", "strong"), ("hub", "pulse")]
                if kind == "shock"
                else [(a, "fixed") for a in ["shuffle", "weak", "none"]]
            )
            for arm, ref in pairs:
                row = dict(branch=kind, method=m, arm=arm, ref=ref, n=REPS[kind])
                for k, v in results[arm].items():
                    row[k], row[k + "_se"] = mean_se(v.astype(float) - results[ref][k])
                t["paired"].append(row)
    if any(old.digest(Path(k)) != v for k, v in hashes.items()):
        raise ValueError("archive changed")
    DEST.mkdir(exist_ok=False)
    for name, rows in t.items():
        with (DEST / (name + ".csv")).open("x", encoding="utf8", newline="") as f:
            w = csv.DictWriter(f, fieldnames=list(rows[0]))
            w.writeheader()
            w.writerows(rows)
    manifest = dict(
        experiment_id=OUT.name,
        protocol_version="v1-draft",
        seed=SEED,
        git=dict(commit=meta["commit"], dirty_state=meta["dirty_state"]),
        inputs=dict(
            data_hash=old.digest(OUT / "receipts.txt"),
            snapshot_hash=None,
            query_hash=None,
            entity_map_hash=None,
            relation_map_hash=None,
            config_hash=PIN,
            synthetic=True,
            hashes=meta["config"]["code"]
            | {str(DIR / "summarize.py"): old.digest(DIR / "summarize.py")},
        ),
        environment=dict(
            python=platform.python_version(),
            numpy=np.__version__,
            os=platform.platform(),
        ),
        hardware=dict(cpu=platform.processor(), ram=16890519552),
        artifacts=dict(hashes=hashes | {str(p): old.digest(p) for p in DEST.iterdir()}),
        access=dict(
            state="dev",
            timestamp=datetime.now(timezone.utc).isoformat(),
            actor_or_runner="P3sim",
        ),
    )
    with (DEST / "manifest.json").open("x", encoding="utf8") as f:
        json.dump(manifest, f, indent=2)
    print({k: len(v) for k, v in t.items()})


if __name__ == "__main__":
    main()
