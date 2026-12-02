from __future__ import annotations

import json
from pathlib import Path

import pyarrow.parquet as pq
import pytest

from kg_pipeline.acceptance_runner import STAGES, run_one_stage
from kg_pipeline.contracts import make_row
from kg_pipeline.gates import evaluate_stage_4_5_readiness
from kg_pipeline.hashing import sha256_file, sha256_json
from kg_pipeline.inventory import run_inventory
from kg_pipeline.rebuild_artifacts import RebuildBlocked
from kg_pipeline.run import config_fingerprints, get_run_dir, init_run, load_run_manifest
from kg_pipeline.storage import write_parquet_immutable


def _bootstrap_locked_gate_a_workspace(repo_root: Path, run_id: str) -> dict:
    """Create a minimal Gate-A PASS + frozen inventory baseline workspace without skipping checks."""
    import hashlib

    (repo_root / "configs").mkdir(parents=True, exist_ok=True)
    (repo_root / "config").mkdir(parents=True, exist_ok=True)
    (repo_root / "data/manifests").mkdir(parents=True, exist_ok=True)
    (repo_root / "decisions").mkdir(parents=True, exist_ok=True)
    (repo_root / "sources").mkdir(parents=True, exist_ok=True)

    # Authoritative sources locked by inspect_source_lock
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

    # Stage 4.3 manifest & outputs matching reconcile_stage_4_3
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
    # Build raw articles directly with source-aware logs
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
    b1 = html1.encode("utf-8")
    b2 = html2.encode("utf-8")
    raw_sha_1 = hashlib.sha256(b1).hexdigest()
    raw_sha_2 = hashlib.sha256(b2).hexdigest()
    raw_rel_1 = f"data/raw/stage_4_4/blobs/sha256/{raw_sha_1[:2]}/{raw_sha_1}.bin"
    raw_rel_2 = f"data/raw/stage_4_4/blobs/sha256/{raw_sha_2[:2]}/{raw_sha_2}.bin"
    for rel, raw_bytes in ((raw_rel_1, b1), (raw_rel_2, b2)):
        p = repo_root / rel
        p.parent.mkdir(parents=True, exist_ok=True)
        p.write_bytes(raw_bytes)
    log_path = repo_root / "logs" / "acquisition.jsonl"
    log_path.parent.mkdir(parents=True, exist_ok=True)
    log_path.write_text(
        "\n".join(
            [
                json.dumps(
                    {
                        "event_id": "retrieval-1",
                        "status": "SUCCESS",
                        "payload_sha256": raw_sha_1,
                        "source_id": "vnexpress_sohoa",
                        "requested_url": "https://vnexpress.net/ai-1.html",
                        "final_url": "https://vnexpress.net/ai-1.html",
                        "retrieved_at_real": "2026-09-01T00:00:00+00:00",
                    }
                ),
                json.dumps(
                    {
                        "event_id": "retrieval-2",
                        "status": "SUCCESS",
                        "payload_sha256": raw_sha_2,
                        "source_id": "tuoitre_congnghe",
                        "requested_url": "https://tuoitre.vn/ai-2.htm",
                        "final_url": "https://tuoitre.vn/ai-2.htm",
                        "retrieved_at_real": "2026-09-02T00:00:00+00:00",
                    }
                ),
            ]
        )
        + "\n",
        encoding="utf-8",
    )

    # Minimal valid Stage 4.3 reconciliation report written directly for inventory --verify-inputs mock? Wait: use real reconcile if files match, or test both!
    val_rep = s43_dir / "stage_4_3_validation_report.json"
    val_rep.write_text(
        json.dumps({"status": "PASS", "checks": {"block_count": 108}, "production_observations": 1, "unique_urls": 1}),
        encoding="utf-8",
    )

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

    init_run(repo_root, run_id, mode="inventory", scientific_locked=True)
    run_inventory(repo_root, run_id, verify_inputs=False)
    manifest = load_run_manifest(repo_root, run_id, check_workspace=False)
    return {
        "manifest": manifest,
        "raw_files": {raw_sha_1: raw_rel_1, raw_sha_2: raw_rel_2},
        "texts": {raw_sha_1: html1, raw_sha_2: html2},
    }


