"""Read the complete signed-off Role48 archive, verify all receipts and calculate frozen endpoints."""

from __future__ import annotations

import statistics  # noqa: F401  # load stdlib before the repo statistics package
import csv
import json
import sys
from collections import Counter
from pathlib import Path
from itertools import product
from typing import Any

import numpy as np
from run import (
    OUT,
    D,
    CFG,
    a,
    check,
    bind,
    jobs,
    keys,
    name,
    verify,
    save,
    sha256_file,
    sha256_json,
)
import run_b1
from step3.methods import korn_graubard_wilson_ci

sys.path.insert(0, str(D.resolve()))
from models import fit  # noqa: E402

Row = dict[str, Any]
PIN = "46649f96e9aeea56e2fecd529d7ee04dd623deca93a81ae5b0a600311355782c"
METHODS = ("B1", "equal_mass", "QR", "EB", "EB_group")
GROUPS = list(product(CFG["pairs"], CFG["families"], CFG["replicas"]))


def get_data() -> tuple[np.ndarray, np.ndarray, Row]:
    check(sha256_file(OUT / "registration.json") == PIN, "pin")
    manifest = json.loads((OUT / "manifest.json").read_bytes())
    header = json.loads((OUT / "registration.json").read_bytes())
    specs, b = bind()
    check(
        manifest["completed"] == 16128 and manifest["inputs"] == b == header["inputs"],
        "binding",
    )
    check(len(manifest["artifacts"]["hashes"]) == 770, "file count")
    for f, h in manifest["artifacts"]["hashes"].items():
        check(sha256_file(OUT / f) == h, f)
    hits = np.zeros((8, 48, 7, 5, 3), dtype=int)
    means = np.zeros((8, 48, 7, 3))
    unique = set()
    for key in keys():
        g = GROUPS.index(key[:3])
        i = key[-1]
        label = name(key)
        receipt = verify(OUT, key, b)
        _, meta = jobs(specs, key)
        check(header["schedule"][label] == sha256_json(meta), "schedule")
        check(
            [[x["label"], x["seed"]] for x in receipt["jobs"]] == meta["order"], label
        )
        unique.update(x["entities"] for x in receipt["jobs"])
        graph = specs[key[0]][0]
        d = np.array(graph["degree"])
        buckets = np.digitize(d, [3, 6])
        folds = a.cf.stratified_folds(
            graph["entities"], buckets.tolist(), key[0] + "->" + CFG["pairs"][key[0]], 5
        )
        with np.load(OUT / (label + ".npz"), allow_pickle=False) as f:
            check(json.loads(f["meta"].item()) == meta, label)
            pairs = np.stack(
                [
                    run_b1.distance(f[f"{j}_base"], f[f"{j}_growth"], folds)
                    for j in range(7)
                ]
            )
        for j in range(7):
            q = fit(np.delete(pairs, j, axis=0), d)
            for k in range(3):
                mask = buckets == k
                means[g, i, j, k] = pairs[j, mask].mean()
                for h, m in enumerate(METHODS):
                    hits[g, i, j, h, k] = np.count_nonzero(pairs[j, mask] > q[m][mask])
    check(len(unique) == 16128, "duplicate trained entities")
    return means, hits, b


