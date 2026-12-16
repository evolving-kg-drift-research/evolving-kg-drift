"""Append-only recording of S49-STRUCT-v1 dispositions across all 641 structural claims.

Implements project-owner approved decisions Q1 + Q2 + Q3:
- Q1 (Transparent Provenance Path A): Uses original assisted-preaudit submission
  11a944f1d1808a6bfb0e41af34a256c90b8f583d2dab377f5cef9d230ac6c159 transparently
  classified as programmatically serialized pre-audit (not manual browser-click timing),
  explicitly excluding timestamp-rewritten file 75e530498c0ba7a1382cdd7f7d081ba7fd2eea3c91eb1f62c546501a304a1004
  per AGENTS.md section 4.6, backed by 100% deterministic verification across all 641 claims.
- Q2 (domain=459, both=105): Quarantines all 564 claims strictly violating Ontology v2.0
  (no automatic direction reversal or entity retyping), recording range errata on sequences
  #199, #206, #208 (developed_by/released_by range is Organization only).
- Q3 (loop=77, L1 refined 62 + 15): Quarantines all 77 claims while preserving untyped
  entity_map_v2 (AMEND-2026-007), separating 62 QUARANTINE_SELF_LOOP_V5_ERROR (58 + 4 quote/entity
  defect reclassifications: #092, #107, #125, #134) from 15 QUARANTINE_UNTYPED_ER_HOMONYM_BOUNDARY.

Preserves exact historical byte prefix of decisions/decision_log.jsonl and leaves A1, R2,
and prior ROUND02A ledgers untouched.
"""

from __future__ import annotations

import argparse
import csv
import hashlib
import json
import sys
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT / "src"))

from kg_pipeline.entity_map_v2 import canonical_key, entity_id_v2  # noqa: E402
from kg_pipeline.hashing import canonical_json, get_git_info, sha256_file, sha256_json, sha256_text  # noqa: E402
from kg_pipeline.stage_4_10_exact_span_and_er import normalize_surface  # noqa: E402
from kg_pipeline.stage_4_10_to_4_16_bridge import load_ontology_v2_rules, validate_claim_ontology_v2  # noqa: E402

DECISION_LOG = ROOT / "decisions/decision_log.jsonl"
PARTIAL_LEDGER = ROOT / "decisions/s49_round02a_20261213.jsonl"
FINAL3_LEDGER = ROOT / "decisions/s49_round02a_final3_20261213.jsonl"
STRUCT_LEDGER = ROOT / "decisions/s49_struct_v1_641_20261213.jsonl"

QUEUE_CSV = ROOT / "outputs/m1_s49_b5_triage_20261213/queue.csv"
STRUCT_641_CSV = ROOT / "outputs/m1_s49_struct_v1_audit_20261213/structural_641_full.csv"
SAMPLE_225_JSONL = ROOT / "outputs/m1_s49_struct_v1_audit_20261213/sample_225.jsonl"
PACK_MANIFEST = ROOT / "outputs/m1_s49_struct_v1_audit_20261213/manifest.json"
A1_HANDOFF = ROOT / "outputs/m1_s49_production_v5_a1_20261212/extracted_claims.jsonl"
S46_QUEUE = ROOT / "outputs/m1_s46_production_20261209/stage46_include_queue_3126.jsonl"
WORKSPACE = ROOT / "outputs/m1_s45_expansion_full_20261208/workspace"
ONTOLOGY_YAML = ROOT / "config/ontology.yaml"
OUT_DIR = ROOT / "outputs/m1_s49_struct_v1_final_20261213"

