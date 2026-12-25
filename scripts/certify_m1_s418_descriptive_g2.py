"""Fail-closed M1 canonical_s418 certifier for descriptive G2 (AMEND-2026-013).

Issues status='PASS_WITH_DESCRIPTIVE_G2' with scientific_certified=False (NEVER fabricates
scientific_certified=True when numeric G2 thresholds are absent). Separate from the legacy
scripts/certify_m1_production_gates.py, which remains preserved intact.
"""

from __future__ import annotations

import argparse
import csv
import json
import re
import sys
from pathlib import Path
from typing import Any

import yaml

ROOT = Path(__file__).resolve().parents[1]
if str(ROOT / "src") not in sys.path:
    sys.path.insert(0, str(ROOT / "src"))

from kg_pipeline.canonical_m1_adapter import EXPECTED_SNAPSHOT_IDS, validate_canonical_s418_layout  # noqa: E402
from kg_pipeline.contract_authority import audit_machine_contract  # noqa: E402
from kg_pipeline.hashing import sha256_file, sha256_json, utc_now_iso  # noqa: E402

_SHA256_RE = re.compile(r"^[0-9a-f]{64}$")
_CASE_ID_SPLIT_RE = re.compile(r"[,;\s|]+")
ALLOWED_REGISTER_STATUSES = frozenset({"AGREED", "ADJUDICATED"})
REQUIRED_REGISTER_COLUMNS = (
    "pool",
    "source_id",
    "r2_id",
    "r1_ref",
    "r2_ref",
    "status",
    "case_ids",
    "reviewer",
    "reviewed_at",
)
REQUIRED_REGISTER_FIELDS = (
    "pool",
    "source_id",
    "r2_id",
    "r1_ref",
    "r2_ref",
    "status",
    "reviewer",
    "reviewed_at",
)
REQUIRED_ADJ_COLUMNS = (
    "case_id",
    "r2_id",
    "field_or_triple",
    "r1_raw",
    "r2_raw",
    "r1_ref",
    "r2_ref",
    "evidence_ref",
    "rule_ref",
    "reason",
    "final_value",
    "status",
    "adjudicator",
    "decided_at",
    "supersedes",
)
REQUIRED_ADJ_FIELDS = (
    "case_id",
    "r2_id",
    "evidence_ref",
    "rule_ref",
    "reason",
    "final_value",
    "status",
    "adjudicator",
    "decided_at",
)


def _finalize(
    *,
    m1_dir: Path,
    checks: list[dict[str, Any]],
    blockers: list[str],
    evidence_hashes: dict[str, str],
    g1_status: str,
    amendment_id: str,
) -> dict[str, Any]:
    status = "PASS_WITH_DESCRIPTIVE_G2" if not blockers else "BLOCKED"
    semantic: dict[str, Any] = {
        "schema_version": "m1_s418_descriptive_g2_cert_v1",
        "mode": "production",
        "m1_layout": "canonical_s418",
        "m1_dir": str(m1_dir),
        "status": status,
        "scientific_certified": False,
        "g1_status": g1_status,
        "g2_mode": "descriptive_dual_adjudicated_54",
        "numeric_g2_thresholds_present": False,
        "amendment_id": amendment_id,
        "checks": checks,
        "blockers": blockers,
        "evidence_hashes": evidence_hashes,
    }
    cert = dict(semantic)
    cert["evaluated_at_utc"] = utc_now_iso()
    cert["certificate_sha256"] = sha256_json(semantic)
    return cert


def _split_case_ids(raw: str) -> list[str]:
    return [tok for tok in _CASE_ID_SPLIT_RE.split(raw.strip()) if tok]


def _read_csv_with_columns(path: Path, required_columns: tuple[str, ...]) -> tuple[list[dict[str, str]], list[str]]:
    with path.open(encoding="utf-8-sig", newline="") as fh:
        reader = csv.DictReader(fh)
        cols = list(reader.fieldnames or [])
        missing = [c for c in required_columns if c not in cols]
        if missing:
            return [], missing
        return list(reader), []