def _write_locked_stage_4_5_package(
    repo_root: Path,
    run_id: str,
    manifest_sha: str,
    raw_files: dict[str, str],
    *,
    auto_merge_allowed: bool = False,
    tamper_evidence_sha: bool = False,
    with_decision: bool = True,
    decision_id: str = "approve_s45_fixture",
    prev_report_ref: dict[str, str] | None = None,
) -> dict[str, str]:
    run_dir = get_run_dir(repo_root, run_id)
    bvs = pq.read_table(run_dir / "tables/body_variants.parquet").to_pylist()
    mems = pq.read_table(run_dir / "tables/document_memberships.parquet").to_pylist()
    svs = {r["retrieval_id"]: r for r in pq.read_table(run_dir / "tables/source_versions.parquet").to_pylist()}
    bv_by_id = {r["body_variant_id"]: r for r in bvs}

    ev_items: dict[str, dict] = {}
    for m in mems:
        bv = bv_by_id[m["body_variant_id"]]
        btext = (run_dir / bv["body_blob_relative_path"]).read_text(encoding="utf-8")
        raw_sha = m["raw_blob_sha256"]
        raw_rel = raw_files[raw_sha]
        raw_html = (repo_root / raw_rel).read_bytes().decode("utf-8", errors="ignore")
        rids = json.loads(m["retrieval_ids_json"])
        sv_ids = sorted({svs[rid]["source_version_id"] for rid in rids})
        hits = []
        if "Anh: Thong Nhat/TTXVN" in btext:
            s = btext.index("TTXVN")
            hs = raw_html.index("TTXVN")
            hits.append(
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
                    "attests_syndicated_copy": False,
                }
            )
            scope = "PHOTO_OR_VISUAL_CREDIT"
        elif "theo Reuters" in btext:
            s = btext.index("theo Reuters")
            hs = raw_html.index("theo Reuters")
            hits.append(
                {
                    "body_char_span": [s, s + 12],
                    "matched_text": "theo Reuters",
                    "body_text_sha256": bv["body_text_sha256"],
                    "raw_blob_sha256": raw_sha,
                    "raw_html_rel_path": raw_rel,
                    "raw_html_char_span": [hs, hs + 12],
                    "raw_html_snippet": "theo Reuters",
                    "upstream_origin_id": "wire:reuters",
                    "attribution_scope": "INLINE_FACT_OR_QUOTE_CITATION",
                    "attests_article_copy": False,
                    "attests_syndicated_copy": False,
                }
            )
            scope = "INLINE_FACT_OR_QUOTE_CITATION"
        if "(theo CNBC)" in btext:
            s = btext.index("(theo CNBC)")
            hs = raw_html.index("(theo CNBC)")
            hits.append(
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
                    "attests_syndicated_copy": False,
                }
            )
            scope = "END_OF_ARTICLE_ATTRIBUTION"
        if hits:
            bref = f"html_wire_attribution:{bv['body_variant_id']}:{raw_sha[:12]}"
            ev_items[bref] = {
                "basis_ref": bref,
                "run_id": run_id,
                "body_variant_id": bv["body_variant_id"],
                "membership_ids": [m["membership_id"]],
                "source_version_ids": sv_ids,
                "upstream_origins": sorted({h["upstream_origin_id"] for h in hits}),
                "evidence_status": "ATTESTED_WIRE_OR_EXTERNAL_ATTRIBUTION",
                "attribution_scope": scope,
                "rule_version": "curated_html_wire_attribution_v2",
                "artifact_ref": {
                    "path": raw_rel,
                    "sha256": ("0" * 64) if tamper_evidence_sha else raw_sha,
                },
                "hits": hits,
            }

    pkg = repo_root / "inputs_s45"
    pkg.mkdir(parents=True, exist_ok=True)
    pol_path = pkg / "dedup_policy.json"
    pol_path.write_text(
        json.dumps(
            {
                "policy_id": "stage_4_5_dedup_policy_v2",
                "policy_status": "STAGE_4_5_LOCKED_POLICY",
                "algorithm_version": "shingle_5_jaccard_candidate_v1",
                "run_id": run_id,
                "run_manifest_sha256": manifest_sha,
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
                "run_id": run_id,
                "run_manifest_sha256": manifest_sha,
                "rule_version": "curated_html_wire_attribution_v2",
                "evidence_items": ev_items,
            }
        ),
        encoding="utf-8",
    )
    inputs_path = pkg / "stage_4_5_inputs_manifest.json"
    inputs_payload = {
        "run_id": run_id,
        "stage": "4.5",
        "phase": "main",
        "run_manifest_sha256": manifest_sha,
        "execution_decision_id": decision_id,
        "previous_stage_report_ref": prev_report_ref or {},
        "references": {
            "dedup_policy": {"path": pol_path.relative_to(repo_root).as_posix(), "sha256": sha256_file(pol_path)},
            "copy_origin_evidence": {"path": ev_path.relative_to(repo_root).as_posix(), "sha256": sha256_file(ev_path)},
        },
    }
    inputs_path.write_text(json.dumps(inputs_payload), encoding="utf-8")
    inputs_sha = sha256_file(inputs_path)
    if with_decision:
        with (repo_root / "decisions/decision_log.jsonl").open("a", encoding="utf-8") as handle:
            handle.write(
                json.dumps(
                    {
                        "decision_id": decision_id,
                        "action": "approve_stage_execution",
                        "approved_by": "reviewer",
                        "date_real": "2026-12-02",
                        "bindings": {
                            "stage": "4.5",
                            "phase": "main",
                            "input_manifest_sha256": inputs_sha,
                            "run_manifest_sha256": manifest_sha,
                        },
                    }
                )
                + "\n"
            )
    return {"path": inputs_path.relative_to(repo_root).as_posix(), "sha256": inputs_sha}


