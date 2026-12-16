"""Build standalone S49-RESIDUAL-402-v1 offline review pack (exact 402 remaining Stage 4.9 claims).

Strictly read-only with respect to A1, R2, and all decision ledgers.
Consumes ROUND02A (30 closed) + S49-STRUCT-v1 (641 closed) = 671 closed claims,
verifies exact 402 residual claims (exception=6, mixed=31, repeat=192, verbatim=173),
and packages offline HTML + JSONL + CSV + portable ZIP bundle.
"""

from __future__ import annotations

import csv
import json
import platform
import sys
import zipfile
from collections import Counter
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT / "src"))

from kg_pipeline.entity_map_v2 import canonical_key, entity_id_v2  # noqa: E402
from kg_pipeline.hashing import get_git_info, sha256_file, sha256_json, sha256_text, utc_now_iso  # noqa: E402
from kg_pipeline.stage_4_10_exact_span_and_er import normalize_surface  # noqa: E402
from kg_pipeline.stage_4_10_to_4_16_bridge import load_ontology_v2_rules, validate_claim_ontology_v2  # noqa: E402

QUEUE = ROOT / "outputs/m1_s49_b5_triage_20261213/queue.csv"
PARTIAL_LEDGER = ROOT / "decisions/s49_round02a_20261213.jsonl"
FINAL3_LEDGER = ROOT / "decisions/s49_round02a_final3_20261213.jsonl"
STRUCT_LEDGER = ROOT / "decisions/s49_struct_v1_641_20261213.jsonl"
REM_402_REF = ROOT / "outputs/m1_s49_struct_v1_final_20261213/remaining_402.csv"
A1_HANDOFF = ROOT / "outputs/m1_s49_production_v5_a1_20261212/extracted_claims.jsonl"
S46_QUEUE = ROOT / "outputs/m1_s46_production_20261209/stage46_include_queue_3126.jsonl"
WORKSPACE = ROOT / "outputs/m1_s45_expansion_full_20261208/workspace"
ONTOLOGY = ROOT / "config/ontology.yaml"
TEMPLATE = HERE / "review_residual_402.html"

EXPECTED_GROUPS = {"exception": 6, "mixed": 31, "repeat": 192, "verbatim": 173}


def require(ok: bool, msg: str) -> None:
    if not ok:
        raise ValueError(msg)


