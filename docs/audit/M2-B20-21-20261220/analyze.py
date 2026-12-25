"""Read-only B1 diagnostics. Run from repository root, with a fresh output directory."""

from __future__ import annotations

import csv
import json
import platform
import subprocess
import sys
from collections import Counter
from datetime import datetime, timezone
from hashlib import sha256
from pathlib import Path
from typing import Any

import matplotlib
import numpy as np
import pyarrow
import pyarrow.parquet as pq

sys.path.insert(0, "reports/defense")
from demo import inputs, require  # noqa: E402
from verify_vectors import distances  # noqa: E402

B = "outputs/b1_dev_screen_20261215_v1/"
P3 = "reports/figures_c/p3/"
PAIRS = {"T01": "T02", "T02": "T03", "T05": "T06"}
Row = dict[str, Any]


def digest(path: Path) -> str:
    return sha256(path.read_bytes()).hexdigest()


def extract(files: dict[str, Path]) -> dict[str, np.ndarray]:
    manifest = json.loads(files[B + "manifest.json"].read_bytes())
    hashes = manifest["artifacts"]["hashes"]
    folder = files[B + "manifest.json"].parent
    result = {}
    for start, end in PAIRS.items():
        path = files[
            f"outputs/m1_prod_dryrun_20261210/snapshots/{start}/snapshot_edges.parquet"
        ]
        rows = pq.read_table(path, columns=["subject_id", "object_id"]).to_pylist()
        degrees = Counter(x for row in rows for x in row.values())
        ids = sorted(degrees)
        degree = np.array([degrees[x] for x in ids])
        buckets = np.digitize(degree, [3, 6])
        folds = np.empty(len(ids), dtype=int)
        for k in range(3):
            ix = np.flatnonzero(buckets == k)
            keys = [
                sha256(f"s5-fold|{start}->{end}|{ids[i]}".encode()).hexdigest()
                for i in ix
            ]
            folds[ix[np.argsort(keys)]] = np.arange(len(ix)) % 5
        for fam in ("degree", "random"):
            for rep in "AB":
                for j in range(16):
                    key = f"{start}_{fam}_{rep}_{j}"
                    f = folder / (key + ".npz")
                    require(digest(f) == hashes[f.name], key)
                    with np.load(f, allow_pickle=False) as raw:
                        ds = np.array(
                            [
                                distances(raw[f"{i}_base"], raw[f"{i}_growth"], folds)
                                for i in range(7)
                            ]
                        )
                        q = raw["growth"][:, 3]
                        require(bool(np.isfinite(ds).all()), key)
                        np.testing.assert_allclose(
                            ds[6], raw["growth"][:, 0], atol=1e-12, rtol=0
                        )
                        np.testing.assert_array_equal(ds[6] > q, raw["growth"][:, 4])
                        result[key] = np.vstack((degree, ds, q))
        print(start, len(result), flush=True)
    return result