def _check_g2_register(
    register_csv: Path,
    *,
    expected_count: int = 54,
    locked_register_template: Path | None = None,
) -> tuple[bool, str, dict[str, int], list[dict[str, str]], str | None]:
    if not register_csv.is_file():
        return False, f"missing_register:{register_csv}", {}, [], None
    rows, missing_cols = _read_csv_with_columns(register_csv, REQUIRED_REGISTER_COLUMNS)
    if missing_cols:
        return False, f"register_missing_columns:{missing_cols}", {}, [], None
    if len(rows) != expected_count:
        return False, f"register_row_count:{len(rows)}!={expected_count}", {}, [], None

    ids = [str(r.get("r2_id") or "").strip() for r in rows]
    if len(set(ids)) != expected_count or any(not x for x in ids):
        return False, "register_duplicate_or_blank_r2_id", {}, [], None

    template_sha: str | None = None
    if locked_register_template is not None:
        if not locked_register_template.is_file():
            return False, f"missing_locked_register_template:{locked_register_template}", {}, [], None
        tmpl_rows, tmpl_missing = _read_csv_with_columns(locked_register_template, ("pool", "source_id", "r2_id"))
        if tmpl_missing:
            return False, f"template_missing_columns:{tmpl_missing}", {}, [], None
        tmpl_keys = {
            (str(r.get("pool") or "").strip(), str(r.get("source_id") or "").strip(), str(r.get("r2_id") or "").strip())
            for r in tmpl_rows
        }
        got_keys = {
            (str(r.get("pool") or "").strip(), str(r.get("source_id") or "").strip(), str(r.get("r2_id") or "").strip())
            for r in rows
        }
        if len(tmpl_rows) != expected_count or len(tmpl_keys) != expected_count or got_keys != tmpl_keys:
            return False, "register_identity_set_mismatch_vs_locked_template", {}, [], None
        template_sha = sha256_file(locked_register_template)

    counts: dict[str, int] = {"AGREED": 0, "ADJUDICATED": 0, "OPEN": 0, "BLANK_OR_OTHER": 0}
    incomplete = 0
    missing_case_ids = 0
    for r in rows:
        st = str(r.get("status") or "").strip().upper()
        if st in counts:
            counts[st] += 1
        else:
            counts["BLANK_OR_OTHER"] += 1
        if any(not str(r.get(fld) or "").strip() for fld in REQUIRED_REGISTER_FIELDS) or st not in ALLOWED_REGISTER_STATUSES:
            incomplete += 1
        if st == "ADJUDICATED" and not _split_case_ids(str(r.get("case_ids") or "")):
            missing_case_ids += 1
    if counts["OPEN"] > 0 or counts["BLANK_OR_OTHER"] > 0 or incomplete > 0 or missing_case_ids > 0:
        return (
            False,
            f"register_incomplete:counts={counts},incomplete={incomplete},missing_case_ids={missing_case_ids}",
            counts,
            rows,
            template_sha,
        )
    return True, f"complete_{expected_count}:counts={counts}", counts, rows, template_sha


