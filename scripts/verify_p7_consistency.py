"""Rebuild the P7 evidence tables in memory and verify the sealed submission (read-only)."""

from __future__ import annotations

import argparse
import hashlib
import importlib
import json
import re
import subprocess
import sys
import unicodedata
import zipfile
from collections import defaultdict
from pathlib import Path
from typing import Any
from xml.etree import ElementTree as ET

import numpy as np
import pandas as pd
import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from src.evaluation.n1_panel import path_answers  # noqa: E402
from src.statistics.two_way_fixed_effects import fit_two_way_fe, wild_cluster_bootstrap  # noqa: E402


def _import_pymupdf() -> Any:
    """Import pymupdf safely even when pytest puts src/ on sys.path (shadowing stdlib statistics)."""
    if "pymupdf" in sys.modules:
        return sys.modules["pymupdf"]
    src_dir = str((ROOT / "src").resolve())
    saved_path = list(sys.path)
    saved_stats = sys.modules.get("statistics")
    try:
        sys.path = [p for p in sys.path if str(Path(p or ".").resolve()) != src_dir]
        if saved_stats is not None:
            stats_file = getattr(saved_stats, "__file__", "") or ""
            if stats_file and str(Path(stats_file).resolve()).startswith(src_dir):
                del sys.modules["statistics"]
        return importlib.import_module("pymupdf")
    finally:
        sys.path = saved_path
        if saved_stats is not None:
            sys.modules["statistics"] = saved_stats

OUT = ROOT / "reports/p7"
W = ROOT / "outputs/w8_locked_s418_20261225"
QR = ROOT / "reports/sedqr_dev128_20261225_v1"
E3 = ROOT / "outputs/ext_20261221_v1/analysis_e3"
KG = ROOT / "outputs/m1_s418_production_20261214"
G2 = ROOT / "outputs/g2_annotation/G2-R2-20261218_closed_v1_20261225"
P6 = ROOT / "reports/p6/submission_manifest.json"
P6_REL = "reports/p6/submission_manifest.json"
LOCK = ROOT / "reports/W8-LOCKED-S418-20261225.md"

# Exact authenticated byte forms of historical reports/p6/submission_manifest.json.
# The two hashes differ strictly by CRLF (working tree) <-> LF (git HEAD).
P6_DISK_CRLF_SHA256 = "1892f4689d743fbf9ef9165e149c0c2a7b3059311070fb6af4b0691469051bff"
P6_HEAD_LF_SHA256 = "6edd9d607655555e8529a62e5132bf9500861c60aa69b8f9d0f20d024a991dce"
P6_ALLOWED_SHA256 = frozenset({P6_DISK_CRLF_SHA256, P6_HEAD_LF_SHA256})

# Exact authenticated byte forms of reports/M2-EXT-E3-20261222.md (CRLF disk <-> LF git).
E3_REPORT_REL = "reports/M2-EXT-E3-20261222.md"
E3_REPORT_DISK_CRLF_SHA256 = "93708961d5dc8e2c0d0a94f3b38ea92e836c84ce8c7f7b954d8802570327064f"
E3_REPORT_HEAD_LF_SHA256 = "69f94d5fdaf0e986560b5898db4084340ba820b549b872d3131f2bfe51196c85"
E3_REPORT_ALLOWED_SHA256 = frozenset({E3_REPORT_DISK_CRLF_SHA256, E3_REPORT_HEAD_LF_SHA256})
EOL_PAIR_SOURCES = {
    P6_REL: (P6_ALLOWED_SHA256, P6_HEAD_LF_SHA256, "P6 manifest"),
    E3_REPORT_REL: (E3_REPORT_ALLOWED_SHA256, E3_REPORT_HEAD_LF_SHA256, "E3 report"),
}

SIGNED = "signed_excess_median"
Table = list[list[str]]
FILES = (
    "REPORT_P7.md",
    "report_p7.tex",
    "p7_tables.tex",
    "report_p7.pdf",
    "Defense_P7.pptx",
    "QA_P7.md",
    "DEMO_P7.md",
)
TEXT_FILES = (
    "REPORT_P7.md",
    "report_p7.tex",
    "p7_tables.tex",
    "QA_P7.md",
    "DEMO_P7.md",
    "submission_manifest.json",
)
REQUIRED_MANIFEST_KEYS = frozenset(
    {
        "schema_version",
        "experiment_id",
        "protocol_version",
        "git",
        "inputs",
        "environment",
        "hardware",
        "access",
        "seed",
        "training_seeds",
        "artifacts",
        "historical_sha256",
        "sources_sha256",
        "slides",
        "pptx_tables",
        "pptx_charts",
        "pptx_workbooks",
        "pptx_notes",
        "pages",
        "tables",
        "table_rows",
        "questions",
        "scientific_certified",
        "interpretation",
        "protocol_sensitivity_matrix",
        "verification_scope",
        "verification_command",
    }
)
EXPECTED_INTERPRETATION = {
    "G2": "PASS_WITH_DESCRIPTIVE_G2",
    "G3": "FAIL",
    "H1": "inconclusive",
    "signed_pseudo_drift": "post hoc",
    "SED+ QR": "Dev exploratory",
    "P3-08": "open",
}
REQUIRED_GOVERNANCE_SOURCES = (
    "reports/p6/submission_manifest.json",
    "reports/W8-LOCKED-S418-20261225.md",
    "configs/protocol_v1.yaml",
    "configs/statistics.yaml",
    "outputs/w8_locked_s418_20261225/m2_entity_drift.parquet",
    "outputs/w8_locked_s418_20261225/m4_qa_panel.parquet",
    "outputs/g2_annotation/G2-R2-20261218_closed_v1_20261225/PROVENANCE_ADDENDUM.json",
    "src/evaluation/n1_panel.py",
    "reports/sedqr_dev128_20261225_v1/blocks.csv",
    "outputs/m2_b51_a1_screening_20261213/manifest.json",
    "outputs/b1_dev_screen_20261215_v1/manifest.json",
    "outputs/role48_dev_20261220_gpu_fresh_v1/manifest.json",
    "outputs/ext_20261221_v1/e3_status.json",
    "outputs/sedqr_dev128_20261225_v1/manifest.json",
    "runs/p3_full168_r3_audit_20261225/audit.log",
)
# Canonical P7 lineage classification, independent of Git index and HEAD.
# 39 Git-tracked source blobs must exist and match at the declared git.commit;
# 28 local-only artifacts (outputs/ and runs/) are verified on disk only.
CANONICAL_GIT_SOURCES = frozenset(
    {
        "amendments/AMEND-2026-013.yaml",
        "amendments/AMEND-2026-014.yaml",
        "configs/prod_m2_m3_m4_v1.yaml",
        "configs/protocol_v1.yaml",
        "configs/statistics.yaml",
        "data/manifests/sources.lock.json",
        "data/manifests/w7_freeze.yaml",
        "reports/M2-EXT-E3-20261222.md",
        "reports/REPORT_C.md",
        "reports/W8-LOCKED-S418-20261225.md",
        "reports/defense/DEMO.md",
        "reports/defense/QA.md",
        "reports/defense/Scope_C.pptx",
        "reports/figures_c/p35b_20261221/extended_cpu/receipt.json",
        "reports/figures_c/p6/e3_calibration_comparison.png",
        "reports/figures_c/p6/e3_mechanism_decomp.png",
        "reports/figures_c/p6/e3_noise_4graphs.png",
        "reports/p6/demo.py",
        "reports/p6/submission_manifest.json",
        "reports/scope_c/check.py",
        "reports/scope_c/e3_tables.tex",
        "reports/scope_c/scope_c.pdf",
        "reports/scope_c/scope_c.tex",
        "reports/scope_c/sources.json",
        "reports/scope_c/tables.tex",
        "reports/sedqr_dev128_20261225_v1/README.md",
        "reports/sedqr_dev128_20261225_v1/blocks.csv",
        "reports/sedqr_dev128_20261225_v1/estimates.csv",
        "reports/sedqr_dev128_20261225_v1/manifest.json",
        "reports/sedqr_dev128_20261225_v1/paired.csv",
        "scripts/build_p6_assets.py",
        "scripts/update_scope_c_slides.py",
        "scripts/verify_p6_consistency.py",
        "src/drift/crossfit.py",
        "src/evaluation/n1_panel.py",
        "src/experiments/prod_m2_m3_m4.py",
        "src/paths/bounded_paths.py",
        "src/statistics/two_way_fixed_effects.py",
        "tests/test_scope_c_check_refs.py",
    }
)
CANONICAL_LOCAL_ONLY_ARTIFACTS = frozenset(
    {
        "outputs/b1_dev_screen_20261215_v1/manifest.json",
        "outputs/ext_20261221_v1/analysis_e3/rows.json",
        "outputs/ext_20261221_v1/analysis_e3/summary.json",
        "outputs/ext_20261221_v1/e3_status.json",
        "outputs/g2_annotation/G2-R2-20261218_closed_v1_20261225/ADJUDICATION.csv",
        "outputs/g2_annotation/G2-R2-20261218_closed_v1_20261225/PROVENANCE_ADDENDUM.json",
        "outputs/g2_annotation/G2-R2-20261218_closed_v1_20261225/REGISTER_54.csv",
        "outputs/g2_annotation/G2-R2-20261218_closed_v1_20261225/m1_s418_descriptive_g2_cert.json",
        "outputs/m1_s418_production_20261214/canonical/T01/snapshot_edges.parquet",
        "outputs/m1_s418_production_20261214/canonical/T02/snapshot_edges.parquet",
        "outputs/m1_s418_production_20261214/canonical/T03/snapshot_edges.parquet",
        "outputs/m1_s418_production_20261214/canonical/T04/snapshot_edges.parquet",
        "outputs/m1_s418_production_20261214/canonical/T05/snapshot_edges.parquet",
        "outputs/m1_s418_production_20261214/canonical/T06/snapshot_edges.parquet",
        "outputs/m1_s418_production_20261214/canonical/T07/snapshot_edges.parquet",
        "outputs/m1_s418_production_20261214/canonical/T08/snapshot_edges.parquet",
        "outputs/m1_s418_production_20261214/canonical/T09/snapshot_edges.parquet",
        "outputs/m1_s418_production_20261214/canonical/T10/snapshot_edges.parquet",
        "outputs/m1_s418_production_20261214/parity_report.json",
        "outputs/m2_b51_a1_screening_20261213/manifest.json",
        "outputs/role48_dev_20261220_gpu_fresh_v1/manifest.json",
        "outputs/sedqr_dev128_20261225_v1/manifest.json",
        "outputs/w8_locked_s418_20261225/m2_entity_drift.parquet",
        "outputs/w8_locked_s418_20261225/m4_qa_panel.parquet",
        "outputs/w8_locked_s418_20261225/prod_m2_m3_m4_manifest.json",
        "outputs/w8_locked_s418_20261225/w8_access_log.jsonl",
        "outputs/w8_locked_s418_20261225_audit/SHA256SUMS",
        "runs/p3_full168_r3_audit_20261225/audit.log",
    }
)
REQUIRED_PDF_KEYWORDS = (
    "Thực thể",
    "dịch chuyển",
    "đối chứng",
    "chênh lệch",
    "phân rã",
    "tái lập",
)
ALLOWED_SENSITIVITY_STATUSES = frozenset({"EXECUTED", "NOT_FOUND", "PARTIAL_UNCONFIRMED"})


