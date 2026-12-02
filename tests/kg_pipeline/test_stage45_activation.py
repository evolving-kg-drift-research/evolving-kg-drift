from __future__ import annotations

import hashlib
import json
from pathlib import Path

import pyarrow.parquet as pq
import pytest

from kg_pipeline.acceptance_runner import STAGES, run_one_stage
from kg_pipeline.contracts import ContractError, make_row, validate_lineage_edge_rows
from kg_pipeline.gates import evaluate_stage_4_5_readiness
from kg_pipeline.hashing import sha256_file, sha256_json
from kg_pipeline.inventory import run_inventory
from kg_pipeline.run import config_fingerprints, get_run_dir, init_run, load_run_manifest, loaded_package_fingerprint
from kg_pipeline.storage import write_parquet_immutable


def _snapshot_tree_hashes(root_dir: Path) -> dict[str, str]:
    return {
        p.relative_to(root_dir).as_posix(): sha256_file(p)
        for p in sorted(root_dir.rglob("*"))
        if p.is_file()
    }


def _bootstrap_locked_parent_run(repo_root: Path, parent_run_id: str, *, monkeypatch=None) -> dict:
    """Create a locked, Gate-A PASS parent inventory run matching real contracts."""
    (repo_root / "configs").mkdir(parents=True, exist_ok=True)
    (repo_root / "config").mkdir(parents=True, exist_ok=True)
    (repo_root / "data/manifests").mkdir(parents=True, exist_ok=True)
    (repo_root / "decisions").mkdir(parents=True, exist_ok=True)
    (repo_root / "sources").mkdir(parents=True, exist_ok=True)

    prop = repo_root / "sources/proposal.pdf"
    plan = repo_root / "sources/plan.md"
    patch = repo_root / "sources/patch.md"
    prop.write_bytes(b"%PDF-1.4\n%fixture proposal\n")
    plan.write_text("# Plan fixture\n", encoding="utf-8")
    patch.write_text("# Patch fixture\n", encoding="utf-8")
    prop_sha, plan_sha, patch_sha = sha256_file(prop), sha256_file(plan), sha256_file(patch)
    (repo_root / "data/manifests/sources.lock.json").write_text(
        json.dumps(
            {
                "proposal": {"path": "sources/proposal.pdf", "sha256": prop_sha},
                "execution_plan": {"path": "sources/plan.md", "sha256": plan_sha},
                "patch": {"path": "sources/patch.md", "sha256": patch_sha},
            }
        ),
        encoding="utf-8",
    )

    real_repo = Path(__file__).resolve().parents[2]
    (repo_root / "config/schema.yaml").write_text((real_repo / "config/schema.yaml").read_text(encoding="utf-8"), encoding="utf-8")
    (repo_root / "configs/protocol_v1.yaml").write_text(
        (
            f"protocol_version: '1.0'\n"
            f"sources:\n"
            f"  proposal_sha256: '{prop_sha}'\n"
            f"  execution_plan_sha256: '{plan_sha}'\n"
            f"  patch_sha256: '{patch_sha}'\n"
            f"  vnexpress_sohoa: {{}}\n"
            f"  tuoitre_congnghe: {{}}\n"
        ),
        encoding="utf-8",
    )
    (repo_root / "configs/data.yaml").write_text("version: 1\n", encoding="utf-8")
    (repo_root / "config/protocol.yaml").write_text("protocol_version: 0.1.0\n", encoding="utf-8")
    (repo_root / "config/ontology.yaml").write_text("relations: {developed_by: {}}\n", encoding="utf-8")
    (repo_root / "config/sources.yaml").write_text(
        "sources:\n"
        "  vnexpress_sohoa:\n"
        "    source_id: vnexpress_sohoa\n"
        "    name: VnExpress\n"
        "    domain: vnexpress.net\n"
        "    source_type: news\n"
        "    enabled: true\n"
        "  tuoitre_congnghe:\n"
        "    source_id: tuoitre_congnghe\n"
        "    name: Tuoi Tre\n"
        "    domain: tuoitre.vn\n"
        "    source_type: news\n"
        "    enabled: true\n",
        encoding="utf-8",
    )
    (repo_root / "config/corpus_scope.yaml").write_text(
        "historical_window: {start: '2025-03-01', end: '2026-08-31'}\n",
        encoding="utf-8",
    )
    (repo_root / "config/filter_policy_v1.yaml").write_text("filter_version: '1.0.0'\n", encoding="utf-8")
    (repo_root / "config/stage_4_3.yaml").write_text("expected_blocks: 1\n", encoding="utf-8")
    (repo_root / "pyproject.toml").write_text(
        '[project]\nname="fixture"\nversion="0.0.1"\ndependencies=["fixture==1.0.0"]\n',
        encoding="utf-8",
    )
    (repo_root / "requirements.lock.txt").write_text("fixture==1.0.0\n", encoding="utf-8")

    # Stage 4.3 artifacts
    s43_dir = repo_root / "data/stage_4_3_runs/stage4_3_final_20260906T144016Z"
    s43_dir.mkdir(parents=True, exist_ok=True)
    disc_log = s43_dir / "discovery_log.jsonl"
    disc_log.write_text(json.dumps({"url": "https://vnexpress.net/ai-1.html", "observation_type": "production"}) + "\n", encoding="utf-8")
    disc_pq = s43_dir / "discovered_urls.parquet"
    write_parquet_immutable(
        disc_pq,
        "coverage_ledger",
        [
            make_row(
                "coverage_ledger",
                coverage_row_id="cov_1",
                upstream_scope="prod",
                upstream_observation_count=1,
                upstream_unique_url_count=1,
                raw_blob_count=1,
                recovered_retrieval_count=1,
                strict_retrieval_count=1,
                comparison_status="MATCH",
                reason="fixture",
            )
        ],
    )

    # 3 HTML blobs: html1 (VnExpress photo + Reuters inline), html2 (Tuoi Tre Reuters inline + end-of-article CNBC),
    # html3 (Tuoi Tre variant whose extracted body text matches a shared duplicate when needed, distinct raw blob)
    html1 = (
        "<!doctype html><html><body><h1 class='title-detail'>AI chip Viet</h1>"
        "<p class='description'>Mo ta ngan ve chip AI.</p>"
        "<article class='fck_detail'><p>Bai viet chi tiet ve chip AI tai Viet Nam, theo Reuters.</p>"
        "<p>Anh: Thong Nhat/TTXVN.</p></article></body></html>"
    )
    html2 = (
        "<!doctype html><html><body><h1 class='detail-title'>San pham AI moi</h1>"
        "<h2 class='detail-sapo'>Sapo bai Tuoi Tre.</h2>"
        "<div data-role='content'><p>Noi dung bai bao khac hoan toan, theo Reuters tu su kien.</p>"
        "<p>Huy Duc (theo CNBC)</p></div></body></html>"
    )
    # Two distinct raw HTML blobs producing exact same extracted body text (to test multi-raw-blob ownership!)
    html3a = (
        "<!doctype html><html><!-- wrapper A --><body><h1 class='title-detail'>Bai trung lap</h1>"
        "<p class='description'>Sapo chung.</p>"
        "<article class='fck_detail'><p>Noi dung trung lap hoan toan, theo AFP.</p></article></body></html>"
    )
    html3b = (
        "<!doctype html><html><!-- wrapper B extra --><body><h1 class='title-detail'>Bai trung lap</h1>"
        "<p class='description'>Sapo chung.</p>"
        "<article class='fck_detail'><p>Noi dung trung lap hoan toan, theo AFP.</p></article></body></html>"
    )

    raw_files: dict[str, str] = {}
    logs = []
    for idx, (src_id, url, html) in enumerate(
        [
            ("vnexpress_sohoa", "https://vnexpress.net/ai-1.html", html1),
            ("tuoitre_congnghe", "https://tuoitre.vn/ai-2.htm", html2),
            ("vnexpress_sohoa", "https://vnexpress.net/dup-a.html", html3a),
            ("vnexpress_sohoa", "https://vnexpress.net/dup-b.html", html3b),
        ],
        1,
    ):
        b = html.encode("utf-8")
        digest = hashlib.sha256(b).hexdigest()
        rel = f"data/raw/stage_4_4/blobs/sha256/{digest[:2]}/{digest}.bin"
        p = repo_root / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(b)
        raw_files[digest] = rel
        logs.append(
            json.dumps(
                {
                    "event_id": f"retrieval-{idx}",
                    "status": "SUCCESS",
                    "payload_sha256": digest,
                    "source_id": src_id,
                    "requested_url": url,
                    "final_url": url,
                    "retrieved_at_real": f"2026-09-0{idx}T00:00:00+00:00",
                }
            )
        )
    log_path = repo_root / "logs" / "acquisition.jsonl"
    log_path.parent.mkdir(parents=True, exist_ok=True)
    log_path.write_text("\n".join(logs) + "\n", encoding="utf-8")

    excluded = ["config/snapshot_cutoffs.yaml", "config/entity_catalog.yaml", "configs/kge.yaml", "configs/statistics.yaml"]
    files = {item["path"]: item["sha256"] for item in config_fingerprints(repo_root) if item["path"] not in excluded}
    bl_digest = sha256_json(
        {
            "baseline_id": "inv_fixture",
            "baseline_scope": "inventory",
            "allowed_modes": ["inventory"],
            "files": files,
            "unconfigured_optional_files": ["config/llm_adapter.yaml"],
            "excluded_downstream_unapproved_files": excluded,
        }
    )
    (repo_root / "data/manifests/config_baseline.json").write_text(
        json.dumps(
            {
                "status": "APPROVED",
                "baseline_id": "inv_fixture",
                "baseline_scope": "inventory",
                "allowed_modes": ["inventory"],
                "decision_id": "approve_inv",
                "unconfigured_optional_files": ["config/llm_adapter.yaml"],
                "excluded_downstream_unapproved_files": excluded,
                "files": files,
            }
        ),
        encoding="utf-8",
    )
    (repo_root / "decisions/decision_log.jsonl").write_text(
        json.dumps(
            {
                "decision_id": "approve_inv",
                "action": "approve_config_baseline",
                "baseline_scope": "inventory",
                "baseline_sha256": bl_digest,
                "approved_by": "reviewer",
                "date_real": "2026-12-02",
            }
        )
        + "\n",
        encoding="utf-8",
    )

    init_run(repo_root, parent_run_id, mode="inventory", scientific_locked=True)
    run_inventory(repo_root, parent_run_id, verify_inputs=False)
    parent_dir = get_run_dir(repo_root, parent_run_id)
    (parent_dir / "reports").mkdir(parents=True, exist_ok=True)
    (parent_dir / "reports/stage_4_3_reconciliation.json").write_text(
        json.dumps({"status": "PASS", "semantic_sha256": "b" * 64}), encoding="utf-8"
    )
    lock_sem = {"run_id": parent_run_id, "status": "READY"}
    lock_payload = {**lock_sem, "created_at_real": "2026-12-02T00:00:00+00:00", "semantic_sha256": sha256_json(lock_sem)}
    (parent_dir / "inputs/input_lock.json").write_text(json.dumps(lock_payload), encoding="utf-8")

    # Write a genuine self-consistent Gate A PASS report for parent run
    parent_manifest = load_run_manifest(repo_root, parent_run_id, check_workspace=False)
    checks = [{"check_id": f"A-{i:03d}", "status": "PASS", "detail": "ok", "evidence_path": "tables/"} for i in range(1, 13)]
    gate_sem = {
        "gate": "A",
        "run_id": parent_run_id,
        "status": "PASS",
        "checks": checks,
        "input_lock_semantic_sha256": lock_payload["semantic_sha256"],
        "run_manifest_semantic_sha256": parent_manifest["semantic_sha256"],
        "commands": [],
    }
    gate_payload = {**gate_sem, "evaluated_at_real": "2026-12-02T00:00:01+00:00", "semantic_sha256": sha256_json(gate_sem)}
    (parent_dir / "gates/A").mkdir(parents=True, exist_ok=True)
    (parent_dir / "gates/A/gate_a.json").write_text(json.dumps(gate_payload), encoding="utf-8")

    return {"parent_manifest": parent_manifest, "raw_files": raw_files}


