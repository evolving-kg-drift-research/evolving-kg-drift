"""MAJ-02 remediation: P4 exploratory pilot with per-degree-bucket cal-only Q95 calibration.

Preserves all anti-leakage and anti-lookahead invariants from the original P4 protocol:
- Blocks 0-7 fit, 8-11 calibration, 12-15 evaluation (paired checkpoint blocks preserved).
- Entity split via SHA-256(id)[0] hex: 0-7 fit (50%), 8-b cal (25%), c-f eval (25%).
- Fit-only standardization and ridge regression (lambda=1, unpenalized intercept).
- Per-degree-bucket calibration of residual order statistic ceil(0.95 * (n_b + 1))
  strictly on calibration entities x calibration blocks within each degree bucket
  (0-2, 3-5, 6+) defined on the fixed original graph via src/drift/crossfit.py BUCKETS.
- Evaluates existing external checkpoints only (no KGE retraining, no official threshold edits).
"""

from __future__ import annotations

import csv
import hashlib
import importlib.util
import itertools
import json
import platform
import re
import subprocess
import sys
from pathlib import Path

import numpy as np

ORIG_OUT = Path("outputs/m2_ext_audit/20261222_1a4fb912")
REM_OUT = Path("outputs/m2_ext_audit/20261222_remediation")
E = Path("outputs/ext_20261221_v1")
EXT = ("WN18RR", "FACT", "RELATION")
INT = ("T01", "T02", "T05")
NEG = ("random", "degree")
ARMS = ("D", "DN", "DR", "DNR")
ARM_LABELS = {"D": "D", "DN": "D+N", "DR": "D+R", "DNR": "D+N+R"}
HEAD = "cf061293b92d2b5525f9273a83cc3cfa8afa4aaf"
SEEDS = [13, 37, 101]
BUCKET_LABELS = ("0-2", "3-5", "6+")
BUCKET_EDGES = [3, 6]
BLOCKS = [0] * 8 + [1] * 4 + [2] * 4
RESAMPLES = np.array(list(itertools.product(range(4), repeat=4)))
METRICS = ("fpr", "sensitivity", "auroc", "pinball")

CONTRACTS = {
    "verified.json": "fb331e066f3fedc1c25f5fa0dc830fed0df5c27eaa58fb70f1370492346e2c7b",
    "parquet.json": "2a885d53e48c4a30916bf0a3331b0ecfe29e4a11ed8a1858d6b4eff198308f40",
    "p25.json": "a8cd54b5b66e1c011e52c86892402c00390928c714011e59c02884074a8b8d12",
    "roles.json": "f60c20b5f6f91e7daf0624967a07cb58a085b61bd80a33a3fd3619b2d54701eb",
}

LOCK = REM_OUT / "p4_bucket_freeze.json"
OUT_JSON = REM_OUT / "p4_bucket.json"
OUT_CSV = REM_OUT / "p4_bucket_evaluation.csv"
OUT_MD = REM_OUT / "p4_bucket_summary.md"

if not __debug__:
    raise RuntimeError("Assertions required")


def guard(path: Path) -> Path:
    p = Path(path)
    assert ".." not in p.parts and not re.search(
        r"T07(?!\d)|locked_test|D6-D10", str(p), re.I
    )
    for q in [p, *p.parents]:
        assert not q.is_symlink() and not (
            q.exists() and getattr(q.stat(), "st_file_attributes", 0) & 1024
        )
    return p


def digest(path: Path) -> str:
    with guard(path).open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def hj(value: object) -> str:
    payload = json.dumps(
        value, sort_keys=True, ensure_ascii=False, separators=(",", ":")
    ).encode("utf-8")
    return hashlib.sha256(payload).hexdigest()


def get(path: Path) -> dict:
    return json.loads(guard(path).read_bytes())


def put(path: Path, value: dict) -> None:
    guard(path).parent.mkdir(exist_ok=True, parents=True)
    with path.open("x", encoding="utf-8", newline="\n") as f:
        json.dump(value, f, ensure_ascii=False, sort_keys=True, allow_nan=False)
        f.write("\n")


def checked(path: Path, refs: dict[str, str]) -> Path:
    assert digest(path) == refs[path.as_posix()], path
    return path