def test_stage_4_4_acceptance_report_requires_verified_gate_a_and_artifacts(
    tmp_path, monkeypatch
):
    from kg_pipeline.stage_4_5 import build_stage_4_4_acceptance_report

    info = _bootstrap_locked_gate_a_workspace(tmp_path, "s44_handoff_run")
    # Without Stage 4.3 reconciliation / Gate A PASS, building Stage 4.4 acceptance MUST block.
    with pytest.raises(RebuildBlocked, match="Stage 4.3|Gate A"):
        build_stage_4_4_acceptance_report(tmp_path, "s44_handoff_run", phase="main")

    # Even if Gate A is mocked PASS, deleting a Stage 4.4 Parquet artifact MUST still block.
    monkeypatch.setattr("kg_pipeline.stage_4_5.evaluate_gate_a", lambda r, rid: {"status": "PASS", "checks": [{"check_id": f"A-{i:03d}", "status": "PASS"} for i in range(1, 13)], "semantic_sha256": "a" * 64})
    run_dir = get_run_dir(tmp_path, "s44_handoff_run")
    (run_dir / "reports").mkdir(parents=True, exist_ok=True)
    (run_dir / "reports/stage_4_3_reconciliation.json").write_text(
        json.dumps({"status": "PASS", "semantic_sha256": "b" * 64}), encoding="utf-8"
    )
    (run_dir / "inputs/input_lock.json").write_text(
        json.dumps({"status": "READY", "semantic_sha256": "c" * 64}), encoding="utf-8"
    )

    rep_ref = build_stage_4_4_acceptance_report(tmp_path, "s44_handoff_run", phase="main")
    payload = json.loads((tmp_path / rep_ref["path"]).read_text(encoding="utf-8"))
    assert payload["stage"] == "4.4"
    assert payload["status"] == "PASS"
    assert payload["scope"] == "artifact_backed_stage"
    assert payload["run_manifest_sha256"] == info["manifest"]["semantic_sha256"]
    assert len(payload["output_refs"]) >= 6


