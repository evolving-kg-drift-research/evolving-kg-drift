"""Dedicated analysis pipeline for the fresh GPU.7.2 ROLE48 archive.

Reuses the exact frozen statistical formulas and D6-D10 criteria from locked
research_notes/M2-ROLE48-20261220/analysis.py without modifying it, and adds
GPU residency provenance checks plus optional read-only cross-archive parity
verification against the preserved CPU archive.
"""

from __future__ import annotations

import statistics  # noqa: F401  # load stdlib before repo src/statistics

import argparse
import csv
import hashlib
import json
import sys
from collections import Counter
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
ROLE_DIR = ROOT / "research_notes/M2-ROLE48-20261220"
for _p in (str(HERE), str(ROLE_DIR)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import analysis as locked_analysis  # noqa: E402
import numpy as np  # noqa: E402
import role48_gpu as g8  # noqa: E402
import run_b1  # noqa: E402

Row = dict[str, Any]
METHODS = locked_analysis.METHODS
GROUPS = locked_analysis.GROUPS
fit = locked_analysis.fit
primary = locked_analysis.primary
summary = locked_analysis.summary
check = g8.check
sha256_file = g8.sha256_file
sha256_json = g8.sha256_json


def _verify_gpu_residency(receipt: Row, label: str) -> None:
    check(
        receipt.get("backend") == "cuda_gpu72",
        f"unexpected backend in {label}: {receipt.get('backend')!r}",
    )
    vt = receipt.get("vram_transfers")
    check(isinstance(vt, dict), f"missing vram_transfers in {label}")
    check(
        vt.get("weight_h2d") == 4
        and vt.get("weight_dtoh") == 4
        and vt.get("slot_h2d") == 80
        and vt.get("loss_dtoh") == 2,
        f"invalid vram_transfers in {label}: {vt}",
    )


def get_data(out: Path, pin: str) -> tuple[np.ndarray, np.ndarray, Row]:
    resolved = out.resolve()
    reg_path = resolved / "registration.json"
    check(sha256_file(reg_path) == pin, "registration pin mismatch")
    manifest = json.loads((resolved / "manifest.json").read_bytes())
    header = json.loads(reg_path.read_bytes())
    specs, b = g8._bind_gpu()
    check(manifest.get("completed") == 16128, "incomplete manifest")
    check(manifest.get("mode") == "fresh", "expected fresh GPU archive")
    check(
        manifest.get("inputs") == b == header["inputs"],
        "binding mismatch",
    )
    check(header.get("config") == g8.role.CFG, "config mismatch")
    hashes = manifest["artifacts"]["hashes"]
    check(len(hashes) == 770, f"expected 770 artifacts, got {len(hashes)}")
    for fname, expected_sha in hashes.items():
        check(sha256_file(resolved / fname) == expected_sha, f"artifact {fname}")

    hits = np.zeros((8, 48, 7, 5, 3), dtype=int)
    means = np.zeros((8, 48, 7, 3))
    unique: set[str] = set()
    for key in g8.role.keys():
        g = GROUPS.index(key[:3])
        i = key[-1]
        label = g8.role.name(key)
        receipt = g8._verify_block(resolved, key, b["config_hash"])
        _verify_gpu_residency(receipt, label)
        _, meta = g8.role.jobs(specs, key)
        check(header["schedule"][label] == sha256_json(meta), f"schedule {label}")
        check(
            [[x["label"], x["seed"]] for x in receipt["jobs"]] == meta["order"],
            f"order {label}",
        )
        unique.update(x["entities"] for x in receipt["jobs"])
        graph = specs[key[0]][0]
        d = np.array(graph["degree"])
        buckets = np.digitize(d, [3, 6])
        folds = g8.a.cf.stratified_folds(
            graph["entities"],
            buckets.tolist(),
            key[0] + "->" + g8.role.CFG["pairs"][key[0]],
            5,
        )
        with np.load(resolved / (label + ".npz"), allow_pickle=False) as f:
            check(json.loads(f["meta"].item()) == meta, f"meta {label}")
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


def compare_preserved_cpu(
    gpu_out: Path,
    cpu_out: Path,
    cpu_pin: str = g8.SOURCE_REG_PIN,
) -> Row:
    """Verify bit-exact agreement on every contiguous completed block in cpu_out."""
    gpu_dir = gpu_out.resolve()
    cpu_dir = cpu_out.resolve()
    cpu_reg_path = cpu_dir / "registration.json"
    check(sha256_file(cpu_reg_path) == cpu_pin, "cpu registration pin mismatch")
    cpu_header = json.loads(cpu_reg_path.read_bytes())
    cpu_binding = cpu_header["inputs"]

    compared: list[str] = []
    block_hashes: dict[str, str] = {}
    for key in g8.role.keys():
        bname = g8.role.name(key)
        cpu_npz = cpu_dir / f"{bname}.npz"
        cpu_json = cpu_dir / f"{bname}.json"
        if not (cpu_npz.is_file() and cpu_json.is_file()):
            break
        cpu_rec = g8.role.verify(cpu_dir, key, cpu_binding)
        gpu_rec = json.loads((gpu_dir / f"{bname}.json").read_bytes())
        check(
            gpu_rec.get("sha256") == sha256_file(gpu_dir / f"{bname}.npz"),
            f"gpu npz hash {bname}",
        )
        cpu_jobs = {(j["label"], j["seed"]): j for j in cpu_rec["jobs"]}
        gpu_jobs = {(j["label"], j["seed"]): j for j in gpu_rec["jobs"]}
        check(set(cpu_jobs) == set(gpu_jobs) and len(cpu_jobs) == 42, f"jobs {bname}")
        for jk, cj in cpu_jobs.items():
            gj = gpu_jobs[jk]
            check(
                cj["entities"] == gj["entities"]
                and cj["relations"] == gj["relations"],
                f"cpu/gpu weight hash mismatch {bname} {jk}",
            )
        with (
            np.load(cpu_npz, allow_pickle=False) as cf,
            np.load(gpu_dir / f"{bname}.npz", allow_pickle=False) as gf,
        ):
            check(set(cf.files) == set(gf.files), f"npz files {bname}")
            check(
                json.loads(cf["meta"].item()) == json.loads(gf["meta"].item()),
                f"npz meta {bname}",
            )
            h = hashlib.sha256()
            for fname in sorted(x for x in cf.files if x != "meta"):
                ca = cf[fname]
                ga = gf[fname]
                check(
                    ca.dtype == ga.dtype == np.float64 and ca.shape == ga.shape,
                    f"array layout {bname} {fname}",
                )
                check(
                    bool(np.array_equal(ca.view(np.uint64), ga.view(np.uint64))),
                    f"bit mismatch {bname} {fname}",
                )
                h.update(ga.tobytes())
            block_hashes[bname] = h.hexdigest()
        compared.append(bname)

    check(len(compared) > 0, "no completed CPU blocks found to compare")
    return dict(
        cpu_archive=str(cpu_dir),
        cpu_pin=cpu_pin,
        blocks_compared=len(compared),
        models_compared=42 * len(compared),
        bit_exact_matches=42 * len(compared),
        first_block=compared[0],
        last_block=compared[-1],
        comparison_sha256=sha256_json(block_hashes),
    )


def run_analysis(
    out: Path,
    pin: str,
    dest: Path,
    *,
    cpu_archive: Path | None = None,
) -> Row:
    resolved_out = out.resolve()
    resolved_dest = dest.resolve()
    check(not resolved_dest.exists(), "fresh folder required")

    means, hits, binding = get_data(resolved_out, pin)
    tables = summary(means, hits)
    cpu_check: Row | None = None
    if cpu_archive is not None:
        cpu_check = compare_preserved_cpu(resolved_out, cpu_archive)

    resolved_dest.mkdir(parents=True, exist_ok=False)
    with (resolved_dest / "observations.npz").open("xb") as stream:
        np.savez(stream, means=means, hits=hits)
    for title, rows in tables.items():
        with (resolved_dest / (title + ".csv")).open("x", encoding="utf8", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=list(rows[0]))
            writer.writeheader()
            writer.writerows(rows)

    report = [
        "# Role48 (GPU.7.2 Fresh) · Kết quả đối chứng âm Dev",
        "",
        "Đã kiểm tra 384 khối, 16.128 lượt học và 2.688 cặp trên cùng backend GPU.7.2 (`cuda_gpu72`). Cặp số 6 là đánh giá chính. Các lượt xoay chỉ dùng chẩn đoán.",
        "",
    ]
    if cpu_check is not None:
        report += [
            "## Đối chiếu chéo với archive CPU gốc được bảo toàn",
            "",
            f"- Archive CPU: `{cpu_check['cpu_archive']}` (PIN `{cpu_check['cpu_pin']}`).",
            f"- Số khối đã đối chiếu liên tiếp: **{cpu_check['blocks_compared']}** (`{cpu_check['first_block']}` → `{cpu_check['last_block']}`).",
            f"- Khớp từng bit: **{cpu_check['bit_exact_matches']}/{cpu_check['models_compared']}** mô hình (`comparison_sha256 = {cpu_check['comparison_sha256']}`).",
            "",
        ]
    report += [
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
        cnt = Counter(r["status"] for r in tables["cells"] if r["method"] == m)
        report.append(
            f"| {m} | {cnt['INSIDE']} | {cnt['INCONCLUSIVE']} | {cnt['CLEAR_FAIL']} |"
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
            f"| {r['snapshot']} {r['family']} {r['replica']} {r['bucket']} | "
            f"{r['rate']:.2%} | {interval} | {vals['equal_mass', 'vs_B1']:+.2f} | "
            f"{vals['B1', 'position']:+.2f} | {vals['EB', 'position']:+.2f} |"
        )
    report += [
        "",
        "Xem effects.csv để đọc CI ghép cặp và tương tác. Chưa kiểm tra can thiệp dương, panel, T07 hay tập khóa. Không cấp chứng nhận G3.",
    ]
    (resolved_dest / "REPORT.md").write_text("\n".join(report) + "\n", encoding="utf8")

    src = json.loads((resolved_out / "manifest.json").read_bytes())
    binding["training_manifest"] = sha256_file(resolved_out / "manifest.json")
    binding["analysis_gpu"] = sha256_file(Path(__file__))
    binding["locked_analysis_py"] = sha256_file(ROLE_DIR / "analysis.py")
    binding["registration_pin"] = pin
    binding["config_hash"] = sha256_json(
        [
            binding["config_hash"],
            binding["analysis_gpu"],
            binding["locked_analysis_py"],
            pin,
        ]
    )
    manifest: Row = dict(
        src,
        experiment_id=resolved_dest.name,
        inputs=binding,
        cpu_cross_check=cpu_check,
        git=g8.a.get_git_info(ROOT),
        seed=g8.role.CFG["permutation_seed"],
        access=dict(
            state="dev",
            timestamp=g8.a.utc_now_iso(),
            actor_or_runner="analysis_gpu.py",
        ),
        artifacts=dict(
            hashes={p.name: sha256_file(p) for p in sorted(resolved_dest.iterdir())}
        ),
    )
    g8._save_exclusive(resolved_dest / "manifest.json", manifest)
    return manifest


def main() -> None:
    parser = argparse.ArgumentParser(description="Analyze fresh GPU.7.2 ROLE48 archive")
    parser.add_argument("--out", type=Path, required=True)
    parser.add_argument("--pin", type=str, required=True)
    parser.add_argument("--dest", type=Path, required=True)
    parser.add_argument("--cpu-archive", type=Path, default=None)
    args = parser.parse_args()
    run_analysis(args.out, args.pin, args.dest, cpu_archive=args.cpu_archive)
    print(json.dumps(dict(ok=True, dest=str(args.dest))))


if __name__ == "__main__":
    main()
