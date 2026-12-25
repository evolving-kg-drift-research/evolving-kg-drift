"""Verify stored hashes and recompute Wilson decisions using inverted score tests."""

from __future__ import annotations

import csv
import json
import hashlib
from pathlib import Path

import numpy as np
from study import N, OUT, CASES, METHODS, group

DEST = OUT.with_name(OUT.name + "_analysis")
PIN = "b47a8794279d03eeca902e3d69a91b89e709b5ae6f60d78caa46ba0d8dc45d3b"


def table(key: str) -> list[dict[str, str]]:
    with (DEST / (key + ".csv")).open(encoding="utf8") as f:
        return list(csv.DictReader(f))


def digest(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def verify() -> None:
    if not __debug__:
        raise RuntimeError("assertions required")
    manifest = json.loads((DEST / "manifest.json").read_bytes())
    assert digest(OUT / "registration.json") == PIN == manifest["inputs"]["config_hash"]
    assert len(manifest["artifacts"]["hashes"]) == 895
    for p, h in (
        manifest["artifacts"]["hashes"] | manifest["inputs"]["hashes"]
    ).items():
        assert digest(Path(p)) == h
    assert (
        digest(Path(__file__).with_name("analyze.py")) == manifest["inputs"]["analysis"]
    )
    rows = table("trials")
    strata = table("strata")
    by = {(int(r["case"]), int(r["r"]), r["method"]): r for r in rows}
    assert len(by) == len(rows) == 5328
    st = {
        (int(r["case"]), int(r["g"]), r["method"], int(r["bucket"])): r for r in strata
    }
    assert len(st) == len(strata) == 8784
    pairs = table("paired")
    cases = table("cases")
    assert len(pairs) == 305 and len(cases) == 366
    for s, case in enumerate(CASES):
        data = []
        for r in range(case[-1]):
            with np.load(OUT / f"s{s:02}_r{r:02}.npz", allow_pickle=False) as a:
                x = a["values"]
                data.append(x)
                if s in [0, 17, 47, 48, 52, 59, 60] and r == 1:
                    g = s % 8
                    vals, parameters = group(s, r, g)
                    np.testing.assert_array_equal(x[g], vals)
                    np.testing.assert_array_equal(a["params"][g], parameters)
        z = np.stack(data)
        n = N[:, None, :]
        y = z[:, :, :, 0]
        raw = y * n[:, None, :, :]
        assert np.max(abs(np.rint(raw) - raw)) < 1e-10
        p = y.mean(2)
        v = y.var(2, ddof=1)
        valid = v > 1e-24
        eff = 48 * np.minimum(n, np.maximum(p * (1 - p), 1e-12) / np.maximum(1e-24, v))
        lower = (p - 0.02) * np.sqrt(eff / (0.02 * 0.98))
        upper = (p - 0.09) * np.sqrt(eff / (0.09 * 0.91))
        t = 2.01174051
        inside = (lower >= t) & (upper <= -t) & valid
        under = (lower < -t) & valid
        over = (upper > t) & valid
        for j, m in enumerate(METHODS):
            for g in range(8):
                for k in range(3):
                    arow = st[s, g, m, k]
                    for key, xarr in zip(
                        ["inside", "under", "over"], [inside, under, over]
                    ):
                        assert int(arow[key]) == xarr[:, g, j, k].sum()
                    for i, key in enumerate(["null", "shift", "log_q"]):
                        assert (
                            abs(float(arow[key]) - z[:, g, :, i, j, k].mean()) < 1e-11
                        )
            for r in range(case[-1]):
                row = by[s, r, m]
                good = inside[r, :, j].sum()
                bad = (under | over)[r, :, j].sum()
                assert int(row["inside"]) == good and int(row["fail"]) == bad
                assert int(row["uncertain"]) == 24 - good - bad
                assert float(row["all_inside"]) == (good == 24)
                assert float(row["any_fail"]) == (bad > 0)
                assert float(row["two_hub_under"]) == (under[r, :, j, 2].sum() >= 2)
                assert float(row["exact_role"]) == (
                    bad == 2 and under[r, 0, j, 2] and under[r, 5, j, 2]
                )
                assert abs(float(row["hub_null"]) - y[r, :, :, j, 2].mean()) < 1e-12
        for line in cases + pairs:
            if int(line["case"]) != s:
                continue
            for key in list(rows[0])[3:]:
                xarr = np.array(
                    [float(by[s, r, line["method"]][key]) for r in range(case[-1])]
                )
                if "reference" in line:
                    xarr -= np.array(
                        [
                            float(by[s, r, line["reference"]][key])
                            for r in range(case[-1])
                        ]
                    )
                assert abs(xarr.mean() - float(line[key])) < 1e-11
                assert (
                    abs(
                        xarr.std(ddof=1) / np.sqrt(len(xarr)) - float(line[key + "_se"])
                    )
                    < 1e-11
                )
    print(
        "895 files, 127872 cell decisions, 5328 trials, 366 cases, 305 paired comparisons, 7 replay groups OK"
    )


if __name__ == "__main__":
    verify()