def load_jsonl(path: Path) -> list[dict[str, Any]]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def build(out: Path) -> None:
    require(not out.exists(), f"Output dir already exists: {out}")
    commit, dirty = get_git_info(ROOT)
    require(commit != "unknown", "Cannot resolve git commit")

    r2a_rows = load_jsonl(PARTIAL_LEDGER) + load_jsonl(FINAL3_LEDGER)
    struct_rows = load_jsonl(STRUCT_LEDGER)
    closed_ids = {r["claim_id"] for r in r2a_rows} | {r["claim_id"] for r in struct_rows}
    require(len(r2a_rows) == 30 and len(struct_rows) == 641 and len(closed_ids) == 671, "Closed ledger count mismatch")

    with QUEUE.open(encoding="utf-8") as f:
        all_queue = list(csv.DictReader(f))
    require(len(all_queue) == 1073, "queue.csv count mismatch")

    remaining = [r for r in all_queue if r["claim_id"] not in closed_ids]
    require(len(remaining) == 402, f"Expected 402 remaining, got {len(remaining)}")
    require(Counter(r["group"] for r in remaining) == EXPECTED_GROUPS, "Group counts mismatch")

    with REM_402_REF.open(encoding="utf-8") as f:
        ref_ids = [r["claim_id"] for r in csv.DictReader(f)]
    require([r["claim_id"] for r in remaining] == ref_ids, "Order/set drift vs remaining_402.csv")

    s46_articles = {r["body_variant_id"]: r for r in load_jsonl(S46_QUEUE)}
    a1_records = {r["body_variant_id"]: r for r in load_jsonl(A1_HANDOFF)}
    ont_rules = load_ontology_v2_rules(ONTOLOGY)

    cases: list[dict[str, Any]] = []
    csv_rows: list[dict[str, Any]] = []
    bodies: dict[str, str] = {}
    article_hashes: dict[str, str] = {}

    for r in remaining:
        aid = r["article"]
        rec = a1_records[aid]
        ordinal = int(r["ordinal"])
        claim = rec["claims"][ordinal]
        require(sha256_json(claim) == r["claim_sha256"], f"Claim hash mismatch on {r['claim_id']}")

        if aid not in bodies:
            text = (WORKSPACE / s46_articles[aid]["body_file"]).read_text(encoding="utf-8")
            tsha = sha256_text(text)
            require(tsha == rec["body_text_sha256"], f"Body hash mismatch on {aid}")
            bodies[aid] = text
            article_hashes[aid] = tsha

        subj = str(claim.get("subject") or "").strip()
        obj = str(claim.get("object") or "").strip()
        ont_err = validate_claim_ontology_v2(claim, ont_rules)
        s_key = canonical_key(subj) if subj else ""
        o_key = canonical_key(obj) if obj else ""
        is_loop = bool(
            (subj and obj and normalize_surface(subj) == normalize_surface(obj))
            or (s_key and o_key and entity_id_v2(s_key) == entity_id_v2(o_key))
        )
        empty_ent = not subj or not obj
        structural_valid = (ont_err is None) and (not is_loop) and (not empty_ent)
        if structural_valid:
            structural_status = "STRUCT_OK"
        else:
            parts = []
            if empty_ent:
                parts.append("EMPTY_ENTITY_NAME")
            if ont_err:
                parts.append(ont_err)
            if is_loop:
                parts.append("SELF_LOOP")
            structural_status = "|".join(parts)

        if r["group"] in ("repeat", "verbatim"):
            require(structural_valid, f"Pure span group claim failed structural check: {r['claim_id']}")
        else:
            require(not structural_valid, f"Mixed/exception claim unexpectedly passed structural check: {r['claim_id']}")

        row_meta = {
            **r,
            "source": s46_articles[aid]["source_id"],
            "body_sha256": article_hashes[aid],
            "structural_valid": structural_valid,
            "structural_status": structural_status,
        }
        csv_rows.append(row_meta)
        cases.append({**row_meta, "claim": claim})

    source_hashes = {
        "queue_csv": sha256_file(QUEUE),
        "partial_ledger": sha256_file(PARTIAL_LEDGER),
        "final3_ledger": sha256_file(FINAL3_LEDGER),
        "struct_v1_ledger": sha256_file(STRUCT_LEDGER),
        "remaining_402_ref": sha256_file(REM_402_REF),
        "bodies_sha256": sha256_json(article_hashes),
        "ontology_yaml": sha256_file(ONTOLOGY),
    }
    inputs_digest = sha256_json(source_hashes)

    payload = {
        "version": "s49_residual_402_pack_1",
        "inputs": inputs_digest,
        "cases": cases,
        "bodies": bodies,
    }
    payload_json = json.dumps(payload, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")
    template_text = TEMPLATE.read_text(encoding="utf-8")
    require("__PAYLOAD__" in template_text, "Missing __PAYLOAD__ placeholder in HTML template")
    html_out = template_text.replace("__PAYLOAD__", payload_json, 1)

    out.mkdir(parents=True, exist_ok=False)
    (out / "review_residual_402.html").write_text(html_out, encoding="utf-8")
    with (out / "residual_402.jsonl").open("w", encoding="utf-8", newline="\n") as f:
        for c in cases:
            f.write(json.dumps(c, ensure_ascii=False, sort_keys=True) + "\n")
    with (out / "residual_402.csv").open("w", encoding="utf-8", newline="\n") as f:
        w = csv.DictWriter(f, fieldnames=list(csv_rows[0].keys()))
        w.writeheader()
        w.writerows(csv_rows)
    readme = (
        "# Gói duyệt 402 ca mở cuối cùng · Stage 4.9 (`S49-RESIDUAL-402-v1`)\n\n"
        "- **Phạm vi:** Đúng `402` claim mở còn lại sau khi đóng `ROUND02A` (30) và `S49-STRUCT-v1` (641): "
        "`exception=6`, `mixed=31`, `repeat=192`, `verbatim=173` trên `245` bài báo phân biệt.\n"
        "- **Cách sử dụng:** Mở `review_residual_402.html` ngoại tuyến trên Chrome/Edge. Tiến độ tự động lưu trong "
        "`localStorage` và có nút **Nạp tiếp JSONL dở** để chấm làm nhiều phiên mà vẫn giữ chuỗi SHA-256 và dấu thời gian thật.\n"
        "- **Lưu ý bảo mật:** Chứa toàn văn 245 bài báo nguồn; chỉ dùng cục bộ, không commit lên Git.\n"
    )
    (out / "README.md").write_text(readme, encoding="utf-8")

    code_hashes = {
        "docs/audit/S49-RESIDUAL-402-REVIEW-20261213/build_residual_402_pack.py": sha256_file(Path(__file__)),
        "docs/audit/S49-RESIDUAL-402-REVIEW-20261213/review_residual_402.html": sha256_file(TEMPLATE),
        "config/ontology.yaml": sha256_file(ONTOLOGY),
    }
    artifact_files = ["README.md", "residual_402.csv", "residual_402.jsonl", "review_residual_402.html"]
    manifest = {
        "experiment_id": out.name,
        "packet_id": "S49-RESIDUAL-402-v1",
        "protocol_version": "v1-draft",
        "scientific_certification": False,
        "git": {"commit": commit, "dirty_state": dirty},
        "counts": {
            "residual_total": len(cases),
            "groups": dict(Counter(r["group"] for r in csv_rows)),
            "distinct_articles": len(bodies),
            "structurally_valid_span_only": sum(1 for r in csv_rows if r["structural_valid"]),
            "structurally_invalid_mixed_or_exception": sum(1 for r in csv_rows if not r["structural_valid"]),
        },
        "source_hashes": source_hashes,
        "inputs": {
            "data_hash": inputs_digest,
            "config_hash": sha256_json(code_hashes),
        },
        "code": code_hashes,
        "environment": {"python": platform.python_version(), "os": platform.platform()},
        "artifacts": {"hashes": {name: sha256_file(out / name) for name in artifact_files}},
        "access": {"state": "dev", "timestamp": utc_now_iso(), "actor_or_runner": Path(__file__).name},
    }
    (out / "manifest.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")

    zip_path = out / "s49_residual_402_review_pack_20261213.zip"
    with zipfile.ZipFile(zip_path, "w", compression=zipfile.ZIP_DEFLATED) as zf:
        for name in [*artifact_files, "manifest.json"]:
            zf.write(out / name, arcname=name)

    print(
        json.dumps(
            {
                "distinct_articles": len(bodies),
                "groups": manifest["counts"]["groups"],
                "inputs_sha256": inputs_digest,
                "residual_total": len(cases),
                "zip_bytes": zip_path.stat().st_size,
                "zip_sha256": sha256_file(zip_path),
            },
            sort_keys=True,
        )
    )


if __name__ == "__main__":
    target = Path(sys.argv[1]) if len(sys.argv) > 1 else ROOT / "outputs/m1_s49_residual_402_review_20261213"
    build(target)