def _check_g2_adjudication(adj_csv: Path, register_rows: list[dict[str, str]]) -> tuple[bool, str, int]:
    if not adj_csv.is_file():
        return False, f"missing_adjudication:{adj_csv}", 0
    rows, missing_cols = _read_csv_with_columns(adj_csv, REQUIRED_ADJ_COLUMNS)
    if missing_cols:
        return False, f"adjudication_missing_columns:{missing_cols}", 0

    reg_by_id = {str(r.get("r2_id") or "").strip(): r for r in register_rows if str(r.get("r2_id") or "").strip()}
    by_case_id: dict[str, dict[str, str]] = {}
    for r in rows:
        cid = str(r.get("case_id") or "").strip()
        if not cid or cid in by_case_id:
            return False, f"adjudication_blank_or_duplicate_case_id:{cid!r}", len(rows)
        by_case_id[cid] = r

    superseded_by: dict[str, str] = {}
    for cid, r in by_case_id.items():
        target = str(r.get("supersedes") or "").strip()
        if not target:
            continue
        if target == cid:
            return False, f"adjudication_self_supersede:{cid}", len(rows)
        if target not in by_case_id:
            return False, f"adjudication_dangling_supersedes:{cid}->{target}", len(rows)
        if target in superseded_by:
            return False, f"adjudication_branching_supersedes:{target}", len(rows)
        if str(r.get("r2_id") or "").strip() != str(by_case_id[target].get("r2_id") or "").strip():
            return False, f"adjudication_supersedes_r2_id_mismatch:{cid}->{target}", len(rows)
        superseded_by[target] = cid

    def _active_tip(start_cid: str) -> str | None:
        cur = start_cid
        seen: set[str] = set()
        while cur in superseded_by:
            if cur in seen:
                return None
            seen.add(cur)
            cur = superseded_by[cur]
        return cur

    for cid in by_case_id:
        if _active_tip(cid) is None:
            return False, f"adjudication_supersedes_cycle:{cid}", len(rows)

    bad_active = 0
    open_active = 0
    unknown_r2 = 0
    for cid, r in by_case_id.items():
        rid = str(r.get("r2_id") or "").strip()
        if reg_by_id and rid not in reg_by_id:
            unknown_r2 += 1
        if cid in superseded_by:
            continue
        st = str(r.get("status") or "").strip().upper()
        if st == "OPEN":
            open_active += 1
        if st != "DECIDED" or any(not str(r.get(fld) or "").strip() for fld in REQUIRED_ADJ_FIELDS):
            bad_active += 1

    if open_active > 0 or bad_active > 0 or unknown_r2 > 0:
        return (
            False,
            f"adjudication_incomplete:open={open_active},bad_active={bad_active},unknown_r2={unknown_r2},total={len(rows)}",
            len(rows),
        )

    linkage_errors: list[str] = []
    for r in register_rows:
        rid = str(r.get("r2_id") or "").strip()
        st = str(r.get("status") or "").strip().upper()
        cids = _split_case_ids(str(r.get("case_ids") or ""))
        if st == "ADJUDICATED" and not cids:
            linkage_errors.append(f"missing_case_ids:{rid}")
            continue
        for cid in cids:
            if cid not in by_case_id:
                linkage_errors.append(f"missing_case:{rid}:{cid}")
                continue
            if str(by_case_id[cid].get("r2_id") or "").strip() != rid:
                linkage_errors.append(f"case_r2_mismatch:{rid}:{cid}")
                continue
            tip = _active_tip(cid)
            if tip is None or str(by_case_id[tip].get("status") or "").strip().upper() != "DECIDED":
                linkage_errors.append(f"case_not_decided:{rid}:{cid}")

    if linkage_errors:
        return False, f"adjudication_linkage_fail:{linkage_errors[:5]}", len(rows)
    return True, f"adjudication_decided:{len(rows)},active:{len(rows) - len(superseded_by)}", len(rows)


