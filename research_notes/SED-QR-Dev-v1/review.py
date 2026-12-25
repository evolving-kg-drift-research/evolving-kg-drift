"""Read-only checks of the sealed Dev evidence. Invoke from repository root."""

from __future__ import annotations
import hashlib
import json
from pathlib import Path
import csv
import itertools
from collections import Counter
import numpy as np


def sha(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def review() -> dict:
    if not __debug__:
        raise ValueError("Assertions required")
    out = Path("outputs/sedqr_dev128_20261225_v1")
    scores = out.with_name(out.name + "_scores")
    report = Path("reports") / out.name
    train = json.loads((out / "manifest.json").read_bytes())
    analysis = json.loads((report / "manifest.json").read_bytes())
    log = Path("decisions/decision_log.jsonl").read_bytes().splitlines(keepends=True)
    entries = [
        (i, json.loads(v)) for i, v in enumerate(log) if b"sedqr_dev128_20261225" in v
    ]
    ((index, decision),) = entries
    assert (
        decision["status"] == "APPROVED"
        and sha(Path(decision["amendment"])) == decision["amendment_sha256"]
    )
    assert (
        hashlib.sha256(b"".join(log[:index])).hexdigest()
        == decision["prior_log_sha256"]
    )
    assert train["access"]["state"] == analysis["access"]["state"] == "dev"
    assert (
        not train["scientific_certification"]
        and not analysis["scientific_certification"]
    )
    assert train["trains"] == 8448 and train["seeds"] == [13, 37, 101]
    assert analysis["inputs"]["parent"] == sha(out / "manifest.json")
    assert analysis["inputs"]["analysis"] == sha(
        Path(__file__).with_name("summarize.py")
    )
    assert train["inputs"]["plans"] == analysis["inputs"]["plans"]
    assert set(train["inputs"]["snapshot_files"]) == {"T01", "T02", "T03"}
    for f, h in train["inputs"]["code"].items():
        assert sha(Path(f)) == h
    for f, h in train["inputs"]["snapshot_files"].items():
        assert (
            sha(
                Path("outputs/m1_prod_dryrun_20261210/snapshots")
                / f
                / "snapshot_edges.parquet"
            )
            == h
        )
    for root, m, size in [(out, train, 257), (Path("."), analysis, 131)]:
        assert len(m["artifacts"]["hashes"]) == size
        for f, h in m["artifacts"]["hashes"].items():
            assert sha(root / f) == h
    with (report / "blocks.csv").open() as fp:
        rows = list(csv.DictReader(fp))
    with (report / "estimates.csv").open() as fp:
        est = list(csv.DictReader(fp))
    link = {
        (
            r["snapshot"],
            r["family"],
            r["replica"],
            int(r["block"]),
            r["arm"],
            r["group"],
            r["method"],
        ): r
        for r in rows
    }
    assert len(link) == len(rows) == 9216 and len(est) == 648
    cells = list(itertools.product(["T01", "T02"], ["random", "degree"], ["A", "B"]))
    domains = set()
    summary = Counter()
    for cell, k in itertools.product(cells, range(16)):
        key = (*cell, k)
        name = "_".join(map(str, key))
        receipt = json.loads((out / (name + ".json")).read_bytes())
        assert receipt["sha256"] == train["artifacts"]["hashes"][name + ".npz"]
        assert receipt["plan"] == train["inputs"]["plans"][name]
        with np.load(out / (name + ".npz"), allow_pickle=False) as src:
            assert len(src.files) == 23
            meta = json.loads(str(src["meta"]))
            assert meta["key"] == list(key)
            domains.update(meta["domains"])
        with np.load(scores / (name + ".npz"), allow_pickle=False) as z:
            v = {a: z[a] for a in z.files}
        d = v["d"]
        g = v["masks"][-1]
        tier = v["tiers"]
        crits = [v["m"] + 2 * v["scale"], v["q"], v["q0"], np.maximum(v["q0"], v["qu"])]
        assert (crits[3] > v["m"]).all() and np.array_equal(g, meta["masks"][-1])
        assert d.min() == 1
        summary["qU_above_q0"] += int((v["qu"] > v["q0"]).sum())
        summary["n"] += len(d)
        for bucket, mask in [
            ("all", d > 0),
            ("0-2", d < 3),
            ("3-5", (d > 2) & (d < 6)),
            ("6+", d >= 6),
            ("1", d == 1),
            ("2", d == 2),
        ]:
            for arm, t, n in [
                ("rw", g == 1, g == 0),
                ("swap", tier == "direct_target", ~np.char.startswith(tier, "direct_")),
                ("growth", d < 0, d > 0),
            ]:
                delta = v[arm + "_delta"]
                for j, crit in enumerate(crits):
                    flag = delta >= crit if j == 0 else delta > crit
                    row = link[key + (arm, bucket, f"M{j}")]
                    assert [
                        int(row[field])
                        for field in ["tp", "targets", "fp", "untouched"]
                    ] == [
                        int((flag & t & mask).sum()),
                        int((t & mask).sum()),
                        int((flag & n & mask).sum()),
                        int((n & mask).sum()),
                    ]
    assert len(domains) == 896
    for a in est:
        for metric, num, den in [("tpr", "tp", "targets"), ("fpr", "fp", "untouched")]:
            if a["arm"] == "growth" and metric == "tpr":
                continue
            rates = []
            chosen = (
                cells
                if a["snapshot"] == "pooled"
                else [(a["snapshot"], a["family"], a["replica"])]
            )
            counts = Counter()
            for cell in chosen:
                vals = [
                    link[cell + (i, a["arm"], a["group"], a["method"])]
                    for i in range(16)
                ]
                for x in vals:
                    counts["hits"] += int(x[num])
                    counts["n"] += int(x[den])
                    counts["blocks"] += int(int(x[den]) > 0)
                available = [int(x[num]) / int(x[den]) for x in vals if int(x[den])]
                if available:
                    rates.append(sum(available) / len(available))
            for field, total in counts.items():
                assert total == int(a[metric + "_" + field])
            assert (
                len(rates) == len(chosen)
                and abs(sum(rates) / len(rates) - float(a[metric + "_rate"])) < 1e-12
            )
            if not a[metric + "_lo"]:
                assert a[metric + "_ci"] == "unavailable"
    # Independent reconstruction of paired equal-cell intervals via counts per draw.
    rng = np.random.default_rng(25012026)
    draws = rng.integers(0, 16, (8, 19999, 16))
    weights = np.array(
        [np.stack([(ix == j).sum(1) for j in range(16)], axis=1) for ix in draws]
    )
    with (report / "paired.csv").open() as fp:
        paired = list(csv.DictReader(fp))
    assert len(paired) == 90
    for r in paired:
        num, den = ("tp", "targets") if r["metric"] == "tpr" else ("fp", "untouched")
        left, right = r["comparison"].split("-")
        means = []
        resamples = []
        for cell, w in zip(cells, weights, strict=True):
            diffs = []
            ok = []
            for i in range(16):
                a, b = [
                    link[cell + (i, r["arm"], r["group"], j)] for j in (left, right)
                ]
                assert a[den] == b[den]
                total = int(a[den])
                diffs.append((int(a[num]) - int(b[num])) / max(1, total))
                ok.append(int(total > 0))
            means.append(sum(diffs) / sum(ok))
            n = w @ np.array(ok)
            resamples.append(
                np.divide(
                    w @ np.array(diffs), n, out=np.full(len(n), np.nan), where=n > 0
                )
            )
        assert abs(sum(means) / 8 - float(r["difference"])) < 1e-12
        if r["lo"]:
            np.testing.assert_allclose(
                np.nanquantile(np.mean(resamples, axis=0), [0.025, 0.975]),
                [float(r["lo"]), float(r["hi"])],
                atol=1e-12,
                rtol=0,
            )
    return dict(
        artifacts=388,
        domains=len(domains),
        block_rows=len(rows),
        estimates=len(est),
        paired=len(paired),
        **summary,
    )


if __name__ == "__main__":
    print(json.dumps(review()))