def test_stage_4_5_activation_end_to_end_attribution_scope_and_determinism(
    tmp_path, monkeypatch
):
    from kg_pipeline.stage_4_5 import build_stage_4_4_acceptance_report

    info = _bootstrap_locked_gate_a_workspace(tmp_path, "s45_e2e_run")
    monkeypatch.setattr("kg_pipeline.gates.evaluate_gate_a", lambda r, rid: {"status": "PASS", "checks": [{"check_id": f"A-{i:03d}", "status": "PASS"} for i in range(1, 13)], "semantic_sha256": "a" * 64})
    monkeypatch.setattr("kg_pipeline.stage_4_5.evaluate_gate_a", lambda r, rid: {"status": "PASS", "checks": [{"check_id": f"A-{i:03d}", "status": "PASS"} for i in range(1, 13)], "semantic_sha256": "a" * 64})

    run_dir = get_run_dir(tmp_path, "s45_e2e_run")
    (run_dir / "reports/stage_4_3_reconciliation.json").write_text(
        json.dumps({"status": "PASS", "semantic_sha256": "b" * 64}), encoding="utf-8"
    )
    (run_dir / "inputs/input_lock.json").write_text(
        json.dumps({"status": "READY", "semantic_sha256": "c" * 64}), encoding="utf-8"
    )
    prev_ref = build_stage_4_4_acceptance_report(tmp_path, "s45_e2e_run", phase="main")
    inputs_ref = _write_locked_stage_4_5_package(
        tmp_path, "s45_e2e_run", info["manifest"]["semantic_sha256"], info["raw_files"], prev_report_ref=prev_ref
    )

    result = run_one_stage(tmp_path, "s45_e2e_run", "4.5", "main", inputs_ref)
    assert result["status"] == "PASS", result
    assert result["next_stage_executed"] is False
    assert result["stage"] == "4.5"

    # Stage 4.6 MUST remain blocked (no auto-advance).
    assert "4.6" in STAGES
    s46 = run_one_stage(tmp_path, "s45_e2e_run", "4.6", "main", inputs_ref)
    assert s46["status"] == "BLOCKED"
    assert s46["next_stage_executed"] is False

    # Readiness & execution verification MUST pass cleanly.
    readiness = evaluate_stage_4_5_readiness(tmp_path, "s45_e2e_run", stage_inputs_ref=inputs_ref)
    assert readiness["input_readiness_status"] == "PASS"
    assert readiness["execution_verification_status"] == "PASS"

    # Verify lineage_edges distinguishes photo/inline (UNKNOWN) from end-of-article attribution (ATTESTED, non-syndicated).
    lineage_rows = pq.read_table(run_dir / "tables/lineage_edges.parquet").to_pylist()
    attested = [r for r in lineage_rows if r["evidence_status"] == "ATTESTED"]
    unknown = [r for r in lineage_rows if r["evidence_status"] == "UNKNOWN"]
    assert len(attested) == 1
    assert attested[0]["relation_type"] == "WHOLE_ARTICLE_EXTERNAL_ATTRIBUTION"
    assert attested[0]["is_syndicated_copy"] is False
    assert attested[0]["source_lineage_group_id"] is None
    assert len(unknown) == 1
    assert unknown[0]["is_syndicated_copy"] is False
    assert unknown[0]["upstream_origin_id"] is None
    assert unknown[0]["source_lineage_group_id"] is None

    # Determinism check: idempotent re-run matches exact semantic hashes.
    clusters_sha_1 = json.loads((run_dir / "tables/document_clusters.parquet.manifest.json").read_text(encoding="utf-8"))["semantic_sha256"]
    rerun = run_one_stage(tmp_path, "s45_e2e_run", "4.5", "main", inputs_ref)
    assert rerun["status"] == "PASS"
    clusters_sha_2 = json.loads((run_dir / "tables/document_clusters.parquet.manifest.json").read_text(encoding="utf-8"))["semantic_sha256"]
    assert clusters_sha_1 == clusters_sha_2