def summarize(arrays: Any, files: dict[str, Path]) -> dict[str, list[Row]]:
    blocks = []
    cells = []
    degrees = []
    p3 = {
        r["key"]: r
        for r in csv.DictReader(
            files[P3 + "rq2_calibration.csv"].read_text().splitlines()
        )
    }
    raw = json.loads(files[B + "blocks.json"].read_bytes())
    for t in PAIRS:
        for fam in ("degree", "random"):
            for rep in "AB":
                label = f"{t}/{fam}/{rep}"
                arr = np.stack([arrays[f"{t}_{fam}_{rep}_{i}"] for i in range(16)])
                d = arr[0, 0].astype(int)
                require(bool((arr[:, 0] == d).all()), label)
                b = np.digitize(d, [3, 6])
                cal, ev, q = arr[:, 1:7], arr[:, 7], arr[:, 8]
                cf, ef = cal > q[:, None, :], ev > q
                for degree in np.unique(d):
                    mask = d == degree
                    cv = cal[:, :, mask]
                    v = ev[:, mask]
                    row = dict(
                        group=label,
                        degree=degree,
                        ids=mask.sum(),
                        cal_n=cv.size,
                        eval_n=v.size,
                        cal_rate=cf[:, :, mask].mean(),
                        eval_rate=ef[:, mask].mean(),
                        mean_threshold=q[:, mask].mean(),
                    )
                    for phase, values in (("cal", cv), ("eval", v)):
                        for p in (5, 25, 50, 75, 90, 95, 99):
                            row[f"{phase}_p{p}"] = np.quantile(
                                values, p / 100, method="inverted_cdf"
                            )
                    degrees.append(row)
                for k in range(3):
                    key = f"{label}/cal/{k}"
                    ix = b == k
                    pool = np.ones_like(ix) if t == "T01" else (b > 0 if k else b == 0)
                    require(pool.sum() > 50 and (pool[ix]).all(), key)
                    c = cal[:, :, ix]
                    e = ev[:, ix]
                    base = cf[:, :, pool].mean((1, 2))
                    cp = cf[:, :, ix].mean((1, 2))
                    ep = ef[:, ix].mean(1)

                    def quant(v: np.ndarray, percent: float) -> np.ndarray:
                        return np.quantile(
                            v.reshape(16, -1), percent, axis=1, method="inverted_cdf"
                        )

                    stats = dict(
                        pool=base,
                        cal=cp,
                        eval=ep,
                        rounding=base - 0.05,
                        mix=cp - base,
                        shift=ep - cp,
                        pool_shift=ef[:, pool].mean(1) - base,
                        mean_shift=e.mean(1) - c.mean((1, 2)),
                        superiority=(
                            (e[:, None, :] > c) + 0.5 * (e[:, None, :] == c)
                        ).mean((1, 2)),
                        cal_median=quant(c, 0.5),
                        eval_median=quant(e, 0.5),
                        cal_p95=quant(c, 0.95),
                        eval_p95=quant(e, 0.95),
                        threshold=q[:, ix].mean(1),
                        q_gap=quant(c, 0.95) - q[:, ix].mean(1),
                    )
                    np.testing.assert_allclose(
                        ep - 0.05,
                        stats["rounding"] + stats["mix"] + stats["shift"],
                        atol=1e-14,
                    )
                    for i in range(16):
                        original = raw[f"{t}_{fam}_{rep}_{i}.npz"][f"cal/{k}"]
                        require([ep[i], ix.sum()] == original, key)
                        blocks.append(
                            dict(
                                key=key,
                                block=i,
                                **{name: x[i] for name, x in stats.items()},
                            )
                        )
                    r = p3[key]
                    require(
                        int(r["hits"]) == ef[:, ix].sum() and int(r["n"]) == e.size, key
                    )
                    record = dict(
                        key=key,
                        status=r["status"],
                        ids=ix.sum(),
                        pool_ids=pool.sum(),
                        cal_hits=cf[:, :, ix].sum(),
                        eval_hits=ef[:, ix].sum(),
                    )
                    for name, x in stats.items():
                        record[name] = x.mean()
                        if name in (
                            "mix",
                            "shift",
                            "mean_shift",
                            "superiority",
                            "pool_shift",
                            "q_gap",
                        ):
                            half = 2.13144955 * x.std(ddof=1) / 4
                            record[name + "_lo"] = (
                                x.mean() - half if half > 1e-12 else None
                            )
                            record[name + "_hi"] = (
                                x.mean() + half if half > 1e-12 else None
                            )
                            record[name + "_positive"] = np.count_nonzero(
                                x > (0.5 if name == "superiority" else 0)
                            )
                    cells.append(record)
    require(len(blocks) == 576 and len(cells) == len(p3) == 36, "coverage")
    return {"cells": cells, "blocks": blocks, "degree": degrees}


def save(out: Path, tables: dict[str, list[Row]]) -> None:
    out.mkdir(parents=True, exist_ok=False)
    for name, rows in tables.items():
        with (out / (name + ".csv")).open("x", encoding="utf8", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=list(rows[0]))
            writer.writeheader()
            writer.writerows(rows)