def _build_evidence_items(
    repo_root: Path,
    parent_run_id: str,
    child_run_id: str,
    raw_files: dict[str, str],
    *,
    tamper_evidence_sha: bool = False,
    cross_assign_sv: bool = False,
    stretch_multi_blob: bool = False,
) -> dict[str, dict]:
    parent_dir = get_run_dir(repo_root, parent_run_id)
    bvs = {r["body_variant_id"]: r for r in pq.read_table(parent_dir / "tables/body_variants.parquet").to_pylist()}
    mems = pq.read_table(parent_dir / "tables/document_memberships.parquet").to_pylist()
    sv_by_retr = {r["retrieval_id"]: r["source_version_id"] for r in pq.read_table(parent_dir / "tables/source_versions.parquet").to_pylist()}

    all_svs = sorted(sv_by_retr.values())
    ev_items: dict[str, dict] = {}
    dup_group_mems: list[tuple[dict, str]] = []

    for m in mems:
        bv = bvs[m["body_variant_id"]]
        btext = (parent_dir / bv["body_blob_relative_path"]).read_text(encoding="utf-8")
        raw_sha = m["raw_blob_sha256"]
        raw_rel = raw_files[raw_sha]
        raw_html = (repo_root / raw_rel).read_bytes().decode("utf-8", errors="ignore")
        rids = json.loads(m["retrieval_ids_json"])
        sv_id = sv_by_retr[rids[0]]

        if "theo AFP" in btext:
            dup_group_mems.append((m, sv_id))
            continue

        if "Anh: Thong Nhat/TTXVN" in btext:
            s = btext.index("TTXVN")
            hs = raw_html.index("TTXVN")
            bref = f"html_wire_attribution:{bv['body_variant_id']}:{raw_sha[:12]}"
            ev_items[bref] = {
                "basis_ref": bref,
                "run_id": child_run_id,
                "body_variant_id": bv["body_variant_id"],
                "membership_ids": [m["membership_id"]],
                "source_version_ids": [sv_id],
                "upstream_origins": ["wire:ttxvn"],
                "evidence_status": "ATTESTED_WIRE_OR_EXTERNAL_ATTRIBUTION",
                "attribution_scope": "PHOTO_OR_VISUAL_CREDIT",
                "rule_version": "curated_html_wire_attribution_v3",
                "artifact_ref": {"path": raw_rel, "sha256": ("0" * 64) if tamper_evidence_sha else raw_sha},
                "hits": [
                    {
                        "body_char_span": [s, s + 5],
                        "matched_text": "TTXVN",
                        "body_text_sha256": bv["body_text_sha256"],
                        "raw_blob_sha256": raw_sha,
                        "raw_html_rel_path": raw_rel,
                        "raw_html_char_span": [hs, hs + 5],
                        "raw_html_snippet": "TTXVN",
                        "upstream_origin_id": "wire:ttxvn",
                        "attribution_scope": "PHOTO_OR_VISUAL_CREDIT",
                        "attests_article_copy": False,
                        "attests_syndicated_copy": None,
                    }
                ],
            }
        elif "(theo CNBC)" in btext:
            s = btext.index("(theo CNBC)")
            hs = raw_html.index("(theo CNBC)")
            other_sv = next(x for x in all_svs if x != sv_id)
            target_svs = [other_sv] if cross_assign_sv else [sv_id]
            bref = f"html_wire_attribution:{bv['body_variant_id']}:{raw_sha[:12]}"
            ev_items[bref] = {
                "basis_ref": bref,
                "run_id": child_run_id,
                "body_variant_id": bv["body_variant_id"],
                "membership_ids": [m["membership_id"]],
                "source_version_ids": target_svs,
                "upstream_origins": ["media:cnbc"],
                "evidence_status": "ATTESTED_WIRE_OR_EXTERNAL_ATTRIBUTION",
                "attribution_scope": "END_OF_ARTICLE_ATTRIBUTION",
                "rule_version": "curated_html_wire_attribution_v3",
                "artifact_ref": {"path": raw_rel, "sha256": ("0" * 64) if tamper_evidence_sha else raw_sha},
                "hits": [
                    {
                        "body_char_span": [s, s + 11],
                        "matched_text": "(theo CNBC)",
                        "body_text_sha256": bv["body_text_sha256"],
                        "raw_blob_sha256": raw_sha,
                        "raw_html_rel_path": raw_rel,
                        "raw_html_char_span": [hs, hs + 11],
                        "raw_html_snippet": "(theo CNBC)",
                        "upstream_origin_id": "media:cnbc",
                        "attribution_scope": "END_OF_ARTICLE_ATTRIBUTION",
                        "attests_article_copy": False,
                        "attests_syndicated_copy": None,
                    }
                ],
            }

    if dup_group_mems:
        # Both dup members share the same body_variant_id but have distinct raw blobs.
        items_to_emit = dup_group_mems[:1] if stretch_multi_blob else dup_group_mems
        sv_list = [s for _, s in dup_group_mems] if stretch_multi_blob else None
        for m, sv_id in items_to_emit:
            bv = bvs[m["body_variant_id"]]
            btext = (parent_dir / bv["body_blob_relative_path"]).read_text(encoding="utf-8")
            raw_sha = m["raw_blob_sha256"]
            raw_rel = raw_files[raw_sha]
            raw_html = (repo_root / raw_rel).read_bytes().decode("utf-8", errors="ignore")
            s = btext.index("theo AFP")
            hs = raw_html.index("theo AFP")
            bref = f"html_wire_attribution:{bv['body_variant_id']}:{raw_sha[:12]}"
            ev_items[bref] = {
                "basis_ref": bref,
                "run_id": child_run_id,
                "body_variant_id": bv["body_variant_id"],
                "membership_ids": [m["membership_id"]],
                "source_version_ids": sv_list if stretch_multi_blob else [sv_id],
                "upstream_origins": ["wire:afp"],
                "evidence_status": "ATTESTED_WIRE_OR_EXTERNAL_ATTRIBUTION",
                "attribution_scope": "INLINE_FACT_OR_QUOTE_CITATION",
                "rule_version": "curated_html_wire_attribution_v3",
                "artifact_ref": {"path": raw_rel, "sha256": raw_sha},
                "hits": [
                    {
                        "body_char_span": [s, s + 8],
                        "matched_text": "theo AFP",
                        "body_text_sha256": bv["body_text_sha256"],
                        "raw_blob_sha256": raw_sha,
                        "raw_html_rel_path": raw_rel,
                        "raw_html_char_span": [hs, hs + 8],
                        "raw_html_snippet": "theo AFP",
                        "upstream_origin_id": "wire:afp",
                        "attribution_scope": "INLINE_FACT_OR_QUOTE_CITATION",
                        "attests_article_copy": False,
                        "attests_syndicated_copy": None,
                    }
                ],
            }
    return ev_items