def certify_s418_descriptive_g2(
    *,
    repo_root: Path,
    m1_dir: Path,
    g1_cert_path: Path,
    register_csv: Path,
    adjudication_csv: Path,
    r2_submission_manifest: Path,
    amendment_path: Path = Path("amendments/AMEND-2026-013.yaml"),
    locked_register_template: Path | None = None,
    expected_snapshot_ids: tuple[str, ...] = EXPECTED_SNAPSHOT_IDS,
    expected_g1_evaluated_count: int = 10783,
    expected_g2_count: int = 54,
) -> dict[str, Any]:
    checks: list[dict[str, Any]] = []
    blockers: list[str] = []
    ev_hashes: dict[str, str] = {}
    g1_status = "UNKNOWN"
    amendment_id = "AMEND-2026-013"

    # 1. Amendment approved check
    am_path = amendment_path if amendment_path.is_absolute() else (repo_root / amendment_path)
    if not am_path.is_file():
        checks.append({"check_id": "AMENDMENT-APPROVED", "status": "FAIL", "detail": f"missing:{am_path}"})
        blockers.append("MISSING_AMEND_2026_013")
    else:
        ev_hashes["amendment_sha256"] = sha256_file(am_path)
        am_doc = yaml.safe_load(am_path.read_text(encoding="utf-8")) or {}
        amendment_id = str(am_doc.get("amendment_id") or amendment_id)
        am_ok = am_doc.get("amendment_id") == "AMEND-2026-013" and am_doc.get("status") == "APPROVED"
        checks.append({"check_id": "AMENDMENT-APPROVED", "status": "PASS" if am_ok else "FAIL", "detail": f"status={am_doc.get('status')!r}"})
        if not am_ok:
            blockers.append("AMEND_2026_013_NOT_APPROVED")

    # 2. Schema authority
    schema_audit = audit_machine_contract(repo_root)
    schema_ok = schema_audit.get("status") == "PASS"
    checks.append({"check_id": "M1-SCHEMA-AUTHORITY", "status": "PASS" if schema_ok else "FAIL", "detail": f"status={schema_audit.get('status')}"})
    if not schema_ok:
        blockers.append("SCHEMA_AUDIT_NOT_PASS")

    # 3. Canonical S418 layout, parity, and SHA-256 hashes
    actual_m1_manifest_sha: str | None = None
    try:
        layout_info = validate_canonical_s418_layout(m1_dir, expected_snapshot_ids=expected_snapshot_ids, verify_hashes=True)
        actual_m1_manifest_sha = layout_info["manifest_sha256"]
        ev_hashes["s418_manifest_sha256"] = layout_info["manifest_sha256"]
        ev_hashes["canonical_dataset_manifest_sha256"] = layout_info["canonical_dataset_manifest_sha256"]
        ev_hashes["parity_report_sha256"] = layout_info["parity_report_sha256"]
        checks.append({
            "check_id": "M1-CANONICAL-LAYOUT-AND-PARITY",
            "status": "PASS",
            "detail": f"snapshots={layout_info['snapshots_verified']} total_edges={layout_info['total_edges']} hash_files={layout_info['files_hash_verified']}",
        })
    except Exception as exc:
        checks.append({"check_id": "M1-CANONICAL-LAYOUT-AND-PARITY", "status": "FAIL", "detail": str(exc)})
        blockers.append("CANONICAL_S418_LAYOUT_OR_PARITY_FAIL")

    # 4. G1 scientific certificate check
    if not g1_cert_path.is_file():
        g1_status = "MISSING"
        checks.append({"check_id": "G1-CERTIFICATE", "status": "FAIL", "detail": f"missing:{g1_cert_path}"})
        blockers.append("MISSING_G1_CERTIFICATE")
    else:
        ev_hashes["g1_certificate_sha256"] = sha256_file(g1_cert_path)
        g1 = json.loads(g1_cert_path.read_text(encoding="utf-8"))
        g1_status = str(g1.get("status") or "UNKNOWN")
        g1_ev = g1.get("evidence_hashes") or {}
        g1_ok = (
            g1.get("gate") == "G1"
            and g1_status == "PASS"
            and int(g1.get("evaluated_count", -1)) == expected_g1_evaluated_count
            and g1_ev.get("temporal_normal_sha256") == g1_ev.get("temporal_reverse_sha256")
            and bool(g1_ev.get("temporal_normal_sha256"))
            and (actual_m1_manifest_sha is None or g1_ev.get("s418_manifest_sha256") == actual_m1_manifest_sha)
        )
        checks.append({
            "check_id": "G1-CERTIFICATE",
            "status": "PASS" if g1_ok else "FAIL",
            "detail": f"status={g1_status} evaluated={g1.get('evaluated_count')}",
        })
        if not g1_ok:
            blockers.append("G1_CERTIFICATE_INVALID")

    # 5. G2-R2 54-unit dual adjudication completeness & cross-table linkage
    reg_ok, reg_detail, _counts, reg_rows, tmpl_sha = _check_g2_register(
        register_csv,
        expected_count=expected_g2_count,
        locked_register_template=locked_register_template,
    )
    checks.append({"check_id": "G2-R2-REGISTER-54", "status": "PASS" if reg_ok else "FAIL", "detail": reg_detail})
    if reg_ok:
        ev_hashes["g2_register_54_sha256"] = sha256_file(register_csv)
        if tmpl_sha is not None:
            ev_hashes["g2_locked_register_template_sha256"] = tmpl_sha
    else:
        blockers.append("G2_R2_REGISTER_INCOMPLETE")

    adj_ok, adj_detail, _n_adj = _check_g2_adjudication(adjudication_csv, reg_rows)
    checks.append({"check_id": "G2-R2-ADJUDICATION", "status": "PASS" if adj_ok else "FAIL", "detail": adj_detail})
    if adj_ok:
        ev_hashes["g2_adjudication_sha256"] = sha256_file(adjudication_csv)
    else:
        blockers.append("G2_R2_ADJUDICATION_INCOMPLETE")

    if not r2_submission_manifest.is_file():
        checks.append({"check_id": "G2-R2-SUBMISSION-MANIFEST", "status": "FAIL", "detail": f"missing:{r2_submission_manifest}"})
        blockers.append("MISSING_G2_R2_SUBMISSION_MANIFEST")
    else:
        ev_hashes["g2_r2_submission_manifest_sha256"] = sha256_file(r2_submission_manifest)
        sub = json.loads(r2_submission_manifest.read_text(encoding="utf-8"))
        agree_sha = str(sub.get("pre_adjudication_agreement_sha256") or "")
        rater_id = str(sub.get("rater_id") or "").strip()
        indep = sub.get("blind_independence_confirmed") is True
        sub_ok = bool(rater_id) and indep and bool(_SHA256_RE.match(agree_sha))
        checks.append({
            "check_id": "G2-R2-SUBMISSION-MANIFEST",
            "status": "PASS" if sub_ok else "FAIL",
            "detail": f"rater={rater_id!r} blind_confirmed={indep} agreement_sha_valid={bool(_SHA256_RE.match(agree_sha))}",
        })
        if not sub_ok:
            blockers.append("G2_R2_SUBMISSION_MANIFEST_INVALID")

    return _finalize(
        m1_dir=m1_dir,
        checks=checks,
        blockers=blockers,
        evidence_hashes=ev_hashes,
        g1_status=g1_status,
        amendment_id=amendment_id,
    )


