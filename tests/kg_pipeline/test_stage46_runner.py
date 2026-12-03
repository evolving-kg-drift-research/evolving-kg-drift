from __future__ import annotations
import base64
import gzip
import json

import pyarrow.parquet as pq

from kg_pipeline.acceptance_runner import record_stage_report, run_one_stage
from kg_pipeline.hashing import sha256_file
from kg_pipeline.run import init_run
from kg_pipeline.stage_4_5 import build_stage_4_4_acceptance_report
from kg_pipeline.stage_4_6 import default_policy
from test_stage45_activation import (
    _bootstrap_locked_parent_run,
    _write_child_s45_package,
)


def test_stage46_preflight_is_read_only_and_pending_execution_cannot_pass(tmp_path):
    from kg_pipeline.stage_4_6 import evaluate_stage_4_6_readiness

    root = tmp_path
    info = _bootstrap_locked_parent_run(root, "inv")
    prev = build_stage_4_4_acceptance_report(root, "inv")
    init_run(root, "s45", mode="inventory", parent_run_id="inv", scientific_locked=True)
    ref = _write_child_s45_package(root, "inv", "s45", prev, info["raw_files"])
    result = run_one_stage(root, "s45", "4.5", "main", ref)
    assert result["status"] == "PASS"
    report = record_stage_report(root, "s45", result)
    manifest = init_run(
        root, "s46", mode="inventory", parent_run_id="s45", scientific_locked=True
    )
    import yaml

    manifest = yaml.safe_load((root / "runs/s46/run_manifest.yaml").read_text())
    bvs = {
        r["body_variant_id"]: r
        for r in pq.read_table(
            root / "runs/inv/tables/body_variants.parquet"
        ).to_pylist()
    }
    members = pq.read_table(
        root / "runs/inv/tables/document_memberships.parquet"
    ).to_pylist()
    raw = {
        r["content_hash_sha256"]: r
        for r in pq.read_table(
            root / "runs/inv/tables/raw_source_versions.parquet"
        ).to_pylist()
    }
    docs = []
    for row in members:
        bv = bvs[row["body_variant_id"]]
        docs.append(
            {
                "membership_id": row["membership_id"],
                "transport_encoding": "gzip",
                "raw_base64": base64.b64encode(gzip.compress(
                    (root / raw[row["raw_blob_sha256"]]["raw_blob_path"]).read_bytes(), mtime=0)
                ).decode(),
                "body_text": (
                    root / "runs/inv" / bv["body_blob_relative_path"]
                ).read_text(),
            }
        )
    payloads = {
        "filter_policy": default_policy(),
        "corpus_scope": {"historical_window": {**default_policy()["time_window"], "rationale": "Existing scope rationale"}},
        "ontology": {"relations": {"developed_by": {}}},
        "content_reviews": {"reviews": []},
        "acceptance_audit": {},
        "document_bundle": {"parent_run_id": "s45", "documents": docs},
    }
    refs = {}
    for name, data in payloads.items():
        p = root / (name + ".json")
        p.write_text(json.dumps(data))
        refs[name] = {"path": p.name, "sha256": sha256_file(p)}
    from kg_pipeline.run import loaded_package_fingerprint

    data = {
        "run_id": "s46",
        "parent_run_id": "s45",
        "stage": "4.6",
        "phase": "main",
        "run_manifest_sha256": manifest["semantic_sha256"],
        "producer_code_fingerprint_sha256": loaded_package_fingerprint(),
        "execution_decision_id": "s46_approve",
        "previous_stage_report_ref": {
            "path": str(report.relative_to(root)),
            "sha256": sha256_file(report),
        },
        "references": refs,
    }
    p = root / "s46_inputs.json"
    p.write_text(json.dumps(data))
    inputs = {"path": p.name, "sha256": sha256_file(p)}
    ready = evaluate_stage_4_6_readiness(root, "s46", inputs)
    assert ready["technical_status"] == "PASS", ready
    assert ready["scientific_status"] == "BLOCKED"
    assert not list((root / "runs/s46/tables").iterdir())
    original_previous = json.loads(report.read_text())
    for change in ("missing_identity", "wrong_output"):
        bad_previous = dict(original_previous)
        if change == "missing_identity":
            bad_previous.pop("run_id")
        else:
            bad_previous["output_refs"] = [refs["ontology"]]
        from kg_pipeline.hashing import sha256_json
        semantic = {k: v for k, v in bad_previous.items() if k not in {"evaluated_at_real", "semantic_sha256"}}
        bad_previous["semantic_sha256"] = sha256_json(semantic)
        bp = root / "bad_previous.json"
        bp.write_text(json.dumps(bad_previous))
        altered = dict(data)
        altered["previous_stage_report_ref"] = {"path": bp.name, "sha256": sha256_file(bp)}
        ap = root / "altered_inputs.json"
        ap.write_text(json.dumps(altered))
        rejected = evaluate_stage_4_6_readiness(root, "s46", {"path": ap.name, "sha256": sha256_file(ap)})
        assert rejected["technical_status"] == "BLOCKED", change
    assert run_one_stage(root, "s46", "4.6", "main", inputs)["status"] == "BLOCKED"
    decision = {
        "decision_id": "s46_approve",
        "action": "approve_stage_execution",
        "approved_by": "fixture",
        "date_real": "2026-12-03",
        "bindings": {
            "stage": "4.6",
            "phase": "main",
            "input_manifest_sha256": inputs["sha256"],
            "run_manifest_sha256": manifest["semantic_sha256"],
        },
    }
    with (root / "decisions/decision_log.jsonl").open("a") as f:
        f.write(json.dumps(decision) + "\n")
    result = run_one_stage(root, "s46", "4.6", "main", inputs)
    assert result["status"] == "BLOCKED"
    assert result["scope"] == "artifact_backed_stage"
    assert result["audit"]["pending"] == len(members)
    first = (root / "runs/s46/tables/filter_decisions.parquet").read_bytes()
    assert run_one_stage(root, "s46", "4.6", "main", inputs)["status"] == "BLOCKED"
    assert (root / "runs/s46/tables/filter_decisions.parquet").read_bytes() == first
    bad = json.loads((root / "document_bundle.json").read_text())
    bad["documents"][0]["body_text"] = "tampered"
    (root / "document_bundle.json").write_text(json.dumps(bad))
    assert (
        evaluate_stage_4_6_readiness(root, "s46", inputs)["technical_status"]
        == "BLOCKED"
    )