def _write_child_s45_package(
    repo_root: Path,
    parent_run_id: str,
    child_run_id: str,
    prev_report_ref: dict[str, str],
    raw_files: dict[str, str],
    *,
    decision_id: str = "dec_s45_child",
    auto_merge_allowed: bool = False,
    tamper_evidence_sha: bool = False,
    cross_assign_sv: bool = False,
    stretch_multi_blob: bool = False,
    producer_code_fp: str | None = None,
) -> dict[str, str]:
    child_manifest = load_run_manifest(repo_root, child_run_id, check_workspace=False)
    ev_items = _build_evidence_items(
        repo_root,
        parent_run_id,
        child_run_id,
        raw_files,
        tamper_evidence_sha=tamper_evidence_sha,
        cross_assign_sv=cross_assign_sv,
        stretch_multi_blob=stretch_multi_blob,
    )
    pkg = repo_root / f"inputs_s45_{decision_id}"
    pkg.mkdir(parents=True, exist_ok=True)
    pol_path = pkg / "dedup_policy.json"
    pol_path.write_text(
        json.dumps(
            {
                "policy_id": "stage_4_5_dedup_policy_v3",
                "policy_status": "STAGE_4_5_LOCKED_POLICY",
                "algorithm_version": "shingle_5_jaccard_candidate_v1",
                "run_id": child_run_id,
                "run_manifest_sha256": child_manifest["semantic_sha256"],
                "exact_body_policy": {
                    "cluster_type": "EXACT_BODY",
                    "dedup_method": "NORMALIZED_BODY_SHA256_V1",
                    "algorithm_version": "exact_body_sha256_v1",
                    "canonical_selection_rule": "MIN_LEX_MEMBERSHIP_ID_V1",
                    "dedup_score": None,
                },
                "near_duplicate_policy": {
                    "algorithm_version": "shingle_5_jaccard_candidate_v1",
                    "similarity_method": "SHINGLE_5_JACCARD_V1",
                    "normalization": "NFC_LOWER_ALNUM_TOKENS_V1",
                    "shingle_k": 5,
                    "cross_publisher_candidate_threshold": 0.25,
                    "same_publisher_candidate_threshold": 0.80,
                    "auto_merge_allowed": auto_merge_allowed,
                    "default_merge_decision": "NO_AUTO_MERGE",
                },
            }
        ),
        encoding="utf-8",
    )
    ev_path = pkg / "copy_origin_evidence.json"
    ev_path.write_text(
        json.dumps(
            {
                "run_id": child_run_id,
                "run_manifest_sha256": child_manifest["semantic_sha256"],
                "rule_version": "curated_html_wire_attribution_v3",
                "evidence_items": ev_items,
            }
        ),
        encoding="utf-8",
    )
    inputs_path = pkg / "stage_4_5_inputs_manifest.json"
    inputs_payload = {
        "run_id": child_run_id,
        "parent_run_id": parent_run_id,
        "stage": "4.5",
        "phase": "main",
        "run_manifest_sha256": child_manifest["semantic_sha256"],
        "producer_code_fingerprint_sha256": producer_code_fp or loaded_package_fingerprint(),
        "execution_decision_id": decision_id,
        "previous_stage_report_ref": prev_report_ref,
        "references": {
            "dedup_policy": {"path": pol_path.relative_to(repo_root).as_posix(), "sha256": sha256_file(pol_path)},
            "copy_origin_evidence": {"path": ev_path.relative_to(repo_root).as_posix(), "sha256": sha256_file(ev_path)},
        },
    }
    inputs_path.write_text(json.dumps(inputs_payload), encoding="utf-8")
    inputs_sha = sha256_file(inputs_path)
    with (repo_root / "decisions/decision_log.jsonl").open("a", encoding="utf-8") as handle:
        handle.write(
            json.dumps(
                {
                    "decision_id": decision_id,
                    "action": "approve_stage_execution",
                    "approved_by": "reviewer",
                    "date_real": "2026-12-03",
                    "bindings": {
                        "stage": "4.5",
                        "phase": "main",
                        "input_manifest_sha256": inputs_sha,
                        "run_manifest_sha256": child_manifest["semantic_sha256"],
                    },
                }
            )
            + "\n"
        )
    return {"path": inputs_path.relative_to(repo_root).as_posix(), "sha256": inputs_sha}


