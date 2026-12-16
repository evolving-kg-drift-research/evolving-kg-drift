"""Build standalone S49-STRUCT-v1 audit pack (225 structural sample claims across 170 articles).

Read-only with respect to A1, R2, decision ledgers, and previous review packets.
Consumes both ROUND02A ledgers (27 partial + 3 final = 30 closed) to reconcile
the residual 1,043 queue and packages ONLY the 225 structural sample claims into
a dedicated offline HTML + CSV + JSONL + portable ZIP audit bundle.
"""

from __future__ import annotations

import csv
import hashlib
import json
import platform
import sys
import zipfile
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT / "src"))

from kg_pipeline.hashing import canonical_json, get_git_info, sha256_file, sha256_json, sha256_text, utc_now_iso  # noqa: E402

QUEUE = ROOT / "outputs/m1_s49_b5_triage_20261213/queue.csv"
PARTIAL_LEDGER = ROOT / "decisions/s49_round02a_20261213.jsonl"
FINAL3_LEDGER = ROOT / "decisions/s49_round02a_final3_20261213.jsonl"
PRIOR_SAMPLE = ROOT / "outputs/m1_s49_b51a_review_20261213/sample.csv"
A1_HANDOFF = ROOT / "outputs/m1_s49_production_v5_a1_20261212/extracted_claims.jsonl"
S46_QUEUE = ROOT / "outputs/m1_s46_production_20261209/stage46_include_queue_3126.jsonl"
WORKSPACE = ROOT / "outputs/m1_s45_expansion_full_20261208/workspace"
TEMPLATE = HERE / "review_struct_v1.html"

SEED = 49131226
STRUCTURE = {"domain": 459, "loop": 77, "both": 105}
EXPECTED_SAMPLE = {"domain": 82, "loop": 77, "both": 66}


def require(ok: bool, msg: str) -> None:
    if not ok:
        raise ValueError(msg)


def load_jsonl(path: Path) -> list[dict]:
    return [json.loads(line) for line in path.read_text(encoding="utf-8").splitlines() if line.strip()]


