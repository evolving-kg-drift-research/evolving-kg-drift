"""B1b-GateCert: Fail-closed M1 Production Gate Readiness & Certificate Verifier (AMEND-2026-007).

Verifies:
1. Schema authority: audit_machine_contract(repo_root) == PASS (23/23 tables, schema_version 2.0.0).
2. M1 temporal & provenance invariants: TIME_BASIS_UNVERIFIED == 0, wayback > 0, DRAFT == 0,
   html_files_scanned == articles_processed, published_vs_retrieved_checked == articles_processed.
3. Snapshot & Ontology 2.0 strict 3B-1 invariants: 10 snapshots (T01..T10) present on disk,
   is_CEO_of_edges == 0, Neo4j Stage 4.18 parity 10/10 PASS.
4. Quality evidence hashes: S3A-BLIND-80-R01 report + Gold-50 v2.0 audit JSON.
5. Mode enforcement:
   - --mode production: requires articles_processed == expected_articles (default 3126),
     manifest.mode == "production", and Neo4j live state retained (cleaned_up_after_dryrun == False).
     Fails closed (exit code 2, status="BLOCKED") on partial or dry-run data.
   - --mode dev_dryrun: stamps scientific_certified=False and status="DEV_DRYRUN_PREFLIGHT_PASS".
"""

from __future__ import annotations

import argparse
import hashlib
import json
import sys
from pathlib import Path
from typing import Any

import pyarrow.parquet as pq

from kg_pipeline.contract_authority import audit_machine_contract
from kg_pipeline.contracts import TABLE_SCHEMAS
from kg_pipeline.hashing import sha256_file, sha256_json, utc_now_iso


