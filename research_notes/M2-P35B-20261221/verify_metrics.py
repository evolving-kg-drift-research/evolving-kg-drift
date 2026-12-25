"""Post-run read-only audit. Pass the registration and manifest SHA-256 tokens."""

from __future__ import annotations
from pathlib import Path
import csv
import hashlib
import json
import math
import statistics as st
import sys
import numpy as np


def main() -> None:
    if not __debug__:
        raise RuntimeError("Enable assertions to verify results")
    p = Path("reports/figures_c/p35b_20261221")
    a = p / "analysis"

    def sha(file: str | Path) -> str:
        return hashlib.sha256(Path(file).read_bytes()).hexdigest()

    def rows(file: str) -> list[dict[str, str]]:
        with (a / file).open() as f:
            return list(csv.DictReader(f))

    assert sha(a / "manifest.json") == sys.argv[2]
    manifest = json.loads((a / "manifest.json").read_bytes())
    reg = json.loads((p / "registration.json").read_bytes())
    assert (
        sha(p / "registration.json") == manifest["inputs"]["config_hash"] == sys.argv[1]
    )
    assert reg["config"]["inputs"] == manifest["inputs"]["hashes"]
    assert (
        reg["registered"]
        < json.loads((p / "raw" / "start.json").read_bytes())["start"]
        < json.loads((p / "raw" / "end.json").read_bytes())["end"]
    )
    for group, count in [("inputs", 41), ("artifacts", 27)]:
        hashes = manifest[group]["hashes"]
        assert len(hashes) == count
        for file, h in hashes.items():
            assert (
                file.startswith(
                    ("research_notes/", "reports/", "docs/audit/", "configs/")
                )
                and ".." not in file
                and "T07" not in file
            )
            assert sha(file) == h, file
        print(group, count, "OK")

    def verify(v: np.ndarray, row: dict[str, str]) -> None:
        for j, k in enumerate(("auc", "tpr", "fpr")):
            assert abs(float(row[k]) - st.mean(v[:, j])) < 1e-13
            assert (
                abs(float(row[k + "_mcse"]) - st.stdev(v[:, j]) / math.sqrt(128))
                < 1e-13
            )

    allrows = rows("metrics.csv")
    trials = {}
    for file in a.glob("scores_*.npz"):
        _, size, regime = file.stem.split("_")
        with np.load(file, allow_pickle=False) as npz:
            for row in allrows:
                if (row["size"], row["regime"]) != (size, regime):
                    continue
                fit, domain, k = row["fit"], row["domain"], row["k"]
                cut = float(row["cut"])
                data = npz[fit + "__" + domain + "__" + k]
                plus, minus = data.reshape(2, 128, 384)
                assert np.isfinite(data).all()
                v = np.empty((128, 3))
                for i in range(128):
                    diff = plus[i, :, None] - minus[i, None, :]
                    v[i, 0] = (
                        np.count_nonzero(diff > 0) + 0.5 * np.count_nonzero(diff == 0)
                    ) / 384**2
                v[:, 1:] = (
                    np.count_nonzero(data.reshape(2, 128, 384) > cut, axis=2).T / 384
                )
                ref = np.sort(minus.ravel())
                pc = sum(
                    np.searchsorted(ref, plus, side=side).sum()
                    for side in ("left", "right")
                ) / (2 * 49152**2)
                assert abs(pc - float(row["pooled_auc"])) < 1e-13
                verify(v, row)
                trials[(size, regime, domain, fit, k)] = (v, cut)
    assert len(allrows) == len(trials) == 160
    for (size, regime, domain, fit, k), (v, cut) in trials.items():
        if fit == "transfer":
            assert trials[size, regime, "matched", "in_domain", k][1] == cut
        if fit == "frozen1":
            assert trials[size, regime, domain, "in_domain", "1"][1] == cut
    diffs = rows("contrasts.csv")
    assert len(diffs) == 220
    for r in diffs:
        key = r["size"], r["regime"], r["domain"]
        fit, high, low = r["fit"], r["k"], r["baseline"]
        base = "in_domain" if fit == "frozen1" and low == "1" else fit
        verify(trials[(*key, fit, high)][0] - trials[(*key, base, low)][0], r)
    print(
        "Direct comparison 20,480 AUROCs + all thresholds, pooled AUC and 220 paired contrasts OK"
    )
    print("manifest", sha(a / "manifest.json"))

    ext = p / "extended_cpu"
    receipt = json.loads((ext / "receipt.json").read_bytes())
    assert receipt["manifest"] == sys.argv[2]
    assert receipt["csv_sha256"] == sha(ext / "cpu_vs_gpu.csv")
    assert receipt["check_sha256"] == sha(Path(__file__).with_name("extended_check.py"))
    with (ext / "cpu_vs_gpu.csv").open() as f:
        cpu = list(csv.DictReader(f))
    assert len(cpu) == receipt["rows"] == 160
    adjust = {}
    for row in cpu:
        fit, domain, k = row["task"].split("__")
        key = row["size"], row["regime"], domain, fit, k
        assert key not in adjust
        adjust[key] = float(row["auc_delta"])
    assert adjust.keys() == trials.keys()
    for source, field in [
        ("over_1e_minus8", "over_tolerance"),
        ("flags_changed", "flags_changed"),
        ("reps_changed", "reps_changed"),
    ]:
        assert sum(int(row[source]) for row in cpu) == receipt[field]
    assert max(float(row["max_error"]) for row in cpu) == receipt["max_score_error"]
    assert max(map(abs, adjust.values())) == receipt["max_mean_auc_error"]

    def rounded_diff(row: dict[str, str]) -> bool:
        fit, domain, k = row["fit"], row["domain"], row["k"]
        prefix = row["size"], row["regime"], domain
        change = adjust[(*prefix, fit, k)]
        if "baseline" in row:
            base = "in_domain" if fit == "frozen1" and row["baseline"] == "1" else fit
            change -= adjust[(*prefix, base, row["baseline"])]
        auc = float(row["auc"])
        return round(auc + change, 4) != round(auc, 4)

    print("Extended CPU results", receipt)
    print(
        "Changed AUROCs and contrasts at 4 decimals",
        sum(map(rounded_diff, allrows)),
        sum(map(rounded_diff, diffs)),
    )


if __name__ == "__main__":
    main()
