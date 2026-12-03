"""Register approved operational policy and prepare a run; never execute Stage 4.6."""
from __future__ import annotations

import argparse
from datetime import datetime, timezone
import hashlib
import json
from pathlib import Path
import sys

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from kg_pipeline.baseline import inspect_config_approval  # noqa: E402
from kg_pipeline.hashing import sha256_file, sha256_json  # noqa: E402
from kg_pipeline.run import config_fingerprints, init_run, loaded_package_fingerprint  # noqa: E402
from kg_pipeline.stage_4_6 import default_policy, evaluate_stage_4_6_readiness  # noqa: E402
from kg_pipeline.storage import write_json_immutable  # noqa: E402


def load_and_verify_policy(policy_path: Path) -> tuple[dict, str]:
    loaded = yaml.safe_load(policy_path.read_text(encoding="utf-8"))
    runtime = default_policy()
    if loaded != runtime:
        raise ValueError(
            f"Policy file {policy_path} ({loaded.get('rule_version') if isinstance(loaded, dict) else None}) "
            f"does not match runtime default_policy() ({runtime.get('rule_version')})"
        )
    return loaded, sha256_file(policy_path)


def prepare(
    root: Path,
    workspace: Path,
    audit: Path,
    run_id: str,
    reuse_baseline: bool,
    policy_relpath: str = "config/filter_policy_v3.yaml",
) -> dict:
    audit.mkdir(parents=True, exist_ok=True)
    if (workspace / "runs" / run_id).exists():
        raise ValueError("Prepared run already exists; inspect it instead of overwriting")
    policy, policy_sha = load_and_verify_policy(root / policy_relpath)
    ws_policy_path = workspace / policy_relpath
    if ws_policy_path.exists():
        _, ws_policy_sha = load_and_verify_policy(ws_policy_path)
        if ws_policy_sha != policy_sha:
            raise ValueError("Root/workspace policy file hash mismatch")
    major = str(policy["filter_version"]).split(".")[0]
    candidate = config_fingerprints(workspace)
    if not reuse_baseline:
        old_path = root / "data/manifests/config_baseline.json"
        old_bytes = old_path.read_bytes()
        archive = audit / "prior_config_baseline.json"
        if archive.exists() and archive.read_bytes() != old_bytes:
            raise ValueError("Baseline archive conflicts")
        if not archive.exists():
            archive.write_bytes(old_bytes)
        old = json.loads(old_bytes)
        candidate = config_fingerprints(workspace)
        files = {r["path"]: r["sha256"] for r in candidate
                 if r["path"] not in old["excluded_downstream_unapproved_files"]}
        for record in config_fingerprints(root):
            if record["path"] in files and files[record["path"]] != record["sha256"]:
                raise ValueError("Root/workspace config mismatch")
        semantic = {"baseline_id": f"config_baseline_s46_policy_v{major}_lf",
                    "baseline_scope": "inventory", "allowed_modes": ["inventory"],
                    "files": files, "unconfigured_optional_files": old["unconfigured_optional_files"],
                    "excluded_downstream_unapproved_files": old["excluded_downstream_unapproved_files"]}
        baseline = {**semantic, "status": "APPROVED", "decision_id": f"approve_config_baseline_s46_policy_v{major}_lf"}
        now = datetime.now(timezone.utc).isoformat()
        records = [
            {"decision_id": f"stage46_publication_content_policy_v{major}_20261203",
             "action": "approve_operational_filter_policy", "approved_by": "project owner, explicit replies in this session",
             "date_real": now, "policy_path": policy_relpath, "policy_sha256": policy_sha,
             "rule_version": policy["rule_version"],
             "scope": "NEW_RUN_ONLY; preparation, no Stage 4.6 execution approval",
             "change": "Publication dates from owned source declarations; missing/conflicting dates pending. Keywords diagnostic only; domain/relation decisions require reviewed exact content evidence. Unclear content pending.",
             "engineering_contract": "Membership ledger; accepted-only cluster projection; no date fallback; immutable bundle bytes; missing reviews/audit prevent scientific PASS.",
             "protocol_parameters_changed": False},
            {"decision_id": baseline["decision_id"], "action": "approve_config_baseline",
             "approved_by": "user-delegated Stage 4.6 preparation", "date_real": now,
             "baseline_scope": "inventory", "baseline_sha256": sha256_json(semantic),
             "scope": "Typed Stage 4.6 schema preparation only; downstream modes remain unapproved"},
        ]
        prefixes = {}
        targets = [root] if root.resolve() == workspace.resolve() else [root, workspace]
        for base in targets:
            log = base / "decisions/decision_log.jsonl"
            before = log.read_bytes()
            for record in records:
                if record["decision_id"].encode() in before:
                    raise ValueError("Decision already recorded; inspect partial preparation")
            prefixes[str(log.relative_to(root))] = {"bytes": len(before), "sha256": hashlib.sha256(before).hexdigest()}
            with log.open("ab") as stream:
                stream.write(("".join(json.dumps(r, ensure_ascii=False) + "\n" for r in records)).encode())
            assert log.read_bytes()[:len(before)] == before
            (base / "data/manifests/config_baseline.json").write_text(
                json.dumps(baseline, ensure_ascii=False, indent=2) + "\n", encoding="utf-8")
        write_json_immutable(audit / "decision_log_prefixes.json", prefixes)
        write_json_immutable(audit / "policy_decisions.json", {"decisions": records})
    approval = inspect_config_approval(workspace, candidate, mode="inventory")
    if approval["status"] != "FROZEN":
        raise ValueError(approval)
    init_run(workspace, run_id, mode="inventory", parent_run_id="m1_s45_exec_01", scientific_locked=True)
    manifest = yaml.safe_load((workspace / "runs" / run_id / "run_manifest.yaml").read_text())
    package = workspace / ("inputs_" + run_id)
    package.mkdir(exist_ok=False)
    payloads = {
        "filter_policy": policy,
        "corpus_scope": yaml.safe_load((workspace / "config/corpus_scope.yaml").read_text()),
        "ontology": yaml.safe_load((workspace / "config/ontology.yaml").read_text()),
        "content_reviews": {"reviews": []},
        "acceptance_audit": {},
    }
    refs = {}
    for name, payload in payloads.items():
        path = package / (name + ".json")
        write_json_immutable(path, payload)
        refs[name] = {"path": path.relative_to(workspace).as_posix(), "sha256": sha256_file(path)}
    bundle = workspace / "inputs_s46/document_bundle.json"
    refs["document_bundle"] = {"path": bundle.relative_to(workspace).as_posix(), "sha256": sha256_file(bundle)}
    previous = workspace / "runs/m1_s45_exec_01/reports/acceptance_c858c06688eb4f6d88c11a380632d08d.json"
    inputs = {"stage": "4.6", "phase": "main", "run_id": run_id, "parent_run_id": "m1_s45_exec_01",
              "run_manifest_sha256": manifest["semantic_sha256"],
              "producer_code_fingerprint_sha256": loaded_package_fingerprint(),
              "execution_decision_id": f"approve_stage_4_6_{run_id}_NOT_GRANTED",
              "previous_stage_report_ref": {"path": previous.relative_to(workspace).as_posix(), "sha256": sha256_file(previous)},
              "references": refs}
    path = package / "stage_4_6_inputs_manifest.json"
    write_json_immutable(path, inputs)
    input_ref = {"path": path.relative_to(workspace).as_posix(), "sha256": sha256_file(path)}
    write_json_immutable(audit / "stage_4_6_inputs_manifest.json", inputs)
    write_json_immutable(audit / "input_ref.json", input_ref)
    readiness = evaluate_stage_4_6_readiness(workspace, run_id, input_ref)
    assert not list((workspace / "runs" / run_id / "tables").iterdir())
    write_json_immutable(audit / "preflight.json", readiness)
    return readiness


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--workspace", type=Path, required=True)
    parser.add_argument("--audit", type=Path, required=True)
    parser.add_argument("--run-id", default="m1_s46_ready_01")
    parser.add_argument("--reuse-baseline", action="store_true")
    args = parser.parse_args()
    repo = Path(__file__).resolve().parents[1]
    print(json.dumps(prepare(repo, args.workspace.resolve(), args.audit.resolve(), args.run_id, args.reuse_baseline)))
