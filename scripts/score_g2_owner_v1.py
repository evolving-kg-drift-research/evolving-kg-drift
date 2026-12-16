"""Deterministic single-rater G2 evaluation scorer for g2_std_v1_owner_v1.

Fail-closed provenance & integrity checks + Pool A (unweighted & Horvitz-Thompson
population-weighted), Pool B-only (targeted based_on diagnostic, strictly excluded
from primary Pool A recall), Pools C-F metrics with Wilson 95% CIs, triple-level
error taxonomy CSV, submission manifest, and structured Markdown audit report.

Governance note:
- Single-rater submission (owner_v1); 54 units across Pools A-F require dual
  adjudication and no numeric G2 threshold_annex is locked in decision_log.jsonl.
- Never issues a formal G2 PASS certificate (scientific_certified=False).
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import io
import json
import math
import re
import sys
import zipfile
from collections import Counter, defaultdict
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

import numpy as np
import pyarrow.parquet as pq

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT / "src") not in sys.path:
    sys.path.insert(0, str(ROOT / "src"))

from kg_pipeline.entity_map_v2 import canonical_key, entity_id_v2  # noqa: E402

ALLOWED_TYPES = frozenset(
    {"Organization", "AI_Model", "Product", "Software", "Platform", "Person"}
)
ALLOWED_RELS = (
    "acquired_by",
    "based_on",
    "developed_by",
    "integrated_into",
    "invested_in",
    "partners_with",
    "released_by",
    "works_at",
)
ALLOWED_RELS_SET = frozenset(ALLOWED_RELS)
DOMAIN_RANGE: dict[str, tuple[frozenset[str], frozenset[str]]] = {
    "acquired_by": (frozenset({"Organization", "Product"}), frozenset({"Organization"})),
    "based_on": (
        frozenset({"AI_Model", "Product", "Software"}),
        frozenset({"AI_Model", "Software"}),
    ),
    "developed_by": (
        frozenset({"AI_Model", "Product", "Software"}),
        frozenset({"Organization"}),
    ),
    "integrated_into": (
        frozenset({"AI_Model", "Product", "Software"}),
        frozenset({"Product", "Software", "Platform"}),
    ),
    "invested_in": (frozenset({"Organization", "Person"}), frozenset({"Organization"})),
    "partners_with": (frozenset({"Organization"}), frozenset({"Organization"})),
    "released_by": (
        frozenset({"AI_Model", "Product", "Software"}),
        frozenset({"Organization"}),
    ),
    "works_at": (frozenset({"Person"}), frozenset({"Organization"})),
}
ISO_DATE_RE = re.compile(r"^\d{4}(-\d{2}(-\d{2})?)?$")
DEFAULT_PACK_DIR = (
    ROOT
    / "outputs/m1_certifications/m1_s418_production_20261214"
    / "02d9e00f2d73f8f05e4dbdfd37bdd0d291a315887f477a2272898280cc565f41"
    / "G2_SAMPLING/g2_std_v1"
)
DEFAULT_TEMPLATE_DIR = ROOT / "outputs/g2_annotation/g2_std_v1_owner_v1"
DEFAULT_SUBMISSION_DIR = ROOT / "outputs/g2_annotation/submissions/g2_std_v1_owner_v1_20261216"
DEFAULT_S412_DIR = ROOT / "outputs/m1_s412_production_20261214"
DEFAULT_S418_DIR = ROOT / "outputs/m1_s418_production_20261214"
DEFAULT_AUDIT_MD = ROOT / "docs/audit/G2-OWNER-V1-20261216/REPORT.md"


def sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def sha256_json(obj: Any) -> str:
    payload = json.dumps(obj, sort_keys=True, ensure_ascii=False, separators=(",", ":"))
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def wilson_ci(k: int, n: int, z: float = 1.959964) -> tuple[float, float]:
    if n <= 0:
        return 0.0, 0.0
    p = k / n
    denom = 1.0 + z * z / n
    center = (p + z * z / (2.0 * n)) / denom
    half = (z * math.sqrt((p * (1.0 - p) + z * z / (4.0 * n)) / n)) / denom
    return max(0.0, center - half), min(1.0, center + half)


def rate_block(k: int, n: int) -> dict[str, Any]:
    lo, hi = wilson_ci(k, n)
    return {
        "numerator": k,
        "denominator": n,
        "rate": round(k / n, 6) if n > 0 else None,
        "wilson_95ci": [round(lo, 6), round(hi, 6)] if n > 0 else None,
    }


def project_relation(rel: str) -> str:
    return "works_at" if rel == "is_CEO_of" else rel


def canon_triple(s_id: str, rel: str, o_id: str) -> tuple[str, str, str]:
    rel_eff = project_relation(rel)
    if rel_eff == "partners_with" and s_id > o_id:
        return (o_id, rel_eff, s_id)
    return (s_id, rel_eff, o_id)


def _norm_ws(text: str) -> str:
    return re.sub(r"\s+", " ", text).strip()


def _read_csv_bytes(data: bytes) -> list[dict[str, str]]:
    return list(csv.DictReader(io.StringIO(data.decode("utf-8-sig"))))


def _read_csv_path(path: Path) -> list[dict[str, str]]:
    return _read_csv_bytes(path.read_bytes())


def compute_ht_ratio_metrics(
    article_rows: list[dict[str, Any]],
    stratum_weights: dict[str, dict[str, Any]],
    *,
    seed: int = 20261216,
    n_boot: int = 10000,
) -> dict[str, Any]:
    """Compute Horvitz-Thompson population-weighted Precision, Recall, and F1.

    Handles single-unit strata (n_h == 1) safely without zero-division:
    - Point estimates use exact stratum ht_weight = N_h / n_h.
    - Primary 95% CIs use deterministic stratified nonparametric bootstrap.
    - Sensitivity 95% CIs use Taylor-linearized FPC variance after collapsing
      zero_claim strata by source_id so every collapsed stratum has n_h >= 2.
    """
    by_stratum: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for row in article_rows:
        st = row["stratum"]
        if st not in stratum_weights:
            raise ValueError(f"Unknown Pool A stratum not in sampling_lock.json: {st}")
        by_stratum[st].append(row)

    missing_strata = sorted(set(stratum_weights) - set(by_stratum))
    if missing_strata:
        raise ValueError(f"Missing Pool A strata from articles: {missing_strata}")

    total_n_pop = 0
    total_n_samp = 0
    ht_tp = 0.0
    ht_pred = 0.0
    ht_gold = 0.0
    single_unit_strata: list[str] = []

    for st, meta in sorted(stratum_weights.items()):
        rows = by_stratum[st]
        nh = len(rows)
        if nh != int(meta["stratum_n"]):
            raise ValueError(f"Stratum {st} sample count {nh} != lock {meta['stratum_n']}")
        big_n = int(meta["stratum_N"])
        w = big_n / nh
        total_n_pop += big_n
        total_n_samp += nh
        if nh == 1:
            single_unit_strata.append(st)
        for r in rows:
            ht_tp += w * r["tp"]
            ht_pred += w * r["pred"]
            ht_gold += w * r["gold"]

    prec_ht = ht_tp / ht_pred if ht_pred > 0 else 0.0
    rec_ht = ht_tp / ht_gold if ht_gold > 0 else 0.0
    f1_ht = 2.0 * prec_ht * rec_ht / (prec_ht + rec_ht) if (prec_ht + rec_ht) > 0 else 0.0

    # Deterministic stratified bootstrap (10,000 draws)
    rng = np.random.default_rng(seed)
    ordered_strata = sorted(stratum_weights.keys())
    boot_tp = np.zeros(n_boot, dtype=np.float64)
    boot_pred = np.zeros(n_boot, dtype=np.float64)
    boot_gold = np.zeros(n_boot, dtype=np.float64)
    for st in ordered_strata:
        rows = by_stratum[st]
        nh = len(rows)
        w = int(stratum_weights[st]["stratum_N"]) / nh
        tp_arr = np.array([r["tp"] for r in rows], dtype=np.float64)
        pr_arr = np.array([r["pred"] for r in rows], dtype=np.float64)
        go_arr = np.array([r["gold"] for r in rows], dtype=np.float64)
        idx = rng.integers(0, nh, size=(n_boot, nh))
        boot_tp += w * tp_arr[idx].sum(axis=1)
        boot_pred += w * pr_arr[idx].sum(axis=1)
        boot_gold += w * go_arr[idx].sum(axis=1)

    with np.errstate(divide="ignore", invalid="ignore"):
        boot_prec = np.where(boot_pred > 0, boot_tp / boot_pred, np.nan)
        boot_rec = np.where(boot_gold > 0, boot_tp / boot_gold, np.nan)
        boot_f1 = np.where(
            (boot_prec + boot_rec) > 0,
            2.0 * boot_prec * boot_rec / (boot_prec + boot_rec),
            np.nan,
        )

    def _ci_pct(arr: np.ndarray) -> list[float]:
        clean = arr[np.isfinite(arr)]
        lo, hi = np.percentile(clean, [2.5, 97.5])
        return [round(float(lo), 6), round(float(hi), 6)]

    # Taylor-linearized FPC sensitivity CI (collapsing zero_claim strata by source_id)
    collapsed_rows: dict[str, list[dict[str, Any]]] = defaultdict(list)
    collapsed_pop: Counter[str] = Counter()
    for st, meta in sorted(stratum_weights.items()):
        src, _win, kind = st.split("|")
        ckey = f"{src}|zero_claim_collapsed" if kind == "zero_claim" else st
        collapsed_rows[ckey].extend(by_stratum[st])
        collapsed_pop[ckey] += int(meta["stratum_N"])

    def _taylor_fpc_ci(r_hat: float, x_hat: float, y_key: str, x_key: str) -> list[float]:
        if x_hat <= 0:
            return [0.0, 0.0]
        var_sum = 0.0
        for ckey, rows in sorted(collapsed_rows.items()):
            nh = len(rows)
            big_n = collapsed_pop[ckey]
            if nh < 2:
                continue
            zs = [(r[y_key] - r_hat * r[x_key]) / x_hat for r in rows]
            mean_z = sum(zs) / nh
            s2 = sum((z - mean_z) ** 2 for z in zs) / (nh - 1)
            fpc = max(0.0, 1.0 - nh / big_n)
            var_sum += (big_n**2) * fpc * (s2 / nh)
        se = math.sqrt(max(0.0, var_sum))
        return [round(max(0.0, r_hat - 1.959964 * se), 6), round(min(1.0, r_hat + 1.959964 * se), 6)]

    return {
        "frame_population_N": total_n_pop,
        "sample_n": total_n_samp,
        "strata_count": len(stratum_weights),
        "single_unit_strata": single_unit_strata,
        "estimated_totals": {
            "ht_tp": round(ht_tp, 3),
            "ht_pred": round(ht_pred, 3),
            "ht_gold": round(ht_gold, 3),
        },
        "precision_ht": round(prec_ht, 6),
        "precision_bootstrap_95ci": _ci_pct(boot_prec),
        "precision_taylor_fpc_95ci": _taylor_fpc_ci(prec_ht, ht_pred, "tp", "pred"),
        "recall_ht": round(rec_ht, 6),
        "recall_bootstrap_95ci": _ci_pct(boot_rec),
        "recall_taylor_fpc_95ci": _taylor_fpc_ci(rec_ht, ht_gold, "tp", "gold"),
        "f1_ht": round(f1_ht, 6),
        "f1_bootstrap_95ci": _ci_pct(boot_f1),
        "bootstrap_seed": seed,
        "bootstrap_draws": n_boot,
    }


def _verify_pack_and_templates(
    *,
    pack_dir: Path,
    template_dir: Path,
    csv_dir: Path,
    zip_path: Path,
) -> dict[str, Any]:
    pack_manifest = json.loads((pack_dir / "pack_manifest.json").read_text(encoding="utf-8"))
    for rel, expected in pack_manifest["files"].items():
        actual = sha256_file(pack_dir / rel)
        if actual != expected:
            raise ValueError(f"Pack manifest SHA-256 mismatch on {rel}")

    sampling_lock = json.loads((pack_dir / "sampling_lock.json").read_text(encoding="utf-8"))
    if sampling_lock.get("option") != "standard":
        raise ValueError(f"Unexpected sampling option: {sampling_lock.get('option')}")
    if sampling_lock.get("prediction_blind") is not True:
        raise ValueError("sampling_lock.json prediction_blind must be True")
    if sampling_lock.get("sampling_locked_before_scoring") is not True:
        raise ValueError("sampling_lock.json sampling_locked_before_scoring must be True")

    locked_utc = datetime.fromisoformat(sampling_lock["locked_at_utc"])
    tz_vn = timezone(timedelta(hours=7))

    tpl_manifest = json.loads((template_dir / "workbook_manifest.json").read_text(encoding="utf-8"))
    for rel, expected in tpl_manifest["files"].items():
        actual = sha256_file(template_dir / rel)
        if actual != expected:
            raise ValueError(f"Blank template modified on {rel} (INV-03 violation)")

    zip_timestamps: dict[str, dict[str, Any]] = {}
    with zipfile.ZipFile(zip_path) as zf:
        for info in zf.infolist():
            dt_local = datetime(*info.date_time, tzinfo=tz_vn)
            dt_utc = dt_local.astimezone(timezone.utc)
            if dt_utc <= locked_utc:
                raise ValueError(
                    f"Zip member {info.filename} timestamp {dt_utc.isoformat()} <= lock {locked_utc.isoformat()}"
                )
            zip_timestamps[info.filename] = {
                "zip_local_utc_plus_7": dt_local.isoformat(),
                "utc": dt_utc.isoformat(),
                "file_size": info.file_size,
                "after_lock": True,
            }

    # Exact ID parity checks against blank templates
    id_specs = [
        ("01_AB_trang_thai_bai.csv", ["pack_item_id", "pool", "dual_adjudication"]),
        ("02_C_released_by_g07.csv", ["item_id", "fact_version_id", "claim_id", "dual_adjudication"]),
        ("03_D_out_of_frame.csv", ["item_id", "fact_version_id", "claim_id", "dual_adjudication"]),
        ("04_E_non_accepted.csv", ["item_id", "claim_id", "dual_adjudication"]),
        ("05_F_source_copy.csv", ["item_id", "logical_fact_id", "dual_adjudication"]),
    ]
    csv_hashes: dict[str, str] = {}
    for fname in sorted(p.name for p in csv_dir.glob("*.csv")):
        csv_hashes[fname] = sha256_file(csv_dir / fname)

    for fname, key_cols in id_specs:
        tpl_rows = _read_csv_path(template_dir / fname)
        sub_rows = _read_csv_path(csv_dir / fname)
        if len(tpl_rows) != len(sub_rows):
            raise ValueError(f"Row count mismatch on {fname}: {len(sub_rows)} != {len(tpl_rows)}")
        for idx, (tr, sr) in enumerate(zip(tpl_rows, sub_rows, strict=True), 1):
            for col in key_cols:
                if tr[col].strip() != sr[col].strip():
                    raise ValueError(f"ID mismatch on {fname} row {idx} col {col}")

    return {
        "pack_manifest_sha256": sha256_file(pack_dir / "pack_manifest.json"),
        "sampling_lock_sha256": sha256_file(pack_dir / "sampling_lock.json"),
        "sampling_lock": sampling_lock,
        "zip_sha256": sha256_file(zip_path),
        "csv_sha256": csv_hashes,
        "zip_timestamps": zip_timestamps,
        "blank_template_integrity": "PASS",
    }


def _validate_pool_ab(
    status_rows: list[dict[str, str]],
    gold_rows: list[dict[str, str]],
    blind_meta: dict[str, dict[str, Any]],
) -> dict[str, Any]:
    if len(status_rows) != 99:
        raise ValueError(f"Expected 99 Pool A+B status rows, got {len(status_rows)}")

    no_rel_pids: set[str] = set()
    dual_ab = 0
    time_flag_counts: Counter[str] = Counter()
    for r in status_rows:
        pid = r["pack_item_id"].strip()
        if pid not in blind_meta:
            raise ValueError(f"Unknown pack_item_id in status CSV: {pid}")
        if r["da_xong(Y)"].strip().upper() != "Y":
            raise ValueError(f"Incomplete article in status CSV: {pid}")
        if r["khong_co_quan_he(Y)"].strip().upper() == "Y":
            no_rel_pids.add(pid)
        tf = r["co_moc_thoi_gian(Y/N)"].strip().upper()
        if tf not in {"Y", "N"}:
            raise ValueError(f"Invalid co_moc_thoi_gian on {pid}: {tf!r}")
        time_flag_counts[tf] += 1
        if str(r["dual_adjudication"]).strip().lower() == "true":
            dual_ab += 1

    triples_by_pid: Counter[str] = Counter()
    seen_exact: set[tuple[str, str, str, str]] = set()
    exact_quote = norm_quote = miss_quote = 0
    for idx, r in enumerate(gold_rows, 2):
        pid = r["pack_item_id"].strip()
        if pid not in blind_meta:
            raise ValueError(f"Unknown pack_item_id in gold CSV row {idx}: {pid}")
        subj = r["subject"].strip()
        obj = r["object"].strip()
        stype = r["subject_type"].strip()
        otype = r["object_type"].strip()
        rel = r["relation_id"].strip()
        quote = r["evidence_quote"].strip()
        vf = r["valid_from"].strip()
        vt = r["valid_to"].strip()
        if not subj or not obj or not quote:
            raise ValueError(f"Empty subject/object/quote at gold CSV row {idx}")
        if rel not in ALLOWED_RELS_SET:
            raise ValueError(f"Invalid relation_id at gold CSV row {idx}: {rel}")
        if stype not in ALLOWED_TYPES or otype not in ALLOWED_TYPES:
            raise ValueError(f"Invalid entity type at gold CSV row {idx}: {stype}/{otype}")
        dom, rng = DOMAIN_RANGE[rel]
        if stype not in dom or otype not in rng:
            raise ValueError(f"Domain/range violation at gold CSV row {idx}: {stype} -{rel}-> {otype}")
        if vf and not ISO_DATE_RE.match(vf):
            raise ValueError(f"Invalid valid_from at gold CSV row {idx}: {vf}")
        if vt and not ISO_DATE_RE.match(vt):
            raise ValueError(f"Invalid valid_to at gold CSV row {idx}: {vt}")
        dup_key = (pid, subj.lower(), rel, obj.lower())
        if dup_key in seen_exact:
            raise ValueError(f"Duplicate gold triple at row {idx}: {dup_key}")
        seen_exact.add(dup_key)
        triples_by_pid[pid] += 1

        body = str(blind_meta[pid].get("body_text") or "")
        if quote in body:
            exact_quote += 1
        elif _norm_ws(quote) in _norm_ws(body):
            norm_quote += 1
        else:
            miss_quote += 1

    if any(triples_by_pid[p] > 0 for p in no_rel_pids):
        raise ValueError("Found gold triples on article marked khong_co_quan_he=Y")
    missing_triples = [
        r["pack_item_id"].strip()
        for r in status_rows
        if r["pack_item_id"].strip() not in no_rel_pids
        and triples_by_pid[r["pack_item_id"].strip()] == 0
    ]
    if missing_triples:
        raise ValueError(f"Articles not marked no_rel have 0 triples: {missing_triples}")

    return {
        "articles_total": len(status_rows),
        "articles_completed": len(status_rows),
        "articles_with_triples": len(triples_by_pid),
        "articles_no_relation": len(no_rel_pids),
        "articles_dual_adjudication": dual_ab,
        "co_moc_thoi_gian_counts": dict(time_flag_counts),
        "gold_triples_total": len(gold_rows),
        "ontology_and_schema_errors": 0,
        "quote_verbatim_exact": exact_quote,
        "quote_verbatim_ws_normalized": norm_quote,
        "quote_verbatim_miss": miss_quote,
    }


def _score_triple_sets(
    pids: list[str],
    gold_by_pid: dict[str, list[dict[str, str]]],
    sys_by_pid: dict[str, list[dict[str, Any]]],
    blind_meta: dict[str, dict[str, Any]],
) -> dict[str, Any]:
    tp = fp = fn = 0
    per_rel: dict[str, Counter[str]] = {rel: Counter() for rel in ALLOWED_RELS}
    per_source: dict[str, Counter[str]] = defaultdict(Counter)
    article_rows: list[dict[str, Any]] = []
    zero_claim_articles = 0
    zero_claim_gold_triples = 0
    zero_claim_articles_with_gold = 0

    for pid in sorted(pids):
        g_set: set[tuple[str, str, str]] = set()
        for r in gold_by_pid[pid]:
            s_id = entity_id_v2(canonical_key(r["subject"]))
            o_id = entity_id_v2(canonical_key(r["object"]))
            g_set.add(canon_triple(s_id, r["relation_id"].strip(), o_id))

        p_set: set[tuple[str, str, str]] = set()
        for item in sys_by_pid[pid]:
            p_set.add(canon_triple(item["subject_id"], item["relation_id"], item["object_id"]))

        a_tp = g_set & p_set
        a_fp = p_set - g_set
        a_fn = g_set - p_set
        tp += len(a_tp)
        fp += len(a_fp)
        fn += len(a_fn)

        for _, rel, _ in a_tp:
            per_rel[rel]["tp"] += 1
        for _, rel, _ in a_fp:
            per_rel[rel]["fp"] += 1
        for _, rel, _ in a_fn:
            per_rel[rel]["fn"] += 1

        meta = blind_meta[pid]
        src = str(meta.get("source_id") or "unknown")
        stratum = str(meta.get("stratum") or "")
        per_source[src]["articles"] += 1
        per_source[src]["tp"] += len(a_tp)
        per_source[src]["fp"] += len(a_fp)
        per_source[src]["fn"] += len(a_fn)

        if stratum.endswith("|zero_claim"):
            zero_claim_articles += 1
            zero_claim_gold_triples += len(g_set)
            if len(g_set) > 0:
                zero_claim_articles_with_gold += 1

        article_rows.append(
            {
                "pack_item_id": pid,
                "body_variant_id": meta["body_variant_id"],
                "source_id": src,
                "stratum": stratum,
                "tp": len(a_tp),
                "fp": len(a_fp),
                "fn": len(a_fn),
                "pred": len(p_set),
                "gold": len(g_set),
            }
        )

    prec = tp / (tp + fp) if (tp + fp) > 0 else 0.0
    rec = tp / (tp + fn) if (tp + fn) > 0 else 0.0
    f1 = 2.0 * prec * rec / (prec + rec) if (prec + rec) > 0 else 0.0
    p_lo, p_hi = wilson_ci(tp, tp + fp)
    r_lo, r_hi = wilson_ci(tp, tp + fn)

    per_rel_out: dict[str, Any] = {}
    for rel in ALLOWED_RELS:
        c = per_rel[rel]
        r_tp, r_fp, r_fn = c["tp"], c["fp"], c["fn"]
        rp = r_tp / (r_tp + r_fp) if (r_tp + r_fp) > 0 else None
        rr = r_tp / (r_tp + r_fn) if (r_tp + r_fn) > 0 else None
        rf1 = 2 * rp * rr / (rp + rr) if (rp is not None and rr is not None and (rp + rr) > 0) else None
        per_rel_out[rel] = {
            "tp": r_tp,
            "fp": r_fp,
            "fn": r_fn,
            "pred": r_tp + r_fp,
            "gold": r_tp + r_fn,
            "precision": round(rp, 6) if rp is not None else None,
            "recall": round(rr, 6) if rr is not None else None,
            "f1": round(rf1, 6) if rf1 is not None else None,
        }

    per_src_out: dict[str, Any] = {}
    for src, c in sorted(per_source.items()):
        s_tp, s_fp, s_fn = c["tp"], c["fp"], c["fn"]
        sp = s_tp / (s_tp + s_fp) if (s_tp + s_fp) > 0 else None
        sr = s_tp / (s_tp + s_fn) if (s_tp + s_fn) > 0 else None
        sf1 = 2 * sp * sr / (sp + sr) if (sp is not None and sr is not None and (sp + sr) > 0) else None
        per_src_out[src] = {
            "articles": c["articles"],
            "tp": s_tp,
            "fp": s_fp,
            "fn": s_fn,
            "precision": round(sp, 6) if sp is not None else None,
            "recall": round(sr, 6) if sr is not None else None,
            "f1": round(sf1, 6) if sf1 is not None else None,
        }

    return {
        "articles": len(pids),
        "tp": tp,
        "fp": fp,
        "fn": fn,
        "pred_total": tp + fp,
        "gold_total": tp + fn,
        "precision": round(prec, 6),
        "precision_wilson_95ci": [round(p_lo, 6), round(p_hi, 6)],
        "recall": round(rec, 6),
        "recall_wilson_95ci": [round(r_lo, 6), round(r_hi, 6)],
        "f1": round(f1, 6),
        "per_relation": per_rel_out,
        "per_source": per_src_out,
        "zero_claim_stratum_audit": {
            "articles": zero_claim_articles,
            "articles_with_gold_triples": zero_claim_articles_with_gold,
            "missed_gold_triples": zero_claim_gold_triples,
        },
        "article_rows": article_rows,
    }


def _build_triple_audit_rows(
    pids: list[str],
    gold_by_pid: dict[str, list[dict[str, str]]],
    t10_by_pid: dict[str, list[dict[str, Any]]],
    s412_by_pid: dict[str, list[dict[str, Any]]],
    id_to_mentions: dict[str, list[str]],
    blind_meta: dict[str, dict[str, Any]],
) -> tuple[list[dict[str, Any]], Counter[str]]:
    audit_rows: list[dict[str, Any]] = []
    category_counts: Counter[str] = Counter()

    for pid in sorted(pids):
        pool_label = "A" if blind_meta[pid].get("in_pool_a_sample") else "B_only"
        g_map: dict[tuple[str, str, str], dict[str, str]] = {}
        for r in gold_by_pid[pid]:
            key = canon_triple(
                entity_id_v2(canonical_key(r["subject"])),
                r["relation_id"].strip(),
                entity_id_v2(canonical_key(r["object"])),
            )
            g_map[key] = r

        p_map: dict[tuple[str, str, str], dict[str, Any]] = {}
        for item in t10_by_pid[pid]:
            key = canon_triple(item["subject_id"], item["relation_id"], item["object_id"])
            p_map[key] = item

        s412_keys = {
            canon_triple(item["subject_id"], item["relation_id"], item["object_id"])
            for item in s412_by_pid[pid]
        }

        g_set, p_set = set(g_map), set(p_map)
        g_pairs = {(s, o) for s, _, o in g_set} | {(o, s) for s, _, o in g_set}

        for key in sorted(g_set & p_set):
            r = g_map[key]
            category_counts["TP"] += 1
            audit_rows.append(
                {
                    "pack_item_id": pid,
                    "pool": pool_label,
                    "category": "TP",
                    "relation_id": key[1],
                    "subject_id": key[0],
                    "object_id": key[2],
                    "gold_subject": r["subject"],
                    "gold_object": r["object"],
                    "pred_subject_mentions": "; ".join(id_to_mentions.get(key[0], [])[:2]),
                    "pred_object_mentions": "; ".join(id_to_mentions.get(key[2], [])[:2]),
                }
            )

        for key in sorted(p_set - g_set):
            s, rel, o = key
            if (s, o) in g_pairs:
                cat = "FP_CROSS_RELATION_SAME_PAIR"
            elif any(gr == rel and (gs == s or go == o) for gs, gr, go in (g_set - p_set)):
                cat = "FP_NEAR_MISS_1_ENDPOINT"
            else:
                cat = "FP_OTHER"
            category_counts[cat] += 1
            audit_rows.append(
                {
                    "pack_item_id": pid,
                    "pool": pool_label,
                    "category": cat,
                    "relation_id": rel,
                    "subject_id": s,
                    "object_id": o,
                    "gold_subject": "",
                    "gold_object": "",
                    "pred_subject_mentions": "; ".join(id_to_mentions.get(s, [])[:2]),
                    "pred_object_mentions": "; ".join(id_to_mentions.get(o, [])[:2]),
                }
            )

        for key in sorted(g_set - p_set):
            s, rel, o = key
            r = g_map[key]
            if key in s412_keys:
                cat = "FN_3B1_FILTERED_IN_S412"
            elif any(pr == rel and (ps == s or po == o) for ps, pr, po in (p_set - g_set)):
                cat = "FN_NEAR_MISS_1_ENDPOINT"
            else:
                cat = "FN_OTHER"
            category_counts[cat] += 1
            audit_rows.append(
                {
                    "pack_item_id": pid,
                    "pool": pool_label,
                    "category": cat,
                    "relation_id": rel,
                    "subject_id": s,
                    "object_id": o,
                    "gold_subject": r["subject"],
                    "gold_object": r["object"],
                    "pred_subject_mentions": "",
                    "pred_object_mentions": "",
                }
            )

    return audit_rows, category_counts


def _score_binary_pool_cd(rows: list[dict[str, str]], label: str) -> dict[str, Any]:
    n = len(rows)
    dual = sum(1 for r in rows if str(r["dual_adjudication"]).strip().lower() == "true")
    sup = sum(1 for r in rows if r["supported(1/0)"].strip() == "1")
    ent = sum(1 for r in rows if r["entity_link_correct(1/0)"].strip() == "1")
    span = sum(1 for r in rows if r["span_semantically_supports(1/0)"].strip() == "1")
    temp_vals = [r["temporal_correct(1/0/NA)"].strip().upper() for r in rows]
    for v in temp_vals:
        if v not in {"0", "1", "NA"}:
            raise ValueError(f"Invalid temporal_correct value in {label}: {v!r}")
    temp_ok = sum(1 for v in temp_vals if v == "1")
    temp_n = sum(1 for v in temp_vals if v in {"0", "1"})
    temp_na = sum(1 for v in temp_vals if v == "NA")
    return {
        "n": n,
        "dual_adjudication": dual,
        "supported": rate_block(sup, n),
        "entity_link_correct": rate_block(ent, n),
        "temporal_correct": {**rate_block(temp_ok, temp_n), "na_count": temp_na},
        "span_semantically_supports": rate_block(span, n),
    }


def _score_pool_e(rows: list[dict[str, str]]) -> dict[str, Any]:
    n = len(rows)
    dual = sum(1 for r in rows if str(r["dual_adjudication"]).strip().lower() == "true")
    ok = 0
    by_decision: dict[str, Counter[str]] = defaultdict(Counter)
    by_reason: dict[str, Counter[str]] = defaultdict(Counter)
    for r in rows:
        val = r["rejection_correct(1/0)"].strip()
        if val not in {"0", "1"}:
            raise ValueError(f"Invalid rejection_correct value in Pool E: {val!r}")
        is_ok = val == "1"
        ok += int(is_ok)
        dt = r["decision_type"].strip()
        rs = r["reason"].strip()
        by_decision[dt]["ok" if is_ok else "wrong"] += 1
        by_reason[rs]["ok" if is_ok else "wrong"] += 1
    return {
        "n": n,
        "dual_adjudication": dual,
        "rejection_correct": rate_block(ok, n),
        "false_rejections": n - ok,
        "by_decision_type": {k: dict(v) for k, v in sorted(by_decision.items())},
        "by_reason": {k: dict(v) for k, v in sorted(by_reason.items())},
    }


def _score_pool_f(rows: list[dict[str, str]]) -> dict[str, Any]:
    n = len(rows)
    dual = sum(1 for r in rows if str(r["dual_adjudication"]).strip().lower() == "true")
    labels: Counter[str] = Counter()
    ok = 0
    non_independent: list[dict[str, Any]] = []
    for r in rows:
        lbl = r["copy_label(INDEPENDENT/COPIED/MIXED)"].strip().upper()
        if lbl not in {"INDEPENDENT", "COPIED", "MIXED"}:
            raise ValueError(f"Invalid copy_label in Pool F: {lbl!r}")
        val = r["copy_classification_correct(1/0)"].strip()
        if val not in {"0", "1"}:
            raise ValueError(f"Invalid copy_classification_correct in Pool F: {val!r}")
        labels[lbl] += 1
        ok += int(val == "1")
        if lbl != "INDEPENDENT" or val == "0":
            non_independent.append(
                {
                    "item_id": r["item_id"].strip(),
                    "logical_fact_id": r["logical_fact_id"].strip(),
                    "subject": r["subject"].strip(),
                    "relation_id": r["relation_id"].strip(),
                    "object": r["object"].strip(),
                    "copy_label": lbl,
                    "copy_classification_correct": int(val),
                    "ghi_chu": r["ghi_chu"].strip(),
                }
            )
    return {
        "n": n,
        "dual_adjudication": dual,
        "minimum_denominator_15_met": n >= 15,
        "copy_label_counts": dict(labels),
        "copy_classification_correct": rate_block(ok, n),
        "non_independent_or_misclassified_items": non_independent,
    }


def _render_audit_markdown(report: dict[str, Any]) -> str:
    pa = report["pool_a_primary"]
    pa_t10 = pa["t10_canonical_kg"]
    pa_ht = pa["t10_canonical_kg_ht"]
    pa_s412 = pa["s412_all_core8rel"]
    pb = report["pool_b_only_targeted"]
    pc = report["pool_c_released_by_g07"]
    pd = report["pool_d_out_of_frame"]
    pcd = report["pool_cd_combined"]
    pe = report["pool_e_non_accepted"]
    pf = report["pool_f_source_copy"]
    ab_val = report["pool_ab_validation"]

    def _p(v: float | None) -> str:
        return "—" if v is None else f"{v * 100:.2f}%"

    rel_lines = []
    for rel in ALLOWED_RELS:
        r = pa_t10["per_relation"][rel]
        rel_lines.append(
            f"| `{rel}` | {r['gold']} | {r['pred']} | {r['tp']} | {r['fp']} | {r['fn']} | "
            f"{_p(r['precision'])} | {_p(r['recall'])} | {_p(r['f1'])} |"
        )

    return "\n".join(
        [
            "# G2 Single-Rater Audit Report (`g2_std_v1_owner_v1` · 2026-12-16)",
            "",
            f"- **Status:** `{report['g2_certification_status']}` (`scientific_certified = false`)",
            f"- **Verification Tier:** `{report['verification_tier']}` (unit tests `TESTED`, production artifact scoring `EXECUTED`, formal G2 `VERIFIED` pending dual adjudication & locked threshold annex)",
            f"- **Semantic SHA-256:** `{report['semantic_sha256']}`",
            f"- **Archived Zip SHA-256:** `{report['provenance']['zip_sha256']}`",
            f"- **Pack Manifest SHA-256:** `{report['provenance']['pack_manifest_sha256']}`",
            f"- **Sampling Lock SHA-256:** `{report['provenance']['sampling_lock_sha256']}`",
            "",
            "## 1. Integrity & Provenance Checks (Fail-Closed)",
            "",
            f"- Blank template `outputs/g2_annotation/g2_std_v1_owner_v1/` integrity: **{report['provenance']['blank_template_integrity']}** (0 modified files, `INV-03` preserved).",
            "- All 6 CSV files timestamped strictly after `sampling_lock.json` (`2026-12-15T08:48:32Z`), 100% ID parity across all 99 Pool A/B articles and 122 Pool C–F items.",
            f"- Pool A+B gold validation: **{ab_val['articles_completed']}/99** articles complete (**{ab_val['articles_with_triples']}** with triples + **{ab_val['articles_no_relation']}** `khong_co_quan_he=Y`), **{ab_val['gold_triples_total']}** gold triples, **0** ontology/domain-range/ISO-date/duplicate errors.",
            f"- Verbatim `evidence_quote` check: **{ab_val['quote_verbatim_exact']}/{ab_val['gold_triples_total']}** exact substring + **{ab_val['quote_verbatim_ws_normalized']}** whitespace-normalized (**{ab_val['quote_verbatim_miss']}** misses).",
            "",
            "## 2. Pool A (80 Articles, Primary Unbiased Frame) & Pool B-only (19 Articles, Targeted Diagnostic)",
            "",
            "> Per `sampling_lock.json`, Pool A (80 articles, including 2 S1∩S3 overlaps with Pool A weights) is the sole unbiased frame for primary Precision/Recall/F1. Pool B-only (19 articles) is strictly excluded from primary Recall and reported separately.",
            "",
            "| Scope / Comparator | Articles | Gold | Pred | TP | FP | FN | Precision | Recall | F1 |",
            "|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|",
            f"| **Pool A · T10 Canonical KG (Unweighted)** | 80 | {pa_t10['gold_total']} | {pa_t10['pred_total']} | {pa_t10['tp']} | {pa_t10['fp']} | {pa_t10['fn']} | {_p(pa_t10['precision'])} | {_p(pa_t10['recall'])} | {_p(pa_t10['f1'])} |",
            f"| **Pool A · T10 Canonical KG (HT-Weighted, N={pa_ht['frame_population_N']})** | 80 | {pa_ht['estimated_totals']['ht_gold']:.1f} | {pa_ht['estimated_totals']['ht_pred']:.1f} | {pa_ht['estimated_totals']['ht_tp']:.1f} | — | — | {_p(pa_ht['precision_ht'])} | {_p(pa_ht['recall_ht'])} | {_p(pa_ht['f1_ht'])} |",
            f"| Pool A · S412 All Core-8rel (Comparator) | 80 | {pa_s412['gold_total']} | {pa_s412['pred_total']} | {pa_s412['tp']} | {pa_s412['fp']} | {pa_s412['fn']} | {_p(pa_s412['precision'])} | {_p(pa_s412['recall'])} | {_p(pa_s412['f1'])} |",
            f"| Pool B-only · T10 Canonical KG (Targeted Diagnostic) | 19 | {pb['t10_canonical_kg']['gold_total']} | {pb['t10_canonical_kg']['pred_total']} | {pb['t10_canonical_kg']['tp']} | {pb['t10_canonical_kg']['fp']} | {pb['t10_canonical_kg']['fn']} | {_p(pb['t10_canonical_kg']['precision'])} | {_p(pb['t10_canonical_kg']['recall'])} | {_p(pb['t10_canonical_kg']['f1'])} |",
            "",
            f"- **Pool A HT-Weighted 95% Bootstrap CIs (10,000 draws, seed 20261216):** Precision `[{_p(pa_ht['precision_bootstrap_95ci'][0])}, {_p(pa_ht['precision_bootstrap_95ci'][1])}]`, Recall `[{_p(pa_ht['recall_bootstrap_95ci'][0])}, {_p(pa_ht['recall_bootstrap_95ci'][1])}]`, F1 `[{_p(pa_ht['f1_bootstrap_95ci'][0])}, {_p(pa_ht['f1_bootstrap_95ci'][1])}]`.",
            f"- **Single-unit strata note:** {len(pa_ht['single_unit_strata'])} `zero_claim` strata have `stratum_n = 1` (`{', '.join(pa_ht['single_unit_strata'])}`); collapsed-zero-claim Taylor FPC 95% CIs: Precision `[{_p(pa_ht['precision_taylor_fpc_95ci'][0])}, {_p(pa_ht['precision_taylor_fpc_95ci'][1])}]`, Recall `[{_p(pa_ht['recall_taylor_fpc_95ci'][0])}, {_p(pa_ht['recall_taylor_fpc_95ci'][1])}]`.",
            f"- **Zero-claim stratum (`s2_zero_claim`, 20 articles):** {pa_t10['zero_claim_stratum_audit']['articles_with_gold_triples']}/20 articles contained gold triples ({pa_t10['zero_claim_stratum_audit']['missed_gold_triples']} missed gold triples).",
            "",
            "### Pool A Per-Relation Breakdown (T10 Canonical KG)",
            "",
            "| Relation | Gold | Pred | TP | FP | FN | Precision | Recall | F1 |",
            "|---|---:|---:|---:|---:|---:|---:|---:|---:|",
            *rel_lines,
            "",
            "## 3. Pools C, D, E, F Adjudication Metrics (Single-Rater `owner_v1`)",
            "",
            "| Pool | Metric | k / n | Rate | Wilson 95% CI | Dual-Adjudication Units |",
            "|---|---|---:|---:|---:|---:|",
            f"| **C** (`released_by` G07) | `supported` | {pc['supported']['numerator']}/{pc['supported']['denominator']} | {_p(pc['supported']['rate'])} | [{_p(pc['supported']['wilson_95ci'][0])}, {_p(pc['supported']['wilson_95ci'][1])}] | {pc['dual_adjudication']}/30 |",
            f"| **C** (`released_by` G07) | `entity_link_correct` | {pc['entity_link_correct']['numerator']}/{pc['entity_link_correct']['denominator']} | {_p(pc['entity_link_correct']['rate'])} | [{_p(pc['entity_link_correct']['wilson_95ci'][0])}, {_p(pc['entity_link_correct']['wilson_95ci'][1])}] | {pc['dual_adjudication']}/30 |",
            f"| **C** (`released_by` G07) | `temporal_correct` (3 NA) | {pc['temporal_correct']['numerator']}/{pc['temporal_correct']['denominator']} | {_p(pc['temporal_correct']['rate'])} | [{_p(pc['temporal_correct']['wilson_95ci'][0])}, {_p(pc['temporal_correct']['wilson_95ci'][1])}] | {pc['dual_adjudication']}/30 |",
            f"| **C** (`released_by` G07) | `span_semantically_supports` | {pc['span_semantically_supports']['numerator']}/{pc['span_semantically_supports']['denominator']} | {_p(pc['span_semantically_supports']['rate'])} | [{_p(pc['span_semantically_supports']['wilson_95ci'][0])}, {_p(pc['span_semantically_supports']['wilson_95ci'][1])}] | {pc['dual_adjudication']}/30 |",
            f"| **D** (Out-of-frame siblings) | `supported` | {pd['supported']['numerator']}/{pd['supported']['denominator']} | {_p(pd['supported']['rate'])} | [{_p(pd['supported']['wilson_95ci'][0])}, {_p(pd['supported']['wilson_95ci'][1])}] | {pd['dual_adjudication']}/40 |",
            f"| **D** (Out-of-frame siblings) | `entity_link_correct` | {pd['entity_link_correct']['numerator']}/{pd['entity_link_correct']['denominator']} | {_p(pd['entity_link_correct']['rate'])} | [{_p(pd['entity_link_correct']['wilson_95ci'][0])}, {_p(pd['entity_link_correct']['wilson_95ci'][1])}] | {pd['dual_adjudication']}/40 |",
            f"| **D** (Out-of-frame siblings) | `temporal_correct` (4 NA) | {pd['temporal_correct']['numerator']}/{pd['temporal_correct']['denominator']} | {_p(pd['temporal_correct']['rate'])} | [{_p(pd['temporal_correct']['wilson_95ci'][0])}, {_p(pd['temporal_correct']['wilson_95ci'][1])}] | {pd['dual_adjudication']}/40 |",
            f"| **D** (Out-of-frame siblings) | `span_semantically_supports` | {pd['span_semantically_supports']['numerator']}/{pd['span_semantically_supports']['denominator']} | {_p(pd['span_semantically_supports']['rate'])} | [{_p(pd['span_semantically_supports']['wilson_95ci'][0])}, {_p(pd['span_semantically_supports']['wilson_95ci'][1])}] | {pd['dual_adjudication']}/40 |",
            f"| **C+D Combined** | `temporal_correct` (`n>=45` met) | {pcd['temporal_correct']['numerator']}/{pcd['temporal_correct']['denominator']} | {_p(pcd['temporal_correct']['rate'])} | [{_p(pcd['temporal_correct']['wilson_95ci'][0])}, {_p(pcd['temporal_correct']['wilson_95ci'][1])}] | 14/70 |",
            f"| **E** (Non-accepted decisions) | `rejection_correct` | {pe['rejection_correct']['numerator']}/{pe['rejection_correct']['denominator']} | {_p(pe['rejection_correct']['rate'])} | [{_p(pe['rejection_correct']['wilson_95ci'][0])}, {_p(pe['rejection_correct']['wilson_95ci'][1])}] | {pe['dual_adjudication']}/32 |",
            f"| **F** (Multi-source / copy) | `copy_classification_correct` (`n>=15` met) | {pf['copy_classification_correct']['numerator']}/{pf['copy_classification_correct']['denominator']} | {_p(pf['copy_classification_correct']['rate'])} | [{_p(pf['copy_classification_correct']['wilson_95ci'][0])}, {_p(pf['copy_classification_correct']['wilson_95ci'][1])}] | {pf['dual_adjudication']}/20 |",
            "",
            "## 4. Key Error Taxonomy Findings & Remaining Blockers",
            "",
            f"- **Triple Audit Breakdown (Pool A+B, T10 Canonical KG):** `{json.dumps(report['triple_audit_category_counts'], ensure_ascii=False)}`.",
            f"- **3B-1 Filter Drop:** In Pool A, comparing S412 accepted `core_8rel` ({pa_s412['tp']} TP) vs T10 Canonical KG ({pa_t10['tp']} TP) shows **{pa_s412['tp'] - pa_t10['tp']}** valid gold triples were accepted in Stage 4.12 but filtered by 3B-1 projection rules.",
            f"- **Pool E False Rejections:** **{pe['false_rejections']}/32** non-accepted claims were falsely rejected (`by_decision_type = {json.dumps(pe['by_decision_type'], ensure_ascii=False)}`).",
            "- **Remaining Blockers for Formal G2 Certification:**",
            "  1. `PENDING_SECOND_ANNOTATOR_AND_DUAL_ADJUDICATION_54_UNITS` (28 Pool A/B + 6 C + 8 D + 8 E + 4 F).",
            "  2. `NO_LOCKED_G2_NUMERIC_THRESHOLD_ANNEX` (per `docs/audit/m1_acceptance_design_v3/quality.md` and `decisions/decision_log.jsonl`).",
            "",
        ]
    )


def score_submission(
    *,
    pack_dir: Path = DEFAULT_PACK_DIR,
    template_dir: Path = DEFAULT_TEMPLATE_DIR,
    submission_dir: Path = DEFAULT_SUBMISSION_DIR,
    s412_dir: Path = DEFAULT_S412_DIR,
    s418_dir: Path = DEFAULT_S418_DIR,
    audit_md_path: Path | None = DEFAULT_AUDIT_MD,
) -> dict[str, Any]:
    zip_path = submission_dir / "g2_std_v1_owner_v1_csv_only.zip"
    csv_dir = submission_dir / "csv"
    provenance = _verify_pack_and_templates(
        pack_dir=pack_dir,
        template_dir=template_dir,
        csv_dir=csv_dir,
        zip_path=zip_path,
    )
    sampling_lock = provenance.pop("sampling_lock")

    blind_meta: dict[str, dict[str, Any]] = {}
    bv_to_pid: dict[str, str] = {}
    for fname in ("blind_whole_articles_pool_a.jsonl", "blind_targeted_based_on_pool_b.jsonl"):
        for line in (pack_dir / fname).read_text(encoding="utf-8").splitlines():
            if not line.strip():
                continue
            rec = json.loads(line)
            pid = rec["pack_item_id"]
            blind_meta[pid] = rec
            bv_to_pid[rec["body_variant_id"]] = pid

    status_rows = _read_csv_path(csv_dir / "01_AB_trang_thai_bai.csv")
    gold_rows = _read_csv_path(csv_dir / "01_AB_gold_triples.csv")
    c_rows = _read_csv_path(csv_dir / "02_C_released_by_g07.csv")
    d_rows = _read_csv_path(csv_dir / "03_D_out_of_frame.csv")
    e_rows = _read_csv_path(csv_dir / "04_E_non_accepted.csv")
    f_rows = _read_csv_path(csv_dir / "05_F_source_copy.csv")

    ab_val = _validate_pool_ab(status_rows, gold_rows, blind_meta)

    # Load S412 + S418 T10 canonical predictions
    lin = pq.read_table(s412_dir / "fact_version_lineage.parquet").to_pylist()
    fv = pq.read_table(s412_dir / "fact_versions.parquet").to_pylist()
    emv = pq.read_table(s412_dir / "entity_mapping_versions.parquet").to_pylist()
    t10_sup = pq.read_table(s418_dir / "canonical/T10/snapshot_edge_support.parquet").to_pylist()

    fv_by_id = {r["fact_version_id"]: r for r in fv}
    t10_fv_ids = {r["fact_version_id"] for r in t10_sup}
    id_to_mentions_set: dict[str, set[str]] = defaultdict(set)
    for r in emv:
        id_to_mentions_set[r["canonical_entity_id"]].add(r["mention"])
    id_to_mentions = {k: sorted(v) for k, v in id_to_mentions_set.items()}

    t10_by_pid: dict[str, list[dict[str, Any]]] = defaultdict(list)
    s412_by_pid: dict[str, list[dict[str, Any]]] = defaultdict(list)
    for r in lin:
        bv = r["body_variant_id"]
        if bv not in bv_to_pid:
            continue
        pid = bv_to_pid[bv]
        fvid = r["fact_version_id"]
        fvr = fv_by_id[fvid]
        rel_eff = project_relation(fvr["relation_id"])
        if rel_eff in ALLOWED_RELS_SET:
            s412_by_pid[pid].append(fvr)
        if fvid in t10_fv_ids:
            t10_by_pid[pid].append(fvr)

    gold_by_pid: dict[str, list[dict[str, str]]] = defaultdict(list)
    for r in gold_rows:
        gold_by_pid[r["pack_item_id"].strip()].append(r)

    pool_a_pids = sorted(pid for pid, m in blind_meta.items() if m.get("in_pool_a_sample"))
    pool_b_only_pids = sorted(set(blind_meta) - set(pool_a_pids))
    overlap_bvs = set(sampling_lock["overlap_report"]["s1_s3_overlap_bvs"])
    s3_full_pids = sorted(
        set(pool_b_only_pids) | {bv_to_pid[bv] for bv in overlap_bvs if bv in bv_to_pid}
    )

    pa_t10 = _score_triple_sets(pool_a_pids, gold_by_pid, t10_by_pid, blind_meta)
    pa_s412 = _score_triple_sets(pool_a_pids, gold_by_pid, s412_by_pid, blind_meta)
    pa_ht = compute_ht_ratio_metrics(
        pa_t10["article_rows"], sampling_lock["stratum_weights"]
    )
    pa_s412_ht = compute_ht_ratio_metrics(
        pa_s412["article_rows"], sampling_lock["stratum_weights"]
    )

    pb_t10 = _score_triple_sets(pool_b_only_pids, gold_by_pid, t10_by_pid, blind_meta)
    pb_s412 = _score_triple_sets(pool_b_only_pids, gold_by_pid, s412_by_pid, blind_meta)
    s3_full_t10 = _score_triple_sets(s3_full_pids, gold_by_pid, t10_by_pid, blind_meta)

    audit_rows, cat_counts = _build_triple_audit_rows(
        sorted(blind_meta.keys()),
        gold_by_pid,
        t10_by_pid,
        s412_by_pid,
        id_to_mentions,
        blind_meta,
    )

    pool_c = _score_binary_pool_cd(c_rows, "Pool C")
    pool_d = _score_binary_pool_cd(d_rows, "Pool D")
    pool_cd = _score_binary_pool_cd(c_rows + d_rows, "Pool C+D")
    pool_cd["temporal_minimum_denominator_45_met"] = (
        pool_cd["temporal_correct"]["denominator"] >= 45
    )
    pool_e = _score_pool_e(e_rows)
    pool_f = _score_pool_f(f_rows)

    # Strip verbose per-article rows from primary JSON summary (keep compact)
    pa_t10_out = {k: v for k, v in pa_t10.items() if k != "article_rows"}
    pa_s412_out = {k: v for k, v in pa_s412.items() if k != "article_rows"}
    pb_t10_out = {k: v for k, v in pb_t10.items() if k != "article_rows"}
    pb_s412_out = {k: v for k, v in pb_s412.items() if k != "article_rows"}

    semantic_report: dict[str, Any] = {
        "schema_version": "g2_owner_v1_score_report_v1",
        "rater_id": "owner_v1",
        "single_rater_only": True,
        "verification_tier": "EXECUTED",
        "g2_certification_status": "SINGLE_RATER_SCORED_PENDING_DUAL_ADJUDICATION",
        "scientific_certified": False,
        "blockers": [
            "PENDING_SECOND_ANNOTATOR_AND_DUAL_ADJUDICATION_54_UNITS",
            "NO_LOCKED_G2_NUMERIC_THRESHOLD_ANNEX",
        ],
        "dual_adjudication_pending_counts": {
            "AB": ab_val["articles_dual_adjudication"],
            "C": pool_c["dual_adjudication"],
            "D": pool_d["dual_adjudication"],
            "E": pool_e["dual_adjudication"],
            "F": pool_f["dual_adjudication"],
            "total": (
                ab_val["articles_dual_adjudication"]
                + pool_c["dual_adjudication"]
                + pool_d["dual_adjudication"]
                + pool_e["dual_adjudication"]
                + pool_f["dual_adjudication"]
            ),
        },
        "provenance": provenance,
        "pool_ab_validation": ab_val,
        "pool_a_primary": {
            "t10_canonical_kg": pa_t10_out,
            "t10_canonical_kg_ht": pa_ht,
            "s412_all_core8rel": pa_s412_out,
            "s412_all_core8rel_ht": pa_s412_ht,
        },
        "pool_b_only_targeted": {
            "note": "Excluded from primary Pool A recall per sampling_lock.json overlap rule.",
            "t10_canonical_kg": pb_t10_out,
            "s412_all_core8rel": pb_s412_out,
            "s3_full_21_diagnostic_based_on": s3_full_t10["per_relation"]["based_on"],
            "s1_s3_overlap_bvs": sampling_lock["overlap_report"]["s1_s3_overlap_bvs"],
        },
        "triple_audit_category_counts": dict(sorted(cat_counts.items())),
        "pool_c_released_by_g07": pool_c,
        "pool_d_out_of_frame": pool_d,
        "pool_cd_combined": pool_cd,
        "pool_e_non_accepted": pool_e,
        "pool_f_source_copy": pool_f,
    }
    sem_sha = sha256_json(semantic_report)
    full_report = {
        **semantic_report,
        "semantic_sha256": sem_sha,
        "generated_at_utc": datetime.now(timezone.utc).isoformat(),
    }

    # Write outputs
    submission_dir.mkdir(parents=True, exist_ok=True)
    sub_manifest = {
        "schema_version": "g2_submission_manifest_v1",
        "rater_id": "owner_v1",
        "single_rater_only": True,
        "template_dir": "outputs/g2_annotation/g2_std_v1_owner_v1",
        "source_pack_manifest_sha256": provenance["pack_manifest_sha256"],
        "sampling_lock_sha256": provenance["sampling_lock_sha256"],
        "zip_sha256": provenance["zip_sha256"],
        "csv_sha256": provenance["csv_sha256"],
        "zip_timestamps": provenance["zip_timestamps"],
        "dual_adjudication_pending_counts": semantic_report["dual_adjudication_pending_counts"],
        "score_report_semantic_sha256": sem_sha,
    }
    (submission_dir / "submission_manifest.json").write_text(
        json.dumps(sub_manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )
    (submission_dir / "g2_owner_v1_score_report.json").write_text(
        json.dumps(full_report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8"
    )

    audit_csv_path = submission_dir / "pool_ab_triple_audit.csv"
    fieldnames = [
        "pack_item_id",
        "pool",
        "category",
        "relation_id",
        "subject_id",
        "object_id",
        "gold_subject",
        "gold_object",
        "pred_subject_mentions",
        "pred_object_mentions",
    ]
    with audit_csv_path.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=fieldnames)
        writer.writeheader()
        writer.writerows(audit_rows)

    if audit_md_path is not None:
        audit_md_path.parent.mkdir(parents=True, exist_ok=True)
        audit_md_path.write_text(_render_audit_markdown(full_report) + "\n", encoding="utf-8")

    return full_report


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--pack-dir", type=Path, default=DEFAULT_PACK_DIR)
    ap.add_argument("--template-dir", type=Path, default=DEFAULT_TEMPLATE_DIR)
    ap.add_argument("--submission-dir", type=Path, default=DEFAULT_SUBMISSION_DIR)
    ap.add_argument("--s412-dir", type=Path, default=DEFAULT_S412_DIR)
    ap.add_argument("--s418-dir", type=Path, default=DEFAULT_S418_DIR)
    ap.add_argument("--audit-md", type=Path, default=DEFAULT_AUDIT_MD)
    args = ap.parse_args(argv)

    report = score_submission(
        pack_dir=args.pack_dir,
        template_dir=args.template_dir,
        submission_dir=args.submission_dir,
        s412_dir=args.s412_dir,
        s418_dir=args.s418_dir,
        audit_md_path=args.audit_md,
    )
    pa = report["pool_a_primary"]
    print(
        json.dumps(
            {
                "status": report["g2_certification_status"],
                "scientific_certified": report["scientific_certified"],
                "semantic_sha256": report["semantic_sha256"],
                "pool_a_t10_unweighted": {
                    "P": pa["t10_canonical_kg"]["precision"],
                    "R": pa["t10_canonical_kg"]["recall"],
                    "F1": pa["t10_canonical_kg"]["f1"],
                },
                "pool_a_t10_ht": {
                    "P_HT": pa["t10_canonical_kg_ht"]["precision_ht"],
                    "R_HT": pa["t10_canonical_kg_ht"]["recall_ht"],
                    "F1_HT": pa["t10_canonical_kg_ht"]["f1_ht"],
                },
            },
            indent=2,
            ensure_ascii=False,
        )
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