def build(out: Path) -> None:
    require(not out.exists(), f"Output already exists: {out}")
    commit, dirty = get_git_info(ROOT)
    require(commit != "unknown", "Cannot identify git commit")

    partial_rows = load_jsonl(PARTIAL_LEDGER)
    final3_rows = load_jsonl(FINAL3_LEDGER)
    closed_ids = {r["claim_id"] for r in partial_rows + final3_rows}
    require(len(partial_rows) == 27 and len(final3_rows) == 3 and len(closed_ids) == 30, "ROUND02A closure mismatch")

    with QUEUE.open(encoding="utf-8") as f:
        all_queue = list(csv.DictReader(f))
    require(len(all_queue) == 1073, "Queue count mismatch")

    remaining = [r for r in all_queue if r["claim_id"] not in closed_ids]
    require(len(remaining) == 1043, f"Expected 1043 remaining, got {len(remaining)}")
    rem_groups = Counter(r["group"] for r in remaining)
    require(
        rem_groups == {**STRUCTURE, "mixed": 31, "exception": 6, "repeat": 192, "verbatim": 173},
        f"Unexpected remaining groups: {dict(rem_groups)}",
    )

    s46_articles = {r["body_variant_id"]: r for r in load_jsonl(S46_QUEUE)}
    a1_records = {r["body_variant_id"]: r for r in load_jsonl(A1_HANDOFF)}
    require(len(s46_articles) == 3126 and len(a1_records) == 3126, "A1/S46 count mismatch")

    selected: dict[str, set[str]] = {}
    for g in STRUCTURE:
        article_ids = {r["article"] for r in remaining if r["group"] == g}
        selected[g] = set(
            sorted(article_ids, key=lambda i: (hashlib.sha256(f"{SEED}/{g}/{i}".encode()).digest(), i))[:59]
        )
        require(len(selected[g]) == 59, f"Expected 59 articles in {g}")

    with PRIOR_SAMPLE.open(encoding="utf-8") as f:
        prior_sample_ids = [r["claim_id"] for r in csv.DictReader(f)]
    require(len(prior_sample_ids) == 225, "Prior sample mismatch")

    structural_rows: list[dict] = []
    sample_rows: list[dict] = []
    sample_cases: list[dict] = []
    bodies: dict[str, str] = {}
    article_hashes: dict[str, str] = {}

    for r in remaining:
        aid = r["article"]
        rec = a1_records[aid]
        ordinal = int(r["ordinal"])
        claim = rec["claims"][ordinal]
        require(sha256_json(claim) == r["claim_sha256"], f"Claim hash mismatch: {r['claim_id']}")
        r_copy = dict(r)
        r_copy["body_sha256"] = rec["body_text_sha256"]
        if r["group"] in STRUCTURE:
            in_sample = aid in selected[r["group"]]
            require(in_sample == (r["review_sample"] == "1"), f"Sample flag mismatch: {r['claim_id']}")
            r_copy["audit_scope"] = "IN_SAMPLE_225" if in_sample else "HELD_OUT_OF_SAMPLE_416"
            structural_rows.append(r_copy)
            if in_sample:
                text = (WORKSPACE / s46_articles[aid]["body_file"]).read_text(encoding="utf-8")
                text_sha = sha256_text(text)
                require(text_sha == rec["body_text_sha256"], f"Body hash mismatch: {aid}")
                bodies[aid] = text
                article_hashes[aid] = text_sha
                sample_rows.append(r_copy)
                sample_cases.append(dict(**r_copy, claim=claim))

    require(len(structural_rows) == 641, "Expected 641 structural claims")
    require(len(sample_rows) == 225 and Counter(r["group"] for r in sample_rows) == EXPECTED_SAMPLE, "Sample counts")
    require([r["claim_id"] for r in sample_rows] == prior_sample_ids, "Exact order/set drift from B5.1a sample.csv")
    require(len(bodies) == 170, f"Expected 170 distinct articles, got {len(bodies)}")

    input_hashes = {
        "queue_csv": sha256_file(QUEUE),
        "partial_ledger": sha256_file(PARTIAL_LEDGER),
        "final3_ledger": sha256_file(FINAL3_LEDGER),
        "prior_sample_csv": sha256_file(PRIOR_SAMPLE),
        "sample_bodies_sha256": sha256_json(article_hashes),
    }
    config = {
        "rule_id": "S49-STRUCT-v1",
        "seed": SEED,
        "articles_per_group": 59,
        "expected_sample_counts": EXPECTED_SAMPLE,
        "code": {
            p.relative_to(ROOT).as_posix(): sha256_file(p)
            for p in (Path(__file__), TEMPLATE, ROOT / "config/ontology.yaml")
        },
    }
    inputs_digest = sha256_json(input_hashes)
    payload = {
        "packet_id": "S49-STRUCT-v1-audit-225",
        "version": "s49_struct_v1_pack_1",
        "inputs": inputs_digest,
        "cases": sample_cases,
        "bodies": bodies,
    }
    html_content = TEMPLATE.read_text(encoding="utf-8").replace(
        "__PAYLOAD__", json.dumps(payload, ensure_ascii=False).replace("<", "\\u003c")
    )

    out.mkdir(parents=True, exist_ok=False)
    for name, table in (
        ("remaining_1043.csv", remaining),
        ("structural_641_full.csv", structural_rows),
        ("sample_225.csv", sample_rows),
    ):
        with (out / name).open("x", encoding="utf-8", newline="") as f:
            writer = csv.DictWriter(f, fieldnames=list(table[0]))
            writer.writeheader()
            writer.writerows(table)

    with (out / "sample_225.jsonl").open("x", encoding="utf-8", newline="\n") as f:
        for item in sample_cases:
            f.write(canonical_json(item) + "\n")

    with (out / "review_struct_v1.html").open("x", encoding="utf-8", newline="\n") as f:
        f.write(html_content)

    readme = (
        "# Lô kiểm toán độc lập S49-STRUCT-v1 (225 ca mẫu cấu trúc)\n\n"
        "- **Mục đích:** Kiểm toán 225 claim mẫu (`domain`: 82, `loop`: 77, `both`: 66 trên 170 bài phân biệt) "
        "tách biệt hoàn toàn khỏi 365 ca span (`repeat`/`verbatim`) trước khi quyết định có áp dụng quy tắc "
        "`S49-STRUCT-v1` cho 416 claim cấu trúc ngoài mẫu hay không.\n"
        "- **Trạng thái nền sau khi đóng ROUND02A 30/30:** Còn `1.043` claim mở (`remaining_1043.csv`), "
        "`0` ca `02A`. Chưa áp dụng cách ly hàng loạt cho 641 ca cấu trúc.\n"
        "- **Cách duyệt:**\n"
        "  1. Mở `review_struct_v1.html` ngoại tuyến trên Chrome/Edge.\n"
        "  2. Nhập tên người duyệt, duyệt tuần tự 3 nhóm `domain` (82), `loop` (77), `both` (66).\n"
        "  3. Chỉ chọn `QUARANTINE` khi xác nhận đúng lỗi domain/range hoặc self-loop trên toàn văn gốc. "
        "Nếu gặp ngoại lệ hợp lệ hoặc lỗi gán cờ, chọn `STOP_BATCH` để dừng lô tương ứng.\n"
        "  4. Bấm **Xuất sổ kiểm toán JSONL** (`s49-struct-v1-audit-*.jsonl`) trước khi đóng trình duyệt.\n"
        "- **Lưu ý bảo mật dữ liệu:** Gói chứa toàn văn 170 bài báo nguồn; giữ cục bộ, không commit lên Git.\n"
    )
    (out / "README.md").write_text(readme, encoding="utf-8")

    artifact_names = [
        "README.md",
        "remaining_1043.csv",
        "review_struct_v1.html",
        "sample_225.csv",
        "sample_225.jsonl",
        "structural_641_full.csv",
    ]
    manifest = {
        "experiment_id": out.name,
        "packet_id": "S49-STRUCT-v1-audit-225",
        "protocol_version": "v1-draft",
        "seed": SEED,
        "scientific_certification": False,
        "git": {"commit": commit, "dirty_state": dirty},
        "config": config,
        "remaining_total": len(remaining),
        "remaining_groups": dict(rem_groups),
        "structural_total": len(structural_rows),
        "sample_claims": len(sample_rows),
        "sample_groups": dict(Counter(r["group"] for r in sample_rows)),
        "sample_distinct_articles": len(bodies),
        "held_out_of_sample_structural": len(structural_rows) - len(sample_rows),
        "source_hashes": input_hashes,
        "inputs": {
            "data_hash": inputs_digest,
            "config_hash": sha256_json(config),
            "query_hash": None,
            "snapshot_hash": None,
            "entity_map_hash": None,
            "relation_map_hash": None,
        },
        "environment": {"python": platform.python_version(), "os": platform.platform()},
        "artifacts": {"hashes": {name: sha256_file(out / name) for name in artifact_names}},
        "access": {"state": "dev", "timestamp": utc_now_iso(), "actor_or_runner": Path(__file__).name},
    }
    (out / "manifest.json").write_text(json.dumps(manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf-8")

    zip_path = out / "s49_struct_v1_audit_pack_20261213.zip"
    with zipfile.ZipFile(zip_path, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=6) as zf:
        for name in (*artifact_names, "manifest.json"):
            zf.write(out / name, arcname=f"s49_struct_v1_audit_20261213/{name}")
    zip_sha = sha256_file(zip_path)
    (out / f"{zip_path.name}.sha256").write_text(f"{zip_sha}  {zip_path.name}\n", encoding="utf-8")

    print(
        "Built S49-STRUCT-v1 audit pack:",
        dict(Counter(r["group"] for r in sample_rows)),
        "distinct_articles=",
        len(bodies),
        "remaining=",
        len(remaining),
        "zip_sha256=",
        zip_sha,
    )


if __name__ == "__main__":
    build(Path(sys.argv[1]))
