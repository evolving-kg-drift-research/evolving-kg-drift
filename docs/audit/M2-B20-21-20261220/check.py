"""Check exported tables and compare all seven pair positions without fitting B2."""

from __future__ import annotations

import csv
import json
import sys
from pathlib import Path

import numpy as np

from analyze import B, P3, digest, extract, inputs, require


def check(out: Path, arrays: dict[str, np.ndarray]) -> None:
    files = inputs()
    manifest = json.loads((out / "manifest.json").read_bytes())
    for f, h in manifest["artifacts"]["hashes"].items():
        require(digest(out / f) == h, f)
    for f, h in manifest["inputs"]["files"].items():
        require(digest(Path(f)) == h, f)
    hashes = json.loads(files[B + "manifest.json"].read_bytes())["artifacts"]["hashes"]
    require(len(hashes) == 387, "manifest size")
    for f, h in hashes.items():
        require(digest(files[B + "manifest.json"].parent / f) == h, f)

    def rows(path: Path) -> list[dict[str, str]]:
        return list(csv.DictReader(path.read_text(encoding="utf8").splitlines()))

    degree = rows(out / "degree.csv")
    cells = rows(out / "cells.csv")
    blocks = rows(out / "blocks.csv")
    p3 = {r["key"]: r for r in rows(files[P3 + "rq2_calibration.csv"])}
    require((len(cells), len(blocks), len(degree)) == (36, 576, 220), "coverage")
    total = 0
    for group in sorted({r["group"] for r in degree}):
        a = np.stack([arrays[group.replace("/", "_") + f"_{i}"] for i in range(16)])
        d = a[0, 0]
        ds = a[:, 1:8]
        for row in (r for r in degree if r["group"] == group):
            ix = d == int(row["degree"])
            require(int(row["ids"]) == ix.sum(), group)
            total += int(row["eval_n"])
            for phase, values in (("cal", ds[:, :6, ix]), ("eval", ds[:, 6:, ix])):
                v = np.sort(values.ravel())
                require(int(row[phase + "_n"]) == len(v), group)
                for p in (5, 25, 50, 75, 90, 95, 99):
                    require(
                        v[(len(v) * p + 99) // 100 - 1] == float(row[f"{phase}_p{p}"]),
                        group,
                    )
        for k, ix in enumerate((d <= 2, (d >= 3) & (d <= 5), d >= 6)):
            key = f"{group}/cal/{k}"
            (c,) = [r for r in cells if r["key"] == key]
            r0 = p3[key]
            require(c["status"] == r0["status"] and c["eval_hits"] == r0["hits"], key)
            v = ds[:, :, ix]
            q = a[:, 8, ix]
            for label, z in (("cal", v[:, :6]), ("eval", v[:, 6:])):
                require(int(c[label + "_hits"]) == int((z > q[:, None, :]).sum()), key)
            sub = [r for r in blocks if r["key"] == key]
            require(len(sub) == 16, key)
            for name in (
                "mix",
                "shift",
                "mean_shift",
                "superiority",
                "pool_shift",
                "q_gap",
            ):
                x = np.array([float(r[name]) for r in sub])
                m = x.sum() / 16
                half = 2.13144955 * np.sqrt(((x - m) ** 2).sum() / 240)
                require(abs(m - float(c[name])) < 1e-12, key)
                if half > 1e-12:
                    np.testing.assert_allclose(
                        [m - half, m + half],
                        [float(c[name + s]) for s in ("_lo", "_hi")],
                        atol=1e-12,
                        rtol=0,
                    )
            if k == 1 and group.startswith("T02"):
                print(group, "pair means", v.mean((0, 2)).round(5))
    require(total == 148288, "total")
    print("OK 387 B1 hashes, 36 cells, 576 blocks, 220 degree profiles, 3080 quantiles")


if __name__ == "__main__":
    check(Path(sys.argv[1]), extract(inputs()))