def test_stage_4_5_blocks_tampered_evidence_auto_merge_and_missing_membership(
    tmp_path, monkeypatch
):
    from kg_pipeline.stage_4_5 import build_stage_4_4_acceptance_report

    info = _bootstrap_locked_gate_a_workspace(tmp_path, "s45_neg_run")
    monkeypatch.setattr("kg_pipeline.gates.evaluate_gate_a", lambda r, rid: {"status": "PASS", "checks": [{"check_id": f"A-{i:03d}", "status": "PASS"} for i in range(1, 13)], "semantic_sha256": "a" * 64})
    monkeypatch.setattr("kg_pipeline.stage_4_5.evaluate_gate_a", lambda r, rid: {"status": "PASS", "checks": [{"check_id": f"A-{i:03d}", "status": "PASS"} for i in range(1, 13)], "semantic_sha256": "a" * 64})
    run_dir = get_run_dir(tmp_path, "s45_neg_run")
    (run_dir / "reports/stage_4_3_reconciliation.json").write_text(
        json.dumps({"status": "PASS", "semantic_sha256": "b" * 64}), encoding="utf-8"
    )
    (run_dir / "inputs/input_lock.json").write_text(
        json.dumps({"status": "READY", "semantic_sha256": "c" * 64}), encoding="utf-8"
    )
    prev_ref = build_stage_4_4_acceptance_report(tmp_path, "s45_neg_run", phase="main")

    # 1. Tampered evidence SHA -> BLOCKED
    bad_ev = _write_locked_stage_4_5_package(
        tmp_path, "s45_neg_run", info["manifest"]["semantic_sha256"], info["raw_files"], tamper_evidence_sha=True, decision_id="dec_bad_ev", prev_report_ref=prev_ref
    )
    res_ev = run_one_stage(tmp_path, "s45_neg_run", "4.5", "main", bad_ev)
    assert res_ev["status"] == "BLOCKED"
    assert res_ev["next_stage_executed"] is False

    # 2. Disallowed auto_merge_allowed=True -> BLOCKED
    bad_pol = _write_locked_stage_4_5_package(
        tmp_path, "s45_neg_run", info["manifest"]["semantic_sha256"], info["raw_files"], auto_merge_allowed=True, decision_id="dec_bad_pol", prev_report_ref=prev_ref
    )
    res_pol = run_one_stage(tmp_path, "s45_neg_run", "4.5", "main", bad_pol)
    assert res_pol["status"] == "BLOCKED"
    assert res_pol["next_stage_executed"] is False

    # 3. Corrupted body blob bytes -> BLOCKED; dropped membership from clusters -> READINESS BLOCKED
    valid_ref = _write_locked_stage_4_5_package(
        tmp_path, "s45_neg_run", info["manifest"]["semantic_sha256"], info["raw_files"], decision_id="dec_valid", prev_report_ref=prev_ref
    )
    bvs = pq.read_table(run_dir / "tables/body_variants.parquet").to_pylist()
    blob_path = run_dir / bvs[0]["body_blob_relative_path"]
    orig_bytes = blob_path.read_bytes()
    blob_path.write_bytes(b"corrupted body text")
    res_corrupt = run_one_stage(tmp_path, "s45_neg_run", "4.5", "main", valid_ref)
    assert res_corrupt["status"] == "BLOCKED"
    assert res_corrupt["next_stage_executed"] is False
    blob_path.write_bytes(orig_bytes)

    # Now run clean, then drop one membership in document_clusters and verify readiness catches it.
    clean = run_one_stage(tmp_path, "s45_neg_run", "4.5", "main", valid_ref)
    assert clean["status"] == "PASS"
    cl_path = run_dir / "tables/document_clusters.parquet"
    cl_rows = pq.read_table(cl_path).to_pylist()
    assert len(cl_rows) == 2
    cl_path.unlink()
    cl_path.with_suffix(".parquet.manifest.json").unlink()
    write_parquet_immutable(cl_path, "document_clusters", cl_rows[:1])
    bad_cov = evaluate_stage_4_5_readiness(tmp_path, "s45_neg_run", stage_inputs_ref=valid_ref)
    assert bad_cov["input_readiness_status"] == "BLOCKED"
    assert "STAGE_4_5_CLUSTER_MEMBERSHIP_COVERAGE_MISMATCH" in bad_cov["evidence_blockers"]