def primary(means: np.ndarray, eb: np.ndarray) -> tuple[list[Row], Row]:
    v = np.concatenate([means, eb], axis=3)
    centered = v - v.mean(axis=2, keepdims=True)
    scale = np.sqrt((centered**2).mean(axis=(1, 2), keepdims=True))
    valid = (scale > 0).all(axis=(1, 2, 3))
    z = (centered / np.where(scale > 0, scale, 1)).mean(axis=3)
    effect = z[:, :, 6].mean(1) * 7 / 6
    raw = np.concatenate(
        (centered[:, :, :, :3], 7 * eb - eb.sum(axis=2, keepdims=True)), axis=3
    )

    def agree(x: np.ndarray) -> np.ndarray:
        return (x[:, ::2] * x[:, 1::2] > 0).sum((1, 2))

    actual = int(agree(raw[:, :, 6].sum(1)[None])[0])
    rng = np.random.default_rng(CFG["permutation_seed"])
    size = CFG["permutations"]
    samples = []
    extreme = 0
    for _ in range(size // 250):
        index = (
            np.arange(8)[None, :, None],
            np.arange(48),
            rng.integers(0, 7, (250, 8, 48)),
        )
        samples.append(z[index].mean(2) * 7 / 6)
        extreme += int((agree(raw[index].sum(2)) >= actual).sum())
    null = np.vstack(samples)
    check(len(null) == size, "permutations")
    rows = []
    for g in range(0, 8, 2):
        r = dict(
            snapshot=GROUPS[g][0], family=GROUPS[g][1], A=effect[g], B=effect[g + 1]
        )
        if valid[g : g + 2].all():
            low = (1 + (null[:, g : g + 2] <= effect[g : g + 2] + 1e-14).sum(0)) / (
                size + 1
            )
            high = (1 + (null[:, g : g + 2] >= effect[g : g + 2] - 1e-14).sum(0)) / (
                size + 1
            )
            adjusted = min(1.0, 8 * min(max(low), max(high)))
            r.update(
                lower_A=low[0],
                lower_B=low[1],
                upper_A=high[0],
                upper_B=high[1],
                adjusted=adjusted,
                status="REPLICATED" if adjusted <= 0.05 else "NOT_ESTABLISHED",
            )
        else:
            r.update(
                lower_A=None,
                lower_B=None,
                upper_A=None,
                upper_B=None,
                adjusted=None,
                status="INCONCLUSIVE",
            )
        rows.append(r)
    return rows, dict(agree=actual, extreme=extreme, p=(1 + extreme) / (size + 1))


def summary(means: np.ndarray, hits: np.ndarray) -> dict[str, list[Row]]:
    comp, joint = primary(means, hits[:, :, :, 3, :])
    cells = []
    effects = []
    for g, (t, f, r) in enumerate(GROUPS):
        n = np.array([250, 33, 13] if t == "T01" else [516, 60, 23])
        y = hits[g] / n
        for h, m in enumerate(METHODS):
            obs = y[:, 6, h, :]
            ci = korn_graubard_wilson_ci(obs[None], n)
            for k in range(3):
                key = dict(snapshot=t, family=f, replica=r, method=m, bucket=k)
                status = (
                    "INSIDE"
                    if ci["inside"][0, k]
                    else "CLEAR_FAIL"
                    if ci["outside"][0, k]
                    else "INCONCLUSIVE"
                )
                cells.append(
                    dict(
                        **key,
                        hits=int(hits[g, :, 6, h, k].sum()),
                        n=int(48 * n[k]),
                        rate=obs[:, k].mean(),
                        lo=ci["left"][0, k] if ci["valid"][0, k] else None,
                        hi=ci["right"][0, k] if ci["valid"][0, k] else None,
                        status=status,
                    )
                )
                x = y[:, :, h, k]
                diff = x - y[:, :, 0, k]
                for what, v in (
                    ("rotated", x.mean(1)),
                    ("position", x[:, 6] - x[:, :6].mean(1)),
                    ("vs_B1", diff.mean(1)),
                    ("interaction", diff[:, 6] - diff[:, :6].mean(1)),
                ):
                    radius = 2.01174051 * v.std(ddof=1) / np.sqrt(48)
                    effects.append(
                        dict(
                            **key,
                            contrast=what,
                            estimate=v.mean(),
                            lo=v.mean() - radius if radius > 1e-12 else None,
                            hi=v.mean() + radius if radius > 1e-12 else None,
                        )
                    )
    return dict(primary=comp, agreement=[joint], cells=cells, effects=effects)


def main(dest: Path) -> None:
    check(not dest.exists(), "fresh folder required")
    means, hits, binding = get_data()
    tables = summary(means, hits)
    dest.mkdir(parents=True, exist_ok=False)
    with (dest / "observations.npz").open("xb") as stream:
        np.savez(stream, means=means, hits=hits)
    for title, rows in tables.items():
        with (dest / (title + ".csv")).open("x", encoding="utf8", newline="") as f:
            w = csv.DictWriter(f, fieldnames=list(rows[0]))
            w.writeheader()
            w.writerows(rows)
    report = [
        "# Role48 · Kết quả đối chứng âm Dev",
        "",
        "Đã kiểm tra 384 khối, 16.128 lượt học và 2.688 cặp. Cặp số 6 là đánh giá chính. Các lượt xoay chỉ dùng chẩn đoán.",
        "",
        "## Sai lệch vị trí lặp lại giữa A và B",
        "",
        "| Mốc | Họ | Hiệu A | Hiệu B | p hiệu chỉnh | Kết luận |",
        "|---|---|---:|---:|---:|---|",
    ]
    for row in tables["primary"]:
        report.append(
            "| {snapshot} | {family} | {A:.4f} | {B:.4f} | {adjusted} | {status} |".format(
                **row
            )
        )
    joint = tables["agreement"][0]
    report += [
        "",
        f"Đồng thuận dấu ở {joint['agree']}/24 đối chiếu, p hoán vị mô tả {joint['p']:.5f}.",
        "",
        "## Hiệu chuẩn theo nhóm bậc gốc",
        "",
        "| Phương án | Đạt | Chưa kết luận | Trượt rõ |",
        "|---|---:|---:|---:|",
    ]
    for m in METHODS:
        c = Counter(r["status"] for r in tables["cells"] if r["method"] == m)
        report.append(
            f"| {m} | {c['INSIDE']} | {c['INCONCLUSIVE']} | {c['CLEAR_FAIL']} |"
        )
    report += [
        "",
        "## EB chính và đối chiếu cơ chế",
        "",
        "Các hiệu tính bằng điểm phần trăm. Đổi trọng số là trung bình equal_mass trừ B1 qua bảy vị trí. Hiệu vị trí là cặp 6 trừ trung bình sáu cặp còn lại.",
        "",
        "| Mốc, họ, lần, bậc | EB | CI 95% | Đổi trọng số | Vị trí B1 | Vị trí EB |",
        "|---|---:|---:|---:|---:|---:|",
    ]
    for r in tables["cells"]:
        if r["method"] != "EB":
            continue
        vals = {
            (v["method"], v["contrast"]): v["estimate"] * 100
            for v in tables["effects"]
            if all(r[k] == v[k] for k in ("snapshot", "family", "replica", "bucket"))
        }
        interval = "thiếu" if r["lo"] is None else f"{r['lo']:.2%} – {r['hi']:.2%}"
        report.append(
            f"| {r['snapshot']} {r['family']} {r['replica']} {r['bucket']} | {r['rate']:.2%} | {interval} | {vals['equal_mass', 'vs_B1']:+.2f} | {vals['B1', 'position']:+.2f} | {vals['EB', 'position']:+.2f} |"
        )
    report += [
        "",
        "Xem effects.csv để đọc CI ghép cặp và tương tác. Chưa kiểm tra can thiệp dương, panel, T07 hay tập khóa. Không cấp chứng nhận G3.",
    ]
    (dest / "REPORT.md").write_text("\n".join(report) + "\n", encoding="utf8")
    src = json.loads((OUT / "manifest.json").read_bytes())
    binding["training_manifest"] = sha256_file(OUT / "manifest.json")
    binding["analysis"] = sha256_file(Path(__file__))
    binding["config_hash"] = sha256_json(
        [binding["config_hash"], binding["analysis"], PIN]
    )
    src.update(
        experiment_id=dest.name,
        inputs=binding,
        git=a.get_git_info(Path.cwd()),
        seed=CFG["permutation_seed"],
        access=dict(
            state="dev", timestamp=a.utc_now_iso(), actor_or_runner="analysis.py"
        ),
        artifacts=dict(hashes={p.name: sha256_file(p) for p in dest.iterdir()}),
    )
    save(dest / "manifest.json", src)


if __name__ == "__main__":
    main(Path(sys.argv[1]))
