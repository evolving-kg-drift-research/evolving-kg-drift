"""Evaluate Stage 4.6 filter_policy_v5 FNR validation sample (n >= 200) with Clopper-Pearson 95% CI.

Stdlib-only. Computes exact two-sided 95% Clopper-Pearson upper bounds for:
- strict (INCLUDE only): must be <= 0.020 (0/200 -> 1.83%)
- conservative (INCLUDE + PENDING): must be <= 0.036 (<= 2/200 -> 3.57%)
Outputs `fnr_validation_report.json` matching the contract required by `stage_4_6.py` v5.
"""

from __future__ import annotations

import argparse
import datetime
import hashlib
import json
import math
from pathlib import Path
from typing import Any


def clopper_pearson_upper(k: int, n: int, alpha: float = 0.05) -> float:
    """Exact two-sided (1 - alpha) Clopper-Pearson upper bound for k successes in n trials."""
    if n <= 0:
        raise ValueError("n must be > 0")
    if k < 0 or k > n:
        raise ValueError("k must be in [0, n]")
    if k == n:
        return 1.0
    target = alpha / 2.0
    lo, hi = 0.0, 1.0
    for _ in range(80):
        mid = (lo + hi) / 2.0
        # P(X <= k | p = mid)
        cdf = sum(math.comb(n, i) * (mid**i) * ((1.0 - mid) ** (n - i)) for i in range(k + 1))
        if cdf > target:
            lo = mid
        else:
            hi = mid
    return round(hi, 6)


def evaluate_fnr(
    sample_rows: list[dict[str, Any]],
    answers_by_sha: dict[str, dict[str, Any]],
    *,
    strict_max: float = 0.020,
    conservative_max: float = 0.036,
) -> dict[str, Any]:
    n = len(sample_rows)
    missing: list[str] = []
    include_ids: list[str] = []
    pending_ids: list[str] = []
    outside_ids: list[str] = []
    no_rel_ids: list[str] = []

    for row in sample_rows:
        bvid = row["body_variant_id"]
        sha = row["body_text_sha256"]
        ans = answers_by_sha.get(sha)
        if not ans or not ans.get("done"):
            missing.append(bvid)
            continue
        dom = ans.get("domain")
        rel = ans.get("relation")
        if dom == "pending" or rel == "pending":
            pending_ids.append(bvid)
        elif dom == "yes" and rel == "yes":
            include_ids.append(bvid)
        elif dom == "yes" and rel == "no":
            no_rel_ids.append(bvid)
        else:
            outside_ids.append(bvid)

    if missing:
        return {
            "status": "INCOMPLETE",
            "sample_size": n,
            "missing_count": len(missing),
            "missing_body_variant_ids": missing[:20],
        }

    k_strict = len(include_ids)
    k_cons = len(include_ids) + len(pending_ids)
    ci_strict = clopper_pearson_upper(k_strict, n, alpha=0.05)
    ci_cons = clopper_pearson_upper(k_cons, n, alpha=0.05)
    passed = n >= 200 and ci_strict <= strict_max and ci_cons <= conservative_max

    return {
        "evaluated_at_utc": datetime.datetime.now(datetime.timezone.utc).isoformat(),
        "status": "PASS" if passed else "FAIL",
        "sample_size": n,
        "ci_method": "clopper_pearson_95_two_sided_upper",
        "thresholds": {
            "strict_ci95_upper_max": strict_max,
            "conservative_ci95_upper_max": conservative_max,
        },
        "counts": {
            "INCLUDE": len(include_ids),
            "PENDING": len(pending_ids),
            "NO_RELEVANT_RELATION": len(no_rel_ids),
            "OUTSIDE_DOMAIN": len(outside_ids),
        },
        "strict_missed_count": k_strict,
        "strict_ci95_upper": ci_strict,
        "conservative_missed_count": k_cons,
        "conservative_ci95_upper": ci_cons,
        "include_body_variant_ids": include_ids,
        "pending_body_variant_ids": pending_ids,
        "sample_body_variant_ids": [r["body_variant_id"] for r in sample_rows],
    }


def selftest() -> None:
    assert abs(clopper_pearson_upper(0, 200) - 0.018275) < 0.0005
    assert abs(clopper_pearson_upper(1, 200) - 0.0275) < 0.0005
    assert abs(clopper_pearson_upper(2, 200) - 0.0357) < 0.0005
    rows = [{"body_variant_id": f"bv_{i}", "body_text_sha256": f"sha_{i}"} for i in range(200)]
    ans = {f"sha_{i}": {"done": True, "domain": "no", "relation": "no"} for i in range(200)}
    rep = evaluate_fnr(rows, ans)
    assert rep["status"] == "PASS" and rep["strict_missed_count"] == 0
    ans["sha_0"] = {"done": True, "domain": "yes", "relation": "yes"}
    rep_fail = evaluate_fnr(rows, ans)
    assert rep_fail["status"] == "FAIL" and rep_fail["strict_missed_count"] == 1
    print("evaluate_s46_fnr_200 selftest OK")


def main() -> int:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--selftest", action="store_true")
    parser.add_argument("--sample-queue", type=Path)
    parser.add_argument("--exports-dir", type=Path)
    parser.add_argument("--out", type=Path)
    args = parser.parse_args()

    if args.selftest:
        selftest()
        return 0
    if not (args.sample_queue and args.exports_dir and args.out):
        parser.error("Provide --sample-queue, --exports-dir, and --out (or --selftest)")

    sample_rows = [
        json.loads(line)
        for line in args.sample_queue.read_text(encoding="utf-8").splitlines()
        if line.strip()
    ]
    answers_by_sha: dict[str, dict[str, Any]] = {}
    for p in sorted(args.exports_dir.glob("*.json")):
        data = json.loads(p.read_text(encoding="utf-8"))
        for ans in (data.get("answers") or {}).values():
            if isinstance(ans, dict) and ans.get("sha") and ans.get("done"):
                answers_by_sha[ans["sha"]] = ans

    report = evaluate_fnr(sample_rows, answers_by_sha)
    raw = json.dumps(report, ensure_ascii=False, indent=2)
    args.out.parent.mkdir(parents=True, exist_ok=True)
    args.out.write_text(raw, encoding="utf-8")
    print(f"Wrote {args.out} | status={report['status']} | sha256={hashlib.sha256(raw.encode('utf-8')).hexdigest()[:16]}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
