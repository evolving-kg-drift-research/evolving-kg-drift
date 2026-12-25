"""Aggregate the complete HIER48 run. No refitting or selection."""

from __future__ import annotations

import csv
import json
import platform
from datetime import datetime, timezone
from typing import Any

import numpy as np
from study import CASES, JOBS, OUT, METHODS, N, FILES, D, old

PIN = "b47a8794279d03eeca902e3d69a91b89e709b5ae6f60d78caa46ba0d8dc45d3b"
DEST = OUT.with_name(OUT.name + "_analysis")
Row = dict[str, Any]


def check_inputs() -> tuple[Row, dict[str, str]]:
    reg = OUT / "registration.json"
    receipts = OUT / "receipts.txt"
    m = json.loads(reg.read_bytes())
    if old.digest(reg) != PIN or m["config"]["hashes"] != {
        str(p): old.digest(p) for p in FILES
    }:
        raise ValueError("source mismatch")
    rows = [x.split() for x in receipts.read_text().splitlines()]
    if [(int(s), int(r)) for s, r, _ in rows] != JOBS:
        raise ValueError("missing receipts")
    hs = {f"s{int(s):02}_r{int(r):02}.npz": h for s, r, h in rows}
    if len(hs) != 888 or len(set(hs.values())) != 888:
        raise ValueError("duplicate trials")
    hs.update({"registration.json": PIN, "receipts.txt": old.digest(receipts)})
    if hs != {p.name: old.digest(p) for p in OUT.iterdir()}:
        raise ValueError("hashes")
    return m, hs


def metric(v: np.ndarray) -> tuple[float, float]:
    return float(v.mean()), float(v.std(ddof=1) / np.sqrt(len(v)))


def calculate() -> dict[str, list[Row]]:
    tables: dict[str, list[Row]] = {
        k: [] for k in ("trials", "cases", "strata", "paired", "parameters")
    }
    for s, (ratio, rho, f, alpha, size) in enumerate(CASES):
        values = []
        pars = []
        for r in range(size):
            with np.load(OUT / f"s{s:02}_r{r:02}.npz", allow_pickle=False) as t:
                values.append(t["values"])
                pars.append(t["params"])
        a = np.array(values)
        p = np.array(pars)
        if (
            a.shape != (size, 8, 48, 3, 6, 3)
            or p.shape != (size, 8, 15)
            or not np.isfinite(a).all()
            or not np.isfinite(p).all()
        ):
            raise ValueError("archive schema")
        if not (
            (a[:, :, :, 0] >= 0)
            & (a[:, :, :, 0] <= a[:, :, :, 1])
            & (a[:, :, :, 1] <= 1)
        ).all():
            raise ValueError("rates")
        base = dict(
            case=s,
            branch="grid" if s < 48 else "profile" if s < 60 else "no_block",
            ratio=ratio,
            rho=rho,
            law=f,
            alpha=alpha,
            reps=size,
        )
        fields = (
            "A C T V0 V1 V2 Ahat Chat That V0hat V1hat V2hat q0 qpair qfull".split()
        )
        for g in range(8):
            tables["parameters"].append(
                dict(**base, g=g, **dict(zip(fields, p[:, g].mean(0))))
            )
        effects = {}
        for j, m in enumerate(METHODS):
            q = dict(**base, method=m)
            y = a[:, :, :, 0, j]
            shift = a[:, :, :, 1, j]
            ci = old.korn_graubard_wilson_ci(
                y.reshape(-1, 48, 3), np.tile(N, (size, 1))
            )
            ok, fail, hi, lo = [
                ci[k].reshape(size, 8, 3)
                for k in ["inside", "outside", "right", "left"]
            ]
            under = fail & (hi < 0.02)
            over = fail & (lo > 0.09)
            if not np.array_equal(under | over, fail):
                raise ValueError("outside classification")
            good = ok.sum((1, 2))
            bad = fail.sum((1, 2))
            low = under[:, :, 2]
            avg = y.mean(2)
            z = y - avg[:, :, None, :]
            z0, z2 = z[:, :, :, 0], z[:, :, :, 2]
            den = np.sqrt((z0 * z0).sum(2) * (z2 * z2).sum(2))
            corr = np.divide(
                (z0 * z2).sum(2), den, out=np.full_like(den, np.nan), where=den > 1e-15
            )
            metrics = dict(
                inside=good,
                uncertain=24 - good - bad,
                fail=bad,
                any_fail=(bad > 0) * 1.0,
                all_inside=(good == 24) * 1.0,
                hub_under=low.sum(1),
                two_hub_under=(low.sum(1) >= 2) * 1.0,
                exact_role=((bad == 2) & low[:, 0] & low[:, 5]) * 1.0,
                any_hub_under=low.any(1) * 1.0,
                hub_over=over[:, :, 2].sum(1),
                hub_null=avg[:, :, 2].mean(1),
                hub_shift=shift[:, :, :, 2].mean((1, 2)),
                low_null=avg[:, :, 0].mean(1),
                mid_null=avg[:, :, 1].mean(1),
                hub_block_sd=y[:, :, :, 2].std(2, ddof=1).mean(1),
                hub_uncertain=(~(ok | fail))[:, :, 2].sum(1),
            )
            effects[m] = metrics
            for r in range(size):
                tables["trials"].append(
                    dict(case=s, r=r, method=m, **{k: t[r] for k, t in metrics.items()})
                )
            row = q.copy()
            for k, t in metrics.items():
                row[k], row[k + "_se"] = metric(t)
            row.update(
                corr_valid=int(np.isfinite(corr).sum()), corr_mean=np.nanmean(corr)
            )
            tables["cases"].append(row)
            for g in range(8):
                for k in range(3):
                    tables["strata"].append(
                        dict(
                            **q,
                            g=g,
                            bucket=k,
                            null=avg[:, g, k].mean(),
                            shift=shift[:, g, :, k].mean(),
                            log_q=a[:, g, :, 2, j, k].mean(),
                            inside=int(ok[:, g, k].sum()),
                            under=int(under[:, g, k].sum()),
                            over=int(over[:, g, k].sum()),
                            block_sd=y[:, g, :, k].std(1, ddof=1).mean(),
                            width=np.nanmean(hi[:, g, k] - lo[:, g, k]),
                            valid=int(np.isfinite(hi[:, g, k]).sum()),
                        )
                    )
        for m, b in [
            ("Hfull", "Hpair"),
            ("Hpair", "H0"),
            ("Hfull", "H0"),
            ("Hfull", "EB_var"),
            ("EB_var", "EB"),
        ]:
            row = dict(**base, method=m, reference=b)
            for k, t in effects[m].items():
                row[k], row[k + "_se"] = metric(t - effects[b][k])
            tables["paired"].append(row)
    return tables