def main(argv: list[str] | None = None) -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--repo-root", type=Path, default=ROOT)
    ap.add_argument("--m1-dir", type=Path, required=True)
    ap.add_argument("--g1-cert", type=Path, required=True)
    ap.add_argument("--register-csv", type=Path, required=True)
    ap.add_argument("--adjudication-csv", type=Path, required=True)
    ap.add_argument("--r2-submission-manifest", type=Path, required=True)
    ap.add_argument("--amendment", type=Path, default=Path("amendments/AMEND-2026-013.yaml"))
    ap.add_argument("--locked-register-template", type=Path, default=None)
    ap.add_argument("--out-json", type=Path, default=None)
    args = ap.parse_args(argv)

    cert = certify_s418_descriptive_g2(
        repo_root=args.repo_root,
        m1_dir=args.m1_dir,
        g1_cert_path=args.g1_cert,
        register_csv=args.register_csv,
        adjudication_csv=args.adjudication_csv,
        r2_submission_manifest=args.r2_submission_manifest,
        amendment_path=args.amendment,
        locked_register_template=args.locked_register_template,
    )
    rendered = json.dumps(cert, indent=2, ensure_ascii=False) + "\n"
    if args.out_json is not None:
        if args.out_json.exists():
            raise FileExistsError(f"Refusing to overwrite existing certificate: {args.out_json}")
        args.out_json.parent.mkdir(parents=True, exist_ok=True)
        with args.out_json.open("x", encoding="utf-8") as fh:
            fh.write(rendered)
    print(f"CERT_S418_STATUS={cert['status']} scientific_certified={cert['scientific_certified']} blockers={len(cert['blockers'])}")
    return 0 if cert["status"] == "PASS_WITH_DESCRIPTIVE_G2" else 2


if __name__ == "__main__":
    raise SystemExit(main())
