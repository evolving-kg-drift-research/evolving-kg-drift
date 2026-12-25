"""Independent recomputation of QRVAR endpoints, with deterministic spot replay."""

from __future__ import annotations

import csv
import hashlib
import json
from pathlib import Path

import numpy as np

DIR = Path("reports/figures_c/qrvar_20261220")
PIN = "9c17d3e0b0c17f9f6135770fa64aa5614c2be6e4f3f8639103539fd645a7f73b"


def sha(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def table(name: str) -> list[dict[str, str]]:
    with (DIR / (name + ".csv")).open(encoding="utf8") as f:
        return list(csv.DictReader(f))


def main() -> None:
    if not __debug__:
        raise RuntimeError("assertions required")
    assert sha(DIR / "registration.json") == PIN
    m = json.loads((DIR / "manifest.json").read_bytes())
    assert len(m["artifacts"]["hashes"]) == 260
    for name, h in m["artifacts"]["hashes"].items():
        assert sha(DIR / name) == h
    for name, h in m["inputs"]["hashes"].items():
        assert sha(Path(name)) == h
    files = sorted(DIR.glob("trial*.npy"))
    assert len(files) == 256 and len(set(map(sha, files))) == 256
    a = np.stack([np.load(p, allow_pickle=False) for p in files])
    x = a.reshape(4, 64, 8, 48, 3, 3, 3)
    n = np.array([[250, 33, 13]] * 4 + [[516, 60, 23]] * 4)
    y = x[:, :, :, :, 0]
    counts = y * n[:, None, None, :]
    assert np.max(np.abs(counts - np.rint(counts))) < 1e-10
    p = y.mean(3)
    var = y.var(3, ddof=1)
    valid = var > 1e-24
    eff = 48 * np.minimum(
        n[:, None, :], np.maximum(p * (1 - p), 1e-12) / np.maximum(var, 1e-24)
    )
    # Invert the score test at each boundary instead of using the Wilson routine.
    t = 2.01174051
    lower = (p - 0.02) * np.sqrt(eff / (0.02 * 0.98))
    upper = (p - 0.09) * np.sqrt(eff / (0.09 * 0.91))
    inside = valid & (lower >= t) & (upper <= -t)
    fail = valid & ((lower < -t) | (upper > t))
    totals = inside.sum((2, 4)), fail.sum((2, 4))
    names = ["flat", "down", "up", "tail_down"]
    methods = ["QR", "EB", "EB_var"]
    trials, summary, strata = table("trials"), table("summary"), table("strata")
    assert (len(trials), len(summary), len(strata)) == (768, 12, 288)
    for row in trials + summary + strata:
        s = names.index(row["scenario"])
        j = methods.index(row["method"])
        u, v = (e[s, :, j] for e in totals)
        if "replicate" in row:
            r = int(row["replicate"])
            assert (int(row["inside"]), int(row["fail"])) == (u[r], v[r])
        elif "size" in row:
            g = (
                4 * (int(row["size"]) == 599)
                + 2 * (float(row["rho"]) > 0)
                + (row["replica"] == "B")
            )
            k = int(row["bucket"])
            assert inside[s, :, g, j, k].sum() == int(row["inside"])
            assert fail[s, :, g, j, k].sum() == int(row["fail"])
            for i, key in enumerate(["null", "shift", "q_log"]):
                assert abs(x[s, :, g, :, i, j, k].mean() - float(row[key])) < 1e-11
        else:
            d = (v > 0).astype(float) - (totals[1][s, :, 1] > 0)
            vals = [
                (v > 0).sum(),
                (u == 24).sum(),
                u.mean(),
                24 - u.mean() - v.mean(),
                v.mean(),
                d.mean(),
                d.std(ddof=1) / 8,
            ]
            np.testing.assert_allclose(
                vals,
                [
                    float(row[k])
                    for k in [
                        "any_fail",
                        "all_inside",
                        "mean_inside",
                        "mean_uncertain",
                        "mean_fail",
                        "risk_diff_EB",
                        "paired_mcse",
                    ]
                ],
                rtol=0,
                atol=1e-12,
            )
    from simulate import sample, score

    for s in range(4):
        for g in range(8):
            np.testing.assert_array_equal(x[s, 17, g, 23], score(*sample(s, 17, g, 23)))
    print("260 output hashes, 18432 cell decisions, 32 replay blocks and tables OK")
    for s, name in enumerate(names):
        print(name)
        for j, method in enumerate(methods):
            v = x[s, :, :, :, :, j, :].mean((0, 2)).reshape(2, 2, 2, 3, 3).mean((0, 2))
            q = inside[s, :, :, j].reshape(64, 2, 2, 2, 3).mean((0, 1, 3, 4))
            print(
                method,
                "null",
                (100 * v[:, 0].mean(0)).round(3),
                "shift",
                (100 * v[:, 1].mean(0)).round(2),
                "inside by rho",
                (100 * q).round(1),
                "fail low/high",
                np.sum(fail[s, :, :, j] & (p[s, :, :, j] < 0.02)),
                np.sum(fail[s, :, :, j] & (p[s, :, :, j] > 0.09)),
            )


if __name__ == "__main__":
    main()
