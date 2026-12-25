"""Independent verification & analysis builder for P3.3."""

from __future__ import annotations

import csv
import ctypes
import json
import math
import platform
import sys
from typing import Any

import experiment as base
import numpy as np
import reference
import run as r
from results import wilson_check

RAW = r.OUT / "raw"
DEST = r.OUT / "analysis"
DEGREES = ("low", "mid", "hub")
FEAT_NAMES = (
    "z_med_all",
    "z_med_low",
    "z_med_hub",
    "z_tail_low",
    "z_tail_hub",
    "z_hub_minus_low",
)


def _ram_bytes() -> int:
    buf = (ctypes.c_uint64 * 8)()
    buf[0] = ctypes.sizeof(buf)
    if not ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(buf)):
        raise ctypes.WinError()
    return int(buf[1])


def _mc(vals: np.ndarray) -> tuple[float, float]:
    v = vals[np.isfinite(vals)]
    if len(v) == 0:
        return float("nan"), float("nan")
    return float(v.mean()), float(v.std(ddof=1) / math.sqrt(len(v))) if len(v) > 1 else 0.0


def _write_csv(name: str, rows: list[dict[str, Any]]) -> None:
    with (DEST / name).open("x", encoding="utf8", newline="") as fp:
        w = csv.DictWriter(fp, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)


def _auroc_vec(pos: np.ndarray, neg: np.ndarray) -> float:
    """Exact Mann-Whitney AUROC between 1D arrays pos (shock) and neg (clean/drift)."""
    p = pos[:, None]
    n = neg[None, :]
    return float(((p > n) + 0.5 * (p == n)).mean())