def figures(out: Path, tables: dict[str, list[Row]]) -> None:
    matplotlib.use("Agg")
    import matplotlib.pyplot as plt

    teal, red, navy = "#00766e", "#bc4326", "#163453"
    plt.rcParams.update(
        {
            "font.size": 10,
            "text.color": navy,
            "axes.labelcolor": navy,
            "axes.spines.top": False,
            "axes.spines.right": False,
            "axes.edgecolor": "#bcc8d0",
        }
    )
    fig, axes = plt.subplots(3, 2, figsize=(12, 9), sharex=True)
    for i, t in enumerate(PAIRS):
        for j, f in enumerate(("degree", "random")):
            ax = axes[i, j]
            for rep, marker in (("A", "o"), ("B", "x")):
                sub = [r for r in tables["degree"] if r["group"] == f"{t}/{f}/{rep}"]
                for name, col in (
                    ("cal_p95", teal),
                    ("mean_threshold", red),
                    ("cal_p50", navy),
                ):
                    for r in sub:
                        ax.scatter(
                            r["degree"],
                            r[name],
                            s=12 + 8 * np.log2(r["ids"]),
                            marker=marker,
                            color=col,
                            alpha=0.8,
                        )
            ax.set_xscale("log", base=2)
            ax.set_xticks([1, 2, 4, 8, 16, 32, 64], labels=[1, 2, 4, 8, 16, 32, 64])
            ax.grid(axis="y", alpha=0.2)
            ax.set_title(
                t + ("   •   Thiên lệch bậc" if not j else "   •   Ngẫu nhiên"),
                loc="left",
            )
            if i == 2:
                ax.set_xlabel("Bậc thực thể (thang log₂)")
    fig.suptitle(
        "Phân bố nhiễu theo từng mức bậc", fontsize=18, fontweight="bold", y=0.98
    )
    for x, s, c in (
        (0.08, "Trung vị nền", navy),
        (0.25, "P95 nền", teal),
        (0.38, "Q95 B1 trung bình", red),
        (0.61, "●  Lần A     ×  Lần B     ·     Điểm lớn có nhiều ID hơn", navy),
    ):
        fig.text(x, 0.926, s, color=c)
    fig.tight_layout(rect=(0.01, 0.02, 0.99, 0.91), h_pad=1.5)
    fig.savefig(out / "degree.png", dpi=160)
    plt.close(fig)
    fig, axes = plt.subplots(1, 2, figsize=(12, 8), sharey=True)
    sub = [
        r
        for r in tables["cells"]
        if r["key"].endswith("/2")
        or (r["key"].startswith("T02") and r["key"].endswith("/1"))
    ]
    for ax, name, title, c in zip(
        axes,
        ("mix", "shift"),
        ("Nhóm trừ nền gộp", "Đánh giá trừ hiệu chuẩn"),
        (teal, red),
    ):
        ax.axvline(0, color=navy, lw=0.8)
        for i, r in enumerate(sub):
            if i % 2 == 0:
                ax.axhspan(
                    i - 0.5,
                    i + 1.5,
                    color="#eff4f6",
                    zorder=-2 if i % 4 == 0 else -3,
                    alpha=1 if i % 4 == 0 else 0,
                )
            if r[name + "_lo"] is not None:
                ax.plot(
                    [100 * r[name + "_lo"], 100 * r[name + "_hi"]],
                    [i, i],
                    color=c,
                    lw=1.6,
                )
            ax.scatter(100 * r[name], i, color=c, s=34)
        ax.set_title(title, fontsize=14)
        ax.set_xlabel("Chênh lệch (điểm phần trăm)")
        ax.grid(axis="x", alpha=0.18)
    labels = []
    for r in sub:
        t, f, rep, _, b = r["key"].split("/")
        labels.append(
            f"{t}   {'theo bậc' if f == 'degree' else 'ngẫu nhiên'}   {rep}   {'hub' if b == '2' else '3–5'}"
            + ("  *" if r["status"] == "CLEAR_FAIL" else "")
        )
    axes[0].set_yticks(range(len(labels)), labels)
    axes[0].invert_yaxis()
    fig.suptitle(
        "Sai lệch đã có trong nền hay xuất hiện khi đổi mẫu?",
        fontsize=17,
        fontweight="bold",
    )
    fig.text(
        0.04,
        0.92,
        "Toàn bộ ô hub và nhóm 3–5 tại T02   •   * ô trượt B1   •   Đoạn ngang là CI t 95% từ 16 chênh lệch theo khối",
    )
    fig.tight_layout(rect=(0.01, 0.02, 0.99, 0.91))
    fig.savefig(out / "contrasts.png", dpi=160)
    plt.close(fig)


def main(out: Path) -> None:
    require(not out.exists(), "Use a new output directory")
    files = inputs()
    data = extract(files)
    tables = summarize(data, files)
    save(out, tables)
    figures(out, tables)
    p3 = json.loads(files[P3 + "manifest.json"].read_bytes())
    b1 = json.loads(files[B + "manifest.json"].read_bytes())
    src = {p: digest(f) for p, f in files.items()}
    for p in [
        "reports/defense/demo.py",
        "reports/defense/verify_vectors.py",
        "reports/scope_c/sources.json",
        Path(__file__).resolve().relative_to(Path.cwd()).as_posix(),
    ]:
        src[p] = digest(Path(p))
    config = dict(
        b1=b1["config"],
        pairs=PAIRS,
        block_t=2.13144955,
        quantile="inverted_cdf",
        mode="B1 diagnostics only",
    )

    def hashed(x: Row) -> str:
        return sha256(json.dumps(x, sort_keys=True).encode()).hexdigest()

    manifest = dict(
        experiment_id=out.name,
        protocol_version=p3["protocol_version"],
        git=dict(
            commit=subprocess.check_output(
                ["git", "rev-parse", "HEAD"], text=True
            ).strip(),
            dirty_state=bool(subprocess.check_output(["git", "status", "--short"])),
        ),
        inputs={
            **p3["inputs"],
            "files": src,
            "data_hash": hashed(src),
            "config_hash": hashed(config),
        },
        seed=None,
        training_seeds=b1["config"]["seeds"],
        config=config,
        environment=dict(
            python=platform.python_version(),
            os=platform.platform(),
            numpy=np.__version__,
            pyarrow=pyarrow.__version__,
            matplotlib=matplotlib.__version__,
        ),
        hardware=dict(cpu=platform.processor(), ram=None),
        access=dict(
            state="dev",
            timestamp=datetime.now(timezone.utc).isoformat(),
            actor_or_runner="analyze.py",
        ),
        artifacts=dict(hashes={p.name: digest(p) for p in sorted(out.iterdir())}),
    )
    with (out / "manifest.json").open("x", encoding="utf8") as f:
        json.dump(manifest, f, indent=2)
    print({k: len(v) for k, v in tables.items()})


if __name__ == "__main__":
    main(Path(sys.argv[1]))