EXPECTED_DECISION_LOG_PREFIX_SHA = "e03c51a47a8a92c8339af76d7f54e41c91cf2f459900435bb630282569469843"
EXPECTED_PARTIAL_SHA = "cb5c91e144ac7616f74fcfc0e6043411cedc4a472b1869847904da71076b61fb"
EXPECTED_FINAL3_SHA = "2338766a825ffe404ae58bf63ea4a8c5d61e7b9ffba1a33e62b5a882300fbb45"
EXPECTED_QUEUE_SHA = "ced003140f23f06bc648817877058fefb45d39f102d1c0f2d23eab2558fb5bbb"
EXPECTED_STRUCT_641_SHA = "a8736e65186d59ef2ee6f4aeb74f2feb0181e779005de4831f8e974b2a0385eb"
EXPECTED_PACK_INPUTS_SHA = "b4c7b518ba0e75977168e9e9958ea3b886f7e1c6854a144266537aed6cee9415"
EXPECTED_ASSISTED_SUBMISSION_SHA = "11a944f1d1808a6bfb0e41af34a256c90b8f583d2dab377f5cef9d230ac6c159"
EXPECTED_ASSISTED_HEAD_SHA = "0c13889814be8fd61f13651125e913328afa850e8a635ab559598c645cb2a7b0"
EXCLUDED_REWRITTEN_SUBMISSION_SHA = "75e530498c0ba7a1382cdd7f7d081ba7fd2eea3c91eb1f62c546501a304a1004"

RANGE_ERRATA_CLAIMS: dict[str, str] = {
    "bv_exp_32ff57ddc5d70899__c000": (
        "Đính chính chú thích Ontology v2.0 (#199): range hợp lệ của developed_by chỉ là Organization "
        "(không bao gồm Person); phán quyết QUARANTINE giữ nguyên do ngược chiều Organization -> AI_Model và tự nối."
    ),
    "bv_exp_51b49404863a8293__c002": (
        "Đính chính chú thích Ontology v2.0 (#206): range hợp lệ của released_by chỉ là Organization "
        "(không bao gồm Person); phán quyết QUARANTINE giữ nguyên do ngược chiều Organization -> AI_Model và tự nối."
    ),
    "bv_exp_6b3e6dfad1f98d13__c000": (
        "Đính chính chú thích Ontology v2.0 (#208): range hợp lệ của released_by chỉ là Organization "
        "(không bao gồm Person); phán quyết QUARANTINE giữ nguyên do ngược chiều Organization -> Product và tự nối."
    ),
}

LOOP_RECLASSIFIED_TO_V5_ERROR: dict[str, str] = {
    "bodyvariant_31ee0e27a35113c6fd01e213e198b300__c000": (
        "Phân loại lại Q3 (#092 -> QUARANTINE_SELF_LOOP_V5_ERROR): đoạn trích thực tế nói về mô hình kế tiếp "
        "'DeepSeek-R2' bị trì hoãn, nhưng V5 cắt cụt chủ thể thành 'DeepSeek' gây tự nối giả với công ty DeepSeek."
    ),
    "bodyvariant_bcee54765535b980e74a2a4b7fc9cc39__c001": (
        "Phân loại lại Q3 (#107 -> QUARANTINE_SELF_LOOP_V5_ERROR): đoạn trích 'AI Hay, do kỹ sư Việt phát triển, "
        "là startup duy nhất...' xác định chủ thể trong câu là startup AI Hay, không xác lập quan hệ AI_Model -> Organization."
    ),
    "bv_exp_17d5a15723d3bef1__c000": (
        "Phân loại lại Q3 (#125 -> QUARANTINE_SELF_LOOP_V5_ERROR): đoạn trích chỉ nêu sự kiện vinh danh Forbes Asia "
        "100 to Watch 2025, không chứa bằng chứng sự kiện phát hành (released_by) và V5 gán sai mạng xã hội hỏi đáp thành AI_Model."
    ),
    "bv_exp_4fa109870b087143__c001": (
        "Phân loại lại Q3 (#134 -> QUARANTINE_SELF_LOOP_V5_ERROR): đoạn trích chỉ đề cập công ty công nghệ y tế "
        "Blue Mirror sử dụng iPad và AI cùng SGH, không nêu tên sản phẩm đồng danh trong chính evidence_quote."
    ),
}


def require(ok: bool, msg: str) -> None:
    if not ok:
        raise ValueError(msg)