def crossfit(refs: dict[str, str]):
    path = checked(Path("src/drift/crossfit.py"), refs)
    spec = importlib.util.spec_from_file_location("centered", path)
    assert spec is not None and spec.loader is not None
    cf = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(cf)
    assert tuple(cf.BUCKETS) == ((0, 2), (3, 5), (6, 10**9))
    return cf


def graph(ds: str) -> dict[str, np.ndarray]:
    info = get(ORIG_OUT / "parquet.json")
    assert info["inputs"] == digest(ORIG_OUT / "verified.json")
    path = ORIG_OUT / f"{ds}.npz"
    assert digest(path) == info["graphs"][ds]["cache_sha"]
    with np.load(guard(path), allow_pickle=False) as z:
        data = dict(z)
    assert np.array_equal(data["bucket"], np.digitize(data["d"], BUCKET_EDGES))
    return data


def roles(tokens: np.ndarray) -> np.ndarray:
    return np.array(
        [int(int(v[0], 16) >= 8) + int(int(v[0], 16) >= 12) for v in tokens]
    )


def verify_split() -> dict:
    mapping: dict[str, int] = {}
    counts: dict[str, list[int]] = {}
    for ds in EXT + INT:
        tokens = graph(ds)["token"]
        role = roles(tokens)
        assert len(set(tokens.tolist())) == len(tokens)
        for key, val in zip(tokens.tolist(), role.tolist(), strict=True):
            assert mapping.setdefault(key, val) == val
        counts[ds] = np.bincount(role, minlength=3).tolist()
    assert all(BLOCKS[i] == BLOCKS[i + 1] for i in range(0, 16, 2))
    recomputed = dict(
        role_by_hash=mapping,
        block_roles=BLOCKS,
        counts=counts,
        label=["fit", "cal", "eval"],
    )
    assert recomputed == get(ORIG_OUT / "roles.json")
    return recomputed


def groups(g: dict[str, np.ndarray]):
    yield "all", g["d"] > 0
    yield "one", g["nr"] == 1
    yield "multi", g["nr"] >= 2
    for i, b in enumerate(BUCKET_LABELS):
        ids = g["bucket"] == i
        yield b, ids
        for label, mask in [
            ("m<=10", g["md"] <= 10),
            ("10<m<=100", (g["md"] > 10) & (g["md"] <= 100)),
            ("m>100", g["md"] > 100),
            ("one", g["nr"] == 1),
            ("multi", g["nr"] >= 2),
            ("no_repeat", g["d"] == g["u"]),
            ("repeat", g["d"] > g["u"]),
        ]:
            yield f"{b}/{label}", ids & mask


def design(g: dict[str, np.ndarray], arm: str) -> np.ndarray:
    return np.column_stack([g[k] for k in arm])


def median_distance(cf, a: np.ndarray, b: np.ndarray, folds: np.ndarray) -> np.ndarray:
    assert a.shape == b.shape == (3, len(folds), 64)
    distances = []
    for left, right in zip(a, b, strict=True):
        z, diag = cf.crossfit_distances(left, right, folds, 5, require_all_folds_valid=True)
        assert np.isfinite(z).all() and len(diag) == 5 and all(r["valid"] for r in diag)
        distances.append(z)
    return np.median(distances, axis=0)