def certify_m1_run(
    *,
    repo_root: Path,
    m1_dir: Path,
    mode: str = "dev_dryrun",
    expected_articles: int = 3126,
    s3a_report_path: Path = Path("docs/audit/S3A-BLIND-80-R01/s3a_blind_80_R01_evaluation_report.json"),
    gold50_audit_path: Path = Path("outputs/s49_gold50_v20_eval/gold50_stage_and_er_audit.json"),
) -> dict[str, Any]:
    if mode not in ("dev_dryrun", "production"):
        raise ValueError(f"Unsupported mode: {mode!r}")

    blockers: list[str] = []
    checks: list[dict[str, Any]] = []

    # 1. Machine schema authority (23/23 PASS)
    schema_audit = audit_machine_contract(repo_root)
    schema_pass = schema_audit.get("status") == "PASS"
    checks.append({
        "check_id": "M1-SCHEMA-23",
        "status": "PASS" if schema_pass else "FAIL",
        "detail": f"status={schema_audit.get('status')} tables={len(schema_audit.get('tables', []))}",
    })
    if not schema_pass:
        blockers.append("SCHEMA_AUDIT_NOT_PASS")

    # 2. Load M1 manifest
    manifest_path = m1_dir / "stage_4_10_to_4_18_manifest.json"
    if not manifest_path.is_file():
        blockers.append(f"MISSING_MANIFEST:{manifest_path}")
        return _finalize_report(mode, m1_dir, checks, blockers, {})

    manifest = json.loads(manifest_path.read_text(encoding="utf-8"))
    articles = int(manifest.get("articles_processed", 0))
    tb = manifest.get("temporal_basis_counts", {})
    rev = manifest.get("review_status_synced_counts", {})
    html_scanned = int(manifest.get("html_files_scanned", 0))
    pub_vs_retr = int(manifest.get("published_vs_retrieved_checked_count", 0))
    snaps = manifest.get("snapshots", [])
    neo4j = manifest.get("neo4j_stage418_parity") or {}

    unverified = int(tb.get("TIME_BASIS_UNVERIFIED", 0))
    wayback = int(tb.get("wayback_archive_datetime", 0))
    drafts = int(rev.get("DRAFT", 0))

    for cid, ok, detail, blocker in (
        ("G1-TEMPORAL-UNVERIFIED-ZERO", unverified == 0, f"unverified={unverified}", f"TIME_BASIS_UNVERIFIED:{unverified}"),
        ("G1-WAYBACK-PRESENT", wayback > 0, f"wayback={wayback}", "WAYBACK_ZERO"),
        ("G1-REVIEW-STATUS-NO-DRAFT", drafts == 0, f"draft={drafts}", f"STALE_DRAFT_STATUS:{drafts}"),
        ("G1-HTML-SILENT-EDIT-SCANNED", html_scanned == articles and articles > 0, f"scanned={html_scanned}/{articles}", "HTML_SCAN_INCOMPLETE"),
        ("G1-PUB-VS-RETR-CHECKED", pub_vs_retr == articles and articles > 0, f"checked={pub_vs_retr}/{articles}", "PUB_VS_RETR_INCOMPLETE"),
        ("G1-TEN-SNAPSHOTS", len(snaps) == 10, f"snapshots={len(snaps)}", f"SNAPSHOT_COUNT:{len(snaps)}"),
        ("G1-STRICT-3B1-CEO-ZERO", all(int(s.get("is_CEO_of_edges", -1)) == 0 for s in snaps), "all is_CEO_of_edges==0", "STRICT_3B1_VIOLATION"),
        ("G1-NEO4J-PARITY-10OF10", bool(neo4j.get("all_parity_passed")) and int(neo4j.get("snapshots_verified", 0)) == 10, f"verified={neo4j.get('snapshots_verified')} all_passed={neo4j.get('all_parity_passed')}", "NEO4J_PARITY_FAILED"),
    ):
        checks.append({"check_id": cid, "status": "PASS" if ok else "FAIL", "detail": detail})
        if not ok:
            blockers.append(blocker)

    # 3. Verify all 10 snapshot parquet files exist on disk AND match TABLE_SCHEMAS (H1)
    snaps_dir = m1_dir / "snapshots"
    missing_snaps = [f"T{i:02d}" for i in range(1, 11) if not (snaps_dir / f"T{i:02d}_edges.parquet").is_file()]
    checks.append({
        "check_id": "G1-SNAPSHOT-FILES-PRESENT",
        "status": "PASS" if not missing_snaps else "FAIL",
        "detail": "10/10 present" if not missing_snaps else f"missing={missing_snaps}",
    })
    if missing_snaps:
        blockers.append(f"MISSING_SNAPSHOT_FILES:{','.join(missing_snaps)}")

    schema_mismatches: list[str] = []
    fv_pq = m1_dir / "fact_versions.parquet"
    to_check: list[tuple[str, Path, str]] = [("fact_versions", fv_pq, "fact_versions")]
    for i in range(1, 11):
        sid = f"T{i:02d}"
        to_check.append((f"{sid}/snapshot_edges", snaps_dir / sid / "snapshot_edges.parquet", "snapshot_edges"))
        to_check.append((f"{sid}/snapshot_edge_support", snaps_dir / sid / "snapshot_edge_support.parquet", "snapshot_edge_support"))
        to_check.append((f"{sid}/snapshot_exclusions", snaps_dir / sid / "snapshot_exclusions.parquet", "snapshot_exclusions"))

    for label, ppath, tname in to_check:
        if not ppath.is_file():
            schema_mismatches.append(f"{label}:MISSING")
            continue
        actual_sc = pq.read_schema(ppath)
        expected_sc = TABLE_SCHEMAS[tname]
        actual_sig = [(f.name, str(f.type).replace("list<element:", "list<item:")) for f in actual_sc]
        expected_sig = [(f.name, str(f.type).replace("list<element:", "list<item:")) for f in expected_sc]
        if actual_sig != expected_sig:
            schema_mismatches.append(f"{label}:SCHEMA_MISMATCH")

    checks.append({
        "check_id": "G1-ONDISK-PARQUET-SCHEMA",
        "status": "PASS" if not schema_mismatches else "FAIL",
        "detail": f"checked={len(to_check)} mismatches={len(schema_mismatches)}"
        + (f" ({','.join(schema_mismatches[:5])})" if schema_mismatches else ""),
    })
    if schema_mismatches:
        blockers.append(f"ONDISK_PARQUET_SCHEMA_DRIFT:{len(schema_mismatches)}")

    # 4. Quality evidence hashes (G2 annex)
    evidence_hashes: dict[str, str] = {"m1_manifest_sha256": sha256_file(manifest_path)}
    for cid, label, path in (
        ("G2-S3A-BLIND-80-R01", "s3a_blind_80_report_sha256", s3a_report_path),
        ("G2-GOLD50-V20-AUDIT", "gold50_audit_sha256", gold50_audit_path),
    ):
        ok = path.is_file()
        checks.append({"check_id": cid, "status": "PASS" if ok else "FAIL", "detail": str(path)})
        if ok:
            evidence_hashes[label] = sha256_file(path)
        else:
            blockers.append(f"MISSING_EVIDENCE:{path}")

    # 5. Strict production-only gates
    if mode == "production":
        if articles < expected_articles:
            checks.append({
                "check_id": "PROD-FULL-CORPUS",
                "status": "FAIL",
                "detail": f"articles={articles} < expected={expected_articles}",
            })
            blockers.append(f"INSUFFICIENT_ARTICLES:{articles}<{expected_articles}")
        else:
            checks.append({"check_id": "PROD-FULL-CORPUS", "status": "PASS", "detail": f"articles={articles}"})

        if manifest.get("mode") != "production":
            checks.append({"check_id": "PROD-MANIFEST-MODE", "status": "FAIL", "detail": f"manifest.mode={manifest.get('mode')}"})
            blockers.append(f"MANIFEST_NOT_PRODUCTION:{manifest.get('mode')}")
        else:
            checks.append({"check_id": "PROD-MANIFEST-MODE", "status": "PASS", "detail": "production"})

        if bool(neo4j.get("cleaned_up_after_dryrun", True)):
            checks.append({"check_id": "PROD-NEO4J-RETAINED", "status": "FAIL", "detail": "cleaned_up_after_dryrun=True"})
            blockers.append("NEO4J_CLEANED_UP_NOT_RETAINED")
        else:
            checks.append({"check_id": "PROD-NEO4J-RETAINED", "status": "PASS", "detail": "live Neo4j retained"})

    return _finalize_report(mode, m1_dir, checks, blockers, evidence_hashes)