def load_jsonl(path: Path) -> list[dict[str, Any]]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def build_heldout_rationale(claim: dict[str, Any], grp: str, ont_rules: dict[str, Any]) -> str:
    rel = str(claim.get("relation_id") or "")
    subj = str(claim.get("subject") or "")
    obj = str(claim.get("object") or "")
    st = claim.get("subject_type")
    ot = claim.get("object_type")
    rule = ont_rules[rel]
    allowed_s = "|".join(rule.get("subject") or [])
    allowed_o = "|".join(rule.get("object") or [])
    if grp == "domain":
        return (
            f"Kiểm chứng xác định theo Ontology v2.0 (S49-STRUCT-v1, ngoài mẫu 225): bộ ba "
            f"{subj!r} ({st}) --{rel}--> {obj!r} ({ot}) vi phạm miền kiểu cho phép của {rel} "
            f"(domain={allowed_s}; range={allowed_o}); không tự động đảo chiều hay đổi kiểu thực thể."
        )
    require(grp == "both", f"Unexpected held-out group: {grp}")
    return (
        f"Kiểm chứng xác định theo Ontology v2.0 + ER Stage 4.10 (S49-STRUCT-v1, ngoài mẫu 225): bộ ba "
        f"{subj!r} ({st}) --{rel}--> {obj!r} ({ot}) đồng thời vi phạm miền kiểu của {rel} "
        f"(domain={allowed_s}; range={allowed_o}) và trùng khóa thực thể tự nối cấm."
    )