def test_unknown_lineage_edge_rejects_boolean_is_syndicated_copy_false():
    with pytest.raises(ContractError, match="is_syndicated_copy=null"):
        validate_lineage_edge_rows(
            [
                make_row(
                    "lineage_edges",
                    lineage_edge_id="lin_bad",
                    from_source_version_id="sv_1",
                    to_source_version_id=None,
                    source_lineage_group_id=None,
                    upstream_origin_id=None,
                    relation_type="UNRESOLVED_UNKNOWN",
                    is_syndicated_copy=False,
                    evidence_status="UNKNOWN",
                    basis_ref=None,
                    rule_version="curated_html_wire_attribution_v3",
                    reason="Missing lineage",
                    evidence_path=None,
                )
            ]
        )


def test_stage_4_5_child_run_preserves_parent_immutability_and_determinism(tmp_path):
    from kg_pipeline.stage_4_5 import build_stage_4_4_acceptance_report

    info = _bootstrap_locked_parent_run(tmp_path, "parent_inv_run")
    prev_ref = build_stage_4_4_acceptance_report(tmp_path, "parent_inv_run", phase="main")
    parent_dir = get_run_dir(tmp_path, "parent_inv_run")
    parent_before = _snapshot_tree_hashes(parent_dir)

    init_run(tmp_path, "child_s45_run", mode="inventory", parent_run_id="parent_inv_run", scientific_locked=True)
    # Before running child Stage 4.5, readiness on child MUST NOT confuse parent placeholder tables for child outputs.
    inputs_ref = _write_child_s45_package(tmp_path, "parent_inv_run", "child_s45_run", prev_ref, info["raw_files"], decision_id="dec_1")
    pre = evaluate_stage_4_5_readiness(tmp_path, "child_s45_run", stage_inputs_ref=inputs_ref)
    assert pre["gate_a_status"] == "PASS"
    assert pre["lineage_table_state"] == "NOT_CREATED"
    assert pre["execution_verification_status"] == "NOT_RUN_OR_INCOMPLETE"

    res = run_one_stage(tmp_path, "child_s45_run", "4.5", "main", inputs_ref)
    assert res["status"] == "PASS", res
    assert res["next_stage_executed"] is False

    # 1. Parent run artifacts MUST remain 100% bit-identical.
    assert _snapshot_tree_hashes(parent_dir) == parent_before

    # 2. Child readiness & Stage 4.5 manifest pass cleanly; Stage 4.6 never executes.
    post = evaluate_stage_4_5_readiness(tmp_path, "child_s45_run", stage_inputs_ref=inputs_ref)
    assert post["input_readiness_status"] == "PASS"
    assert post["execution_verification_status"] == "PASS"
    assert "4.6" in STAGES and run_one_stage(tmp_path, "child_s45_run", "4.6", "main", inputs_ref)["status"] == "BLOCKED"

    # 3. Attribution & is_syndicated_copy=None semantics
    child_dir = get_run_dir(tmp_path, "child_s45_run")
    lineage_rows = pq.read_table(child_dir / "tables/lineage_edges.parquet").to_pylist()
    attested = [r for r in lineage_rows if r["evidence_status"] == "ATTESTED"]
    unknown = [r for r in lineage_rows if r["evidence_status"] == "UNKNOWN"]
    assert len(attested) == 1
    assert attested[0]["is_syndicated_copy"] is None
    assert attested[0]["source_lineage_group_id"] is None
    # Two AFP duplicate-raw-blob members + 1 TTXVN photo credit = 3 UNKNOWN rows, all with is_syndicated_copy=None
    assert len(unknown) == 3
    assert all(r["is_syndicated_copy"] is None for r in unknown)
    assert all(r["upstream_origin_id"] is None for r in unknown)

    # 4. Deterministic idempotent re-run leaves hashes unchanged and never overwrites.
    sem_1 = json.loads((child_dir / "tables/document_clusters.parquet.manifest.json").read_text(encoding="utf-8"))["semantic_sha256"]
    rerun = run_one_stage(tmp_path, "child_s45_run", "4.5", "main", inputs_ref)
    assert rerun["status"] == "PASS"
    sem_2 = json.loads((child_dir / "tables/document_clusters.parquet.manifest.json").read_text(encoding="utf-8"))["semantic_sha256"]
    assert sem_1 == sem_2
    assert _snapshot_tree_hashes(parent_dir) == parent_before