def _finalize_report(
    mode: str,
    m1_dir: Path,
    checks: list[dict[str, Any]],
    blockers: list[str],
    evidence_hashes: dict[str, str],
) -> dict[str, Any]:
    if blockers:
        status = "BLOCKED"
        certified = False
    elif mode == "production":
        status = "PASS_READY_FOR_W7_FREEZE"
        certified = True
    else:
        status = "DEV_DRYRUN_PREFLIGHT_PASS"
        certified = False

    semantic = {
        "mode": mode,
        "m1_dir": str(m1_dir),
        "status": status,
        "scientific_certified": certified,
        "checks": checks,
        "blockers": blockers,
        "evidence_hashes": evidence_hashes,
    }
    return {
        **semantic,
        "evaluated_at_utc": utc_now_iso(),
        "certificate_sha256": sha256_json(semantic),
    }


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--repo-root", type=Path, default=Path("."))
    ap.add_argument("--m1-dir", type=Path, required=True)
    ap.add_argument("--mode", choices=["dev_dryrun", "production"], default="dev_dryrun")
    ap.add_argument("--expected-articles", type=int, default=3126)
    ap.add_argument(
        "--s3a-report",
        type=Path,
        default=Path("docs/audit/S3A-BLIND-80-R01/s3a_blind_80_R01_evaluation_report.json"),
    )
    ap.add_argument(
        "--gold50-audit",
        type=Path,
        default=Path("outputs/s49_gold50_v20_eval/gold50_stage_and_er_audit.json"),
    )
    ap.add_argument("--out-json", type=Path, default=None)
    args = ap.parse_args()

    report = certify_m1_run(
        repo_root=args.repo_root,
        m1_dir=args.m1_dir,
        mode=args.mode,
        expected_articles=args.expected_articles,
        s3a_report_path=args.s3a_report,
        gold50_audit_path=args.gold50_audit,
    )
    if args.out_json is not None:
        args.out_json.parent.mkdir(parents=True, exist_ok=True)
        args.out_json.write_text(json.dumps(report, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    # Also verify certificate hash deterministically
    cert_sha = report["certificate_sha256"]
    print(
        f"GATE_CERT status={report['status']} mode={report['mode']} "
        f"certified={report['scientific_certified']} blockers={len(report['blockers'])} "
        f"sha={hashlib.sha256(cert_sha.encode()).hexdigest()[:12]}"
    )
    if report["blockers"]:
        print("BLOCKERS:", ", ".join(report["blockers"]))
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main())
