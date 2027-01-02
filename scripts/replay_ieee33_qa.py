"""Check W8 statistics locally and emit only aggregate QA counts to stdout."""

from __future__ import annotations

import hashlib
import json
from pathlib import Path

import numpy as np
import pandas as pd


def main() -> None:
    run = "w8_locked_s418_20261225"
    manifest = Path("outputs/ieee_v33") / run / "prod_m2_m3_m4_manifest.json"
    m = json.loads(manifest.read_bytes())
    s = m["m4_summary"]
    panel = Path("outputs") / run / "m4_qa_panel.parquet"
    if (
        hashlib.sha256(panel.read_bytes()).hexdigest()
        != m["artifacts"]["hashes"][panel.name]
    ):
        raise ValueError("Unexpected W8 QA panel")
    p = pd.read_parquet(panel)
    s["signed"] = s["H1_sensitivity"]["signed_excess_median"]
    rows = []

    def weights(g: int) -> np.ndarray:
        w = np.sqrt([1.5, 1, 0.5, 0.5, 1, 1.5]) * np.array([-1, -1, -1, 1, 1, 1])
        return np.random.default_rng(101).choice(w, size=(9999, g))

    for df, a, b, key in [
        (
            p[p.gold_in_seen_t1],
            "a_seen_t1",
            "b_seen_t1",
            "H2_retrain_vs_frozen_seen_t1",
        ),
        (p, "a_open", "b_open", "H2_secondary_open_world"),
        (p, "b", "c", "H3a_arm_c_vs_arm_b"),
    ]:
        delta = df["rr_arm_" + b] - df["rr_arm_" + a]
        stats = delta.groupby(df.transition, sort=False).agg(["sum", "count"])
        g = len(stats)
        values = np.vstack([np.ones(g), weights(g)]) * stats["sum"].to_numpy()
        means = values.sum(axis=1) / len(df)
        errors = (
            np.linalg.norm(values - means[:, None] * stats["count"].to_numpy(), axis=1)
            * np.sqrt(g / (g - 1))
            / len(df)
        )
        t = np.abs(means / errors)
        pv = (1 + (t[1:] >= t[0]).sum()) / 10000
        np.testing.assert_allclose(
            [means[0], errors[0], pv],
            [s[key][c] for c in ("mean_delta", "se_cluster", "p_wcb")],
            rtol=1e-10,
        )
        for step, values_step in delta.groupby(df.transition):
            rows.append(
                dict(
                    comparison=key,
                    transition=step,
                    n=len(values_step),
                    wins=int((values_step > 0).sum()),
                    ties=int((values_step == 0).sum()),
                    losses=int((values_step < 0).sum()),
                    mean_delta=round(float(values_step.mean()), 12),
                )
            )
    q = p[p.duplicated("query_id", keep=False)]
    codes, _ = pd.factorize(q.query_id)
    t, _ = pd.factorize(q.transition)
    n, g, nq = len(q), len(set(t)), len(set(codes))
    assert (n, g, nq) == (56462, 9, 16153)

    def within(z: np.ndarray) -> np.ndarray:
        return z - pd.DataFrame(z).groupby(codes).transform("mean").to_numpy()

    D = np.eye(g)[t]
    A = within(D[:, 1:])
    assert np.linalg.matrix_rank(A) == g - 1

    def residual(z: np.ndarray) -> np.ndarray:
        r = within(z)
        return r - A @ np.linalg.lstsq(A, r, rcond=None)[0]

    for xcol, key in [
        ("sed_plus_median", "H1_primary_sed_plus"),
        ("pseudo_drift_sym_sed", "H1_falsification_sym_pseudo_drift"),
        ("signed_excess_median", "signed"),
    ]:
        x, y = residual(q[[xcol, "rr_arm_b"]].to_numpy()).T
        z = residual(y[:, None] * D)
        W = weights(g)
        B = np.column_stack([y, z])
        ss = x @ x
        coeff = x @ B / ss
        scores = (D.T @ (x[:, None] * (B - x[:, None] * coeff))) / ss
        beta = np.r_[coeff[0], W @ coeff[1:]]
        se = np.linalg.norm(
            np.vstack([scores[:, 0], W @ scores[:, 1:].T]), axis=1
        ) * np.sqrt(g / (g - 1) * (n - 1) / (n - nq))
        ts = np.abs(beta / se)
        pv = (1 + (ts[1:] >= ts[0]).sum()) / 10000

        np.testing.assert_allclose(
            [beta[0], se[0], pv],
            [s[key][c] for c in ("beta", "se", "p_wcb")],
            rtol=1e-8,
        )
    print(json.dumps(rows, indent=2))


if __name__ == "__main__":
    main()