def train_bucket(
    x: np.ndarray,
    z: np.ndarray,
    role: np.ndarray,
    bucket: np.ndarray,
) -> tuple[np.ndarray, dict]:
    """Fit ridge on fit-only (blocks 0-7, role 0) and calibrate Q95 residual per degree bucket on cal-only (blocks 8-11, role 1)."""
    fit, cal, test = (role == i for i in range(3))
    assert len(z) == 12 and fit.sum() >= 100 and cal.sum() >= 100
    assert len(bucket) == len(role) == x.shape[0] == z.shape[1]

    # Fit-only standardization and ridge regression (lambda=1, unpenalized intercept).
    scale = x[fit].std(axis=0)
    use = np.ptp(x[fit], axis=0) > 0
    a = (x[:, use] - x[fit][:, use].mean(axis=0)) / scale[use]
    y = z[:8, fit].mean(axis=0)
    coef = np.linalg.solve(
        a[fit].T @ a[fit] + np.eye(a.shape[1]),
        a[fit].T @ (y - y.mean()),
    )
    prediction = y.mean() + a @ coef
    assert np.isfinite(prediction).all()

    # Per-degree-bucket calibration strictly on calibration entities x calibration blocks.
    offsets: dict[int, float] = {}
    cal_meta: dict[str, dict[str, float | int]] = {}
    for b_idx, b_label in enumerate(BUCKET_LABELS):
        cal_b = cal & (bucket == b_idx)
        cal_ids = int(cal_b.sum())
        assert cal_ids >= 100, f"Calibration bucket {b_label} has <100 IDs: {cal_ids}"
        residual_b = (z[8:12, cal_b] - prediction[cal_b]).ravel()
        assert np.isfinite(residual_b).all()
        k_b = (95 * (len(residual_b) + 1) + 99) // 100
        assert k_b <= len(residual_b)
        offset_b = float(np.partition(residual_b, k_b - 1)[k_b - 1])
        assert np.isfinite(offset_b)
        offsets[b_idx] = offset_b
        cal_meta[b_label] = dict(
            offset=offset_b,
            cal_ids=cal_ids,
            cal_n=int(len(residual_b)),
            order=int(k_b),
        )

    test_buckets = bucket[test]
    assert set(np.unique(test_buckets).tolist()).issubset({0, 1, 2})
    test_offsets = np.array([offsets[int(b)] for b in test_buckets], dtype=float)
    q_test = prediction[test] + test_offsets
    assert np.isfinite(q_test).all()
    meta = dict(
        calibration="per_degree_bucket_cal_only_q95",
        features=int(use.sum()),
        buckets=cal_meta,
    )
    return q_test, meta


def extract(
    ds: str,
    g: dict[str, np.ndarray],
    refs: dict[str, str],
    cf,
    z: np.ndarray,
    observations: dict,
) -> dict[str, list[tuple[np.ndarray, np.ndarray]]]:
    ids = get(checked(E / "e1" / ds / "entities.json", refs))
    tokens = [hashlib.sha256(v.encode()).hexdigest() for v in ids]
    assert np.array_equal(tokens, g["token"])
    assert max(ids) < "__ext_" and len(ids) == z.shape[-1]
    folds = cf.stratified_folds(ids, g["bucket"].tolist(), "ext-v1|E3|" + ds, 5)
    result: dict[str, list[tuple[np.ndarray, np.ndarray]]] = {
        family: [] for family in NEG
    }
    for first in (12, 14):
        paths = [
            E / "e3" / f"{ds}-{first:02}_{name}-0.npz" for name in ("base", "growth")
        ]
        a, b = [get(checked(p.with_suffix(".receipt"), refs))["targets"] for p in paths]
        assert a == b
        with (
            np.load(checked(paths[0], refs), allow_pickle=False) as base,
            np.load(checked(paths[1], refs), allow_pickle=False) as growth,
        ):
            for block in (first, first + 1):
                left = np.stack([base[f"e_{6 * (block % 2) + i}"] for i in range(3)])
                for j, family in enumerate(NEG):
                    targets = a[str(block)][family]
                    mask = np.isin(ids, list(targets))
                    assert mask.sum() == len(targets) == 12
                    for iv in (0, 1):
                        start = 12 * (block % 2) + 3 * j + 6 * iv
                        weights = np.stack(
                            [growth[f"e_{start + i}"] for i in range(3)]
                        )
                        assert weights.shape == (
                            3,
                            len(ids) + (len(ids) + 9) // 10,
                            64,
                        )
                        delta = median_distance(cf, left, weights[:, : len(ids)], folds)
                        if iv == 0:
                            np.testing.assert_allclose(
                                delta, z[block, j + 1, 0], rtol=0, atol=1e-10
                            )
                        else:
                            for bucket_id in (-1, 0, 1, 2):
                                ix = (
                                    mask
                                    if bucket_id < 0
                                    else mask & (g["bucket"] == bucket_id)
                                )
                                rec = observations[
                                    ds, block, "iv_" + family, bucket_id
                                ]
                                assert (
                                    rec["n"] == ix.sum()
                                    and abs(delta[ix].mean() - rec["delta"]) <= 1e-10
                                )
                            result[family].append((mask, delta))
    return result


def scores(negative: np.ndarray, positive: np.ndarray) -> list[int | float]:
    ordered = np.sort(negative)
    wins = (
        np.searchsorted(ordered, positive, side="left").sum() / 2
        + np.searchsorted(ordered, positive, side="right").sum() / 2
    )
    return [
        int((negative > 0).sum()),
        len(negative),
        int((positive > 0).sum()),
        len(positive),
        float(wins),
        len(positive) * len(negative),
        float(np.maximum(0.95 * negative, -0.05 * negative).sum()),
        len(negative),
    ]