def main() -> None:
    meta, hs = check_inputs()
    tables = calculate()
    if any(old.digest(OUT / name) != v for name, v in hs.items()):
        raise ValueError("changed during analysis")
    DEST.mkdir(exist_ok=False)
    for name, rows in tables.items():
        with (DEST / (name + ".csv")).open("x", encoding="utf8", newline="") as f:
            w = csv.DictWriter(f, fieldnames=list(rows[0]))
            w.writeheader()
            w.writerows(rows)
    m = dict(
        experiment_id=OUT.name,
        protocol_version="v1-draft",
        seed=meta["config"]["seed"],
        git=dict(commit=meta["commit"], dirty_state=meta["dirty_state"]),
        inputs=dict(
            config_hash=PIN,
            data_hash=old.digest(OUT / "receipts.txt"),
            snapshot_hash=None,
            entity_map_hash=None,
            relation_map_hash=None,
            query_hash=None,
            simulation=True,
            hashes=meta["config"]["hashes"],
            analysis=old.digest(D / "analyze.py"),
        ),
        environment=dict(
            python=platform.python_version(),
            numpy=np.__version__,
            os=platform.platform(),
        ),
        hardware=dict(cpu=platform.processor(), ram=16890519552),
        artifacts=dict(
            hashes={str(OUT / name): v for name, v in hs.items()}
            | {str(p): old.digest(p) for p in DEST.iterdir()}
        ),
        access=dict(
            state="dev",
            timestamp=datetime.now(timezone.utc).isoformat(),
            actor_or_runner="HIER48",
        ),
    )
    with (DEST / "manifest.json").open("x", encoding="utf8") as f:
        json.dump(m, f, indent=2)
    print({k: len(v) for k, v in tables.items()})


if __name__ == "__main__":
    main()
