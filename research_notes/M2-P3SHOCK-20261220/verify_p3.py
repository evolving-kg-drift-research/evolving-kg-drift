"""Check P3 receipts, replay, and invert score tests at both fixed D6 boundaries."""

from __future__ import annotations

import csv
import hashlib
import json
from pathlib import Path

import numpy as np
from p3sim import OUT, SHOCK, ID, N, REPS, group, inputs, make, old, eb_batch

DEST = OUT.with_name(OUT.name + "_analysis")
PIN = "58eaa217c4929194cf65391b814eeb3f4e9e68f3075e416e9306ab2ccfb1b60b"


def rows(name: str) -> list[dict[str, str]]:
    with (DEST / (name + ".csv")).open(encoding="utf8") as f:
        return list(csv.DictReader(f))


def sha(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def replay() -> None:
    checked = 0
    for branch, r, g in [
        ("id", 1, 0),
        ("id", 80, 5),
        ("shock", 24, 4),
        ("shock", 480, 7),
    ]:
        x = inputs(branch, r, g)
        batch = group(branch, r, g)
        with np.load(OUT / f"{branch}{r:03}.npz", allow_pickle=False) as f:
            for k, a in batch.items():
                np.testing.assert_array_equal(f[k + str(g)], a)
        for arm in SHOCK if branch == "shock" else ID:
            y = make(x, arm)[0]
            z = eb_batch(y[:, :, :6], x["d"])
            for i, cal in enumerate(y[:, :, :6]):
                ref = old.fit_eb_log_calibration(
                    cal,
                    np.log1p(x["d"]),
                    var_mode="pooled",
                    quantile_mode="loo_empirical",
                )
                np.testing.assert_allclose(z[i], ref["q95_log"], atol=2e-12, rtol=0.0)
                np.testing.assert_array_equal(
                    y[i, :, 6] > z[i], y[i, :, 6] > ref["q95_log"]
                )
                checked += 1
    print("replayed and compared with original EB", checked)


def main() -> None:
    if not __debug__:
        raise RuntimeError("assertions required")
    m = json.loads((DEST / "manifest.json").read_bytes())
    assert sha(OUT / "registration.json") == PIN == m["inputs"]["config_hash"]
    assert len(m["artifacts"]["hashes"]) == 618
    for name, h in (m["inputs"]["hashes"] | m["artifacts"]["hashes"]).items():
        assert sha(Path(name)) == h
    trials = {
        (x["branch"], x["method"], x["arm"], int(x["r"])): x for x in rows("trials")
    }
    cells = {
        (x["branch"], x["method"], x["arm"], int(x["g"]), int(x["k"])): x
        for x in rows("cells")
    }
    assert len(trials) == 7136 and len(cells) == 744
    total = 0
    for branch, methods, arms in [
        ("id", ["qr", "eb", "reference"], ID),
        ("shock", ["eb"], SHOCK),
    ]:
        h = {k: [] for k in methods}
        for r in range(REPS[branch]):
            with np.load(OUT / f"{branch}{r:03}.npz", allow_pickle=False) as f:
                for k in methods:
                    h[k].append(np.stack([f[k + str(g)] for g in range(8)], axis=1))
                if branch == "id":
                    for g in range(8):
                        np.testing.assert_array_equal(
                            f["hub_flags" + str(g)].sum(-1), h["qr"][-1][:, g, :, 2]
                        )
        for k, arr in h.items():
            hits = np.array(arr)
            y = hits / N[:, None, :]
            p = hits.sum(-2) / (48 * N)
            var = ((y - p[:, :, :, None, :]) ** 2).sum(-2) / 47
            eff = np.minimum(
                48 * N, 48 * np.maximum(p * (1 - p), 1e-12) / np.maximum(var, 1e-24)
            )
            valid = var > 1e-24
            t = 2.01174051
            left = (p - 0.02) * np.sqrt(eff / (0.02 * 0.98))
            right = (p - 0.09) * np.sqrt(eff / (0.09 * 0.91))
            inside = (left >= t) & (right <= -t) & valid
            below = (left < -t) & valid
            above = (right > t) & valid
            total += inside.size
            for j, arm in enumerate(arms):
                for g in range(8):
                    for b in range(3):
                        line = cells[branch, k, arm, g, b]
                        for col, a in [
                            ("inside", inside),
                            ("below", below),
                            ("above", above),
                            ("invalid", ~valid),
                        ]:
                            assert int(line[col]) == a[:, j, g, b].sum()
                        assert abs(float(line["mean"]) - p[:, j, g, b].mean()) < 1e-11
                for r in range(REPS[branch]):
                    line = trials[branch, k, arm, r]
                    i = inside[r, j].sum()
                    bad = below[r, j].sum() + above[r, j].sum()
                    under = below[r, j, :, 2]
                    hubs = hits[r, j, :, :, 2].sum(1)
                    g4 = hits[r, j, 4]
                    order = sorted(range(48), key=lambda idx: -int(g4[idx, 0]))[:5]
                    cluster = int(g4[order, 2].sum()) * 90 >= 64 * int(hubs[4])
                    for key, expected in dict(
                        inside=i,
                        fail=bad,
                        uncertain=24 - i - bad,
                        all_inside=i == 24,
                        any_fail=bad > 0,
                        hub_under=under.sum(),
                        two_under=under.sum() >= 2,
                        exact_role=bad == 2 and under[0] and under[5],
                        gap_abs=abs(int(hubs[4]) - int(hubs[5])) >= 84,
                        gap_signed=int(hubs[4]) - int(hubs[5]) >= 84,
                        triple=hubs[0] <= 2 and hubs[4] >= 90 and hubs[5] <= 6,
                        top_share_A=hubs[4] > 0 and cluster,
                        many_cluster_A=hubs[4] >= 90 and cluster,
                        few_B=np.count_nonzero(hits[r, j, 5, :, 2]) <= 5,
                    ).items():
                        assert float(line[key]) == expected
    assert total == 171264
    print(total, "score inversions, tables and primary extremes OK")
    for line in rows("summary") + rows("paired"):
        kind, method, arm = (line[c] for c in ["branch", "method", "arm"])
        for key in list(next(iter(trials.values())))[4:]:
            z = np.array(
                [float(trials[kind, method, arm, i][key]) for i in range(REPS[kind])]
            )
            if "ref" in line:
                z -= np.array(
                    [
                        float(trials[kind, method, line["ref"], i][key])
                        for i in range(REPS[kind])
                    ]
                )
            assert abs(float(line[key]) - z.mean()) < 1e-11
            assert (
                abs(float(line[key + "_se"]) - z.std(ddof=1) / np.sqrt(len(z))) < 1e-11
            )
    print("summary and paired means/MCSE OK")
    replay()


if __name__ == "__main__":
    main()