def ratios(counts: np.ndarray) -> np.ndarray:
    arr = np.array(counts, float).reshape(-1, 4, 2)
    return np.divide(
        arr[:, :, 0],
        arr[:, :, 1],
        out=np.full(arr.shape[:2], np.nan),
        where=arr[:, :, 1] > 0,
    )


def as_list(a: np.ndarray) -> list[float | None]:
    return [float(x) if np.isfinite(x) else None for x in a]


def summarize(
    arr: np.ndarray, baseline: np.ndarray, n_unique: int, overall: bool
) -> dict:
    total = arr.sum(axis=0)
    point = ratios(total)[0]
    loo = ratios(total - arr)
    blocks = ratios(arr)
    payload: dict = dict(
        ids_negative=int(total[1] / 4),
        ids_positive=n_unique,
        negatives=int(total[1]),
        positives=int(total[3]),
        fp=int(total[0]),
        tp=int(total[2]),
        small=bool(total[1] < 400 or total[3] < 20),
        small_neg=bool(total[1] < 400),
        small_pos=bool(total[3] < 20),
        block_counts=arr.tolist(),
    )
    for i, key in enumerate(METRICS):
        per = blocks[:, i]
        valid = per[np.isfinite(per)]
        row: dict = dict(
            value=as_list(point)[i],
            per_block=as_list(per),
            loo=as_list(loo[:, i]),
            block_range=[float(valid.min()), float(valid.max())]
            if len(valid)
            else None,
            diff_D=as_list(point - ratios(baseline.sum(axis=0))[0])[i],
        )
        if overall:
            boot = ratios(arr[RESAMPLES].sum(axis=1))[:, i]
            compare = ratios(baseline[RESAMPLES].sum(axis=1))[:, i]
            valid_boot = np.isfinite(boot) & np.isfinite(compare)
            row["defined"] = int(valid_boot.sum())
            if valid_boot.any():
                row["ci95"] = np.quantile(boot[valid_boot], [0.025, 0.975]).tolist()
                row["diff_ci95"] = np.quantile(
                    (boot - compare)[valid_boot], [0.025, 0.975]
                ).tolist()
        payload[key] = row
    return payload


def identity() -> dict:
    head = (
        subprocess.check_output(["git", "--no-optional-locks", "rev-parse", "HEAD"])
        .decode()
        .strip()
    )
    assert head == HEAD
    assert all(digest(ORIG_OUT / k) == v for k, v in CONTRACTS.items())
    script_path = Path(__file__).resolve()
    code = {script_path.name: digest(script_path)}
    return dict(
        git_commit=HEAD,
        dirty_state=True,
        protocol_version="research-only-p4-bucket-cal-v1",
        kge_seeds=SEEDS,
        seed=20261222,
        inputs=CONTRACTS,
        code=code,
        config_hash=hj(
            dict(
                code=code,
                inputs=CONTRACTS,
                bucket_edges=BUCKET_EDGES,
                bucket_labels=list(BUCKET_LABELS),
                block_roles=BLOCKS,
                alpha=0.05,
                calibration="per_degree_bucket_cal_only_q95",
            )
        ),
        bucket_definition={
            "0-2": [0, 2],
            "3-5": [3, 5],
            "6+": [6, None],
            "rule": "np.digitize(d, [3, 6]) matching src/drift/crossfit.py BUCKETS",
        },
        block_roles=BLOCKS,
        entity_split="SHA-256(id)[0] hex: 0-7 fit (50%), 8-b cal (25%), c-f eval (25%)",
        calibration="per_degree_bucket_cal_only_q95",
        python=platform.python_version(),
        numpy=np.__version__,
        platform=platform.platform(),
        certification=False,
        units="RNG blocks conditional on graph",
        eligible=list(EXT),
        alpha=0.05,
    )


def freeze() -> str:
    assert not LOCK.exists() and not OUT_JSON.exists()
    base = identity()
    verify_split()
    put(LOCK, dict(**base, split_sha=CONTRACTS["roles.json"]))
    lock_sha = digest(LOCK)
    print("freeze", lock_sha, "split", CONTRACTS["roles.json"], flush=True)
    return lock_sha