def test_stage_4_5_blocks_mid_write_failure_wrong_code_cross_sv_and_bad_ancestry(tmp_path, monkeypatch):
    from kg_pipeline import stage_4_5
    from kg_pipeline.stage_4_5 import build_stage_4_4_acceptance_report

    info = _bootstrap_locked_parent_run(tmp_path, "parent_neg")
    prev_ref = build_stage_4_4_acceptance_report(tmp_path, "parent_neg", phase="main")
    parent_dir = get_run_dir(tmp_path, "parent_neg")
    parent_before = _snapshot_tree_hashes(parent_dir)

    init_run(tmp_path, "child_neg", mode="inventory", parent_run_id="parent_neg", scientific_locked=True)
    child_dir = get_run_dir(tmp_path, "child_neg")

    # A. Loaded producer code fingerprint mismatch -> BLOCKED
    bad_fp = _write_child_s45_package(
        tmp_path, "parent_neg", "child_neg", prev_ref, info["raw_files"], decision_id="dec_fp", producer_code_fp="0" * 64
    )
    assert run_one_stage(tmp_path, "child_neg", "4.5", "main", bad_fp)["status"] == "BLOCKED"

    # B. Evidence from article A assigned to source_version B -> BLOCKED
    bad_sv = _write_child_s45_package(
        tmp_path, "parent_neg", "child_neg", prev_ref, info["raw_files"], decision_id="dec_sv", cross_assign_sv=True
    )
    assert run_one_stage(tmp_path, "child_neg", "4.5", "main", bad_sv)["status"] == "BLOCKED"

    # C. Multi-raw-blob body variant stretching 1 blob's HTML evidence to another blob's SV -> BLOCKED
    bad_stretch = _write_child_s45_package(
        tmp_path, "parent_neg", "child_neg", prev_ref, info["raw_files"], decision_id="dec_stretch", stretch_multi_blob=True
    )
    assert run_one_stage(tmp_path, "child_neg", "4.5", "main", bad_stretch)["status"] == "BLOCKED"

    # D. Wrong ancestry (Stage 4.4 report from unrelated run) -> BLOCKED
    init_run(tmp_path, "unrelated_parent", mode="inventory", scientific_locked=True)
    bad_ancestry = _write_child_s45_package(
        tmp_path,
        "parent_neg",
        "child_neg",
        prev_ref,
        info["raw_files"],
        decision_id="dec_anc",
    )
    init_run(tmp_path, "orphan_child", mode="inventory", parent_run_id="unrelated_parent", scientific_locked=True)
    assert run_one_stage(tmp_path, "orphan_child", "4.5", "main", bad_ancestry)["status"] == "BLOCKED"

    # E. Mid-write failure on 3rd output table -> parent unchanged, child not certified complete.
    valid = _write_child_s45_package(tmp_path, "parent_neg", "child_neg", prev_ref, info["raw_files"], decision_id="dec_mid")
    orig_write = stage_4_5.write_parquet_immutable

    def _fail_on_lineage(path, table_name, rows):
        if table_name == "lineage_edges":
            raise OSError("Simulated mid-write disk error")
        return orig_write(path, table_name, rows)

    monkeypatch.setattr(stage_4_5, "write_parquet_immutable", _fail_on_lineage)
    mid_fail = run_one_stage(tmp_path, "child_neg", "4.5", "main", valid)
    assert mid_fail["status"] == "BLOCKED"
    assert mid_fail["next_stage_executed"] is False
    assert _snapshot_tree_hashes(parent_dir) == parent_before
    assert not (child_dir / "reports/stage_4_5_execution.json").exists()
    assert not (child_dir / "reports/stage_4_5_manifest.yaml").exists()
    readiness = evaluate_stage_4_5_readiness(tmp_path, "child_neg", stage_inputs_ref=valid)
    assert readiness["execution_verification_status"] != "PASS"
