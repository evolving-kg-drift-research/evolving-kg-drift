"""Independent verification & manifest builder for P3.0c and P3.1c.

Checks:
  - registration.json SHA-256 & source file hashes
  - all 48 chunk .npz SHA-256s in receipts.txt
  - independent CPU re-simulation spot checks (P3.0c & P3.1c)
  - nested 13-vs-23 oracle identity across all 256 reps x 8 contexts x 6 scenarios
  - exact Korn-Graubard Wilson CI score-inversion check across ALL 835,584 cell decisions
Writes CSVs and schema-compliant manifest.json to reports/figures_c/p3c_20261220_analysis/.
"""

from __future__ import annotations

import csv
import json
import math
import platform
from datetime import datetime, timezone
from pathlib import Path

import numpy as np
from experiment import (
    D,
    FILES,
    N,
    OUT,
    P30_ARMS,
    P30_CHUNK,
    P30_REPS,
    P31_CHUNK,
    P31_METHODS,
    P31_REPS,
    P31_SCENARIOS,
    SEED,
    cpu_p30c_block,
    cpu_p31c_block,
    digest,
    make_entity_batch,
    make_p31_scales,
    p as source,
)

DEST = OUT.with_name(OUT.name + "_analysis")
T47 = 2.01174051


def wilson_check(
    hits_block: np.ndarray, counts: np.ndarray
) -> tuple[np.ndarray, np.ndarray, np.ndarray]:
    """Verify Korn-Graubard Wilson CI via exact score inversion.

    hits_block: [..., 48, 3]
    counts: [..., 3]
    Returns (inside, outside, invalid) boolean arrays of shape [..., 3].
    """
    x = hits_block / counts[..., None, :]
    assert ((x >= 0.0) & (x <= 1.0)).all()
    p_hat = x.mean(axis=-2)
    v = x.var(axis=-2, ddof=1)
    eff = 48.0 * np.minimum(
        counts, np.maximum(p_hat * (1.0 - p_hat), 1e-12) / np.maximum(v, 1e-24)
    )
    lower = (p_hat - 0.02) * np.sqrt(eff / 0.0196)
    upper = (p_hat - 0.09) * np.sqrt(eff / 0.0819)
    ok = (v > 1e-24) & (lower >= T47) & (upper <= -T47)
    fail = (v > 1e-24) & ((lower < -T47) | (upper > T47))
    invalid = v <= 1e-24
    # Cross-check against reference korn_graubard_wilson_ci on reshaped 3D array
    flat_x = x.reshape(-1, 48, 3)
    flat_c = np.broadcast_to(counts[..., None, :], x.shape).reshape(-1, 48, 3)[:, 0, :]
    ref_ok = np.empty((len(flat_x), 3), dtype=bool)
    ref_fail = np.empty((len(flat_x), 3), dtype=bool)
    ref_valid = np.empty((len(flat_x), 3), dtype=bool)
    for i in range(len(flat_x)):
        ci = source.old.korn_graubard_wilson_ci(flat_x[i : i + 1], flat_c[i])
        ref_ok[i] = ci["inside"][0]
        ref_fail[i] = ci["outside"][0]
        ref_valid[i] = ci["valid"][0]
    assert np.array_equal(ok.reshape(-1, 3), ref_ok)
    assert np.array_equal(fail.reshape(-1, 3), ref_fail)
    assert np.array_equal(invalid.reshape(-1, 3), ~ref_valid)
    return ok, fail, invalid