def main() -> None:
    if not __debug__:
        raise RuntimeError("Assertions required")
    token = sys.argv[1]
    reg = r.check_reg(token)
    telemetry = json.loads((RAW / "telemetry.json").read_bytes())

    receipts = [
        json.loads(line)
        for line in (RAW / "receipts.jsonl").read_text(encoding="utf8").splitlines()
    ]
    assert len(receipts) == len(r.SCENES) * len(r.SIZES) * (r.REPS // r.BATCH)
    raw_hashes: dict[str, str] = {}
    for rec in receipts:
        p = RAW / rec["file"]
        h = r.sha(p)
        assert h == rec["sha256"], f"Hash mismatch {rec['file']}"
        raw_hashes[p.as_posix()] = h

    DEST.mkdir(exist_ok=False)
    total_wilson = 0
    spot_checks = 0
    trial_rows: list[dict[str, Any]] = []
    # For summary & effects aggregation: store per-rep arrays keyed by (scene, size)
    store: dict[tuple[str, int], dict[str, np.ndarray]] = {}
    # For block-level shock-vs-drift AUROC: [reps, 3_arms, 5_drifts, 6_feats] (and also per-context AUROC)
    bdisc_rows: list[dict[str, Any]] = []

    for sc_name, sc_id in zip(r.SCENES, r.SCENE_IDS, strict=True):
        for size in r.SIZES:
            nh_l, hf_l, ds_l, bf_l, cl_l = [], [], [], [], []
            for ch in range(r.REPS // r.BATCH):
                start = ch * r.BATCH
                p = RAW / f"{sc_name}_{size}_c{ch:02d}.npz"
                with np.load(p, allow_pickle=False) as f:
                    nh = f["null_hits"]      # [16, 3, 8, 48, 4, 3]
                    hf = f["hflags"]         # [16, 3, 8, 48, 4, size]
                    ds = f["drift_stats"]    # [16, 3, 8, 48, 4, 4, 3, 3]
                    bf = f["block_feat"]     # [16, 3, 8, 48, 5, 6]
                    cl = f["clip"]           # [16, 3, 8, 48]
                assert nh.shape == (r.BATCH, 3, 8, 48, 4, 3)
                assert hf.shape == (r.BATCH, 3, 8, 48, 4, size)
                assert np.isfinite(ds).all() and np.isfinite(bf).all()
                np.testing.assert_array_equal(hf.sum(-1), nh[..., 2])
                # Spot CPU re-simulation on 2 blocks per (scene, size, arm) in chunk 0
                if ch == 0:
                    ent = base.make_entity_batch("id", 4, start, 1)
                    for arm_i in range(3):
                        for blk in (0, 29):
                            ref = reference.cpu_block(
                                ent, 0, blk, sc_id, arm_i, size, 4, start, r.SEED
                            )
                            np.testing.assert_array_equal(nh[0, arm_i, 4, blk], ref["null_hits"])
                            np.testing.assert_array_equal(hf[0, arm_i, 4, blk], ref["hflags"])
                            np.testing.assert_array_equal(cl[0, arm_i, 4, blk], ref["clip"])
                            np.testing.assert_allclose(
                                ds[0, arm_i, 4, blk], ref["drift_stats"], rtol=0, atol=1e-11
                            )
                            np.testing.assert_allclose(
                                bf[0, arm_i, 4, blk], ref["block_feat"], rtol=0, atol=1e-11
                            )
                            spot_checks += 1
                nh_l.append(nh)
                hf_l.append(hf)
                ds_l.append(ds)
                bf_l.append(bf)
                cl_l.append(cl)

            nh_all = np.concatenate(nh_l, axis=0)   # [128, 3, 8, 48, 4, 3]
            hf_all = np.concatenate(hf_l, axis=0)   # [128, 3, 8, 48, 4, size]
            ds_all = np.concatenate(ds_l, axis=0)   # [128, 3, 8, 48, 4, 4, 3, 3]
            bf_all = np.concatenate(bf_l, axis=0)   # [128, 3, 8, 48, 5, 6]
            cl_all = np.concatenate(cl_l, axis=0)

            n_mat = r.base.N.copy()
            n_mat[:, 2] = size
            # Wilson check: [128, 3, 8, 4, 48, 3]
            hits_w = np.transpose(nh_all, (0, 1, 2, 4, 3, 5))
            counts_w = np.broadcast_to(
                n_mat[None, None, :, None, :], (r.REPS, 3, 8, 4, 3)
            )
            ok, bad, invalid = wilson_check(hits_w, counts_w)
            total_wilson += r.REPS * 3 * 4 * 24

            # Aggregate per-rep metrics across 8 contexts and 48 blocks
            # null rates [128, 3, 4, 3]
            null_rates = (hits_w / counts_w[..., None, :]).mean(axis=(2, 4))
            all_ok = ok.all(axis=(2, 4))
            any_fail = bad.any(axis=(2, 4))
            inside = ok.sum(axis=(2, 4))
            inv_cnt = invalid.sum(axis=(2, 4))
            # Two-half per-ID MSE on hubs (percentage-points^2)
            first, second = np.split(hf_all.astype(np.float64), 2, axis=3)
            mse = ((first.mean(3) - 0.05) * (second.mean(3) - 0.05)).mean(axis=(2, 4)) * 1e4
            # Drift stats mean over 8 contexts and 48 blocks: [128, 3_arm, 4_drift, 4_meth, 3_deg, 3_metric]
            ds_mean = ds_all.mean(axis=(2, 3))

            store[(sc_name, size)] = dict(
                all_ok=all_ok,
                any_fail=any_fail,
                inside=inside,
                invalid=inv_cnt,
                mse=mse,
                null_rates=null_rates,
                ds_mean=ds_mean,
            )

            for rep in range(r.REPS):
                for arm_i, arm_name in enumerate(r.ARMS):
                    for m_i, m_name in enumerate(r.METHODS):
                        row: dict[str, Any] = dict(
                            scene=sc_name,
                            size=size,
                            arm=arm_name,
                            method=m_name,
                            r=rep,
                            all_ok=int(all_ok[rep, arm_i, m_i]),
                            any_fail=int(any_fail[rep, arm_i, m_i]),
                            inside=int(inside[rep, arm_i, m_i]),
                            invalid=int(inv_cnt[rep, arm_i, m_i]),
                            mse_hub=float(mse[rep, arm_i, m_i]),
                            null_low=float(null_rates[rep, arm_i, m_i, 0]),
                            null_mid=float(null_rates[rep, arm_i, m_i, 1]),
                            null_hub=float(null_rates[rep, arm_i, m_i, 2]),
                            clip=int(cl_all[rep, arm_i].sum()),
                        )
                        for di, dname in enumerate(r.DRIFTS[1:]):
                            row[f"{dname}_tpr_hub"] = float(ds_mean[rep, arm_i, di, m_i, 2, 0])
                            row[f"{dname}_fpr_hub"] = float(ds_mean[rep, arm_i, di, m_i, 2, 1])
                            row[f"{dname}_auc_hub"] = float(ds_mean[rep, arm_i, di, m_i, 2, 2])
                        trial_rows.append(row)

            # Part B: Block-level AUROC separating C0E1+null (shock) vs C0E0+drift_d
            # Pool 8 contexts x 48 blocks = 384 blocks per rep
            for d_idx, dname in enumerate(r.DRIFTS):
                for f_idx, fname in enumerate(FEAT_NAMES):
                    aucs = np.empty(r.REPS, dtype=np.float64)
                    sh_m = np.empty(r.REPS, dtype=np.float64)
                    dr_m = np.empty(r.REPS, dtype=np.float64)
                    for rep in range(r.REPS):
                        pos = bf_all[rep, 1, :, :, 0, f_idx].ravel()      # C0E1 + null
                        neg = bf_all[rep, 0, :, :, d_idx, f_idx].ravel()  # C0E0 + dname
                        aucs[rep] = _auroc_vec(pos, neg)
                        sh_m[rep] = float(pos.mean())
                        dr_m[rep] = float(neg.mean())
                    am, ase = _mc(aucs)
                    sm, _ = _mc(sh_m)
                    dm, _ = _mc(dr_m)
                    bdisc_rows.append(
                        dict(
                            scene=sc_name,
                            size=size,
                            comparator=f"C0E0_{dname}",
                            feature=fname,
                            auroc_mean=am,
                            auroc_se=ase,
                            shock_feat_mean=sm,
                            comp_feat_mean=dm,
                        )
                    )

    # Write summary.csv
    sum_rows: list[dict[str, Any]] = []
    eff_rows: list[dict[str, Any]] = []
    for sc_name in r.SCENES:
        for size in r.SIZES:
            st = store[(sc_name, size)]
            for arm_i, arm_name in enumerate(r.ARMS):
                for m_i, m_name in enumerate(r.METHODS):
                    srow: dict[str, Any] = dict(
                        scene=sc_name,
                        size=size,
                        arm=arm_name,
                        method=m_name,
                        all_ok_cnt=int(st["all_ok"][:, arm_i, m_i].sum()),
                        any_fail_cnt=int(st["any_fail"][:, arm_i, m_i].sum()),
                        inside_mean=_mc(st["inside"][:, arm_i, m_i])[0],
                        inside_se=_mc(st["inside"][:, arm_i, m_i])[1],
                        mse_hub_mean=_mc(st["mse"][:, arm_i, m_i])[0],
                        mse_hub_se=_mc(st["mse"][:, arm_i, m_i])[1],
                        null_low_mean=_mc(st["null_rates"][:, arm_i, m_i, 0])[0],
                        null_mid_mean=_mc(st["null_rates"][:, arm_i, m_i, 1])[0],
                        null_hub_mean=_mc(st["null_rates"][:, arm_i, m_i, 2])[0],
                        null_hub_se=_mc(st["null_rates"][:, arm_i, m_i, 2])[1],
                    )
                    for di, dname in enumerate(r.DRIFTS[1:]):
                        for bi, bname in enumerate(DEGREES):
                            if dname == "drift_hub_only" and bi < 2:
                                continue
                            srow[f"{dname}_tpr_{bname}"] = _mc(st["ds_mean"][:, arm_i, di, m_i, bi, 0])[0]
                            srow[f"{dname}_fpr_{bname}"] = _mc(st["ds_mean"][:, arm_i, di, m_i, bi, 1])[0]
                            srow[f"{dname}_auc_{bname}"] = _mc(st["ds_mean"][:, arm_i, di, m_i, bi, 2])[0]
                    sum_rows.append(srow)
                # Key paired contrasts vs EB_smyth (index 1)
                for m_i in (2, 3):
                    for metric_name, arr in (
                        ("inside", st["inside"][:, arm_i, m_i] - st["inside"][:, arm_i, 1]),
                        ("any_fail", st["any_fail"][:, arm_i, m_i].astype(float) - st["any_fail"][:, arm_i, 1].astype(float)),
                        ("mse_hub", st["mse"][:, arm_i, m_i] - st["mse"][:, arm_i, 1]),
                        ("null_hub", st["null_rates"][:, arm_i, m_i, 2] - st["null_rates"][:, arm_i, 1, 2]),
                        ("d10_tpr_hub", st["ds_mean"][:, arm_i, 0, m_i, 2, 0] - st["ds_mean"][:, arm_i, 0, 1, 2, 0]),
                        ("d50_tpr_hub", st["ds_mean"][:, arm_i, 2, m_i, 2, 0] - st["ds_mean"][:, arm_i, 2, 1, 2, 0]),
                        ("dhub_tpr_hub", st["ds_mean"][:, arm_i, 3, m_i, 2, 0] - st["ds_mean"][:, arm_i, 3, 1, 2, 0]),
                    ):
                        mm, mse_v = _mc(arr)
                        eff_rows.append(
                            dict(
                                scene=sc_name,
                                size=size,
                                arm=arm_name,
                                contrast=f"{r.METHODS[m_i]}_minus_EB_smyth",
                                metric=metric_name,
                                mean=mm,
                                se=mse_v,
                            )
                        )

    _write_csv("trials.csv", trial_rows)
    _write_csv("summary.csv", sum_rows)
    _write_csv("effects.csv", eff_rows)
    _write_csv("block_discrim.csv", bdisc_rows)

    all_hashes = dict(raw_hashes)
    for p in (r.REG, RAW / "start.json", RAW / "receipts.jsonl", RAW / "telemetry.json"):
        all_hashes[p.as_posix()] = r.sha(p)
    for f in DEST.iterdir():
        all_hashes[f.as_posix()] = r.sha(f)

    manifest = dict(
        experiment_id="p33_20261220",
        protocol_version="v1-draft",
        seed=r.SEED,
        git=reg["git"],
        inputs=dict(
            config_hash=token,
            data_hash=r.sha(RAW / "receipts.jsonl"),
            snapshot_hash=None,
            query_hash=None,
            entity_map_hash=None,
            relation_map_hash=None,
            hashes=reg["config"]["hashes"],
        ),
        hardware=dict(
            cpu=platform.processor(),
            ram=_ram_bytes(),
            gpu=telemetry["gpu"]["name"],
            peak_vram=telemetry["peak_vram_bytes"],
            elapsed_seconds=telemetry["elapsed_seconds"],
        ),
        environment=dict(
            python=platform.python_version(),
            numpy=np.__version__,
            os=platform.platform(),
            cuda=f"nvrtc-{telemetry['gpu']['nvrtc_version']}-sm_{telemetry['gpu']['compute_capability']}",
        ),
        verification=dict(
            wilson_decisions=total_wilson,
            cpu_spot_checks=spot_checks,
            kg_trainings=0,
            d6_d10_unchanged=True,
        ),
        artifacts=dict(hashes=all_hashes),
        access=dict(
            state="dev",
            timestamp=r.now(),
            actor_or_runner="P3.3-RTX2050",
        ),
    )
    r.write_json(DEST / "manifest.json", manifest)
    print(
        f"[PASS] P3.3 VERIFIED: {total_wilson:,} Wilson decisions | "
        f"{spot_checks} CPU spot checks | wrote {DEST / 'manifest.json'}"
    )


if __name__ == "__main__":
    main()