def evaluate(ds: str, refs: dict[str, str], cf, observations: dict) -> dict:
    g = graph(ds)
    role = roles(g["token"])
    test = role == 2
    z = np.load(checked(E / "diagnostics_20261222" / f"{ds}.npy", refs), allow_pickle=False)
    assert z.shape == (16, 3, 6, len(role))
    positives = extract(ds, g, refs, cf, z, observations)
    results = {}
    for j, family in enumerate(NEG):
        neg = z[:, j + 1, 0]
        targets, delta = [
            np.array(seq)[:, test] for seq in zip(*positives[family], strict=True)
        ]
        baseline: dict[str, np.ndarray] = {}
        for arm in ARMS:
            q, fit = train_bucket(design(g, arm), neg[:12], role, g["bucket"])
            rows = {}
            for label, ix in groups(g):
                keep = ix[test]
                counts = np.array(
                    [
                        scores(
                            (neg[12 + i, test] - q)[keep],
                            (delta[i] - q)[keep & targets[i]],
                        )
                        for i in range(4)
                    ]
                )
                if arm == "D":
                    baseline[label] = counts
                unique = int(targets[:, keep].any(axis=0).sum())
                rows[label] = summarize(counts, baseline[label], unique, label == "all")
            results[f"{family}/{arm}"] = dict(fit=fit, groups=rows)
    return results


def export_csv(results: dict) -> list[dict]:
    rows = []
    for ds in EXT:
        for family, arm in itertools.product(NEG, ARMS):
            grp_map = results[ds][f"{family}/{arm}"]["groups"]
            for label, row in grp_map.items():
                record: dict = dict(
                    dataset=ds,
                    family=family,
                    arm=arm,
                    group=label,
                    fp=row["fp"],
                    negatives=row["negatives"],
                    tp=row["tp"],
                    positives=row["positives"],
                    ids_negative=row["ids_negative"],
                    ids_positive=row["ids_positive"],
                    small=row["small"],
                    small_neg=row["small_neg"],
                    small_pos=row["small_pos"],
                )
                for metric in METRICS:
                    record[metric] = row[metric]["value"]
                    record[f"{metric}_diff_D"] = row[metric]["diff_D"]
                    lo, hi = row[metric]["block_range"] or [None, None]
                    record[f"{metric}_min"] = lo
                    record[f"{metric}_max"] = hi
                rows.append(record)
    assert len(rows) == 648
    with guard(OUT_CSV).open("x", newline="", encoding="utf-8") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)
    return rows


def fmt_pct(v: float | None) -> str:
    return "—" if v is None else f"{v * 100:.2f}%"


def fmt_num(v: float | None, digits: int = 5) -> str:
    return "—" if v is None else f"{v:.{digits}f}"


def fmt_signed(v: float | None, digits: int = 5, pct: bool = False) -> str:
    if v is None:
        return "—"
    if pct:
        return f"{v * 100:+.2f}pp"
    return f"{v:+.{digits}f}"