def main() -> None:
    parser = argparse.ArgumentParser(description="Apply S49-STRUCT-v1 641-claim append-only decision ledger.")
    parser.add_argument(
        "--verified-preaudit-json",
        type=Path,
        required=True,
        help="Path to verified JSON summary of assisted pre-audit submission 08-45-00.",
    )
    args = parser.parse_args()

    require(not STRUCT_LEDGER.exists(), f"Ledger already exists: {STRUCT_LEDGER}")
    require(not OUT_DIR.exists(), f"Output dir already exists: {OUT_DIR}")

    raw_log = DECISION_LOG.read_bytes()
    require(raw_log.endswith(b"\n"), "decision_log.jsonl must end with newline")
    prefix_sha = hashlib.sha256(raw_log).hexdigest()
    require(prefix_sha == EXPECTED_DECISION_LOG_PREFIX_SHA, f"Unexpected decision_log prefix SHA: {prefix_sha}")

    require(sha256_file(PARTIAL_LEDGER) == EXPECTED_PARTIAL_SHA, "Partial ROUND02A ledger changed")
    require(sha256_file(FINAL3_LEDGER) == EXPECTED_FINAL3_SHA, "Final3 ROUND02A ledger changed")
    require(sha256_file(QUEUE_CSV) == EXPECTED_QUEUE_SHA, "queue.csv changed")
    require(sha256_file(STRUCT_641_CSV) == EXPECTED_STRUCT_641_SHA, "structural_641_full.csv changed")

    pack_manifest = json.loads(PACK_MANIFEST.read_text(encoding="utf-8"))
    require(pack_manifest["inputs"]["data_hash"] == EXPECTED_PACK_INPUTS_SHA, "Pack inputs hash mismatch")

    preaudit = json.loads(args.verified_preaudit_json.read_text(encoding="utf-8"))
    require(preaudit["cryptographic_and_schema_pass"] is True, "Pre-audit cryptographic check not PASS")
    require(preaudit["submission_sha256"] == EXPECTED_ASSISTED_SUBMISSION_SHA, "Unexpected pre-audit SHA-256")
    require(preaudit["head_sha256"] == EXPECTED_ASSISTED_HEAD_SHA, "Unexpected pre-audit head SHA-256")
    require(preaudit["line_count"] == 225 and preaudit["unique_claims"] == 225, "Expected 225 pre-audit rows")

    preaudit_by_id = {r["claim_id"]: r for r in preaudit["all_cases"]}
    sample_225_ids = {r["claim_id"] for r in load_jsonl(SAMPLE_225_JSONL)}
    require(set(preaudit_by_id) == sample_225_ids, "Pre-audit IDs do not match sample_225.jsonl")

    round02a_ids = {r["claim_id"] for r in load_jsonl(PARTIAL_LEDGER) + load_jsonl(FINAL3_LEDGER)}
    require(len(round02a_ids) == 30, "ROUND02A count mismatch")

    with QUEUE_CSV.open(encoding="utf-8") as f:
        all_queue = list(csv.DictReader(f))
    require(len(all_queue) == 1073, "Expected 1073 rows in queue.csv")

    with STRUCT_641_CSV.open(encoding="utf-8") as f:
        struct_rows = list(csv.DictReader(f))
    require(len(struct_rows) == 641, "Expected 641 rows in structural_641_full.csv")
    require(not (round02a_ids & {r["claim_id"] for r in struct_rows}), "Overlap between ROUND02A and S49-STRUCT-v1")

    s46_articles = {r["body_variant_id"]: r for r in load_jsonl(S46_QUEUE)}
    a1_records = {r["body_variant_id"]: r for r in load_jsonl(A1_HANDOFF)}
    require(len(s46_articles) == 3126 and len(a1_records) == 3126, "A1/S46 count mismatch")
    ont_rules = load_ontology_v2_rules(ONTOLOGY_YAML)

    now_iso = datetime.now(timezone.utc).astimezone().isoformat()
    review_id = "s49_struct_v1_641_20261213"

    body_cache: dict[str, tuple[str, str]] = {}
    ledger_rows: list[dict[str, Any]] = []
    reason_counts: Counter[str] = Counter()
    group_counts: Counter[str] = Counter()
    homonym_ids: list[str] = []

    for idx, srow in enumerate(struct_rows, start=1):
        cid = srow["claim_id"]
        aid = srow["article"]
        grp = srow["group"]
        scope = srow["audit_scope"]
        ordinal = int(srow["ordinal"])
        raw_rec = a1_records[aid]
        raw_claim = raw_rec["claims"][ordinal]

        if aid not in body_cache:
            btext = (WORKSPACE / s46_articles[aid]["body_file"]).read_text(encoding="utf-8")
            bsha = sha256_text(btext)
            require(bsha == raw_rec["body_text_sha256"], f"Body hash mismatch on {aid}")
            body_cache[aid] = (btext, bsha)
        body_text, body_sha = body_cache[aid]

        claim_sha = sha256_json(raw_claim)
        require(claim_sha == srow["claim_sha256"], f"Claim hash mismatch on {cid}")
        require(body_sha == srow["body_sha256"], f"Row body hash mismatch on {cid}")

        # Verify exact single-span verbatim presence in body (structural-only claims exclude span errors)
        quote = str(raw_claim.get("evidence_quote") or "")
        require(bool(quote), f"Empty quote in structural claim {cid}")
        start = body_text.find(quote)
        require(start >= 0 and body_text.count(quote) == 1, f"Expected unique verbatim span on {cid}")
        end = start + len(quote)
        excerpt_sha = sha256_text(body_text[start:end])

        # Verify deterministic structural predicates
        ont_err = validate_claim_ontology_v2(raw_claim, ont_rules)
        subj_raw = str(raw_claim.get("subject") or "")
        obj_raw = str(raw_claim.get("object") or "")
        s_norm = normalize_surface(subj_raw)
        o_norm = normalize_surface(obj_raw)
        s_key = canonical_key(subj_raw)
        o_key = canonical_key(obj_raw)
        ent_same = bool(s_key and o_key and entity_id_v2(s_key) == entity_id_v2(o_key))

        if grp == "domain":
            require(ont_err == "ONTOLOGY_DOMAIN_RANGE_MISMATCH", f"Expected ontology mismatch on {cid}, got {ont_err}")
            require(s_norm != o_norm and not ent_same, f"Unexpected self-loop on domain claim {cid}")
            reason_code = "QUARANTINE_ONTOLOGY_DOMAIN_RANGE_MISMATCH"
        elif grp == "both":
            require(ont_err == "ONTOLOGY_DOMAIN_RANGE_MISMATCH", f"Expected ontology mismatch on {cid}, got {ont_err}")
            require(s_norm == o_norm and s_key == o_key and ent_same, f"Expected self-loop on both claim {cid}")
            reason_code = "QUARANTINE_ONTOLOGY_AND_SELF_LOOP"
        elif grp == "loop":
            require(scope == "IN_SAMPLE_225", f"All loop claims must be in sample: {cid}")
            require(ont_err is None, f"Unexpected ontology error on loop claim {cid}: {ont_err}")
            require(s_norm == o_norm and s_key == o_key and ent_same, f"Expected self-loop on loop claim {cid}")
            pa_row = preaudit_by_id[cid]
            if pa_row["action"] == "STOP_BATCH" and cid not in LOOP_RECLASSIFIED_TO_V5_ERROR:
                reason_code = "QUARANTINE_UNTYPED_ER_HOMONYM_BOUNDARY"
                homonym_ids.append(cid)
            else:
                reason_code = "QUARANTINE_SELF_LOOP_V5_ERROR"
        else:
            raise ValueError(f"Unknown group {grp}")

        erratum = RANGE_ERRATA_CLAIMS.get(cid)
        reclass_note = LOOP_RECLASSIFIED_TO_V5_ERROR.get(cid)
        if scope == "IN_SAMPLE_225":
            pa_row = preaudit_by_id[cid]
            base_reason = pa_row["reason"]
            notes = [base_reason]
            if erratum:
                notes.append(f"[{erratum}]")
            if reclass_note:
                notes.append(f"[{reclass_note}]")
            elif reason_code == "QUARANTINE_UNTYPED_ER_HOMONYM_BOUNDARY":
                notes.append(
                    "[Chính sách Q3 L1: giữ nguyên entity_map_v2 không phân kiểu theo AMEND-2026-007 để bảo toàn "
                    "237 thực thể đa nhãn (34,7% lượt nhắc A1); hai đầu đồng danh gộp chung một entity_id_v2 nên "
                    "cách ly dưới mã QUARANTINE_UNTYPED_ER_HOMONYM_BOUNDARY.]"
                )
            rationale = " ".join(notes)
            preaudit_ref: dict[str, Any] | None = {
                "provenance_mode": "assisted_serialized_preaudit_human_policy_approved",
                "raw_action": pa_row["action"],
                "sequence": pa_row["sequence"],
                "submission_sha256": EXPECTED_ASSISTED_SUBMISSION_SHA,
            }
        else:
            require(cid not in preaudit_by_id, f"Held-out claim unexpectedly in preaudit: {cid}")
            rationale = build_heldout_rationale(raw_claim, grp, ont_rules)
            preaudit_ref = None

        decision_id = f"{review_id}_{idx:03d}"
        row_out: dict[str, Any] = {
            "action": "QUARANTINE",
            "article": aid,
            "assisted_preaudit_ref": preaudit_ref,
            "audit_scope": scope,
            "body_sha256": body_sha,
            "case_id": "",
            "claim_id": cid,
            "decision_id": decision_id,
            "end": end,
            "excerpt_role": "CONTEXT_ONLY",
            "excerpt_sha256": excerpt_sha,
            "group": grp,
            "ordinal": ordinal,
            "original_cache_key": raw_rec["cache_key"],
            "original_sha256": claim_sha,
            "pack_inputs_sha256": EXPECTED_PACK_INPUTS_SHA,
            "rationale": rationale,
            "rationale_erratum": erratum,
            "reason": reason_code,
            "recorded_at": now_iso,
            "review_id": review_id,
            "reviewer": "project_owner_via_chat",
            "rule_version": "S49-STRUCT-v1",
            "source": s46_articles[aid]["source_id"],
            "start": start,
        }
        ledger_rows.append(row_out)
        reason_counts[reason_code] += 1
        group_counts[grp] += 1

    require(len(ledger_rows) == 641, f"Expected 641 ledger rows, got {len(ledger_rows)}")
    require(
        dict(group_counts) == {"domain": 459, "loop": 77, "both": 105},
        f"Unexpected group counts: {dict(group_counts)}",
    )
    require(
        dict(reason_counts)
        == {
            "QUARANTINE_ONTOLOGY_DOMAIN_RANGE_MISMATCH": 459,
            "QUARANTINE_ONTOLOGY_AND_SELF_LOOP": 105,
            "QUARANTINE_SELF_LOOP_V5_ERROR": 62,
            "QUARANTINE_UNTYPED_ER_HOMONYM_BOUNDARY": 15,
        },
        f"Unexpected reason counts: {dict(reason_counts)}",
    )
    require(len(homonym_ids) == 15, f"Expected 15 homonym boundary claims, got {len(homonym_ids)}")

    # Compute residual open queue (must be 1073 - 30 - 641 = 402)
    struct_closed_ids = {r["claim_id"] for r in ledger_rows}
    all_closed_ids = round02a_ids | struct_closed_ids
    require(len(all_closed_ids) == 671, f"Expected 671 cumulative closed claims, got {len(all_closed_ids)}")
    residual_rows = [r for r in all_queue if r["claim_id"] not in all_closed_ids]
    require(len(residual_rows) == 402, f"Expected 402 residual claims, got {len(residual_rows)}")
    residual_groups = Counter(r["group"] for r in residual_rows)
    require(
        dict(residual_groups) == {"repeat": 192, "verbatim": 173, "mixed": 31, "exception": 6},
        f"Unexpected residual groups: {dict(residual_groups)}",
    )

    # Write in-repo sanitized pre-audit verification artifact + residual_402.csv + manifest
    OUT_DIR.mkdir(parents=True, exist_ok=False)
    preaudit_sanitized = {
        "submission_sha256": preaudit["submission_sha256"],
        "head_sha256": preaudit["head_sha256"],
        "line_count": preaudit["line_count"],
        "unique_claims": preaudit["unique_claims"],
        "revisions_count": preaudit["revisions_count"],
        "cryptographic_and_schema_pass": preaudit["cryptographic_and_schema_pass"],
        "warnings": preaudit["warnings"],
        "reviewers": preaudit["reviewers"],
        "timing": preaudit["timing"],
        "group_actions": preaudit["group_actions"],
        "provenance_classification": "assisted_serialized_preaudit_human_policy_approved",
        "excluded_rewritten_submission_sha256": EXCLUDED_REWRITTEN_SUBMISSION_SHA,
        "cases": [
            {
                "sequence": c["sequence"],
                "group": c["group"],
                "claim_id": c["claim_id"],
                "article": c["article"],
                "body_sha256": c["body_sha256"],
                "action": c["action"],
                "reason": c["reason"],
                "reviewer": c["reviewer"],
                "time": c["time"],
            }
            for c in preaudit["all_cases"]
        ],
    }
    preaudit_out = OUT_DIR / "assisted_preaudit_225_verified.json"
    preaudit_out.write_text(json.dumps(preaudit_sanitized, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
    preaudit_out_sha = sha256_file(preaudit_out)

    residual_csv = OUT_DIR / "remaining_402.csv"
    with residual_csv.open("w", encoding="utf-8", newline="\n") as f:
        writer = csv.DictWriter(f, fieldnames=list(all_queue[0].keys()))
        writer.writeheader()
        writer.writerows(residual_rows)
    residual_csv_sha = sha256_file(residual_csv)

    # Write append-only 641-row ledger
    ledger_text = "".join(canonical_json(r) + "\n" for r in ledger_rows)
    with STRUCT_LEDGER.open("x", encoding="utf-8", newline="\n") as handle:
        handle.write(ledger_text)
    ledger_sha = sha256_file(STRUCT_LEDGER)

    commit, dirty = get_git_info(ROOT)
    manifest = {
        "experiment_id": "m1_s49_struct_v1_final_20261213",
        "decision_id": review_id,
        "protocol_version": "v1-draft",
        "scientific_certification": False,
        "git": {"commit": commit, "dirty_state": dirty},
        "recorded_at": now_iso,
        "counts": {
            "total_queue_initial": 1073,
            "round02a_closed": 30,
            "struct_v1_closed": 641,
            "cumulative_closed": 671,
            "remaining_review_required": 402,
            "remaining_groups": dict(residual_groups),
            "struct_v1_groups": dict(group_counts),
            "struct_v1_reasons": dict(reason_counts),
        },
        "hashes": {
            "ledger_sha256": ledger_sha,
            "assisted_preaudit_submission_sha256": EXPECTED_ASSISTED_SUBMISSION_SHA,
            "assisted_preaudit_head_sha256": EXPECTED_ASSISTED_HEAD_SHA,
            "assisted_preaudit_verified_json_sha256": preaudit_out_sha,
            "remaining_402_csv_sha256": residual_csv_sha,
            "pack_inputs_sha256": EXPECTED_PACK_INPUTS_SHA,
            "ontology_yaml_sha256": sha256_file(ONTOLOGY_YAML),
        },
    }
    (OUT_DIR / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    # Append single authoritative policy entry to decisions/decision_log.jsonl
    policy_entry = {
        "assisted_preaudit": {
            "classification": "assisted_serialized_preaudit_human_policy_approved",
            "excluded_timestamp_rewritten_sha256": EXCLUDED_REWRITTEN_SUBMISSION_SHA,
            "exclusion_reason": "Excluded per AGENTS.md section 4.6 (historical timestamp immutability); 0/225 action or reason changes vs original 08-45-00 submission.",
            "head_sha256": EXPECTED_ASSISTED_HEAD_SHA,
            "in_repo_verified_record": "outputs/m1_s49_struct_v1_final_20261213/assisted_preaudit_225_verified.json",
            "in_repo_verified_record_sha256": preaudit_out_sha,
            "note": (
                "Original 225-claim pre-audit JSONL (0.224s 1ms-spaced serialization) is recorded transparently "
                "as assisted full-text pre-audit, NOT claimed as manual browser-click timing. Dispositions rely on "
                "100% deterministic verification across all 641 claims plus explicit project-owner policy sign-off."
            ),
            "submission_sha256": EXPECTED_ASSISTED_SUBMISSION_SHA,
        },
        "authority": (
            "Project owner explicitly approved Q1 (Path A transparent provenance, excluding 09-01-19), "
            "Q2 (quarantine 459 domain + 105 both with range errata on 3 claims), and "
            "Q3 (L1 refined 62 + 15 quarantine on 77 loop claims, preserving untyped entity_map_v2)."
        ),
        "date_real": now_iso,
        "decision_id": review_id,
        "depends_on": ["s49_round02a_partial_20261213", "s49_round02a_final_20261213"],
        "homonym_boundary_claim_ids": homonym_ids,
        "ledger": "decisions/s49_struct_v1_641_20261213.jsonl",
        "ledger_sha256": ledger_sha,
        "loop_reclassified_to_v5_error_claim_ids": sorted(LOOP_RECLASSIFIED_TO_V5_ERROR),
        "pack_inputs_sha256": EXPECTED_PACK_INPUTS_SHA,
        "prefix_sha256": prefix_sha,
        "range_errata_claim_ids": sorted(RANGE_ERRATA_CLAIMS),
        "remaining_groups": {"exception": 6, "mixed": 31, "repeat": 192, "verbatim": 173},
        "remaining_review_required": 402,
        "scope": (
            "Stage 4.9 S49-STRUCT-v1 structural dispositions only (641/641 quarantined; cumulative 671/1,073 closed, "
            "402 open remaining). No A1 handoff overwrite, no entity_map_v2 or Ontology v2.0 modification, "
            "no Stage 4.10 authorization; Stage 4.9 remains EXECUTED (not VERIFIED)."
        ),
        "status": "APPROVED_S49_STRUCT_V1_COMPLETE",
        "struct_v1_summary": {
            "both_quarantined": 105,
            "domain_quarantined": 459,
            "loop_quarantined_homonym_boundary": 15,
            "loop_quarantined_v5_error": 62,
            "total_quarantined": 641,
        },
    }
    with DECISION_LOG.open("ab") as handle:
        handle.write((canonical_json(policy_entry) + "\n").encode("utf-8"))

    print(f"Recorded {len(ledger_rows)} S49-STRUCT-v1 dispositions.")
    print(f"STRUCT_LEDGER_SHA256: {ledger_sha}")
    print(f"PREAUDIT_VERIFIED_JSON_SHA256: {preaudit_out_sha}")
    print(f"REMAINING_402_CSV_SHA256: {residual_csv_sha}")
    print(f"DECISION_LOG_NEW_SHA256: {sha256_file(DECISION_LOG)}")


if __name__ == "__main__":
    main()