def read(path: Path) -> dict[str, Any]:
    return json.loads(path.read_bytes())


def read_yaml(path: Path) -> dict[str, Any]:
    return yaml.safe_load(path.read_text(encoding="utf-8"))


def require(ok: bool, msg: str) -> None:
    if not ok:
        raise ValueError(msg)


def _is_strict_int(value: Any) -> bool:
    return isinstance(value, int) and not isinstance(value, bool)


def _is_nonempty_str(value: Any) -> bool:
    return isinstance(value, str) and bool(value.strip())


def _is_sha256_nonzero(value: Any) -> bool:
    return isinstance(value, str) and bool(re.fullmatch(r"[0-9a-f]{64}", value)) and value != "0" * 64


def sha_bytes(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def sha(path: Path) -> str:
    return sha_bytes(path.read_bytes())


def _verify_eol_pair_bytes(
    data: bytes,
    allowed: frozenset[str],
    head_lf: str,
    label: str,
) -> str:
    """Accept only the two exact authenticated CRLF/LF byte forms of a pinned text artifact."""
    digest = sha_bytes(data)
    require(digest in allowed, f"{label} changed: unexpected sha256={digest}")
    bare_cr = data.count(b"\r") - data.count(b"\r\n")
    require(bare_cr == 0, f"{label} changed: unexpected bare CR bytes")
    lf_digest = sha_bytes(data.replace(b"\r\n", b"\n"))
    require(
        lf_digest == head_lf,
        f"{label} changed: LF-normalized sha256 mismatch ({lf_digest})",
    )
    return digest


def verify_p6_bytes(data: bytes) -> str:
    """Accept only the two exact authenticated P6 manifest byte forms (CRLF disk / LF HEAD)."""
    return _verify_eol_pair_bytes(data, P6_ALLOWED_SHA256, P6_HEAD_LF_SHA256, "P6 manifest")


def historical() -> dict[str, str]:
    verify_p6_bytes(P6.read_bytes())
    require(
        sha(LOCK) == "513a50c908aebc501cd0a472cff4ee65fd4865339fa404188310fd71bf7217f9",
        "W8 report changed",
    )
    bundle = read(P6)["bundle_hashes"]
    paths = [
        ROOT / "data/manifests/w7_freeze.yaml",
        W / "w8_access_log.jsonl",
        W / "prod_m2_m3_m4_manifest.json",
        W / "m2_entity_drift.parquet",
        W / "m4_qa_panel.parquet",
        ROOT / "outputs/w8_locked_s418_20261225_audit/SHA256SUMS",
    ]
    hashes = re.findall(r"[`]([0-9a-f]{64})[`]", LOCK.read_text(encoding="utf8"))
    require(len(hashes) == 6 and len(bundle) == 18, "Incomplete historical hashes")
    expected = {
        **bundle,
        **{p.relative_to(ROOT).as_posix(): v for p, v in zip(paths, hashes, strict=True)},
    }
    for f, h in expected.items():
        require(sha(ROOT / f) == h, f"Historical mismatch: {f}")
    return expected


def dec(x: float, n: int = 5, sign: bool = False) -> str:
    return format(x, ("+" if sign else "") + f".{n}f").replace(".", ",").replace("-", "−")


def count(n: int) -> str:
    return f"{n:,}".replace(",", ".")


def pct(x: float) -> str:
    return dec(100 * x, 2) + "%"


def rate(x: float, n: int) -> str:
    hits = round(n * x)
    require(abs(hits / n - x) < 1e-12, "Inconsistent denominator")
    return f"{count(hits)}/{count(n)} ({pct(x)})"


def g3(m: dict[str, Any], dr: pd.DataFrame) -> Table:
    rows = [["Đích", "Bậc", "TPR", "FPR không chạm", "Mọi nút ngoài đích"]]
    for tid, item in m["m2_positive_control_by_transition"].items():
        z = dr[dr.transition == tid]
        for group, s, base in [
            ("0–2", item["by_bucket"]["bucket_0"], len(z[z.degree_a <= 2])),
            ("≥3", item["deg_ge_3_S3"], len(z[z.degree_a >= 3])),
            ("Gộp", item["pooled"], len(z)),
        ]:
            n = s["injected_count"]
            rows.append(
                [
                    tid[-3:],
                    group,
                    rate(s["sensitivity_sed_ge_2"], n),
                    rate(
                        s["non_injected_fpr_sed_ge_2"],
                        s["untouched_non_injected_count"],
                    ),
                    rate(s["non_injected_all_fpr_sed_ge_2"], base - n),
                ]
            )
    return rows


def neg_control(dr: pd.DataFrame) -> Table:
    """Recompute same-snapshot negative control rate (pseudo_drift_sym_sed >= 2) across all 9 transitions."""
    rows: Table = [["Chuyển tiếp", "Báo giả trôi", "Thực thể", "Tỷ lệ"]]
    transitions = sorted(dr.transition.unique())
    require(len(transitions) == 9, f"Expected 9 transitions, got {len(transitions)}")
    hits_total = 0
    n_total = 0
    for tid in transitions:
        z = dr[dr.transition == tid]
        hits = int((z["pseudo_drift_sym_sed"] >= 2).sum())
        n = int(len(z))
        hits_total += hits
        n_total += n
        if tid == "T01->T02":
            require(hits == 57 and n == 494, f"Unexpected T01->T02 neg control: {hits}/{n}")
        if tid == "T09->T10":
            require(hits == 117 and n == 4256, f"Unexpected T09->T10 neg control: {hits}/{n}")
        rows.append([tid.replace("->", " → "), count(hits), count(n), pct(hits / n)])
    rows.append(["Gộp 9 chuyển tiếp", count(hits_total), count(n_total), pct(hits_total / n_total)])
    return rows


def fit(
    label: str,
    data: pd.DataFrame,
    *,
    degree: bool = False,
    pseudo: bool = False,
    seen: bool = False,
) -> list[str]:
    # Apply the recurrence criterion again after every population restriction.
    sub = data[data.duplicated("query_id", keep=False)]
    q = pd.factorize(sub.query_id)[0]
    t = pd.factorize(sub.transition)[0]
    cols = ["pseudo_r" if pseudo else SIGNED]
    if degree:
        cols.append("control_log_degree")
    y = sub["rr_arm_b_seen_t1" if seen else "rr_arm_b"].to_numpy(float)
    model = fit_two_way_fe(y, sub[cols].to_numpy(float), q, t)
    p = wild_cluster_bootstrap(model, t, 9999, 101)
    return [
        label,
        count(len(sub)),
        count(model["n_queries"]),
        dec(model["beta"][0], 5, True),
        dec(model["se"][0]),
        dec(p, 4),
    ]


def h1(s: dict[str, Any], qa: pd.DataFrame, dr: pd.DataFrame) -> dict[str, Table]:
    keys = qa[["query_id", "transition"]].copy()
    keys["entity_id"] = keys.query_id.str.split("|", regex=False).str[::2]
    keys = (
        keys.explode("entity_id")
        .reset_index(names="row")
        .drop_duplicates(["row", "entity_id"])
    )
    b = keys.merge(dr, how="left", on=["transition", "entity_id"], validate="many_to_one")
    cols = [
        "signed_excess",
        "pseudo_drift_sym_excess",
        "pseudo_drift_sym_sed",
        "sed_plus",
    ]
    require(not b[cols].isna().any().any(), "Missing support")
    agg = b.groupby("row")[cols].median()
    for a, c in zip(
        cols,
        [SIGNED, "pseudo_r", "pseudo_drift_sym_sed", "sed_plus_median"],
        strict=True,
    ):
        if c == "pseudo_r":
            qa[c] = agg[a].to_numpy()
        else:
            require(np.array_equal(agg[a], qa[c]), f"Bad aggregation: {c}")
    d = qa[qa.duplicated("query_id", keep=False)]
    residual = d[[SIGNED, "pseudo_r"]].copy()
    for _ in range(200):
        residual -= residual.groupby(d.query_id).transform("mean")
        residual -= residual.groupby(d.transition).transform("mean")
        if residual.groupby(d.query_id).mean().abs().to_numpy().max() < 1e-13:
            break
    else:
        raise ValueError("Fixed effects projection did not converge")
    corr = residual.corr().iloc[0, 1]
    diag = [["Tổng hợp", "Dòng bằng 0", "Tỷ lệ", "ID biến thiên", "Tỷ lệ ID"]]
    for name, col in [
        ("SED⁺ trung vị", "sed_plus_median"),
        ("SED⁺ trung bình", "sed_plus_mean"),
        ("SED⁺ cực đại", "sed_plus_max"),
        ("r trung vị", SIGNED),
    ]:
        zeros = d[col].eq(0)
        varies = d.groupby("query_id")[col].nunique().gt(1)
        diag.append(
            [
                name,
                count(zeros.sum()),
                pct(zeros.mean()),
                count(varies.sum()),
                pct(varies.mean()),
            ]
        )
    hdr = ["Biến hoặc mẫu", "Dòng", "ID", "Hệ số", "SE", "p WCB"]
    sens = s["H1_sensitivity"]
    require(len(sens) == 13, "Expected 13 sensitivities")

    def result(name: str, v: dict[str, Any]) -> list[str]:
        require(v["status"] == "OK" and v["n_clusters"] == 9, name)
        return [
            name,
            count(v["n_obs"]),
            count(v["n_queries"]),
            dec(v["beta"], 5, True),
            dec(v["se"]),
            dec(v["p_wcb"], 4),
        ]

    main = [
        hdr,
        result("SED⁺ chính", s["H1_primary_sed_plus"]),
        result("Giả trôi SED⁺", s["H1_falsification_sym_pseudo_drift"]),
        result("r có dấu", sens[SIGNED]),
    ]
    require(main[-1] == fit("r có dấu", qa), "Signed W8 replay mismatch")
    extra = [
        hdr,
        fit("r và bậc đích", qa, degree=True),
        fit("Giả trôi có dấu", qa, pseudo=True),
        fit("r trên Seen-at-T1", qa[qa.gold_in_seen_t1], seen=True),
    ]
    loto = [["Bỏ chuyển tiếp", *hdr[1:]]] + [
        fit(t.replace("->", " → "), qa[qa.transition != t])
        for t in sorted(qa.transition.unique())
    ]
    other = [v["p_wcb"] for k, v in sens.items() if k != SIGNED]
    summary = [
        ["Đại lượng", "Giá trị"],
        [
            "Khoảng p của 12 nhánh còn lại",
            dec(min(other), 4) + " đến " + dec(max(other), 4),
        ],
        ["Tương quan sau khi khử hai hiệu ứng", dec(corr, 4)],
        [
            "Lượt bỏ một chuyển tiếp có hệ số âm",
            f"{sum(v[3].startswith('−') for v in loto[1:])}/{len(loto) - 1}",
        ],
    ]
    return {
        "Main": main,
        "Variation": diag,
        "Post": extra,
        "Summary": summary,
        "Sensitivity": [hdr] + [result(k, v) for k, v in sens.items()],
        "Loto": loto,
    }


def protocol_matrix_data() -> list[dict[str, str]]:
    """Build the 5-item protocol sensitivity matrix directly from locked configs and W8 manifest."""
    proto = read_yaml(ROOT / "configs/protocol_v1.yaml")
    stats_cfg = read_yaml(ROOT / "configs/statistics.yaml")
    proto_sens = list(proto["statistics"]["sensitivity"])
    stats_sens = list(stats_cfg["sensitivity"])
    require(proto_sens == stats_sens and len(proto_sens) == 5, "Protocol sensitivity list mismatch")

    w8_manifest = read(W / "prod_m2_m3_m4_manifest.json")
    s = w8_manifest["m4_summary"]
    require(len(s.get("H1_LOTO", {})) == 9, "Expected 9 H1_LOTO entries")
    require(
        "sed_plus_mean" in s["H1_sensitivity"] and "sed_plus_max" in s["H1_sensitivity"],
        "Missing mean/max query drift",
    )
    require("signed_excess_median" in s["H1_sensitivity"], "Missing signed_excess_median")
    require("control_log_degree" in s["H1_sensitivity"], "Missing control_log_degree")

    return [
        {
            "item": "LOTO",
            "status": "EXECUTED",
            "evidence_path": "outputs/w8_locked_s418_20261225/prod_m2_m3_m4_manifest.json",
            "evidence_key": "m4_summary.H1_LOTO (9/9 lượt bỏ mốc)",
            "note": "Đã chạy cho SED⁺ chính (W8) và r hậu nghiệm (Bảng B1)",
        },
        {
            "item": "delta_RR_stable_subset",
            "status": "NOT_FOUND",
            "evidence_path": "",
            "evidence_key": "Chưa có trong prod_m2_m3_m4.py và H1_sensitivity",
            "note": "Khoảng trống quản trị còn mở; chưa thấy amendment miễn trừ",
        },
        {
            "item": "mean_max_query_drift",
            "status": "EXECUTED",
            "evidence_path": "outputs/w8_locked_s418_20261225/prod_m2_m3_m4_manifest.json",
            "evidence_key": "m4_summary.H1_sensitivity.sed_plus_mean, sed_plus_max",
            "note": "p WCB lần lượt 0,4979 và 0,4715 (Bảng A1)",
        },
        {
            "item": "signed_raw_excess",
            "status": "EXECUTED",
            "evidence_path": "outputs/w8_locked_s418_20261225/prod_m2_m3_m4_manifest.json",
            "evidence_key": "m4_summary.H1_sensitivity.signed_excess_median",
            "note": "Hệ số −0,43692, p WCB 0,0064 (Bảng 4, A1)",
        },
        {
            "item": "one_pre_specified_covariance",
            "status": "PARTIAL_UNCONFIRMED",
            "evidence_path": "outputs/w8_locked_s418_20261225/prod_m2_m3_m4_manifest.json",
            "evidence_key": "m4_summary.H1_sensitivity.control_log_degree",
            "note": "Ánh xạ sang log(1 + bậc đích) nhưng chưa có amendment đăng ký chính thức (RV-06 nêu biến bất ổn nền)",
        },
    ]


def protocol_table(entries: list[dict[str, str]]) -> Table:
    rows: Table = [["Mục giao thức", "Trạng thái", "Bằng chứng", "Ghi chú"]]
    for e in entries:
        rows.append([e["item"], e["status"], e["evidence_key"], e["note"]])
    return rows


def ranking(qa: pd.DataFrame, s: dict[str, Any]) -> dict[str, Table]:
    graphs: dict[str, set[tuple[str, str, str]]] = {}
    direct_links: dict[str, set[tuple[str, str]]] = {}
    entities: dict[str, set[str]] = {}
    adj_by_t: dict[str, dict[tuple[str, str], set[str]]] = {}
    for i in range(1, 11):
        t = f"T{i:02d}"
        frame = pd.read_parquet(KG / "canonical" / t / "snapshot_edges.parquet")
        triples = list(frame[["subject_id", "relation_id", "object_id"]].itertuples(index=False, name=None))
        graphs[t] = set(triples)
        direct_links[t] = {(h, o) for h, _, o in triples}
        entities[t] = set(frame.subject_id) | set(frame.object_id)
        adj: dict[tuple[str, str], set[str]] = defaultdict(set)
        for src, rel, dst in triples:
            adj[(src, rel)].add(dst)
        adj_by_t[t] = adj
        require(len(graphs[t]) == len(frame) and entities["T01"] <= entities[t], t)

    paths = 0
    gold_in_answers = 0
    ans_lens: list[int] = []
    new_shortcut_diffs: list[float] = []
    q_heads: list[str] = []
    q_golds: list[str] = []
    q_rels: list[tuple[str, ...]] = []
    for row in qa.itertuples(index=False):
        a, b = row.transition.split("->")
        k = row.query_id.split("|")
        head, gold, rels = k[0], k[-1], tuple(k[1::2])
        q_heads.append(head)
        q_golds.append(gold)
        q_rels.append(rels)
        require(
            (head in entities["T01"] and gold in entities["T01"]) == row.gold_in_seen_t1,
            "Seen-at-T1",
        )
        triples = set(zip(k[::2], k[1::2], k[2::2]))
        require(len(triples) == row.hop and triples <= graphs[a], "Query path")
        paths += int(triples <= graphs[b])
        # Verify gold membership in path_answers() equivalent on target snapshot
        ans = {head}
        for rel in rels:
            nxt: set[str] = set()
            for src in ans:
                nxt |= adj_by_t[b].get((src, rel), set())
            ans = nxt
        ans_lens.append(len(ans))
        gold_in_answers += int(gold in ans)
        in_a_dir = (head, gold) in direct_links[a] or (gold, head) in direct_links[a]
        in_b_dir = (head, gold) in direct_links[b] or (gold, head) in direct_links[b]
        require(not in_a_dir, "Unexpected source direct link")
        if in_b_dir:
            new_shortcut_diffs.append(float(row.rr_arm_c - row.rr_arm_b))

    # Cross-check one sample row directly with src.evaluation.n1_panel.path_answers
    sample_row = qa.iloc[0]
    _, sample_b = sample_row.transition.split("->")
    sk = sample_row.query_id.split("|")
    require(
        sk[-1] in path_answers(list(graphs[sample_b]), sk[0], sk[1::2]),
        "path_answers() cross-check failed",
    )

    z = qa[qa.gold_in_seen_t1]
    unseen = qa[~qa.gold_in_seen_t1]
    require(unseen.rr_arm_a_open.eq(0).all() and paths == len(qa), "OOV or retained paths")
    require(gold_in_answers == len(qa), f"Gold membership failed: {gold_in_answers}/{len(qa)}")

    h = [["Mẫu và ứng viên", "Dòng", "RR của A", "RR của B", "B − A", "p WCB"]]
    for label, d, key, tag in [
        ("Đã biết, giao T1", z, "seen_t1", "H2_retrain_vs_frozen_seen_t1"),
        ("Đã biết, mở", z, "open", None),
        ("Ngoài T1, mở", unseen, "open", None),
        ("Toàn bộ, mở", qa, "open", "H2_secondary_open_world"),
    ]:
        x, y = d[f"rr_arm_a_{key}"].mean(), d[f"rr_arm_b_{key}"].mean()
        if tag:
            require(abs(y - x - s[tag]["mean_delta"]) < 1e-12, tag)
        h.append(
            [
                label,
                count(len(d)),
                dec(x),
                dec(y),
                dec(y - x, 5, True),
                dec(s[tag]["p_wcb"], 4) if tag else "—",
            ]
        )

    def changes(label: str, diff: pd.Series) -> list[str]:
        return [
            label,
            count(diff.gt(0).sum()),
            count(diff.eq(0).sum()),
            count(diff.lt(0).sum()),
        ]

    change = [["So sánh RR", "Tăng", "Giữ nguyên", "Giảm"]] + [
        changes(f"{k.upper()} khi mở rộng", z[f"rr_arm_{k}_open"] - z[f"rr_arm_{k}_seen_t1"])
        for k in "ab"
    ]

    # P7-A03: H2 win/tie/loss decomposition on Seen-at-T1 (8,898 rows)
    diff_ba = z["rr_arm_b_seen_t1"] - z["rr_arm_a_seen_t1"]
    b_win = diff_ba.gt(0)
    a_win = diff_ba.lt(0)
    tie = diff_ba.eq(0)
    n_b, n_a, n_t = int(b_win.sum()), int(a_win.sum()), int(tie.sum())
    require(n_b + n_a + n_t == len(z) == 8898, "H2 win-tie-loss sum mismatch")
    gain_b = float(diff_ba[b_win].mean())
    loss_b = float(diff_ba[a_win].mean())
    weighted = (n_b * gain_b + n_a * loss_b) / len(z)
    require(abs(weighted - float(diff_ba.mean())) < 1e-12, "H2 weighted mean mismatch")
    n_a_rr1 = int(z["rr_arm_a_seen_t1"].eq(1.0).sum())
    n_b_rr1 = int(z["rr_arm_b_seen_t1"].eq(1.0).sum())
    require(n_a_rr1 == 1351 and n_b_rr1 == 512, "H2 RR=1 counts mismatch")
    htwo_decomp: Table = [
        ["Nhóm (B − A, Seen-at-T1)", "Số dòng", "Tỷ lệ", "ΔRR TB trong nhóm"],
        ["B tốt hơn A (B > A)", count(n_b), pct(n_b / len(z)), dec(gain_b, 5, True)],
        ["A tốt hơn B (A > B)", count(n_a), pct(n_a / len(z)), dec(loss_b, 5, True)],
        ["Hòa (B = A)", count(n_t), pct(n_t / len(z)), dec(0.0, 5, False)],
        ["Tổng hợp có trọng số", count(len(z)), "100,00%", dec(weighted, 5, True)],
    ]

    n1, n2 = len(entities["T01"]), len(entities["T10"])
    pop = [
        ["Thực thể T01", "Thực thể T10", "Tỷ số", "Ngoài T1", "Tổng lượt cạnh", "Bộ ba T10"],
        [
            count(n1),
            count(n2),
            dec(n2 / n1, 2) + "×",
            pct(len(unseen) / len(qa)),
            count(sum(map(len, graphs.values()))),
            count(len(graphs["T10"])),
        ],
    ]
    delta = qa.rr_arm_c - qa.rr_arm_b
    v = s["H3a_arm_c_vs_arm_b"]
    require(abs(delta.mean() - v["mean_delta"]) < 1e-12, "H3a")
    path = [
        ["RR của B", "RR của C", "C − B", "p WCB", "Đường đi còn nguyên"],
        [
            dec(qa.rr_arm_b.mean()),
            dec(qa.rr_arm_c.mean()),
            dec(delta.mean(), 5, True),
            dec(v["p_wcb"], 4),
            f"{count(paths)}/{count(len(qa))}",
        ],
    ]

    # P7-A04: H3a structural breakdown
    df_h3 = pd.DataFrame(
        {"transition": qa["transition"].to_numpy(), "head": q_heads, "rels": q_rels, "gold": q_golds}
    )
    n_unique_q = int(df_h3[["transition", "head", "rels"]].drop_duplicates().shape[0])
    n_unique_qg = int(df_h3[["transition", "head", "rels", "gold"]].drop_duplicates().shape[0])
    n_dup_rows = int(df_h3.duplicated(["transition", "head", "rels", "gold"], keep=False).sum())
    ans_s = pd.Series(ans_lens)
    n_single = int(ans_s.eq(1).sum())
    n_multi = int(ans_s.gt(1).sum())
    max_ans = int(ans_s.max())
    n_sc = len(new_shortcut_diffs)
    mean_sc = float(np.mean(new_shortcut_diffs)) if new_shortcut_diffs else 0.0
    require(
        n_unique_q == 35308
        and n_unique_qg == 65668
        and n_dup_rows == 350
        and n_single == 5094
        and n_multi == 60750
        and max_ans == 123
        and n_sc == 53,
        "H3a structure counts mismatch",
    )
    hthree_struct: Table = [
        ["Đại lượng cấu trúc H3a", "Giá trị"],
        ["Dòng đường đi × chuyển tiếp", count(len(qa))],
        ["Tổ hợp (chuyển tiếp, đầu, chuỗi quan hệ)", count(n_unique_q)],
        ["Tổ hợp trên kèm đáp án phân biệt", count(n_unique_qg)],
        ["Dòng trùng đích nhưng khác đường trung gian", count(n_dup_rows)],
        ["Dòng có đúng 1 đáp án hợp lệ", f"{count(n_single)} ({pct(n_single / len(qa))})"],
        ["Dòng có >1 đáp án hợp lệ", f"{count(n_multi)} ({pct(n_multi / len(qa))})"],
        ["Số đáp án hợp lệ cực đại trên một dòng", count(max_ans)],
        ["Gold thuộc tập đáp án hợp lệ", f"{count(gold_in_answers)}/{count(len(qa))}"],
        ["Dòng có nối tắt trực tiếp mới tại đích (ΔRR C − B)", f"{count(n_sc)} ({dec(mean_sc, 5, True)})"],
    ]

    return {
        "Population": pop,
        "Htwo": h,
        "Changes": change,
        "HtwoDecomp": htwo_decomp,
        "Hthree": path,
        "Ranks": [change[0], changes("C so với B", delta)],
        "HthreeStruct": hthree_struct,
    }


def _build_e3_spillover(rows: list[dict[str, Any]]) -> Table:
    """Build E3 far-spillover & target detection table (16 blocks, 192 target-visits/branch)."""
    order = [
        ("WN18RR", "iv_random", "WN18RR random"),
        ("WN18RR", "iv_degree", "WN18RR degree"),
        ("FACT", "iv_random", "FACT S1 random"),
        ("FACT", "iv_degree", "FACT S1 degree"),
        ("RELATION", "iv_random", "RELATION S1 random"),
        ("RELATION", "iv_degree", "RELATION S1 degree"),
    ]
    out: Table = [["KG / nhánh", "Xa chung", "Xa khác", "SED⁺ ≥ 2", "δ > Q95", "TPR@5"]]
    for ds, arm, label in order:
        sub = [r for r in rows if r["bucket"] == -1 and r["dataset"] == ds and r["arm"] == arm]
        require(len(sub) == 16, f"Expected 16 E3 IV blocks for {ds}/{arm}, got {len(sub)}")
        far_shared = float(
            np.mean(
                [
                    r["propagation"]["shared_relation_far"]["flags"]
                    / r["propagation"]["shared_relation_far"]["n"]
                    for r in sub
                ]
            )
        )
        far_iso = float(
            np.mean(
                [
                    r["propagation"]["far_isolated"]["flags"] / r["propagation"]["far_isolated"]["n"]
                    for r in sub
                ]
            )
        )
        n_tot = sum(int(r["n"]) for r in sub)
        require(n_tot == 192, f"Expected 192 target-visits for {ds}/{arm}, got {n_tot}")
        sed_hits = sum(round(r["n"] * r["sed2"]) for r in sub)
        q95_hits = sum(round(r["n"] * r["rate"]) for r in sub)
        tpr5_hits = sum(round(r["n"] * r["tpr5"]) for r in sub)
        if (ds, arm) == ("WN18RR", "iv_random"):
            require(
                abs(100 * sed_hits / n_tot - 9.375) < 1e-12 and (sed_hits, q95_hits, tpr5_hits) == (18, 82, 86),
                "Unexpected WN18RR random target detections",
            )
        out.append(
            [
                label,
                dec(100 * far_shared, 3) + "%",
                dec(100 * far_iso, 3) + "%",
                f"{sed_hits}/{n_tot}",
                f"{q95_hits}/{n_tot}",
                f"{tpr5_hits}/{n_tot}",
            ]
        )
    return out


def _build_dev_paired(dev_manifest: dict[str, Any], scores_dir: Path) -> Table:
    """Verify all 128 NPZ hashes via pinned Dev128 manifest and compute paired untouched QR-M0 table."""
    hashes = dev_manifest["artifacts"]["hashes"]
    npz_entries = sorted(
        (rel, h)
        for rel, h in hashes.items()
        if rel.startswith("outputs/sedqr_dev128_20261225_v1_scores/") and rel.endswith(".npz")
    )
    require(len(npz_entries) == 128, f"Expected 128 pinned Dev128 NPZ entries, got {len(npz_entries)}")
    g_rates: list[float] = []
    r_rates: list[float] = []
    n_untouched = 0
    n_inc = 0
    for rel, expected_sha in npz_entries:
        npz_path = ROOT / rel if scores_dir == ROOT / "outputs/sedqr_dev128_20261225_v1_scores" else scores_dir / Path(rel).name
        require(npz_path.is_file(), f"Missing Dev128 NPZ: {rel}")
        actual_sha = sha(npz_path)
        require(actual_sha == expected_sha, f"Dev128 NPZ hash mismatch for {rel}: {actual_sha} != {expected_sha}")
        with np.load(npz_path) as data:
            mask = data["masks"][6] == 0
            g_fl = data["growth_flags"][:, 0][mask]
            r_fl = data["rw_flags"][:, 0][mask]
            n_untouched += int(mask.sum())
            gm = float(np.mean(g_fl))
            rm = float(np.mean(r_fl))
            g_rates.append(gm)
            r_rates.append(rm)
            if rm > gm:
                n_inc += 1
    g_pct = 100.0 * float(np.mean(g_rates))
    r_pct = 100.0 * float(np.mean(r_rates))
    diff_pp = r_pct - g_pct
    require(n_untouched == 38877 and n_inc == 128, f"Unexpected Dev128 paired totals: {n_untouched}, {n_inc}")
    require(
        abs(g_pct - 4.24574) < 1e-4 and abs(r_pct - 46.89040) < 1e-4,
        f"Unexpected Dev128 paired rates: growth={g_pct:.5f}%, rw={r_pct:.5f}%",
    )
    return [
        ["Chế độ QR-M0 (nút không chạm)", "TB 128 khối", "Lượt nút–khối", "Số khối tăng"],
        ["Tăng trưởng thuần túy", dec(g_pct, 5) + "%", count(n_untouched), "—"],
        ["Nối lại cạnh (không chạm)", dec(r_pct, 5) + "%", count(n_untouched), "—"],
        ["Chênh lệch (nối lại − tăng trưởng)", dec(diff_pp, 5, True) + " đpt", count(n_untouched), f"{n_inc}/128"],
    ]


def development() -> dict[str, Table]:
    rows_raw = json.loads((E3 / "rows.json").read_bytes())
    rows = pd.DataFrame(rows_raw)
    evidence_e3 = read(E3 / "summary.json")
    noise = [["Đồ thị", "Bậc 0–2", "Bậc 3–5", "Bậc ≥6", "Khối giảm dần"]]
    e3 = [["Đồ thị", "Học lại Q95", "Học lại SED⁺", "Ngẫu nhiên Q95", "Theo bậc Q95"]]
    for name in ["WN18RR", "FACT", "RELATION"]:
        label = name if name == "WN18RR" else name + " S1"
        n = evidence_e3["noise"][name]
        noise.append([label, *[dec(x) for x in n["means"]], f"{n['ordered']}/16"])
        part = rows[(rows.bucket == -1) & (rows.dataset == name)]
        vals = []
        for arm, col in [
            ("retrain", "rate"),
            ("retrain", "sed2"),
            ("random", "rate"),
            ("degree", "rate"),
        ]:
            z = part[part.arm == arm]
            require(len(z) == z.block.nunique() == 16, "E3 blocks")
            vals.append(pct(z[col].mean()))
        e3.append([label, *vals])
    wn_d6 = float(evidence_e3["noise"]["WN18RR"]["means"][2])
    rel_d6 = float(evidence_e3["noise"]["RELATION"]["means"][2])
    require(abs(wn_d6 / rel_d6 - 246.63) < 0.05, f"Unexpected WN/REL deg>=6 ratio: {wn_d6/rel_d6}")
    spillover = _build_e3_spillover(rows_raw)
    dev_paired = _build_dev_paired(read(QR / "manifest.json"), ROOT / "outputs/sedqr_dev128_20261225_v1_scores")
    est = pd.read_csv(QR / "estimates.csv", float_precision="round_trip")
    pair = pd.read_csv(QR / "paired.csv", float_precision="round_trip")
    require(len(est) == 648 and len(pair) == 90, "Dev128 dimensions")
    dev = [["Quy tắc", "Nối TPR", "Nối FPR", "Tăng trưởng", "Đổi TPR", "Đổi FPR"]]
    for method in ["M0", "M1", "M2", "M3"]:
        pool = est[
            (est.snapshot == "pooled") & (est.method == method) & (est.group == "all")
        ].set_index("arm")
        dev.append(
            [
                "QR-" + method,
                *[
                    pct(pool.at[a, b + "_rate"])
                    for a, b in [
                        ("rw", "tpr"),
                        ("rw", "fpr"),
                        ("growth", "fpr"),
                        ("swap", "tpr"),
                        ("swap", "fpr"),
                    ]
                ],
            ]
        )
    selected = est[(est.method == "M3") & (est.snapshot != "pooled")]
    growth = selected[(selected.arm == "growth") & selected.group.isin(["0-2", "3-5", "6+"])]
    rw = selected[(selected.arm == "rw") & selected.group.isin(["0-2", "all"])]
    require(
        len(rw) == 16 and (rw.tpr_lo >= 0.5).all() and (rw.fpr_hi <= 0.1).all(),
        "Rewire criteria",
    )
    require(
        len(growth) == 24
        and ((growth.fpr_hi < 0.02) | (growth.fpr_lo > 0.09)).sum() == 4
        and not ((growth.fpr_lo >= 0.02) & (growth.fpr_hi <= 0.09)).any(),
        "Growth calibration",
    )
    ci = [["QR-M3", "Ước lượng", "CI 95%", "Khối có mẫu"]]
    for arm, grp, col, label in [
        ("rw", "all", "tpr", "Nối cạnh, độ nhạy"),
        ("rw", "all", "fpr", "Nối cạnh, báo sai"),
        ("growth", "all", "fpr", "Tăng trưởng, tỷ lệ báo"),
        ("swap", "2", "tpr", "Đổi đuôi, độ nhạy bậc 2"),
    ]:
        part = est[
            (est.method == "M3")
            & (est.snapshot == "pooled")
            & (est.arm == arm)
            & (est.group == grp)
        ]
        require(len(part) == 1, "Missing pooled QR estimate")
        row = part.iloc[0]
        ci.append(
            [
                label,
                pct(row[col + "_rate"]),
                pct(row[col + "_lo"]) + " đến " + pct(row[col + "_hi"]),
                str(int(row[col + "_blocks"])),
            ]
        )
    diff = [["QR-M3 trừ QR-M2", "Độ nhạy", "FPR"]]
    for arm, name in [("rw", "Nối lại cạnh"), ("swap", "Đổi đuôi 50%")]:
        z = pair[
            (pair.comparison == "M3-M2") & (pair.arm == arm) & (pair.group == "all")
        ].set_index("metric")
        diff.append([name, *[dec(100 * z.at[c, "difference"], 2, True) for c in ["tpr", "fpr"]]])
    return {
        "Noise": noise,
        "External": e3,
        "Spillover": spillover,
        "Rules": dev,
        "DevPaired": dev_paired,
        "Intervals": ci,
        "Difference": diff,
    }


def sources() -> dict[str, str]:
    files = [
        P6,
        LOCK,
        ROOT / "configs/protocol_v1.yaml",
        ROOT / "configs/prod_m2_m3_m4_v1.yaml",
        ROOT / "configs/statistics.yaml",
        ROOT / "data/manifests/sources.lock.json",
        KG / "parity_report.json",
        G2 / "m1_s418_descriptive_g2_cert.json",
        G2 / "PROVENANCE_ADDENDUM.json",
        G2 / "REGISTER_54.csv",
        G2 / "ADJUDICATION.csv",
        W / "m2_entity_drift.parquet",
        W / "m4_qa_panel.parquet",
        E3 / "rows.json",
        E3 / "summary.json",
        ROOT / "outputs/ext_20261221_v1/e3_status.json",
        ROOT / "outputs/m2_b51_a1_screening_20261213/manifest.json",
        ROOT / "outputs/b1_dev_screen_20261215_v1/manifest.json",
        ROOT / "outputs/role48_dev_20261220_gpu_fresh_v1/manifest.json",
        QR / "estimates.csv",
        QR / "paired.csv",
        QR / "blocks.csv",
        QR / "manifest.json",
        QR / "README.md",
        ROOT / "outputs/sedqr_dev128_20261225_v1/manifest.json",
        ROOT / "runs/p3_full168_r3_audit_20261225/audit.log",
        ROOT / "reports/figures_c/p35b_20261221/extended_cpu/receipt.json",
        ROOT / "reports/M2-EXT-E3-20261222.md",
        ROOT / "src/statistics/two_way_fixed_effects.py",
        ROOT / "src/experiments/prod_m2_m3_m4.py",
        ROOT / "src/drift/crossfit.py",
        ROOT / "src/paths/bounded_paths.py",
        ROOT / "src/evaluation/n1_panel.py",
        ROOT / "amendments/AMEND-2026-013.yaml",
        ROOT / "amendments/AMEND-2026-014.yaml",
    ]
    files.extend(KG / "canonical" / f"T{i:02d}" / "snapshot_edges.parquet" for i in range(1, 11))
    return {p.relative_to(ROOT).as_posix(): sha(p) for p in files}


def verify_run_counts() -> int:
    """Verify the 35,310 total training runs directly from source manifests and audit logs."""
    a1_runs = int(read(ROOT / "outputs/m2_b51_a1_screening_20261213/manifest.json")["trains_executed"])
    b1_runs = int(read(ROOT / "outputs/b1_dev_screen_20261215_v1/manifest.json")["config"]["trains"])
    role48_runs = int(read(ROOT / "outputs/role48_dev_20261220_gpu_fresh_v1/manifest.json")["completed"])
    e3_runs = int(read(ROOT / "outputs/ext_20261221_v1/e3_status.json")["models"])
    dev128_runs = int(read(ROOT / "outputs/sedqr_dev128_20261225_v1/manifest.json")["trains"])
    r3_log = (ROOT / "runs/p3_full168_r3_audit_20261225/audit.log").read_text(encoding="utf8")
    require("RECEIPTS_168_PASS" in r3_log, "Missing RECEIPTS_168_PASS in R3 audit log")
    r2_runs = 168
    r3_runs = 168
    total = a1_runs + b1_runs + role48_runs + e3_runs + r2_runs + r3_runs + dev128_runs
    require(
        (a1_runs, b1_runs, role48_runs, e3_runs, dev128_runs, total)
        == (894, 8640, 16128, 864, 8448, 35310),
        f"Unexpected run count breakdown: {(a1_runs, b1_runs, role48_runs, e3_runs, r2_runs, r3_runs, dev128_runs, total)}",
    )
    blocks_df = pd.read_csv(QR / "blocks.csv")
    require(len(blocks_df) == 9216, f"Unexpected blocks.csv rows: {len(blocks_df)}")
    return total


def evidence() -> dict[str, Table]:
    m = read(W / "prod_m2_m3_m4_manifest.json")
    s = m["m4_summary"]
    cert = read(G2 / "m1_s418_descriptive_g2_cert.json")
    require(
        cert["status"] == "PASS_WITH_DESCRIPTIVE_G2"
        and cert["scientific_certified"] is False
        and cert["g1_status"] == "PASS",
        "G2",
    )
    require(
        pd.read_csv(G2 / "REGISTER_54.csv").status.value_counts().to_dict()
        == {"AGREED": 24, "ADJUDICATED": 30}
        and pd.read_csv(G2 / "ADJUDICATION.csv").status.value_counts().to_dict()
        == {"DECIDED": 88},
        "G2 registers",
    )
    addendum = read(G2 / "PROVENANCE_ADDENDUM.json")
    require(
        addendum["adjudicator"]["code"] == "PX_01"
        and addendum["adjudicator"]["independent_from_r1_owner_v1"] is False,
        "G2 provenance addendum",
    )
    require(
        m["m3_semantic_auditor"]["label_distribution"] == {"RETAIN": 507}
        and m["m3_fact_versions_provenance"]["s412_dirty_state"],
        "M3",
    )
    receipt = read(ROOT / "reports/figures_c/p35b_20261221/extended_cpu/receipt.json")
    require((receipt["flags_changed"], receipt["reps_changed"]) == (0, 1), "P35B")
    r3 = (ROOT / "runs/p3_full168_r3_audit_20261225/audit.log").read_text(encoding="utf8")
    require(
        "R2_VS_R3_CHECKPOINT_SHA256_EQUAL: 0 / 168" in r3
        and "R2_VS_R3_NPZ_NON_TIMESTAMP_CRC_EQUAL: 168 / 168" in r3,
        "R3",
    )
    verify_run_counts()
    qa = pd.read_parquet(W / "m4_qa_panel.parquet")
    dr = pd.read_parquet(W / "m2_entity_drift.parquet")
    require(
        len(qa) == 65844 and len(dr) == 21787 and qa.query_id.nunique() == 25535,
        "W8 rows",
    )
    proto_entries = protocol_matrix_data()
    return {
        "Control": g3(m, dr),
        "NegControl": neg_control(dr),
        **h1(s, qa, dr),
        **development(),
        **ranking(qa, s),
        "ProtocolMatrix": protocol_table(proto_entries),
    }


def markdown(table: Table) -> str:
    rows = [table[0], ["---"] + ["---:"] * (len(table[0]) - 1), *table[1:]]
    return "\n".join("| " + " | ".join(r) + " |" for r in rows)


def tex(text: str) -> str:
    symbols = {
        "%": r"\%",
        "_": r"\_",
        "&": r"\&",
        "≥": r"$\geq$",
        "≤": r"$\leq$",
        "−": r"$-$",
        "→": r"$\to$",
        "⁺": r"$^{+}$",
        "∞": r"$\infty$",
        "δ": r"$\delta$",
        "β": r"$\beta$",
        "ν": r"$\nu$",
        "α": r"$\alpha$",
        "×": r"$\times$",
        "Δ": r"$\Delta$",
    }
    return "".join(symbols.get(c, c) for c in text)


def latex(tables: dict[str, Table]) -> str:
    result = []
    for name, rows in tables.items():
        spec = "l" + "r" * (len(rows[0]) - 1)
        if name == "ProtocolMatrix":
            spec = (
                r">{\raggedright\arraybackslash}p{0.23\linewidth}"
                r">{\raggedright\arraybackslash}p{0.18\linewidth}"
                r">{\raggedright\arraybackslash}p{0.28\linewidth}"
                r">{\raggedright\arraybackslash}p{0.27\linewidth}"
            )
            result.append(r"\newcommand{\tbl" + name + r"}{\begin{evidence}[7.8pt]{" + spec + "}")
        else:
            result.append(r"\newcommand{\tbl" + name + r"}{\begin{evidence}{" + spec + "}")
        for i, row in enumerate(rows):
            fields = [tex(x) for x in row]
            if name == "ProtocolMatrix":
                fields = [f.replace(r"\_", r"\_\allowbreak{}").replace(".", r".\allowbreak{}") for f in fields]
            if not i:
                fields = [r"\textbf{" + x + "}" for x in fields]
            result.append(" & ".join(fields) + r" \\" + (r"\midrule" if not i else ""))
        result.append(r"\end{evidence}}")
    return "\n".join(result) + "\n"


def _verify_sources_map(recorded: dict[str, str], live: dict[str, str]) -> None:
    require(isinstance(recorded, dict), "sources_sha256 must be a dict")
    for req_src in REQUIRED_GOVERNANCE_SOURCES:
        require(req_src in recorded, f"Missing required governance source: {req_src}")
    require(set(recorded.keys()) == set(live.keys()), "sources_sha256 keys mismatch")
    for key, live_hash in live.items():
        rec_hash = recorded[key]
        if key in EOL_PAIR_SOURCES:
            allowed, _, _ = EOL_PAIR_SOURCES[key]
            require(
                live_hash in allowed and rec_hash in allowed,
                f"Source hash mismatch for {key}: recorded={rec_hash} live={live_hash}",
            )
        else:
            require(
                rec_hash == live_hash,
                f"Source hash mismatch for {key}: recorded={rec_hash} live={live_hash}",
            )


def _count_markdown_tables(report: str) -> int:
    return len(re.findall(r"^\| --- \|(?: ---:\s*\|)+$", report, flags=re.MULTILINE))


def _count_qa_questions(qa_text: str) -> int:
    nums = [int(m) for m in re.findall(r"^### (\d+)\. ", qa_text, flags=re.MULTILINE)]
    require(bool(nums) and nums == list(range(1, len(nums) + 1)), f"Non-sequential QA headings: {nums}")
    return len(nums)


def _verify_pdf(pdf_path: Path, expected_pages: int) -> tuple[int, int]:
    pymupdf = _import_pymupdf()
    with pymupdf.open(pdf_path) as doc:
        n_pages = len(doc)
        require(n_pages == expected_pages, f"PDF page count mismatch: {n_pages} != {expected_pages}")
        full_text_parts = []
        eth_count = 0
        for idx, page in enumerate(doc, 1):
            text = page.get_text()
            page_eth = sum(1 for ch in text if 0x1200 <= ord(ch) <= 0x137F)
            require(page_eth == 0, f"Ethiopic extraction glitch on PDF page {idx}: {page_eth} chars")
            eth_count += page_eth
            full_text_parts.append(text)
    full_text = unicodedata.normalize("NFC", "\n".join(full_text_parts))
    for kw in REQUIRED_PDF_KEYWORDS:
        require(kw in full_text, f"Missing Vietnamese keyword in PDF text: {kw}")
    return n_pages, eth_count


def _resolve_evidence_json_keys(doc: dict[str, Any], evidence_key: str) -> None:
    base = evidence_key.split(" (")[0].strip()
    require(bool(base), "Empty evidence_key")
    raw_parts = [p.strip() for p in base.split(",") if p.strip()]
    require(bool(raw_parts) and "." in raw_parts[0], f"Malformed evidence_key: {evidence_key}")
    parent_prefix = raw_parts[0].rsplit(".", 1)[0]
    paths = [p if "." in p else f"{parent_prefix}.{p}" for p in raw_parts]
    for dotted in paths:
        cur: Any = doc
        for seg in dotted.split("."):
            require(isinstance(cur, dict) and seg in cur, f"Missing JSON key {dotted} in evidence artifact")
            cur = cur[seg]
        require(cur is not None and cur != {} and cur != [], f"Empty JSON value at {dotted}")


def _verify_protocol_matrix(
    entries: Any,
    expected_items: list[str],
    expected_entries: list[dict[str, str]] | None = None,
) -> None:
    truth_entries = expected_entries if expected_entries is not None else protocol_matrix_data()
    require(isinstance(entries, list) and len(entries) == len(expected_items), "Invalid protocol_sensitivity_matrix")
    seen_items = []
    for entry in entries:
        require(isinstance(entry, dict), "Protocol matrix entry must be dict")
        item = entry.get("item")
        status = entry.get("status")
        ev_path = entry.get("evidence_path", "")
        ev_key = entry.get("evidence_key", "")
        require(isinstance(item, str) and item in expected_items, f"Unknown protocol item: {item}")
        require(status in ALLOWED_SENSITIVITY_STATUSES, f"Invalid status for {item}: {status}")
        if status in {"EXECUTED", "PARTIAL_UNCONFIRMED"}:
            ev_file = ROOT / ev_path if isinstance(ev_path, str) and bool(ev_path) else None
            require(ev_file is not None and ev_file.is_file(), f"Missing evidence path for {item}: {ev_path}")
            require(ev_file.suffix == ".json", f"Evidence artifact for {item} must be JSON: {ev_path}")
            require(_is_nonempty_str(ev_key), f"Missing evidence_key for {item}")
            _resolve_evidence_json_keys(read(ev_file), ev_key)
        else:
            require(ev_path == "", f"NOT_FOUND item {item} must not claim evidence_path")
            require(_is_nonempty_str(entry.get("note")), f"NOT_FOUND item {item} must document open gap")
        seen_items.append(item)
    require(seen_items == expected_items, f"Protocol matrix items mismatch: {seen_items} != {expected_items}")
    require(entries == truth_entries, "Protocol sensitivity matrix mismatch vs verified artifact truth")


def _run_git(
    args: list[str],
    *,
    context: str,
    input_bytes: bytes | None = None,
) -> subprocess.CompletedProcess[bytes]:
    """Run a read-only Git command fail-closed (never skip when .git or git binary is unavailable)."""
    require((ROOT / ".git").exists(), f"Missing .git repository metadata at {ROOT}; cannot verify {context}")
    try:
        return subprocess.run(
            ["git", *args],
            cwd=ROOT,
            input=input_bytes,
            capture_output=True,
            check=False,
        )
    except OSError as exc:
        raise ValueError(f"Git unavailable while verifying {context}: {exc}") from exc


def _verify_git_commit_lineage(
    commit: str,
    source_hashes: dict[str, str],
    *,
    require_complete: bool = False,
) -> tuple[int, int]:
    """Verify canonical Git-tracked sources exist and match blobs in the declared commit.

    Independent of the Git index (GIT_INDEX_FILE), working-tree dirty_state, and HEAD.
    Never trusts manifest-supplied exemptions; local-only artifacts are strictly pinned.
    """
    require(
        isinstance(commit, str) and bool(re.fullmatch(r"[0-9a-f]{40}", commit)) and commit != "0" * 40,
        f"Invalid git.commit: {commit}",
    )
    require(
        len(CANONICAL_GIT_SOURCES) == 39
        and len(CANONICAL_LOCAL_ONLY_ARTIFACTS) == 28
        and CANONICAL_GIT_SOURCES.isdisjoint(CANONICAL_LOCAL_ONLY_ARTIFACTS),
        "Internal error: corrupted canonical P7 source sets",
    )
    if not source_hashes:
        require(not require_complete, "Empty lineage source map")
        return 0, 0

    keys = set(source_hashes)
    unknown = sorted(keys - CANONICAL_GIT_SOURCES - CANONICAL_LOCAL_ONLY_ARTIFACTS)
    require(
        not unknown,
        f"Unclassified lineage source path(s) (not in canonical P7 sets): {', '.join(unknown)}",
    )
    if require_complete:
        missing_git = sorted(CANONICAL_GIT_SOURCES - keys)
        require(
            not missing_git,
            f"Missing canonical Git source(s) in manifest lineage: {', '.join(missing_git)}",
        )
        missing_local = sorted(CANONICAL_LOCAL_ONLY_ARTIFACTS - keys)
        require(
            not missing_local,
            f"Missing canonical local-only artifact(s) in manifest lineage: {', '.join(missing_local)}",
        )

    reach_res = _run_git(["cat-file", "-e", f"{commit}^{{commit}}"], context=f"commit reachability ({commit})")
    require(reach_res.returncode == 0, f"Unreachable git.commit in repository: {commit}")

    tracked = sorted(p for p in source_hashes if p in CANONICAL_GIT_SOURCES)
    local_only_count = len(source_hashes) - len(tracked)
    if not tracked:
        return 0, local_only_count

    ls_res = _run_git(["ls-tree", "-r", "-z", commit, "--", *tracked], context=f"tree listing at {commit}")
    require(
        ls_res.returncode == 0,
        f"git ls-tree failed for commit {commit}: {ls_res.stderr.decode('utf-8', errors='replace').strip()}",
    )
    tree_entries: dict[str, str] = {}
    for raw_entry in ls_res.stdout.decode("utf-8").split("\0"):
        if not raw_entry:
            continue
        meta, rel = raw_entry.split("\t", 1)
        _mode, obj_type, oid = meta.split(" ", 2)
        require(obj_type == "blob", f"Non-blob Git entry in commit {commit}: {rel} ({obj_type})")
        tree_entries[rel] = oid

    missing = [rel for rel in tracked if rel not in tree_entries]
    require(not missing, f"Missing Git blob(s) in commit {commit}: {', '.join(missing)}")

    batch_input = "".join(f"{tree_entries[rel]}\n" for rel in tracked).encode("ascii")
    cat_res = _run_git(
        ["cat-file", "--batch"],
        context=f"blob contents at {commit}",
        input_bytes=batch_input,
    )
    require(
        cat_res.returncode == 0,
        f"git cat-file --batch failed for commit {commit}: {cat_res.stderr.decode('utf-8', errors='replace').strip()}",
    )
    stdout = cat_res.stdout
    pos = 0
    for rel in tracked:
        oid = tree_entries[rel]
        nl = stdout.find(b"\n", pos)
        require(nl != -1, f"Truncated git cat-file header for {rel} at commit {commit}")
        header = stdout[pos:nl].decode("utf-8", errors="replace")
        parts = header.split(" ")
        require(
            len(parts) == 3 and parts[0] == oid and parts[1] == "blob",
            f"Unexpected git cat-file header for {rel} at commit {commit}: {header}",
        )
        size = int(parts[2])
        start = nl + 1
        end = start + size
        require(
            end < len(stdout) and stdout[end : end + 1] == b"\n",
            f"Truncated git blob for {rel} at commit {commit}",
        )
        blob = stdout[start:end]
        pos = end + 1

        rec_hash = source_hashes[rel]
        if rel in EOL_PAIR_SOURCES:
            allowed, head_lf, label = EOL_PAIR_SOURCES[rel]
            _verify_eol_pair_bytes(blob, allowed, head_lf, label)
            blob_sha = sha_bytes(blob)
            require(
                blob_sha == head_lf and rec_hash in allowed,
                f"Git blob hash mismatch for {rel} at commit {commit}: blob={blob_sha} recorded={rec_hash}",
            )
        else:
            blob_sha = sha_bytes(blob)
            require(
                blob_sha == rec_hash,
                f"Git blob hash mismatch for {rel} at commit {commit}: blob={blob_sha} recorded={rec_hash}",
            )
    require(pos == len(stdout), f"Unexpected trailing bytes from git cat-file at commit {commit}")
    return len(tracked), local_only_count


def _verify_manifest_schema_and_lineage(record: dict[str, Any], w8_m: dict[str, Any]) -> None:
    schema = read_yaml(ROOT / "configs/schemas/experiment_manifest.schema.yaml")
    require(record.get("schema_version") == schema["schema_version"], "Invalid schema_version")
    missing_schema = set(schema["required"]) - set(record.keys())
    require(not missing_schema, f"Missing required schema keys: {sorted(missing_schema)}")
    require(_is_nonempty_str(record.get("experiment_id")), "Invalid experiment_id")
    require(
        _is_nonempty_str(record.get("protocol_version"))
        and record["protocol_version"] == w8_m["protocol_version"],
        "Invalid protocol_version",
    )

    git_obj = record.get("git")
    require(isinstance(git_obj, dict), "Manifest git must be dict")
    for req_k in schema["fields"]["git"]["required"]:
        require(req_k in git_obj, f"Missing git.{req_k}")
    commit = git_obj.get("commit")
    require(
        isinstance(commit, str) and bool(re.fullmatch(r"[0-9a-f]{40}", commit)) and commit != "0" * 40,
        f"Invalid git.commit: {commit}",
    )
    res = _run_git(["cat-file", "-e", f"{commit}^{{commit}}"], context=f"commit reachability ({commit})")
    require(res.returncode == 0, f"Unreachable git.commit in repository: {commit}")
    require(isinstance(git_obj.get("dirty_state"), bool), "git.dirty_state must be strict bool")

    inputs_obj = record.get("inputs")
    require(isinstance(inputs_obj, dict), "Manifest inputs must be dict")
    for req_k in schema["fields"]["inputs"]["required"]:
        require(req_k in inputs_obj and _is_sha256_nonzero(inputs_obj[req_k]), f"Invalid inputs.{req_k}")
    require(inputs_obj == w8_m["inputs"], "Manifest inputs mismatch vs locked W8 manifest")

    env_obj = record.get("environment")
    require(isinstance(env_obj, dict), "Manifest environment must be dict")
    for req_k in schema["fields"]["environment"]["required"]:
        require(_is_nonempty_str(env_obj.get(req_k)), f"Invalid environment.{req_k}")

    hw_obj = record.get("hardware")
    require(isinstance(hw_obj, dict), "Manifest hardware must be dict")
    for req_k in schema["fields"]["hardware"]["required"]:
        require(_is_nonempty_str(hw_obj.get(req_k)), f"Invalid hardware.{req_k}")

    art_obj = record.get("artifacts")
    require(
        isinstance(art_obj, dict) and isinstance(art_obj.get("hashes"), dict) and bool(art_obj["hashes"]),
        "Invalid artifacts.hashes",
    )

    acc_obj = record.get("access")
    require(isinstance(acc_obj, dict), "Manifest access must be dict")
    for req_k in schema["fields"]["access"]["required"]:
        require(_is_nonempty_str(acc_obj.get(req_k)), f"Invalid access.{req_k}")
    allowed_states = set(schema["fields"]["access"]["allowed_state"])
    require(
        acc_obj["state"] in allowed_states and acc_obj["state"] == "dev",
        f"Invalid P7 access.state: {acc_obj['state']}",
    )


def verify(tables: dict[str, Table], history: dict[str, str]) -> None:
    record = read(OUT / "submission_manifest.json")
    missing_keys = REQUIRED_MANIFEST_KEYS - set(record.keys())
    require(not missing_keys, f"Missing required manifest keys: {sorted(missing_keys)}")
    w8_m = read(W / "prod_m2_m3_m4_manifest.json")
    _verify_manifest_schema_and_lineage(record, w8_m)

    # Strict types and scientific status checks (reject bool-as-int traps!)
    require(record["scientific_certified"] is False, "scientific_certified must be strictly False")
    stats_cfg = read_yaml(ROOT / "configs/statistics.yaml")
    proto_cfg = read_yaml(ROOT / "configs/protocol_v1.yaml")
    require(_is_strict_int(record["seed"]) and record["seed"] == int(stats_cfg["wcb"]["seed"]), "Invalid seed in manifest")
    require(
        isinstance(record["training_seeds"], list)
        and all(_is_strict_int(s) for s in record["training_seeds"])
        and record["training_seeds"] == list(proto_cfg["kge"]["seeds"]),
        "Invalid training_seeds in manifest",
    )

    # Cross-check interpretation strictly against locked artifacts
    interp = record["interpretation"]
    require(isinstance(interp, dict) and interp == EXPECTED_INTERPRETATION, f"Invalid interpretation: {interp}")
    cert = read(G2 / "m1_s418_descriptive_g2_cert.json")
    require(interp["G2"] == cert["status"], "G2 interpretation mismatch vs certificate")
    for tid in ("T05->T06", "T09->T10"):
        require(
            w8_m["m2_positive_control_by_transition"][tid]["pooled"]["sensitivity_sed_ge_2"] < 0.50,
            f"Expected G3 TPR < 0.50 at {tid}",
        )
    require(interp["G3"] == "FAIL", "G3 interpretation must remain FAIL")

    # Verify protocol sensitivity matrix
    _verify_protocol_matrix(
        record["protocol_sensitivity_matrix"],
        list(stats_cfg["sensitivity"]),
        protocol_matrix_data(),
    )

    # Verify historical and governance source lineage (on disk and at declared git.commit)
    require(record["historical_sha256"] == history and len(history) == 24, "Historical SHA-256 mismatch")
    _verify_sources_map(record["sources_sha256"], sources())
    lineage_hashes: dict[str, str] = {}
    for mapping in (record["historical_sha256"], record["sources_sha256"]):
        for rel, digest in mapping.items():
            if rel in lineage_hashes:
                require(lineage_hashes[rel] == digest, f"Conflicting recorded hashes for {rel}")
            else:
                lineage_hashes[rel] = digest
    _verify_git_commit_lineage(record["git"]["commit"], lineage_hashes, require_complete=True)

    # Verify pure LF on P7 text files + verifier
    for rel in TEXT_FILES:
        raw = (OUT / rel).read_bytes()
        require(b"\r" not in raw, f"Non-LF line ending in {rel}")
    require(b"\r" not in Path(__file__).read_bytes(), "Non-LF line ending in verify_p7_consistency.py")

    # Verify P7 output hashes
    files = [OUT / x for x in FILES] + [Path(__file__)]
    require(
        record["artifacts"]["hashes"] == {p.relative_to(ROOT).as_posix(): sha(p) for p in files},
        "P7 output changed",
    )

    # Verify MD <-> LaTeX table parity and counts
    report = (OUT / "REPORT_P7.md").read_text(encoding="utf8")
    doc = (OUT / "report_p7.tex").read_text(encoding="utf8")
    require((OUT / "p7_tables.tex").read_text(encoding="utf8") == latex(tables), "TeX table mismatch")
    n_data_rows = 0
    for k, table in tables.items():
        require(markdown(table) in report and doc.count(r"\tbl" + k + "{}") == 1, f"Missing table {k}")
        n_data_rows += len(table) - 1
    require(
        _is_strict_int(record["tables"]) and record["tables"] == len(tables),
        f"Manifest tables count mismatch: {record['tables']} != {len(tables)}",
    )
    require(
        _count_markdown_tables(report) == len(tables),
        f"Markdown table count mismatch: {_count_markdown_tables(report)} != {len(tables)}",
    )
    require(
        _is_strict_int(record["table_rows"]) and record["table_rows"] == n_data_rows,
        f"Manifest table_rows mismatch: {record['table_rows']} != {n_data_rows}",
    )

    # Verify QA question count
    qa_text = (OUT / "QA_P7.md").read_text(encoding="utf8")
    n_questions = _count_qa_questions(qa_text)
    require(
        _is_strict_int(record["questions"]) and record["questions"] == n_questions,
        f"Manifest questions count mismatch: {record['questions']} != {n_questions}",
    )

    # Verify PDF page count, Ethiopic=0, Vietnamese keywords
    require(_is_strict_int(record["pages"]), "Manifest pages must be strict int")
    n_pages, eth_count = _verify_pdf(OUT / "report_p7.pdf", record["pages"])

    # Verify PPTX integrity, counts, and headline evidence
    with zipfile.ZipFile(OUT / "Defense_P7.pptx") as deck:
        names = deck.namelist()
        require(deck.testzip() is None, "PPTX integrity")
        slides = [n for n in names if re.fullmatch(r"ppt/slides/slide\d+\.xml", n)]
        notes = [n for n in names if re.fullmatch(r"ppt/notesSlides/notesSlide\d+\.xml", n)]
        charts = [n for n in names if re.fullmatch(r"ppt/(?:slides/)?charts/chart\d+\.xml", n)]
        workbooks = [n for n in names if re.fullmatch(r"ppt/(?:slides/)?charts/embeddings/[^/]+\.xlsx", n)]
        pptx_tables = sum(deck.read(n).decode("utf-8").count("<a:tbl>") for n in slides)
        for field, actual in [
            ("slides", len(slides)),
            ("pptx_tables", pptx_tables),
            ("pptx_charts", len(charts)),
            ("pptx_workbooks", len(workbooks)),
            ("pptx_notes", len(notes)),
        ]:
            require(
                _is_strict_int(record[field]) and record[field] == actual,
                f"PPTX {field} mismatch: {record[field]} != {actual}",
            )
        content = " ".join(" ".join(ET.fromstring(deck.read(n)).itertext()) for n in slides)

    for label in (
        "G3 FAIL",
        "11,54%",
        "55,41%",
        "35.308",
        "65.844",
        "0,7950",
        "0,0065",
        "0,6599",
        "QR-M3",
        "8.238",
        "0,07581",
        "P3-08",
        "42,64",
        "30,45",
        "20,72",
    ):
        require(label in content and label in report, "Missing evidence: " + label)

    print(
        f"PASS | {len(tables)} tables ({n_data_rows} data rows) | "
        f"{len(slides)} slides ({pptx_tables} tbl, {len(charts)} charts, {len(workbooks)} xlsx, {len(notes)} notes) | "
        f"{n_pages} PDF pages (Ethiopic={eth_count}) | {n_questions} QA | "
        f"P7 {len(files)} hashes | P6 18/18 | W7/W8 6/6 | {len(record['sources_sha256'])} sources"
    )


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument(
        "--tables-json",
        action="store_true",
        help="Emit source tables only, without certifying the submission.",
    )
    args = parser.parse_args()
    hashes = historical()
    tables = evidence()
    if args.tables_json:
        print(json.dumps(tables, ensure_ascii=False, indent=2))
    else:
        verify(tables, hashes)


if __name__ == "__main__":
    main()