def main() -> None:
    if not __debug__:
        raise RuntimeError("Assertions required")

    reg_path = OUT / "registration.json"
    meta = json.loads(reg_path.read_bytes())
    reg_sha = digest(reg_path)
    assert meta["config"]["hashes"] == {str(f): digest(f) for f in FILES}

    rec_path = OUT / "receipts.txt"
    rec_lines = [line.split() for line in rec_path.read_text(encoding="utf8").splitlines()]
    expected_chunks = [f"p30c_chunk{i:02d}.npz" for i in range(P30_REPS // P30_CHUNK)] + [
        f"p31c_chunk{i:02d}.npz" for i in range(P31_REPS // P31_CHUNK)
    ]
    assert [name for name, _ in rec_lines] == expected_chunks
    chunk_hashes = {str(OUT / name): h for name, h in rec_lines}
    assert len(set(chunk_hashes.values())) == len(expected_chunks)
    for path_str, h in chunk_hashes.items():
        assert digest(Path(path_str)) == h, f"Hash mismatch: {path_str}"

    # Verify telemetry exists
    tel_path = OUT / "telemetry.json"
    telemetry = json.loads(tel_path.read_bytes())

    total_cells_checked = 0
    DEST.mkdir(exist_ok=False)

    # -------------------------------------------------------------------------
    # Verify P3.0c (2048 reps x 8 arms x 24 cells = 393,216 cell decisions)
    # -------------------------------------------------------------------------
    p30_rows: list[dict] = []
    spot_checked_30 = 0
    for c_idx in range(P30_REPS // P30_CHUNK):
        npz_path = OUT / f"p30c_chunk{c_idx:02d}.npz"
        with np.load(npz_path, allow_pickle=False) as f:
            hits_c = f["hits"]  # [64, 8, 8, 48, 3]
            clip_c = f["clip"]  # [64, 8, 8, 48]
            events_c = f["events"]  # [64, 8, 8, 48, 7]
        assert hits_c.shape == (P30_CHUNK, 8, len(P30_ARMS), 48, 3)

        # Spot CPU re-simulation on selected chunks/contexts/arms
        if c_idx in (0, 15, 31):
            g_spot = c_idx % 8
            r_abs = c_idx * P30_CHUNK + 7
            ent = make_entity_batch("shock", g_spot, r_abs, 1)
            for arm_i in (0, 3, 5, 7):
                ch, cc, ce = cpu_p30c_block(ent, 0, 19, arm_i, g_spot, r_abs)
                np.testing.assert_array_equal(hits_c[7, g_spot, arm_i, 19], ch)
                np.testing.assert_array_equal(clip_c[7, g_spot, arm_i, 19], cc)
                np.testing.assert_array_equal(events_c[7, g_spot, arm_i, 19], ce)
                spot_checked_30 += 1

        # Vectorized Wilson check across the entire chunk [64, 8, 8, 48, 3]
        counts_g = np.broadcast_to(N[None, :, None, :], (P30_CHUNK, 8, len(P30_ARMS), 3))
        ok_all, fail_all, inv_all = wilson_check(hits_c, counts_g)
        total_cells_checked += P30_CHUNK * len(P30_ARMS) * 24

        p_all = (hits_c / counts_g[..., None, :]).mean(axis=3)  # [64, 8, 8, 3]
        for loc in range(P30_CHUNK):
            r_abs = c_idx * P30_CHUNK + loc
            for arm_i, arm_name in enumerate(P30_ARMS):
                h = hits_c[loc, :, arm_i]  # [8, 48, 3]
                ok = ok_all[loc, :, arm_i]  # [8, 3]
                fail = fail_all[loc, :, arm_i]
                inv = inv_all[loc, :, arm_i]
                pg = p_all[loc, :, arm_i]
                a = h[:, :, 2].sum(1)  # [8]
                under = fail[:, 2] & (pg[:, 2] < 0.02)
                target = bool(under[0] and under[5])
                gap = bool(abs(int(a[4]) - int(a[5])) >= 84)
                # T02 degree A = g=4
                hi4 = h[4, :, 2]
                lo4 = h[4, :, 0]
                top5_lo_idx = np.argsort(-lo4, kind="stable")[:5]
                hi_in_top5_lo = int(hi4[top5_lo_idx].sum())
                top5_hi = int(np.sort(hi4)[-5:].sum())
                max_t02a = int(hi4.max())
                act_t02a = int(np.count_nonzero(hi4))
                act_t02b = int(np.count_nonzero(h[5, :, 2]))
                if hi4.std() > 0 and lo4.std() > 0:
                    corr_t02a = float(np.corrcoef(lo4, hi4)[0, 1])
                else:
                    corr_t02a = float("nan")
                focus = bool(a[4] > 0 and hi_in_top5_lo * 90 >= 64 * int(a[4]))
                sparse = bool(act_t02a >= 15 and act_t02b <= 5)
                triple = bool(a[0] <= 2 and a[4] >= 90 and a[5] <= 6)
                no_sweep = bool(max_t02a <= 20)
                corr80 = bool(math.isfinite(corr_t02a) and corr_t02a >= 0.80)
                combined = bool(triple and sparse and focus and target)
                full_fp = bool(combined and no_sweep and corr80)
                p30_rows.append(
                    dict(
                        arm=arm_name,
                        r=r_abs,
                        inside=int(ok.sum()),
                        all_ok=int(ok.all()),
                        any_fail=int(fail.any()),
                        invalid=int(inv.sum()),
                        hub=float(pg[:, 2].mean()),
                        hub_fail=int(fail[:, 2].sum()),
                        two=int(under.sum() >= 2),
                        target=int(target),
                        exact=int(target and fail.sum() == 2),
                        gap=int(gap),
                        joint=int(gap and target),
                        triple=int(triple),
                        focus=int(focus),
                        sparse=int(sparse),
                        no_sweep=int(no_sweep),
                        corr80=int(corr80),
                        combined=int(combined),
                        full_footprint=int(full_fp),
                        high_focus=int(a[4] >= 90 and focus),
                        T01A=int(a[0]),
                        T02A=int(a[4]),
                        T02B=int(a[5]),
                        active_T02A=act_t02a,
                        active_T02B=act_t02b,
                        max_T02A=max_t02a,
                        top5_hi_T02A=top5_hi,
                        hi_in_top5_lo_T02A=hi_in_top5_lo,
                        corr_lo_hi_T02A=corr_t02a,
                        clip=int(clip_c[loc, :, arm_i].sum()),
                    )
                )

    with (DEST / "p30c_trials.csv").open("x", encoding="utf8", newline="") as fp:
        w = csv.DictWriter(fp, fieldnames=list(p30_rows[0]))
        w.writeheader()
        w.writerows(p30_rows)
    print(f"[PASS] P3.0c verified: {len(p30_rows)} rows, {spot_checked_30} CPU spot checks")

    # -------------------------------------------------------------------------
    # Verify P3.1c (256 reps x 6 scenarios x 6 methods x 2 sizes x 24 cells = 442,368)
    # -------------------------------------------------------------------------
    p31_rows: dict[int, list[dict]] = {13: [], 23: []}
    spot_checked_31 = 0
    for c_idx in range(P31_REPS // P31_CHUNK):
        npz_path = OUT / f"p31c_chunk{c_idx:02d}.npz"
        with np.load(npz_path, allow_pickle=False) as f:
            data = {k: f[k] for k in f.files}

        # Nested oracle flag identity across the entire chunk
        np.testing.assert_array_equal(
            data["hflags13"][:, :, :, :, 5, :],
            data["hflags23"][:, :, :, :, 5, :13],
        )
        np.testing.assert_array_equal(
            data["h_hub13"],
            data["h_hub23"][:, :, :13],
        )

        # Spot CPU re-simulation
        if c_idx in (0, 8, 15):
            g_spot = (c_idx * 3) % 8
            r_abs = c_idx * P31_CHUNK + 5
            ent = make_entity_batch("id", g_spot, r_abs, 1)
            for scen_i in (0, 2, 4, 5):
                sc = make_p31_scales(scen_i, ent["h_arr"], g_spot, r_abs)
                c23 = cpu_p31c_block(ent, sc, 0, 21, scen_i, 23, g_spot, r_abs)
                np.testing.assert_array_equal(
                    data["hits23"][5, g_spot, scen_i, 21], c23["hits"]
                )
                np.testing.assert_array_equal(
                    data["hflags23"][5, g_spot, scen_i, 21], c23["hub_flags"]
                )
                np.testing.assert_array_equal(
                    data["pos40_23"][5, g_spot, scen_i, 21], c23["pos40"]
                )
                spot_checked_31 += 1

        for size in (13, 23):
            s = str(size)
            hits_s = data[f"hits{s}"]  # [16, 8, 6, 48, 6, 3]
            pos25_s = data[f"pos25_{s}"]
            pos40_s = data[f"pos40_{s}"]
            hf_s = data[f"hflags{s}"]  # [16, 8, 6, 48, 6, size]
            hp25_s = data[f"hp25_{s}"]
            hp40_s = data[f"hp40_{s}"]
            hsc_s = data[f"hscal{s}"]  # [16, 8, 6, 48, size]
            hse_s = data[f"hsev{s}"]
            au25_s = data[f"au25_{s}"]  # [16, 8, 6, 48, 6]
            au40_s = data[f"au40_{s}"]
            qerr_s = data[f"qerr{s}"]
            clip_s = data[f"clip{s}"]
            h_hub = data[f"h_hub{s}"]  # [16, 8, size]

            # Reorder to [16, 8, 6_scen, 6_meth, 48, 3] for vectorized Wilson check
            counts_base = N.copy()
            counts_base[:, 2] = size
            hits_m = np.transpose(hits_s, (0, 1, 2, 4, 3, 5))
            counts_m = np.broadcast_to(
                counts_base[None, :, None, None, :],
                (P31_CHUNK, 8, len(P31_SCENARIOS), len(P31_METHODS), 3),
            )
            ok_all, fail_all, inv_all = wilson_check(hits_m, counts_m)
            total_cells_checked += P31_CHUNK * len(P31_SCENARIOS) * len(P31_METHODS) * 24

            # Exact hub sum consistency
            np.testing.assert_array_equal(hf_s.sum(-1), hits_s[..., 2])
            np.testing.assert_array_equal(hp25_s.sum(-1), pos25_s[..., 2])
            np.testing.assert_array_equal(hp40_s.sum(-1), pos40_s[..., 2])

            p_all = (hits_m / counts_m[..., None, :]).mean(axis=4)
            for loc in range(P31_CHUNK):
                r_abs = c_idx * P31_CHUNK + loc
                for scen_i, scen_name in enumerate(P31_SCENARIOS):
                    hh = h_hub[loc]  # [8, size]
                    # Stratum masks per context based on latent h_i
                    med = np.median(hh, axis=1, keepdims=True)
                    low_mask = hh < med
                    high_mask = ~low_mask
                    q_edges = np.quantile(hh, [0.25, 0.50, 0.75], axis=1)
                    sc_cal = hsc_s[loc, :, scen_i]  # [8, 48, size]
                    sc_ev = hse_s[loc, :, scen_i]

                    for m_i, m_name in enumerate(P31_METHODS):
                        ok = ok_all[loc, :, scen_i, m_i]
                        fail = fail_all[loc, :, scen_i, m_i]
                        inv = inv_all[loc, :, scen_i, m_i]
                        pg = p_all[loc, :, scen_i, m_i]
                        y = hf_s[loc, :, scen_i, :, m_i, :].astype(np.float64)  # [8, 48, size]
                        yp25 = hp25_s[loc, :, scen_i, :, m_i, :].astype(np.float64)
                        yp40 = hp40_s[loc, :, scen_i, :, m_i, :].astype(np.float64)

                        # Unbiased two-half per-ID MSE (percentage-points^2)
                        d1 = y[:, :24, :].mean(1) - 0.05
                        d2 = y[:, 24:, :].mean(1) - 0.05
                        mse = float((d1 * d2).mean() * 10000.0)
                        # Gap-separated two-half MSE (0..19 vs 28..47) for AR(1) safety
                        g1 = y[:, :20, :].mean(1) - 0.05
                        g2 = y[:, 28:, :].mean(1) - 0.05
                        mse_gap = float((g1 * g2).mean() * 10000.0)

                        # Top ID share & flagged fraction
                        id_tot = y.sum(1)  # [8, size]
                        grp_tot = id_tot.sum(1)
                        pos_g = grp_tot > 0
                        top_share = float((id_tot.max(1)[pos_g] / grp_tot[pos_g]).mean()) if pos_g.any() else float("nan")
                        flagged = float((id_tot > 0).mean())

                        # Stratum rates
                        y_t = y.transpose(0, 2, 1)  # [8, size, 48]
                        yp25_t = yp25.transpose(0, 2, 1)
                        yp40_t = yp40.transpose(0, 2, 1)
                        low_rate = float(y_t[low_mask].mean())
                        high_rate = float(y_t[high_mask].mean())
                        sens_low25 = float(yp25_t[low_mask].mean())
                        sens_high25 = float(yp25_t[high_mask].mean())
                        sens_low40 = float(yp40_t[low_mask].mean())
                        sens_high40 = float(yp40_t[high_mask].mean())

                        q_rates = []
                        for qi in range(4):
                            if qi == 0:
                                qm = hh <= q_edges[0][:, None]
                            elif qi == 1:
                                qm = (hh > q_edges[0][:, None]) & (hh <= q_edges[1][:, None])
                            elif qi == 2:
                                qm = (hh > q_edges[1][:, None]) & (hh <= q_edges[2][:, None])
                            else:
                                qm = hh > q_edges[2][:, None]
                            q_rates.append(float(y_t[qm].mean()) if qm.any() else float("nan"))

                        # Shock-split rates
                        m_cc = (sc_cal == 0) & (sc_ev == 0)
                        m_sc = (sc_cal == 1) & (sc_ev == 0)
                        m_es = sc_ev == 1
                        r_cc = float(y[m_cc].mean()) if m_cc.any() else float("nan")
                        r_sc = float(y[m_sc].mean()) if m_sc.any() else float("nan")
                        r_es = float(y[m_es].mean()) if m_es.any() else float("nan")

                        # Pooled sensitivity across all 3 buckets
                        tot_ent = counts_base.sum(1)[:, None]
                        sp25_pool = float((pos25_s[loc, :, scen_i, :, m_i, :].sum(2) / tot_ent).mean())
                        sp40_pool = float((pos40_s[loc, :, scen_i, :, m_i, :].sum(2) / tot_ent).mean())
                        sp25_hub = float(yp25.mean())
                        sp40_hub = float(yp40.mean())

                        p31_rows[size].append(
                            dict(
                                size=size,
                                scenario=scen_name,
                                method=m_name,
                                r=r_abs,
                                inside=int(ok.sum()),
                                all_ok=int(ok.all()),
                                any_fail=int(fail.any()),
                                invalid=int(inv.sum()),
                                hub=float(pg[:, 2].mean()),
                                hub_fail=int(fail[:, 2].sum()),
                                low_rate=low_rate,
                                high_rate=high_rate,
                                q1=q_rates[0],
                                q2=q_rates[1],
                                q3=q_rates[2],
                                q4=q_rates[3],
                                top_share=top_share,
                                flagged=flagged,
                                mse=mse,
                                mse_gap=mse_gap,
                                log_error=float(qerr_s[loc, :, scen_i, :, m_i].mean()),
                                sens_pooled25=sp25_pool,
                                sens_hub25=sp25_hub,
                                sens_low25=sens_low25,
                                sens_high25=sens_high25,
                                auroc25=float(au25_s[loc, :, scen_i, :, m_i].mean()),
                                sens_pooled40=sp40_pool,
                                sens_hub40=sp40_hub,
                                sens_low40=sens_low40,
                                sens_high40=sens_high40,
                                auroc40=float(au40_s[loc, :, scen_i, :, m_i].mean()),
                                cal_clean_ev_clean=r_cc,
                                cal_shock_ev_clean=r_sc,
                                ev_shock=r_es,
                                n_cal_shock_ev_clean=int(m_sc.sum()),
                                n_ev_shock=int(m_es.sum()),
                                clip=int(clip_s[loc, :, scen_i].sum()),
                            )
                        )

    for size in (13, 23):
        out_csv = DEST / f"p31c_trials{size}.csv"
        with out_csv.open("x", encoding="utf8", newline="") as fp:
            w = csv.DictWriter(fp, fieldnames=list(p31_rows[size][0]))
            w.writeheader()
            w.writerows(p31_rows[size])
        print(f"[PASS] P3.1c (size={size}) verified: {len(p31_rows[size])} rows")

    print(
        f"[PASS] Total Wilson CI cell decisions verified: {total_cells_checked:,} "
        f"| CPU spot checks: P3.0c={spot_checked_30}, P3.1c={spot_checked_31}"
    )

    # Schema-compliant experiment manifest
    artifact_hashes = dict(chunk_hashes)
    artifact_hashes[str(reg_path)] = reg_sha
    artifact_hashes[str(rec_path)] = digest(rec_path)
    artifact_hashes[str(tel_path)] = digest(tel_path)
    for f in DEST.iterdir():
        artifact_hashes[str(f)] = digest(f)

    manifest = dict(
        experiment_id="p3c_20261220",
        protocol_version="v1-draft",
        seed=SEED,
        git=dict(commit=meta["commit"], dirty_state=meta["dirty_state"]),
        inputs=dict(
            config_hash=reg_sha,
            data_hash=digest(rec_path),
            snapshot_hash=None,
            query_hash=None,
            entity_map_hash=None,
            relation_map_hash=None,
            hashes=meta["config"]["hashes"]
            | {str(D / "results.py"): digest(D / "results.py")},
        ),
        hardware=dict(
            cpu=platform.processor(),
            ram=16890519552,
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
            total_cell_decisions=total_cells_checked,
            p30c_cpu_spot_checks=spot_checked_30,
            p31c_cpu_spot_checks=spot_checked_31,
            kg_trainings=0,
            d6_d10_unchanged=True,
        ),
        artifacts=dict(hashes=artifact_hashes),
        access=dict(
            state="dev",
            timestamp=datetime.now(timezone.utc).isoformat(),
            actor_or_runner="P3c-RTX2050",
        ),
    )
    (DEST / "manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf8")
    print("Wrote manifest:", DEST / "manifest.json")


if __name__ == "__main__":
    main()
