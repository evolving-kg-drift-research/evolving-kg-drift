"""Prepare a Stage 4.6 run package from registered decisions; never self-approve or execute Stage 4.6."""
from __future__ import annotations

import argparse
import json
from pathlib import Path
import subprocess
import sys

import yaml

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "src"))
from kg_pipeline.baseline import inspect_config_approval  # noqa: E402
from kg_pipeline.hashing import sha256_file  # noqa: E402
from kg_pipeline.run import config_fingerprints, init_run, loaded_package_fingerprint  # noqa: E402
from kg_pipeline.stage_4_6 import evaluate_stage_4_6_readiness, supported_policies  # noqa: E402
from kg_pipeline.storage import write_json_immutable  # noqa: E402


def load_and_verify_policy(policy_path: Path) -> tuple[dict, str]:
    loaded = yaml.safe_load(policy_path.read_text(encoding="utf-8"))
    if loaded not in supported_policies():
        raise ValueError(
            f"Policy file {policy_path} ({loaded.get('rule_version') if isinstance(loaded, dict) else None}) "
            "does not match any supported runtime Stage 4.6 policy"
        )
    return loaded, sha256_file(policy_path)


_APPROVED_POLICY_ACTIONS = frozenset(
    {"approve_operational_filter_policy", "approve_scientific_scope_amendment"}
)


def verify_registered_policy_decision(repo_root: Path, policy_path: Path, policy: dict) -> dict:
    """Fail-closed exact-field check that policy approval is registered in decision_log.jsonl."""
    log_path = repo_root / "decisions" / "decision_log.jsonl"
    if not log_path.is_file():
        raise ValueError(f"Missing decision log: {log_path}")
    policy_sha = sha256_file(policy_path)
    rule_version = str(policy.get("rule_version") or "")
    for line in log_path.read_text(encoding="utf-8").splitlines():
        if not line.strip():
            continue
        rec = json.loads(line)
        if rec.get("action") not in _APPROVED_POLICY_ACTIONS:
            continue
        if rec.get("policy_sha256") != policy_sha:
            continue
        if rec.get("rule_version") is not None and rec.get("rule_version") != rule_version:
            continue
        status_or_scope = f"{rec.get('status', '')} {rec.get('scope', '')}".lower()
        if "unapproved" in status_or_scope or "rejected" in status_or_scope:
            continue
        return rec
    raise ValueError(
        f"No registered approval decision with exact policy_sha256={policy_sha} found in {log_path} "
        f"for {policy_path.name} (rule_version={rule_version}); refusing to self-approve"
    )


def prepare(
    root: Path,
    workspace: Path,
    audit: Path,
    run_id: str,
    *,
    parent_run_id: str,
    previous_stage_report_rel: str,
    bundle_rel: str,
    policy_relpath: str = "config/filter_policy_v4.yaml",
) -> dict:
    if (workspace / "runs" / run_id).exists():
        raise ValueError("Prepared run already exists; inspect it instead of overwriting")
    policy, policy_sha = load_and_verify_policy(root / policy_relpath)
    verify_registered_policy_decision(root, root / policy_relpath, policy)
    ws_policy_path = workspace / policy_relpath
    if ws_policy_path.exists():
        _, ws_policy_sha = load_and_verify_policy(ws_policy_path)
        if ws_policy_sha != policy_sha:
            raise ValueError("Root/workspace policy file hash mismatch")

    bundle = workspace / bundle_rel
    previous = workspace / previous_stage_report_rel
    if not bundle.is_file():
        raise ValueError(f"Missing document bundle: {bundle}")
    if not previous.is_file():
        raise ValueError(f"Missing previous stage report: {previous}")

    candidate = config_fingerprints(workspace)
    approval = inspect_config_approval(workspace, candidate, mode="inventory")
    if approval["status"] != "FROZEN":
        raise ValueError(f"Workspace inventory config baseline is not FROZEN: {approval}")

    audit.mkdir(parents=True, exist_ok=True)
    init_run(workspace, run_id, mode="inventory", parent_run_id=parent_run_id, scientific_locked=True)
    manifest = yaml.safe_load((workspace / "runs" / run_id / "run_manifest.yaml").read_text(encoding="utf-8"))
    package = workspace / ("inputs_" + run_id)
    package.mkdir(exist_ok=False)
    payloads = {
        "filter_policy": policy,
        "corpus_scope": yaml.safe_load((workspace / "config/corpus_scope.yaml").read_text(encoding="utf-8")),
        "ontology": yaml.safe_load((workspace / "config/ontology.yaml").read_text(encoding="utf-8")),
        "content_reviews": {"reviews": []},
        "modality_reviews": {"modality_reviews": []},
        "acceptance_audit": {},
    }
    refs = {}
    for name, payload in payloads.items():
        path = package / (name + ".json")
        write_json_immutable(path, payload)
        refs[name] = {"path": path.relative_to(workspace).as_posix(), "sha256": sha256_file(path)}
    refs["document_bundle"] = {"path": bundle.relative_to(workspace).as_posix(), "sha256": sha256_file(bundle)}
    git_commit = subprocess.run(["git", "rev-parse", "HEAD"], cwd=root, capture_output=True, text=True).stdout.strip()
    dirty_state = bool(subprocess.run(["git", "status", "--porcelain"], cwd=root, capture_output=True, text=True).stdout.strip())
    inputs = {
        "stage": "4.6",
        "phase": "main",
        "run_id": run_id,
        "parent_run_id": parent_run_id,
        "run_manifest_sha256": manifest["semantic_sha256"],
        "producer_code_fingerprint_sha256": loaded_package_fingerprint(),
        "git_commit": git_commit or None,
        "dirty_state": dirty_state,
        "prepare_script_sha256": sha256_file(Path(__file__).resolve()),
        "execution_decision_id": f"approve_stage_4_6_{run_id}_NOT_GRANTED",
        "previous_stage_report_ref": {"path": previous.relative_to(workspace).as_posix(), "sha256": sha256_file(previous)},
        "references": refs,
    }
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
    parser.add_argument("--run-id", required=True)
    parser.add_argument("--parent-run-id", required=True)
    parser.add_argument("--previous-stage-report", required=True)
    parser.add_argument("--bundle", default="inputs_s46/document_bundle.json")
    parser.add_argument("--policy", default="config/filter_policy_v4.yaml")
    args = parser.parse_args()
    repo = Path(__file__).resolve().parents[1]
    print(
        json.dumps(
            prepare(
                repo,
                args.workspace.resolve(),
                args.audit.resolve(),
                args.run_id,
                parent_run_id=args.parent_run_id,
                previous_stage_report_rel=args.previous_stage_report,
                bundle_rel=args.bundle,
                policy_relpath=args.policy,
            )
        )
    )