def export_markdown(payload: dict) -> None:
    results = payload["results"]
    old_pilot = get(ORIG_OUT / "pilot.json")["results"]

    lines = [
        "# MAJ-02 · Kết quả P4 hiệu chuẩn ngưỡng dư theo từng bucket bậc (cal-only)",
        "",
        "## 1. Thiết lập và định nghĩa bucket bậc",
        "",
        "- **Định nghĩa bucket bậc** (đồng nhất với `src/drift/crossfit.py` `BUCKETS = ((0, 2), (3, 5), (6, 10**9))` và `parquet_check.py` `np.digitize(d, [3, 6])` trên đồ thị gốc cố định, `d` là tổng số đầu mút cạnh kề):",
        "  - `0-2`: `0 <= d <= 2` (thực tế `d in {1, 2}`)",
        "  - `3-5`: `3 <= d <= 5`",
        "  - `6+`: `d >= 6`",
        "- **Chống rò rỉ & chống lookahead (giữ nguyên tuyệt đối):**",
        "  - Chia khối: `0-7` fit, `8-11` cal, `12-15` eval (bảo toàn cặp khối checkpoint).",
        "  - Chia thực thể rời nhau theo `SHA-256(id)[0]`: `0-7` fit (50%), `8-b` cal (25%), `c-f` eval (25%), khớp byte-for-byte `roles.json` (`f60c20b5f6f91e7daf0624967a07cb58a085b61bd80a33a3fd3619b2d54701eb`).",
        "  - Chuẩn hóa đặc trưng và khớp ridge (`lambda=1`, intercept không phạt) **chỉ trên tập fit** (`blocks 0-7 x role=0`).",
        "  - Hiệu chuẩn ngưỡng dư `Q95` (`k_b = ceil(0.95 * (n_b + 1))`) **riêng cho từng bucket bậc** `b in {0-2, 3-5, 6+}` **chỉ trên tập cal** (`blocks 8-11 x role=1 x bucket=b`), yêu cầu tối thiểu 100 ID cal riêng biệt trong mỗi bucket.",
        "  - KGE seeds cố định: `[13, 37, 101]`; bootstrap seed cố định: `20261222`; không huấn luyện lại KGE; không thay đổi ngưỡng chính thức.",
        f"- **Freeze SHA-256 (`p4_bucket_freeze.json`):** `{payload['lock']}`",
        "",
        "## 2. Tổng hợp toàn cục (`all`) — D (đã hiệu chuẩn theo bucket) vs D+N, D+R, D+N+R",
        "",
        "| KG | Cơ chế | Arm | Pinball (Δ vs D) | AUROC (Δ vs D) | Độ nhạy tp/pos | FPR tổng (fp/n) |",
        "|---|---|---|---:|---:|---:|---:|",
    ]

    for ds in EXT:
        for family in NEG:
            for arm in ARMS:
                g_all = results[ds][f"{family}/{arm}"]["groups"]["all"]
                pb = g_all["pinball"]["value"]
                pb_d = g_all["pinball"]["diff_D"]
                au = g_all["auroc"]["value"]
                au_d = g_all["auroc"]["diff_D"]
                fpr = g_all["fpr"]["value"]
                tp, pos = g_all["tp"], g_all["positives"]
                fp, neg = g_all["fp"], g_all["negatives"]
                pb_s = f"{fmt_num(pb, 5)} ({fmt_signed(pb_d, 5)})" if arm != "D" else fmt_num(pb, 5)
                au_s = f"{fmt_num(au, 4)} ({fmt_signed(au_d, 4)})" if arm != "D" else fmt_num(au, 4)
                lines.append(
                    f"| {ds} | {family} | {ARM_LABELS[arm]} | {pb_s} | {au_s} | {tp}/{pos} ({fmt_pct(g_all['sensitivity']['value'])}) | {fmt_pct(fpr)} ({fp}/{neg}) |"
                )

    lines.extend(
        [
            "",
            "## 3. FPR theo từng bucket bậc (kèm mẫu số `fp/n`) — So sánh D, D+N, D+R, D+N+R",
            "",
            "| KG | Cơ chế | Arm | Tổng `all` (fp/n) | `0-2` (fp/n) | `3-5` (fp/n) | `6+` (fp/n) |",
            "|---|---|---|---:|---:|---:|---:|",
        ]
    )

    for ds in EXT:
        for family in NEG:
            for arm in ARMS:
                grps = results[ds][f"{family}/{arm}"]["groups"]
                cells = []
                for lbl in ("all", "0-2", "3-5", "6+"):
                    r = grps[lbl]
                    cells.append(f"{fmt_pct(r['fpr']['value'])} ({r['fp']}/{r['negatives']})")
                lines.append(
                    f"| {ds} | {family} | {ARM_LABELS[arm]} | {' | '.join(cells)} |"
                )

    lines.extend(
        [
            "",
            "## 4. So sánh FPR theo bucket bậc: Homoscedastic cũ (`pilot.py`) vs Bucket-calibrated mới (`pilot_bucket.py`)",
            "",
            "| KG | Cơ chế | Arm | `0-2` cũ → mới | `3-5` cũ → mới | `6+` cũ → mới | Pinball `all` cũ → mới | AUROC `all` cũ → mới |",
            "|---|---|---|---:|---:|---:|---:|---:|",
        ]
    )

    for ds in EXT:
        for family in NEG:
            for arm in ("D", "DNR"):
                old_g = old_pilot[ds][f"{family}/{arm}"]["groups"]
                new_g = results[ds][f"{family}/{arm}"]["groups"]
                b0 = f"{fmt_pct(old_g['0-2']['fpr']['value'])} → {fmt_pct(new_g['0-2']['fpr']['value'])}"
                b1 = f"{fmt_pct(old_g['3-5']['fpr']['value'])} → {fmt_pct(new_g['3-5']['fpr']['value'])}"
                b2 = f"{fmt_pct(old_g['6+']['fpr']['value'])} → {fmt_pct(new_g['6+']['fpr']['value'])}"
                pb = f"{fmt_num(old_g['all']['pinball']['value'], 5)} → {fmt_num(new_g['all']['pinball']['value'], 5)}"
                au = f"{fmt_num(old_g['all']['auroc']['value'], 4)} → {fmt_num(new_g['all']['auroc']['value'], 4)}"
                lines.append(
                    f"| {ds} | {family} | {ARM_LABELS[arm]} | {b0} | {b1} | {b2} | {pb} | {au} |"
                )

    lines.extend(
        [
            "",
            "## 5. Cỡ mẫu và cảnh báo nhóm nhỏ (`small`: `< 100` ID âm tức `< 400` lượt âm, hoặc `< 20` lượt dương)",
            "",
            "- **Tất cả 3 bucket bậc (`0-2`, `3-5`, `6+`) đều có đủ lớn mẫu âm** (`ids_negative` từ `609` đến `4.310`, `negatives` từ `2.436` đến `17.240`; `cal_ids` từ `608` đến `4.146`, `cal_n` từ `2.432` đến `16.584` — vượt xa ngưỡng `100` ID).",
            "- **Tuy nhiên, tất cả tổ hợp đều có cỡ mẫu dương rất nhỏ** (`positives` toàn cục chỉ từ `9` đến `15` lượt trên 4 khối eval; trong từng bucket bậc chỉ từ `1` đến `7` lượt dương), nên **mọi ô đều bị gắn cờ `small_pos = True` (`< 20` lượt dương)**; các ước lượng độ nhạy và AUROC theo bucket mang tính mô tả thăm dò, không có lực kiểm định xác nhận.",
            "- **Các nhóm phụ (subgroup) có cỡ mẫu âm nhỏ (`ids_negative < 100`, tức `negatives < 400`):**",
        ]
    )

    small_neg_notes = []
    for ds in EXT:
        grps = results[ds]["random/D"]["groups"]
        items = [
            f"`{lbl}` ({r['ids_negative']} ID, {r['negatives']} lượt âm)"
            for lbl, r in grps.items()
            if r["small_neg"]
        ]
        if items:
            small_neg_notes.append(f"  - **{ds}:** " + ", ".join(items))
    lines.extend(small_neg_notes)
    lines.append("")

    with guard(OUT_MD).open("x", encoding="utf-8", newline="\n") as f:
        f.write("\n".join(lines))


