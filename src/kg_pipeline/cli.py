"""CLI wiring for the implemented Ticket A surface only."""

from __future__ import annotations

import argparse
import json
import sys
from pathlib import Path
from typing import Any

from .gates import evaluate_gate_a, evaluate_scientific_gate, latest_gate_a_report
from .hashing import find_repo_root
from .inventory import run_inventory
from .run import get_run_dir, init_run, load_run_manifest
from .storage import read_json
from .extract import run_extraction
from .adjudicate import run_adjudication
from .snapshot_runner import run_snapshot
from .contract_authority import audit_machine_contract


def _parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(prog="kg_pipeline", description="Evidence-first Data/KG rebuild controls")
    parser.add_argument("--repo-root", type=Path, help="Repository root; defaults to the current repository")
    commands = parser.add_subparsers(dest="command", required=True)
    commands.add_parser("audit-schema", help="Compare config/schema.yaml with PyArrow and dataclasses")
    commands.add_parser("rebuild-readiness", help="Read-only M1 acceptance prerequisites and candidate contract inventory")
    stage = commands.add_parser("run-stage", help="Preflight and run exactly one activated acceptance stage")
    stage.add_argument("--run", required=True)
    from .acceptance_runner import STAGES
    stage.add_argument("--stage", required=True, choices=tuple(STAGES))
    stage.add_argument("--phase", required=True, choices=("pilot", "main"))
    stage.add_argument("--inputs", required=True, help="Workspace-relative stage input manifest")
    stage.add_argument("--inputs-sha256", required=True)
    init = commands.add_parser("init-run", help="Create a new immutable run namespace")
    init.add_argument("--run", required=True)
    init.add_argument("--mode", required=True, choices=("inventory", "extraction", "adjudication", "snapshot", "kge", "drift"))
    init.add_argument("--parent-run", default=None, help="Optional parent run ID for lineage and artifact resolution")
    init.add_argument(
        "--scientific-locked", action="store_true",
        help="Bind the run to locked scientific replay mode (requires a frozen baseline)",
    )
    inventory = commands.add_parser("inventory", help="Read raw input and write Ticket A artifacts")
    inventory.add_argument("--run", required=True)
    inventory.add_argument("--verify-inputs", action="store_true", help="Reconcile the upstream Stage 4.3 evidence before inventory")
    inventory.add_argument(
        "--tuoitre-parser-version",
        default="tuoitre_parser_v2",
        help="Versioned Tuoi Tre HTML parser (tuoitre_parser_v2 or tuoitre_parser_v3)",
    )
    verify = commands.add_parser("verify", help="Evaluate the persisted Ticket A readiness gate")
    verify.add_argument("--run", required=True)
    verify.add_argument("--gate", required=True, choices=("A",))
    scientific = commands.add_parser(
        "verify-scientific",
        help="Evaluate artifact-backed G1/G2 certification for an explicit run",
    )
    scientific.add_argument("--run", required=True)
    scientific.add_argument("--gate", required=True, choices=("G1", "G2"))
    status = commands.add_parser("status", help="Show persisted run/input/gate status")
    status.add_argument("--run", required=True)
    extract = commands.add_parser("extract", help="Run offline or local LLM extraction over extracted body variants")
    extract.add_argument("--run", required=True)
    adjudicate = commands.add_parser("adjudicate", help="Adjudicate extracted claims into FactVersions")
    adjudicate.add_argument("--run", required=True)
    snapshot = commands.add_parser("snapshot", help="Build point-in-time SnapshotEdge and support tables from FactVersions")
    snapshot.add_argument("--run", required=True)
    snapshot.add_argument("--cutoff", default=None, help="Optional ISO8601 cutoff timestamp")
    snapshot.add_argument("--snapshot-id", default=None, help="Optional snapshot ID identifier")
    return parser


def _root(argument: Path | None) -> Path:
    return argument.resolve() if argument else find_repo_root()


def _status(repo_root: Path, run_id: str) -> dict[str, Any]:
    manifest = load_run_manifest(repo_root, run_id)
    run_dir = get_run_dir(repo_root, run_id)
    input_lock_path = run_dir / "inputs" / "input_lock.json"
    gate_report = latest_gate_a_report(run_dir)
    readiness_path = run_dir / "reports" / "input_readiness_report.json"
    return {
        "run_id": run_id,
        "run_manifest_semantic_sha256": manifest.get("semantic_sha256"),
        "input_lock_status": read_json(input_lock_path).get("status") if input_lock_path.is_file() else "NOT_RUN",
        "gate_A_status": gate_report.get("status") if gate_report else "NOT_RUN",
        "gate_A_status_basis": "LAST_RECORDED_EVALUATION_NOT_LIVE_VERIFICATION",
        "ticket_A_implementation_status": read_json(readiness_path).get("implementation_status") if readiness_path.is_file() else "NOT_RUN",
        "run_dir": str(run_dir),
    }


def main(argv: list[str] | None = None) -> int:
    parser = _parser()
    args = parser.parse_args(argv)
    try:
        repo_root = _root(args.repo_root)
        if args.command == "rebuild-readiness":
            from .acceptance_runner import readiness
            payload = readiness(repo_root)
            exit_code = 0 if payload["status"] == "PASS" else 2
        elif args.command == "run-stage":
            from .acceptance_runner import run_one_stage
            payload = run_one_stage(repo_root, args.run, args.stage, args.phase,
                                    {"path": args.inputs, "sha256": args.inputs_sha256})
            exit_code = 0 if payload["status"] == "PASS" else 2
        elif args.command == "audit-schema":
            payload = audit_machine_contract(repo_root)
            exit_code = 0 if payload["status"] == "PASS" else 2
        elif args.command == "init-run":
            payload = init_run(
                repo_root, args.run, mode=args.mode, parent_run_id=args.parent_run,
                scientific_locked=args.scientific_locked,
            )
            exit_code = 0
        elif args.command == "inventory":
            payload = run_inventory(
                repo_root,
                args.run,
                verify_inputs=args.verify_inputs,
                tuoitre_parser_version=args.tuoitre_parser_version,
            )
            exit_code = 0
        elif args.command == "verify":
            payload = evaluate_gate_a(repo_root, args.run)
            exit_code = 0 if payload["status"] == "PASS" else 2
        elif args.command == "verify-scientific":
            payload = evaluate_scientific_gate(repo_root, args.run, args.gate)
            exit_code = 0 if payload["status"] == "PASS" else 2
        elif args.command == "status":
            payload = _status(repo_root, args.run)
            exit_code = 0
        elif args.command == "extract":
            payload = run_extraction(repo_root, args.run)
            exit_code = 0
        elif args.command == "adjudicate":
            payload = run_adjudication(repo_root, args.run)
            exit_code = 0
        elif args.command == "snapshot":
            payload = run_snapshot(repo_root, args.run, cutoff_iso=args.cutoff, snapshot_id=args.snapshot_id)
            exit_code = 0
        else:  # argparse makes this unreachable, but keeps the entrypoint total.
            raise ValueError(f"Unsupported command: {args.command}")
    except Exception as exc:  # noqa: BLE001 - CLI must return a nonzero code for any persisted-artifact failure.
        print(f"kg_pipeline: {type(exc).__name__}: {exc}", file=sys.stderr)
        return 2
    # ASCII escaping keeps CLI reports usable in Windows consoles configured with a legacy code page.
    print(json.dumps(payload, ensure_ascii=True, indent=2, sort_keys=True))
    return exit_code