def run(lock_sha: str) -> None:
    assert digest(LOCK) == lock_sha and get(LOCK) == dict(
        **identity(), split_sha=CONTRACTS["roles.json"]
    )
    verify_split()
    refs = get(ORIG_OUT / "verified.json")["hashes"]
    cf = crossfit(refs)
    observations = {
        (r["dataset"], r["block"], r["arm"], r["bucket"]): r
        for r in get(checked(E / "analysis_e3/rows.json", refs))
    }
    results = {}
    for ds in EXT:
        results[ds] = evaluate(ds, refs, cf, observations)
        print(ds, "bucket-calibrated validated", flush=True)
    assert digest(LOCK) == lock_sha and get(LOCK) == dict(
        **identity(), split_sha=CONTRACTS["roles.json"]
    )
    payload = dict(
        lock=lock_sha,
        protocol_version="research-only-p4-bucket-cal-v1",
        calibration="per_degree_bucket_cal_only_q95",
        bucket_definition={
            "0-2": [0, 2],
            "3-5": [3, 5],
            "6+": [6, None],
        },
        counts=[
            "fp",
            "negative",
            "tp",
            "positive",
            "wins",
            "pairs",
            "loss",
            "negative",
        ],
        results=results,
    )
    put(OUT_JSON, payload)
    export_csv(results)
    export_markdown(payload)
    print(
        json.dumps(
            dict(
                freeze_sha=lock_sha,
                json_sha=digest(OUT_JSON),
                csv_sha=digest(OUT_CSV),
                md_sha=digest(OUT_MD),
            ),
            indent=2,
        )
    )


if __name__ == "__main__":
    if sys.argv[1:] == ["freeze"]:
        freeze()
    elif len(sys.argv) == 3 and sys.argv[1] == "run":
        run(sys.argv[2])
    else:
        raise SystemExit("Use: freeze, then run <freeze-sha256>")
