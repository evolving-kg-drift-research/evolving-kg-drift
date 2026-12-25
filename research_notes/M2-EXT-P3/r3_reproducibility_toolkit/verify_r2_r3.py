"""R2-R3 independent integrity verifier and bitwise numerical comparator.

Verification-only mode: does NOT generate reports or figures. Strictly read-only on source runs.
Outputs structured JSON + CSV with statuses: PASS, FAIL, INCOMPLETE, NOT_VERIFIED.
"""

from __future__ import annotations

import argparse
import collections
import glob
import json
import math
import sys
from dataclasses import dataclass, field
from pathlib import Path
from typing import Any

import numpy as np

HERE = Path(__file__).resolve().parent
if str(HERE) not in sys.path:
    sys.path.insert(0, str(HERE))

import toolkit_common as tc  # noqa: E402

STATUS_PASS = "PASS"
STATUS_FAIL = "FAIL"
STATUS_INCOMPLETE = "INCOMPLETE"
STATUS_NOT_VERIFIED = "NOT_VERIFIED"


@dataclass
class CheckResult:
    check_id: str
    category: str
    scope: str
    status: str
    required: bool
    summary: str
    details: dict[str, Any] = field(default_factory=dict)

    def to_dict(self) -> dict[str, Any]:
        return {
            "check_id": self.check_id,
            "category": self.category,
            "scope": self.scope,
            "status": self.status,
            "required": self.required,
            "summary": self.summary,
            "details": self.details,
        }


def _reject_nan_constant(tok: str) -> Any:
    raise ValueError(f"Non-finite JSON constant: {tok}")


def parse_metrics_jsonl(
    metrics_path: Path,
    *,
    expected_epochs: int,
    expected_batches: int,
    expected_model_ids: set[str],
    specs_by_id: dict[str, dict[str, Any]],
) -> dict[str, Any]:
    """Segment metrics.jsonl by epoch==1 rather than dividing line counts.

    Distinguishes completed attempts (len == expected_epochs) from interrupted/resume attempts.
    Never relies on the `resumed` flag to infer duplicates.
    """
    result: dict[str, Any] = {
        "exists": metrics_path.is_file(),
        "total_lines": 0,
        "malformed_lines": [],
        "truncated_final_newline": False,
        "attempts_total": 0,
        "completed_attempts": [],
        "interrupted_attempts": [],
        "duplicate_completed_keys": [],
        "unknown_model_ids": [],
        "non_finite_rows": [],
        "epoch_sequence_errors": [],
        "batch_key_mismatches": [],
        "workers_seen": [],
        "max_host_probe_respawns": 0,
        "min_ram_free_gb": None,
        "completed_rows_count": 0,
        "interrupted_rows_count": 0,
        "completed_loss_by_model": {},
        "completed_attempt_meta_by_model": {},
        "status": STATUS_NOT_VERIFIED,
    }
    if not metrics_path.is_file():
        result["status"] = STATUS_FAIL
        return result

    raw_bytes = metrics_path.read_bytes()
    if not raw_bytes:
        result["status"] = STATUS_INCOMPLETE
        return result
    if not raw_bytes.endswith(b"\n"):
        result["truncated_final_newline"] = True

    raw_lines = raw_bytes.splitlines()
    result["total_lines"] = len(raw_lines)

    attempts: list[dict[str, Any]] = []
    open_attempts_by_key: dict[tuple[Any, ...], dict[str, Any]] = {}
    workers_seen: set[int] = set()
    ram_values: list[float] = []
    max_respawns = 0
    unknown_ids: set[str] = set()

    for line_no, raw in enumerate(raw_lines, start=1):
        try:
            row = json.loads(raw.decode("utf-8"), parse_constant=_reject_nan_constant)
        except Exception as exc:
            result["malformed_lines"].append({"line": line_no, "error": str(exc)})
            continue
        if not isinstance(row, dict):
            result["malformed_lines"].append({"line": line_no, "error": "row_not_dict"})
            continue
        if not any(fields <= row.keys() for fields in (tc.METRIC_FIELDS, tc.LEGACY_METRIC_FIELDS)):
            missing_new = sorted(tc.METRIC_FIELDS - set(row.keys()))
            result["malformed_lines"].append(
                {"line": line_no, "error": f"missing_fields:{missing_new}"}
            )
            continue

        epoch = row.get("epoch")
        block = row.get("block")
        pair_idx = row.get("pair_idx", -1)
        dataset = row.get("dataset")
        losses = row.get("losses")
        epochs_total = row.get("epochs_total")

        if (
            not tc.is_real_int(epoch)
            or not tc.is_real_int(block)
            or not tc.is_real_int(pair_idx)
            or not tc.is_real_int(epochs_total)
            or epochs_total != expected_epochs
            or not isinstance(losses, dict)
            or not losses
        ):
            result["malformed_lines"].append({"line": line_no, "error": "invalid_row_types_or_epochs_total"})
            continue

        # Validate finiteness across numeric fields
        finite_ok = True
        for num_key in (
            "loss_min",
            "loss_mean",
            "loss_max",
            "epoch_s",
            "cuda_s_cum",
            "host_wait_s_cum",
            "ram_check_s_cum",
            "max_launch_s",
            "ram_free_gb",
            "disk_free_gb",
            "peak_alloc_mb",
            "peak_res_mb",
        ):
            val = row.get(num_key)
            if type(val) not in (int, float) or not math.isfinite(float(val)):
                finite_ok = False
                break
        if finite_ok:
            for mid, lval in losses.items():
                if type(lval) not in (int, float) or not math.isfinite(float(lval)):
                    finite_ok = False
                    break
        if not finite_ok:
            result["non_finite_rows"].append({"line": line_no, "block": block, "pair_idx": pair_idx, "dataset": dataset, "epoch": epoch})

        for mid in losses:
            if mid not in expected_model_ids:
                unknown_ids.add(str(mid))
            else:
                sp = specs_by_id[mid]
                if sp["dataset"] != dataset or sp["block_id"] != block or (pair_idx != -1 and sp["pair_idx"] != pair_idx):
                    result["batch_key_mismatches"].append(
                        {"line": line_no, "model_id": mid, "row_key": [dataset, block, pair_idx]}
                    )

        if tc.is_real_int(row.get("workers")):
            workers_seen.add(int(row["workers"]))
        if type(row.get("ram_free_gb")) in (int, float) and math.isfinite(float(row["ram_free_gb"])):
            ram_values.append(float(row["ram_free_gb"]))
        respawns = row.get("host_probe_respawns", 0)
        if tc.is_real_int(respawns):
            max_respawns = max(max_respawns, int(respawns))

        attempt_key = (dataset, block, pair_idx, tuple(sorted(losses.keys())))
        if epoch == 1:
            att = {
                "attempt_idx": len(attempts),
                "dataset": dataset,
                "block": block,
                "pair_idx": pair_idx,
                "model_ids": sorted(losses.keys()),
                "start_line": line_no,
                "end_line": line_no,
                "rows": [row],
                "resumed_flags": {bool(row.get("resumed", False))},
                "workers": {int(row["workers"])} if tc.is_real_int(row.get("workers")) else set(),
                "sequence_ok": True,
            }
            attempts.append(att)
            open_attempts_by_key[attempt_key] = att
        else:
            att = open_attempts_by_key.get(attempt_key)
            if att is None:
                result["epoch_sequence_errors"].append(
                    {"line": line_no, "reason": "orphan_non_epoch1_row", "key": [dataset, block, pair_idx, epoch]}
                )
                continue
            expected_next = len(att["rows"]) + 1
            if epoch != expected_next:
                att["sequence_ok"] = False
                result["epoch_sequence_errors"].append(
                    {
                        "line": line_no,
                        "reason": f"expected_epoch_{expected_next}_got_{epoch}",
                        "key": [dataset, block, pair_idx, epoch],
                    }
                )
            att["rows"].append(row)
            att["end_line"] = line_no
            att["resumed_flags"].add(bool(row.get("resumed", False)))
            if tc.is_real_int(row.get("workers")):
                att["workers"].add(int(row["workers"]))

    result["attempts_total"] = len(attempts)
    result["unknown_model_ids"] = sorted(unknown_ids)
    result["workers_seen"] = sorted(workers_seen)
    result["max_host_probe_respawns"] = max_respawns
    result["min_ram_free_gb"] = min(ram_values) if ram_values else None

    completed_by_model: dict[str, list[float]] = {}
    completed_meta_by_model: dict[str, dict[str, Any]] = {}
    seen_completed_model_ids: set[str] = set()
    dup_models: set[str] = set()

    for att in attempts:
        nrows = len(att["rows"])
        ram_list = [float(r["ram_free_gb"]) for r in att["rows"] if type(r.get("ram_free_gb")) in (int, float) and math.isfinite(float(r["ram_free_gb"]))]
        summary = {
            "attempt_idx": att["attempt_idx"],
            "dataset": att["dataset"],
            "block": att["block"],
            "pair_idx": att["pair_idx"],
            "n_models": len(att["model_ids"]),
            "model_ids": att["model_ids"],
            "n_epochs_logged": nrows,
            "start_line": att["start_line"],
            "end_line": att["end_line"],
            "workers": sorted(att["workers"]),
            "resumed_flags": sorted(att["resumed_flags"]),
            "sequence_ok": att["sequence_ok"],
            "min_ram_free_gb": min(ram_list) if ram_list else None,
            "mean_epoch_s": float(np.mean([float(r["epoch_s"]) for r in att["rows"] if type(r.get("epoch_s")) in (int, float) and math.isfinite(float(r["epoch_s"]))])) if att["rows"] else None,
        }
        if nrows == expected_epochs and att["sequence_ok"]:
            result["completed_attempts"].append(summary)
            result["completed_rows_count"] += nrows
            for mid in att["model_ids"]:
                if mid in seen_completed_model_ids:
                    dup_models.add(mid)
                seen_completed_model_ids.add(mid)
                completed_by_model[mid] = [float(r["losses"][mid]) for r in att["rows"]]
                completed_meta_by_model[mid] = {
                    "attempt_idx": att["attempt_idx"],
                    "workers": sorted(att["workers"]),
                    "start_utc": att["rows"][0].get("utc"),
                    "end_utc": att["rows"][-1].get("utc"),
                    "epoch_s_mean": summary["mean_epoch_s"],
                    "cuda_s_cum": float(att["rows"][-1]["cuda_s_cum"]),
                    "host_wait_s_cum": float(att["rows"][-1]["host_wait_s_cum"]),
                    "max_launch_s": float(att["rows"][-1]["max_launch_s"]),
                }
        else:
            result["interrupted_attempts"].append(summary)
            result["interrupted_rows_count"] += nrows

    result["duplicate_completed_keys"] = sorted(dup_models)
    result["completed_loss_by_model"] = completed_by_model
    result["completed_attempt_meta_by_model"] = completed_meta_by_model

    # Compute status without ever dividing total_lines
    has_fatal = bool(
        result["malformed_lines"]
        or result["truncated_final_newline"]
        or result["non_finite_rows"]
        or result["unknown_model_ids"]
        or result["batch_key_mismatches"]
        or result["epoch_sequence_errors"]
        or result["duplicate_completed_keys"]
    )
    if has_fatal:
        result["status"] = STATUS_FAIL
    elif set(completed_by_model.keys()) == expected_model_ids and len(result["completed_attempts"]) >= expected_batches:
        result["status"] = STATUS_PASS
    else:
        result["status"] = STATUS_INCOMPLETE
    return result


def verify_single_run(
    run_label: str,
    run_dir: Path,
    *,
    expected_pins: dict[str, Any],
    worktree_dir: Path | None = None,
    launcher_logs_glob: str | None = None,
) -> dict[str, Any]:
    """Verify completeness, provenance, hashes, native parity, leakage guards, and metrics of one run."""
    tc.check_forbidden_input_path(run_dir)
    expected_epochs = int(expected_pins.get("expected_epochs", tc.EXPECTED_EPOCHS))
    expected_total = int(expected_pins.get("expected_total_models", tc.EXPECTED_TOTAL_MODELS))
    expected_git = expected_pins.get("git_commit", tc.EXPECTED_GIT_COMMIT)
    expected_manifest = expected_pins.get("manifest_sha256", tc.EXPECTED_MANIFEST_SHA256)
    expected_plan = expected_pins.get("plan_sha256", tc.EXPECTED_PLAN_SHA256)
    expected_protocol = expected_pins.get("protocol_sha256", tc.EXPECTED_PROTOCOL_SHA256)
    expected_roles_sha = expected_pins.get("roles_sha256", tc.EXPECTED_ROLES_SHA256)
    expected_run_pin = expected_pins.get("run_pin", tc.EXPECTED_RUN_PIN)

    specs = tc.build_expected_specs_minimal(epochs=expected_epochs)
    specs_by_id = {s["model_id"]: s for s in specs}
    expected_ids = set(specs_by_id.keys())
    if expected_total != len(specs):
        # For small synthetic fixture runs where caller overrides expected_total_models
        pass

    checks: list[CheckResult] = []
    model_records: dict[str, dict[str, Any]] = {}

    if not run_dir.exists() or not run_dir.is_dir():
        checks.append(
            CheckResult(
                f"{run_label}.dir_exists",
                "completeness",
                run_label,
                STATUS_INCOMPLETE,
                True,
                f"Run directory does not exist yet: {run_dir}",
            )
        )
        return {
            "label": run_label,
            "run_dir": str(run_dir),
            "exists": False,
            "overall_status": STATUS_INCOMPLETE,
            "checks": [c.to_dict() for c in checks],
            "models": {},
            "registration": None,
            "report": None,
            "native": None,
            "metrics": None,
        }

    # 1. Optional worktree plan & protocol hash verification
    if worktree_dir is not None and worktree_dir.is_dir():
        try:
            manifest_path = worktree_dir / "research_notes/M2-EXT-P3/phase0_r3/manifest.json"
            protocol_path = worktree_dir / "research_notes/M2-EXT-P3/phase0_r3/protocol.md"
            roles_path = worktree_dir / "outputs/m2_ext_audit/20261222_1a4fb912/roles.json"
            wt_issues = []
            if not manifest_path.is_file():
                wt_issues.append("missing_phase0_r3_manifest")
            elif tc.sha256_file(manifest_path) != expected_manifest:
                wt_issues.append("phase0_r3_manifest_sha_mismatch")
            if not protocol_path.is_file():
                wt_issues.append("missing_phase0_r3_protocol")
            elif tc.sha256_file(protocol_path) != expected_protocol:
                wt_issues.append("phase0_r3_protocol_sha_mismatch")
            if not roles_path.is_file():
                wt_issues.append("missing_roles_json")
            elif tc.sha256_file(roles_path) != expected_roles_sha:
                wt_issues.append("roles_json_sha_mismatch")
            checks.append(
                CheckResult(
                    f"{run_label}.worktree_pins",
                    "provenance",
                    run_label,
                    STATUS_FAIL if wt_issues else STATUS_PASS,
                    True,
                    "Worktree manifest/protocol/roles SHA verified" if not wt_issues else f"Worktree pin issues: {wt_issues}",
                    {"issues": wt_issues},
                )
            )
        except Exception as exc:
            checks.append(
                CheckResult(
                    f"{run_label}.worktree_pins",
                    "provenance",
                    run_label,
                    STATUS_NOT_VERIFIED,
                    True,
                    f"Unable to verify worktree pins: {exc}",
                )
            )
    else:
        checks.append(
            CheckResult(
                f"{run_label}.worktree_pins",
                "provenance",
                run_label,
                STATUS_NOT_VERIFIED,
                False,
                "Worktree directory not supplied or unavailable; external manifest/protocol file hashes not re-hashed.",
            )
        )

    # 2. Registration check
    reg_path = run_dir / "registration.json"
    reg: dict[str, Any] | None = None
    if not reg_path.is_file():
        checks.append(
            CheckResult(
                f"{run_label}.registration",
                "provenance",
                run_label,
                STATUS_FAIL,
                True,
                "Missing registration.json",
            )
        )
    else:
        try:
            reg = tc.read_strict_json(reg_path)
            if not isinstance(reg, dict):
                raise ValueError("registration.json is not a dict")
            issues = []
            required_reg_keys = (
                "mode",
                "epochs",
                "manifest_sha256",
                "plan_sha256",
                "code_hashes",
                "execution_backend",
                "parity_verified",
                "native_sha256",
                "git_commit",
                "run_pin",
                "blocks",
                "models_total",
                "roles",
            )
            missing_reg = [k for k in required_reg_keys if k not in reg]
            if missing_reg:
                checks.append(
                    CheckResult(
                        f"{run_label}.registration",
                        "provenance",
                        run_label,
                        STATUS_NOT_VERIFIED,
                        True,
                        f"Missing required registration fields: {missing_reg}",
                        {"missing_fields": missing_reg},
                    )
                )
            else:
                if reg["mode"] != "full":
                    issues.append(f"mode={reg['mode']!r}")
                if reg["epochs"] != expected_epochs:
                    issues.append(f"epochs={reg['epochs']!r}")
                if reg["manifest_sha256"] != expected_manifest:
                    issues.append("manifest_sha256_mismatch")
                if reg["plan_sha256"] != expected_plan:
                    issues.append("plan_sha256_mismatch")
                if reg["git_commit"] != expected_git:
                    issues.append("git_commit_mismatch")
                if reg["execution_backend"] != tc.EXPECTED_BACKEND:
                    issues.append(f"backend={reg['execution_backend']!r}")
                if reg["parity_verified"] is not True:
                    issues.append("parity_verified_not_true")
                if reg["run_pin"] != expected_run_pin:
                    issues.append("run_pin_mismatch")
                if reg["blocks"] != list(tc.EXPECTED_BLOCKS):
                    issues.append(f"blocks={reg['blocks']!r}")
                if reg["models_total"] != expected_total:
                    issues.append(f"models_total={reg['models_total']!r}")
                roles = reg["roles"]
                if not isinstance(roles, dict):
                    issues.append("roles_not_dict")
                else:
                    if roles.get("roles_sha256") != expected_roles_sha:
                        issues.append("roles_sha256_mismatch")
                    if roles.get("outcome_arrays_read") is not False:
                        issues.append("outcome_arrays_read_not_false")
                    if roles.get("labels") != ["fit", "cal", "eval"]:
                        issues.append(f"roles_labels={roles.get('labels')!r}")
                    counts = roles.get("counts", {})
                    for ds_name, expected_cnt in tc.EXPECTED_ROLE_COUNTS.items():
                        if counts.get(ds_name) != expected_cnt:
                            issues.append(f"role_counts_{ds_name}_mismatch")
                if not isinstance(reg["code_hashes"], dict) or not reg["code_hashes"]:
                    issues.append("code_hashes_missing_or_empty")
                checks.append(
                    CheckResult(
                        f"{run_label}.registration",
                        "provenance",
                        run_label,
                        STATUS_FAIL if issues else STATUS_PASS,
                        True,
                        "Registration matches all locked pins and leakage guards" if not issues else f"Registration issues: {issues}",
                        {
                            "issues": issues,
                            "registration_file_sha256": tc.sha256_file(reg_path),
                            "run_pin": reg.get("run_pin"),
                            "git_commit": reg.get("git_commit"),
                        },
                    )
                )
        except Exception as exc:
            checks.append(
                CheckResult(
                    f"{run_label}.registration",
                    "provenance",
                    run_label,
                    STATUS_FAIL,
                    True,
                    f"Corrupt registration.json: {exc}",
                )
            )

    # 3. Code hashes vs worktree (if provided)
    if reg is not None and isinstance(reg.get("code_hashes"), dict) and worktree_dir is not None and worktree_dir.is_dir():
        drifted = []
        missing_src = []
        for rel, expected_h in reg["code_hashes"].items():
            fp = worktree_dir / rel
            if not fp.is_file():
                missing_src.append(rel)
            elif tc.sha256_file(fp) != expected_h:
                drifted.append(rel)
        st = STATUS_FAIL if drifted else (STATUS_NOT_VERIFIED if missing_src else STATUS_PASS)
        checks.append(
            CheckResult(
                f"{run_label}.code_hashes_vs_worktree",
                "provenance",
                run_label,
                st,
                True,
                f"Checked {len(reg['code_hashes'])} pinned source files against worktree",
                {"drifted": drifted, "missing": missing_src},
            )
        )
    else:
        checks.append(
            CheckResult(
                f"{run_label}.code_hashes_vs_worktree",
                "provenance",
                run_label,
                STATUS_NOT_VERIFIED,
                False,
                "Worktree unavailable or registration missing code_hashes; source files not re-hashed on disk.",
            )
        )

    # 4. git_preflight.json
    gp_path = run_dir / "git_preflight.json"
    if not gp_path.is_file():
        checks.append(
            CheckResult(
                f"{run_label}.git_preflight",
                "provenance",
                run_label,
                STATUS_NOT_VERIFIED,
                True,
                "Missing git_preflight.json",
            )
        )
    else:
        try:
            gp = tc.read_strict_json(gp_path)
            gp_issues = []
            if gp.get("git_commit") != expected_git:
                gp_issues.append("git_commit_mismatch")
            if gp.get("dirty_state") is not False:
                gp_issues.append("dirty_state_true")
            if gp.get("status") != []:
                gp_issues.append("non_empty_git_status")
            checks.append(
                CheckResult(
                    f"{run_label}.git_preflight",
                    "provenance",
                    run_label,
                    STATUS_FAIL if gp_issues else STATUS_PASS,
                    True,
                    "Clean git preflight at pinned commit" if not gp_issues else f"git_preflight issues: {gp_issues}",
                    {"issues": gp_issues},
                )
            )
        except Exception as exc:
            checks.append(
                CheckResult(
                    f"{run_label}.git_preflight",
                    "provenance",
                    run_label,
                    STATUS_FAIL,
                    True,
                    f"Corrupt git_preflight.json: {exc}",
                )
            )

    # 5. Native parity proof (native.json)
    nat_path = run_dir / "native.json"
    native: dict[str, Any] | None = None
    if not nat_path.is_file():
        checks.append(
            CheckResult(
                f"{run_label}.native_parity",
                "parity",
                run_label,
                STATUS_FAIL,
                True,
                "Missing native.json parity evidence",
            )
        )
    else:
        try:
            native = tc.read_strict_json(nat_path)
            nat_sha = tc.sha256_file(nat_path)
            nat_issues = []
            if reg is not None and nat_sha != reg.get("native_sha256"):
                nat_issues.append("native_sha256_mismatch_vs_registration")
            if native.get("status") != "PASS":
                nat_issues.append(f"status={native.get('status')!r}")
            if native.get("seeds") != list(tc.EXPECTED_SEEDS):
                nat_issues.append(f"seeds={native.get('seeds')!r}")
            diffs = native.get("max_abs_diff")
            if not isinstance(diffs, list) or len(diffs) != 3:
                nat_issues.append("max_abs_diff_len_not_3")
            else:
                for idx, row in enumerate(diffs):
                    if not isinstance(row, dict) or set(row.keys()) != {"E", "R", "loss_history", "final_loss"}:
                        nat_issues.append(f"seed_idx_{idx}_bad_keys")
                    elif any(type(v) not in (int, float) or v != 0.0 for v in row.values()):
                        nat_issues.append(f"seed_idx_{idx}_nonzero_diff")
            checks.append(
                CheckResult(
                    f"{run_label}.native_parity",
                    "parity",
                    run_label,
                    STATUS_FAIL if nat_issues else STATUS_PASS,
                    True,
                    "Native 3-seed parity PASS (all 12 diffs == 0.0)" if not nat_issues else f"Native parity issues: {nat_issues}",
                    {"issues": nat_issues, "native_sha256": nat_sha},
                )
            )
        except Exception as exc:
            checks.append(
                CheckResult(
                    f"{run_label}.native_parity",
                    "parity",
                    run_label,
                    STATUS_FAIL,
                    True,
                    f"Corrupt native.json: {exc}",
                )
            )

    # 6. report.json
    rep_path = run_dir / "report.json"
    report: dict[str, Any] | None = None
    if not rep_path.is_file():
        checks.append(
            CheckResult(
                f"{run_label}.report",
                "completeness",
                run_label,
                STATUS_INCOMPLETE,
                True,
                "Missing report.json (run may still be in progress or interrupted)",
            )
        )
    else:
        try:
            report = tc.read_strict_json(rep_path)
            rep_status = report.get("status")
            rep_issues = []
            if report.get("plan_sha256") != expected_plan:
                rep_issues.append("plan_sha256_mismatch")
            if reg is not None and report.get("run_pin") != reg.get("run_pin"):
                rep_issues.append("run_pin_mismatch")
            if report.get("epochs") != expected_epochs:
                rep_issues.append(f"epochs={report.get('epochs')!r}")
            if report.get("mode") != "full":
                rep_issues.append(f"mode={report.get('mode')!r}")
            if report.get("parity_verified") is not True:
                rep_issues.append("parity_verified_not_true")
            if rep_issues:
                st = STATUS_FAIL
            elif rep_status == "FULL_COMPLETED" and report.get("completed_models") == expected_total and report.get("planned_models") == expected_total and report.get("completed_blocks") == list(tc.EXPECTED_BLOCKS) and report.get("remaining_blocks") == []:
                st = STATUS_PASS
            elif rep_status in ("FULL_PARTIAL", "RUNNING") or (tc.is_real_int(report.get("completed_models")) and report["completed_models"] < expected_total):
                st = STATUS_INCOMPLETE
            else:
                st = STATUS_FAIL
                rep_issues.append(f"unexpected_status:{rep_status}")
            checks.append(
                CheckResult(
                    f"{run_label}.report",
                    "completeness",
                    run_label,
                    st,
                    True,
                    f"report.json status={rep_status}, completed={report.get('completed_models')}/{report.get('planned_models')}",
                    {"issues": rep_issues, "status": rep_status, "completed_blocks": report.get("completed_blocks"), "remaining_blocks": report.get("remaining_blocks")},
                )
            )
        except Exception as exc:
            checks.append(
                CheckResult(
                    f"{run_label}.report",
                    "completeness",
                    run_label,
                    STATUS_FAIL,
                    True,
                    f"Corrupt report.json: {exc}",
                )
            )

    # 7. commit_block_0..3.json
    commit_receipt_bindings: dict[str, str] = {}
    commit_missing_blocks = []
    commit_bad_blocks = []
    for b in tc.EXPECTED_BLOCKS:
        cp = run_dir / f"commit_block_{b}.json"
        if not cp.is_file():
            commit_missing_blocks.append(b)
            continue
        try:
            cdoc = tc.read_strict_json(cp)
            exp_block_ids = sorted(s["model_id"] for s in specs if s["block_id"] == b)
            if (
                cdoc.get("status") != "COMPLETED"
                or cdoc.get("block") != b
                or sorted(cdoc.get("model_ids", [])) != exp_block_ids
                or not isinstance(cdoc.get("receipt_sha256"), dict)
            ):
                commit_bad_blocks.append({"block": b, "reason": "commit_schema_or_model_ids_mismatch"})
            else:
                for mid, body_sha in cdoc["receipt_sha256"].items():
                    if mid in commit_receipt_bindings:
                        commit_bad_blocks.append({"block": b, "reason": f"duplicate_model_in_commits:{mid}"})
                    commit_receipt_bindings[mid] = body_sha
        except Exception as exc:
            commit_bad_blocks.append({"block": b, "reason": str(exc)})
    if commit_bad_blocks:
        c_st = STATUS_FAIL
    elif commit_missing_blocks:
        c_st = STATUS_INCOMPLETE
    else:
        c_st = STATUS_PASS
    checks.append(
        CheckResult(
            f"{run_label}.commit_blocks",
            "completeness",
            run_label,
            c_st,
            True,
            f"commit_block files: {4 - len(commit_missing_blocks)}/4 present, {len(commit_bad_blocks)} invalid",
            {"missing_blocks": commit_missing_blocks, "bad_blocks": commit_bad_blocks},
        )
    )

    # 8. batch_b*_p*_*.json schedules & model bindings
    batch_schedules_by_model: dict[str, str] = {}
    batch_missing = []
    batch_bad = []
    for b in tc.EXPECTED_BLOCKS:
        for p in range(3):
            for ds in tc.EXPECTED_DATASETS:
                bp = run_dir / f"batch_b{b}_p{p}_{ds}.json"
                if not bp.is_file():
                    batch_missing.append(bp.name)
                    continue
                try:
                    bdoc = tc.read_strict_json(bp)
                    mids = bdoc.get("model_ids", [])
                    stats = bdoc.get("stats", {})
                    scheds = stats.get("schedules", [])
                    if not isinstance(mids, list) or not isinstance(scheds, list) or len(mids) != len(scheds):
                        batch_bad.append({"batch": bp.name, "reason": "model_ids_vs_schedules_len_mismatch"})
                        continue
                    if not tc.valid_launch_time(stats.get("max_launch_s")):
                        batch_bad.append({"batch": bp.name, "reason": f"unsafe_max_launch_s:{stats.get('max_launch_s')!r}"})
                    for mid, sch in zip(mids, scheds):
                        if mid in batch_schedules_by_model:
                            batch_bad.append({"batch": bp.name, "reason": f"duplicate_model_in_batches:{mid}"})
                        if not tc.is_valid_sha256(sch):
                            batch_bad.append({"batch": bp.name, "reason": f"invalid_schedule_sha:{mid}"})
                        batch_schedules_by_model[mid] = sch
                except Exception as exc:
                    batch_bad.append({"batch": bp.name, "reason": str(exc)})
    if batch_bad:
        b_st = STATUS_FAIL
    elif batch_missing:
        b_st = STATUS_INCOMPLETE
    else:
        b_st = STATUS_PASS
    checks.append(
        CheckResult(
            f"{run_label}.batch_manifests",
            "integrity",
            run_label,
            b_st,
            True,
            f"batch_*.json: {tc.EXPECTED_BATCHES - len(batch_missing)}/{tc.EXPECTED_BATCHES} present, {len(batch_bad)} invalid",
            {"missing_batches": batch_missing, "bad_batches": batch_bad},
        )
    )

    # 9. models/ inventory (detect missing, extra, orphan, duplicate, WN18RR_1170)
    models_dir = run_dir / "models"
    if not models_dir.is_dir():
        checks.append(
            CheckResult(
                f"{run_label}.models_inventory",
                "completeness",
                run_label,
                STATUS_INCOMPLETE if not report else STATUS_FAIL,
                True,
                "Missing models/ directory",
            )
        )
        return {
            "label": run_label,
            "run_dir": str(run_dir),
            "exists": True,
            "overall_status": tc.aggregate_status([c.status for c in checks if c.required]),
            "checks": [c.to_dict() for c in checks],
            "models": {},
            "registration": reg,
            "report": report,
            "native": native,
            "metrics": None,
        }

    npz_files = sorted(models_dir.glob("*.npz"))
    rec_files = sorted(models_dir.glob("*.receipt.json"))
    npz_ids = [p.name[:-4] for p in npz_files]
    rec_ids = [p.name[:-13] for p in rec_files]
    other_files = sorted(
        p.name for p in models_dir.iterdir()
        if not p.name.endswith(".npz") and not p.name.endswith(".receipt.json")
    )

    npz_set, rec_set = set(npz_ids), set(rec_ids)
    missing_npz = sorted(expected_ids - npz_set)
    missing_rec = sorted(expected_ids - rec_set)
    extra_npz = sorted(npz_set - expected_ids)
    extra_rec = sorted(rec_set - expected_ids)
    orphan_npz = sorted(npz_set - rec_set)
    orphan_rec = sorted(rec_set - npz_set)
    wn1170_found = sorted(x for x in (npz_set | rec_set) if "1170" in x)

    # Also catch duplicate model_id strings declared inside receipt JSONs
    receipt_declared_ids: list[str] = []
    invalid_models: list[dict[str, Any]] = []
    missing_required_fields: list[dict[str, Any]] = []

    expected_code_hashes = reg.get("code_hashes") if reg else None
    run_pin_for_binding = reg.get("run_pin") if reg else expected_run_pin

    for mid in sorted(expected_ids):
        spec = specs_by_id[mid]
        ckpt_path = models_dir / f"{mid}.npz"
        rec_path = models_dir / f"{mid}.receipt.json"
        if not ckpt_path.is_file() or not rec_path.is_file():
            continue
        m_issues: list[str] = []
        m_not_verified: list[str] = []
        rec_data: dict[str, Any] | None = None
        npz_arrays: dict[str, np.ndarray] | None = None
        try:
            rec_data = tc.read_strict_json(rec_path)
            if not isinstance(rec_data, dict):
                raise ValueError("receipt_not_dict")
        except Exception as exc:
            invalid_models.append({"model_id": mid, "reason": f"corrupt_receipt:{exc}"})
            continue

        declared_id = rec_data.get("model_id")
        receipt_declared_ids.append(str(declared_id))
        if declared_id != mid:
            m_issues.append(f"model_id_mismatch:{declared_id!r}!={mid!r}")

        # Verify receipt body hash
        body = {k: v for k, v in rec_data.items() if k != "receipt_body_sha256"}
        if "receipt_body_sha256" not in rec_data:
            m_not_verified.append("missing_receipt_body_sha256")
        elif rec_data.get("receipt_body_sha256") != tc.sha256_json(body):
            m_issues.append("receipt_body_hash_mismatch")

        # Required receipt fields check
        req_rec_fields = (
            "schema_version",
            "binding_sha256",
            "spec",
            "checkpoint_sha256",
            "checkpoint_size_bytes",
            "payload_sha256",
            "schedule_sha256",
            "execution_backend",
            "parity_verified",
            "gpu_parity_claimed",
            "manifest_sha256",
            "specs_sha256",
            "git_commit",
            "created_at_utc",
            "code_hashes",
            "max_launch_s",
            "kernel_max_seconds",
            "final_loss",
            "entity_ids",
        )
        for rf in req_rec_fields:
            if rf not in rec_data:
                m_not_verified.append(f"missing_receipt_field:{rf}")

        if rec_data.get("schema_version") != tc.EXPECTED_SCHEMA_VERSION:
            m_issues.append(f"bad_schema:{rec_data.get('schema_version')!r}")
        expected_binding = tc.sha256_json([run_pin_for_binding, spec])
        if "binding_sha256" in rec_data and rec_data.get("binding_sha256") != expected_binding:
            m_issues.append("binding_sha256_mismatch")
        if "spec" in rec_data and tc.canonical_json(rec_data.get("spec")) != tc.canonical_json(spec):
            m_issues.append("spec_mismatch")
        if expected_code_hashes is not None and "code_hashes" in rec_data and rec_data.get("code_hashes") != expected_code_hashes:
            m_issues.append("code_hashes_mismatch")
        if rec_data.get("execution_backend") != tc.EXPECTED_BACKEND:
            m_issues.append(f"backend:{rec_data.get('execution_backend')!r}")
        if rec_data.get("manifest_sha256") != expected_manifest:
            m_issues.append("manifest_sha_mismatch")
        if rec_data.get("specs_sha256") != expected_plan:
            m_issues.append("specs_sha_mismatch")
        if rec_data.get("git_commit") != expected_git:
            m_issues.append("git_commit_mismatch")
        if "created_at_utc" in rec_data and not tc.is_valid_utc_iso(rec_data.get("created_at_utc")):
            m_issues.append("invalid_created_at_utc")
        if rec_data.get("parity_verified") is not True or rec_data.get("gpu_parity_claimed") is not True:
            m_issues.append("parity_unverified")
        if "schedule_sha256" in rec_data and not tc.is_valid_sha256(rec_data.get("schedule_sha256")):
            m_issues.append("invalid_schedule_sha256")
        if "max_launch_s" in rec_data and "kernel_max_seconds" in rec_data:
            if not tc.valid_launch_time(rec_data.get("max_launch_s")) or rec_data.get("max_launch_s") != rec_data.get("kernel_max_seconds"):
                m_issues.append("unsafe_or_mismatched_launch_time")
        if mid in commit_receipt_bindings and rec_data.get("receipt_body_sha256") != commit_receipt_bindings[mid]:
            m_issues.append("commit_block_binding_mismatch")
        if mid in batch_schedules_by_model and rec_data.get("schedule_sha256") != batch_schedules_by_model[mid]:
            m_issues.append("batch_schedule_mismatch")

        # File size & SHA-256 of NPZ
        actual_size = ckpt_path.stat().st_size
        actual_file_sha = tc.sha256_file(ckpt_path)
        if "checkpoint_size_bytes" in rec_data and actual_size != rec_data.get("checkpoint_size_bytes"):
            m_issues.append("checkpoint_size_mismatch")
        if "checkpoint_sha256" in rec_data and actual_file_sha != rec_data.get("checkpoint_sha256"):
            m_issues.append("checkpoint_sha_mismatch")

        # Load NPZ strictly
        try:
            npz_arrays = tc.safe_load_npz(ckpt_path)
        except Exception as exc:
            invalid_models.append({"model_id": mid, "reason": f"corrupt_npz:{exc}"})
            continue

        missing_npz_keys = sorted(tc.CANONICAL_NPZ_KEYS - set(npz_arrays.keys()))
        extra_npz_keys = sorted(set(npz_arrays.keys()) - tc.CANONICAL_NPZ_KEYS)
        if missing_npz_keys:
            m_not_verified.append(f"missing_npz_keys:{missing_npz_keys}")
        if extra_npz_keys:
            m_issues.append(f"extra_npz_keys:{extra_npz_keys}")

        if not missing_npz_keys:
            if tc.full_payload_sha256(npz_arrays) != rec_data.get("payload_sha256"):
                m_issues.append("payload_sha_mismatch")

            # Numerical arrays & dtypes & finiteness
            for key in tc.NUMERICAL_ARRAY_KEYS:
                arr = npz_arrays[key]
                if arr.dtype != np.float64:
                    m_issues.append(f"{key}_dtype:{arr.dtype}!={tc.EXPECTED_DTYPE}")
                elif not np.isfinite(arr).all():
                    m_issues.append(f"{key}_non_finite")
            if npz_arrays["E"].ndim != 2 or npz_arrays["E"].shape[1] != tc.EXPECTED_DIM:
                m_issues.append(f"E_bad_shape:{npz_arrays['E'].shape}")
            if npz_arrays["R"].ndim != 2 or npz_arrays["R"].shape[1] != tc.EXPECTED_DIM:
                m_issues.append(f"R_bad_shape:{npz_arrays['R'].shape}")
            if npz_arrays["loss_history"].shape != (expected_epochs,):
                m_issues.append(f"loss_history_bad_shape:{npz_arrays['loss_history'].shape}")
            if npz_arrays["final_loss"].ndim != 0:
                m_issues.append(f"final_loss_bad_shape:{npz_arrays['final_loss'].shape}")
            elif npz_arrays["loss_history"].shape == (expected_epochs,) and npz_arrays["final_loss"].dtype == np.float64 and npz_arrays["loss_history"].dtype == np.float64:
                if float(npz_arrays["final_loss"].item()) != float(npz_arrays["loss_history"][-1]):
                    m_issues.append("final_loss_ne_last_epoch")
                if "final_loss" in rec_data and float(rec_data["final_loss"]) != float(npz_arrays["final_loss"].item()):
                    m_issues.append("receipt_final_loss_mismatch")

            # Entity IDs strictly sorted, unique, matching receipt
            eid_arr = npz_arrays["entity_ids"]
            if eid_arr.ndim != 1 or eid_arr.dtype.kind != "U":
                m_issues.append("entity_ids_bad_dtype_or_ndim")
            else:
                eids = [str(x) for x in eid_arr.tolist()]
                if len(eids) != npz_arrays["E"].shape[0] or eids != sorted(set(eids)):
                    m_issues.append("entity_ids_unsorted_dup_or_len_mismatch")
                if "entity_ids" in rec_data and eids != rec_data.get("entity_ids"):
                    m_issues.append("receipt_entity_ids_mismatch")

            # Spec invariants in NPZ
            for fld in (
                "dataset_variant",
                "arm",
                "block_id",
                "seed",
                "pair_idx",
                "seed_pair",
                "seed_role",
                "seed_pairs_overlapping",
                "neg_mode",
                "graph_json_sha256",
                "init_seed",
                "neg_seed",
                "batch_seed",
                "graph_tag",
                "graph_variant",
                "domain",
                "epochs",
                "dim",
            ):
                got_v = tc.scalar_value(npz_arrays[fld])
                if got_v != spec[fld]:
                    m_issues.append(f"npz_{fld}_mismatch:{got_v!r}!={spec[fld]!r}")

            if tc.scalar_value(npz_arrays["schema_version"]) != tc.EXPECTED_SCHEMA_VERSION:
                m_issues.append("npz_schema_version_mismatch")
            if tc.scalar_value(npz_arrays["manifest_sha256"]) != expected_manifest:
                m_issues.append("npz_manifest_sha_mismatch")
            if tc.scalar_value(npz_arrays["specs_sha256"]) != expected_plan:
                m_issues.append("npz_specs_sha_mismatch")
            if tc.scalar_value(npz_arrays["git_commit"]) != expected_git:
                m_issues.append("npz_git_commit_mismatch")
            if tc.scalar_value(npz_arrays["parity_verified"]) is not True:
                m_issues.append("npz_parity_verified_not_true")

        if m_issues:
            invalid_models.append({"model_id": mid, "reason": ";".join(m_issues)})
        if m_not_verified:
            missing_required_fields.append({"model_id": mid, "missing": m_not_verified})

        model_records[mid] = {
            "ckpt_path": str(ckpt_path),
            "rec_path": str(rec_path),
            "file_sha256": actual_file_sha,
            "file_size_bytes": actual_size,
            "receipt_file_sha256": tc.sha256_file(rec_path),
            "receipt_body_sha256": rec_data.get("receipt_body_sha256"),
            "payload_sha256": rec_data.get("payload_sha256"),
            "schedule_sha256": rec_data.get("schedule_sha256"),
            "created_at_utc": rec_data.get("created_at_utc"),
            "final_loss": rec_data.get("final_loss"),
            "valid": not m_issues and not m_not_verified,
            "issues": m_issues,
            "not_verified_fields": m_not_verified,
        }

    # Check duplicate declared model_ids inside receipt files
    dup_declared_ids = sorted(k for k, v in collections.Counter(receipt_declared_ids).items() if v > 1)
    # Check extra files in extra_rec/extra_npz for duplicate model_id payloads
    for extra_name in sorted(set(extra_rec)):
        try:
            extra_data = tc.read_strict_json(models_dir / f"{extra_name}.receipt.json")
            did = str(extra_data.get("model_id", ""))
            if did in expected_ids or did in receipt_declared_ids:
                if did not in dup_declared_ids:
                    dup_declared_ids.append(did)
        except Exception:
            pass
    dup_declared_ids = sorted(set(dup_declared_ids))

    inv_fatal = bool(
        extra_npz
        or extra_rec
        or orphan_npz
        or orphan_rec
        or other_files
        or wn1170_found
        or dup_declared_ids
        or invalid_models
    )
    inv_incomplete = bool(missing_npz or missing_rec)
    inv_not_ver = bool(missing_required_fields)
    if inv_fatal:
        inv_st = STATUS_FAIL
    elif inv_incomplete:
        inv_st = STATUS_INCOMPLETE
    elif inv_not_ver:
        inv_st = STATUS_NOT_VERIFIED
    else:
        inv_st = STATUS_PASS

    checks.append(
        CheckResult(
            f"{run_label}.models_168",
            "completeness",
            run_label,
            inv_st,
            True,
            f"Verified {len(model_records)}/{expected_total} pairs; missing_npz={len(missing_npz)}, missing_rec={len(missing_rec)}, invalid={len(invalid_models)}, extra={len(extra_npz)+len(extra_rec)}, dup_ids={len(dup_declared_ids)}, not_verified={len(missing_required_fields)}",
            {
                "missing_npz": missing_npz[:20],
                "missing_rec": missing_rec[:20],
                "missing_npz_count": len(missing_npz),
                "missing_rec_count": len(missing_rec),
                "extra_npz": extra_npz,
                "extra_rec": extra_rec,
                "orphan_npz": orphan_npz,
                "orphan_rec": orphan_rec,
                "other_files": other_files,
                "wn1170_found": wn1170_found,
                "duplicate_declared_model_ids": dup_declared_ids,
                "invalid_models": invalid_models[:50],
                "invalid_models_count": len(invalid_models),
                "missing_required_fields": missing_required_fields[:50],
                "missing_required_fields_count": len(missing_required_fields),
            },
        )
    )

    # 10. metrics.jsonl segmentation & NPZ loss cross-check
    metrics = parse_metrics_jsonl(
        run_dir / "metrics.jsonl",
        expected_epochs=expected_epochs,
        expected_batches=tc.EXPECTED_BATCHES,
        expected_model_ids=expected_ids,
        specs_by_id=specs_by_id,
    )
    loss_vs_metrics_mismatch: list[str] = []
    if metrics["exists"] and metrics["completed_loss_by_model"]:
        for mid, m_losses in metrics["completed_loss_by_model"].items():
            if mid not in model_records:
                continue
            ckpt_path = Path(model_records[mid]["ckpt_path"])
            try:
                arrs = tc.safe_load_npz(ckpt_path)
                npz_losses = arrs["loss_history"]
                if npz_losses.shape != (expected_epochs,) or npz_losses.dtype != np.float64:
                    loss_vs_metrics_mismatch.append(mid)
                elif not np.array_equal(npz_losses, np.asarray(m_losses, dtype=np.float64)):
                    loss_vs_metrics_mismatch.append(mid)
            except Exception:
                loss_vs_metrics_mismatch.append(mid)

    m_status = metrics["status"]
    if loss_vs_metrics_mismatch:
        m_status = STATUS_FAIL
    checks.append(
        CheckResult(
            f"{run_label}.metrics_jsonl",
            "integrity",
            run_label,
            m_status,
            True,
            (
                f"metrics.jsonl: total={metrics['total_lines']}, completed_attempts={len(metrics['completed_attempts'])} "
                f"({metrics['completed_rows_count']} rows), interrupted_attempts={len(metrics['interrupted_attempts'])} "
                f"({metrics['interrupted_rows_count']} rows), loss_mismatch={len(loss_vs_metrics_mismatch)}"
            ),
            {
                "total_lines": metrics["total_lines"],
                "completed_attempts_count": len(metrics["completed_attempts"]),
                "completed_rows_count": metrics["completed_rows_count"],
                "interrupted_attempts_count": len(metrics["interrupted_attempts"]),
                "interrupted_rows_count": metrics["interrupted_rows_count"],
                "interrupted_attempts": metrics["interrupted_attempts"],
                "malformed_lines": metrics["malformed_lines"][:20],
                "truncated_final_newline": metrics["truncated_final_newline"],
                "non_finite_rows": metrics["non_finite_rows"][:20],
                "epoch_sequence_errors": metrics["epoch_sequence_errors"][:20],
                "batch_key_mismatches": metrics["batch_key_mismatches"][:20],
                "duplicate_completed_keys": metrics["duplicate_completed_keys"],
                "unknown_model_ids": metrics["unknown_model_ids"],
                "loss_vs_metrics_mismatch": loss_vs_metrics_mismatch[:20],
                "workers_seen": metrics["workers_seen"],
                "max_host_probe_respawns": metrics["max_host_probe_respawns"],
                "min_ram_free_gb": metrics["min_ram_free_gb"],
            },
        )
    )

    # 11. Schema limitation check: internal RNG state dump is NOT persisted by p3_phase2_v1
    checks.append(
        CheckResult(
            f"{run_label}.raw_rng_state_snapshot",
            "reproducibility_limitation",
            run_label,
            STATUS_NOT_VERIFIED,
            False,
            "p3_phase2_v1 schema persists init_seed/neg_seed/batch_seed/neg_mode/domain/schedule_sha256, but NOT raw internal NumPy/PyTorch RNG state bytes.",
        )
    )

    # 12. Optional launcher telemetry (for R3 p3_standalone_v2 logs)
    if launcher_logs_glob:
        matched_dirs = sorted(Path(p) for p in glob.glob(launcher_logs_glob) if Path(p).is_dir())
        if not matched_dirs:
            checks.append(
                CheckResult(
                    f"{run_label}.launcher_telemetry",
                    "telemetry",
                    run_label,
                    STATUS_NOT_VERIFIED,
                    False,
                    f"No launcher log directories matched glob: {launcher_logs_glob}",
                )
            )
        else:
            parsed_logs = []
            stop_seen = False
            nonzero_exits = []
            for d in matched_dirs:
                ev_path = d / "events.jsonl"
                exit_val = None
                if ev_path.is_file():
                    evs = [json.loads(ln) for ln in ev_path.read_text(encoding="utf-8").splitlines() if ln.strip()]
                    if evs:
                        exit_val = evs[-1].get("exit")
                if (d / "STOP").exists():
                    stop_seen = True
                if exit_val not in (0, 2, None):
                    nonzero_exits.append({"dir": d.name, "exit": exit_val})
                parsed_logs.append(
                    {
                        "dir": d.name,
                        "exit": exit_val,
                        "stop_file": (d / "STOP").exists(),
                        "has_host_csv": (d / "host.csv").is_file(),
                        "has_linux_jsonl": (d / "linux.jsonl").is_file(),
                    }
                )
            t_st = STATUS_FAIL if (stop_seen or nonzero_exits) else STATUS_PASS
            checks.append(
                CheckResult(
                    f"{run_label}.launcher_telemetry",
                    "telemetry",
                    run_label,
                    t_st,
                    False,
                    f"Found {len(matched_dirs)} launcher log dir(s); stop_seen={stop_seen}, unexpected_exits={len(nonzero_exits)}",
                    {"logs": parsed_logs},
                )
            )

    overall_required = tc.aggregate_status([c.status for c in checks if c.required])
    # Trim large per-model loss lists from returned JSON payload
    metrics_compact = {k: v for k, v in metrics.items() if k not in ("completed_loss_by_model", "completed_attempt_meta_by_model")}
    return {
        "label": run_label,
        "run_dir": str(run_dir),
        "exists": True,
        "overall_status": overall_required,
        "checks": [c.to_dict() for c in checks],
        "models": model_records,
        "registration": reg,
        "report": report,
        "native": native,
        "metrics": metrics_compact,
    }


def compare_array_exact(a: np.ndarray, b: np.ndarray) -> dict[str, Any]:
    """Strict bitwise + numerical discrepancy metrics with zero epsilon tampering."""
    out: dict[str, Any] = {
        "shape_a": list(a.shape),
        "shape_b": list(b.shape),
        "dtype_a": str(a.dtype),
        "dtype_b": str(b.dtype),
        "shape_match": a.shape == b.shape,
        "dtype_match": a.dtype == b.dtype,
        "bitwise_equal": False,
        "value_equal": False,
        "n_elements": int(a.size),
        "n_diff_bits_elements": None,
        "n_diff_value_elements": None,
        "sign_zero_only_diffs": 0,
        "max_abs_diff": None,
        "mean_abs_diff": None,
        "max_rel_diff_nonzero_r2": None,
        "n_diff_at_zero_r2": 0,
        "has_nonfinite": False,
    }
    if a.shape != b.shape or a.dtype != b.dtype:
        return out
    if a.dtype.kind == "f":
        if not (np.isfinite(a).all() and np.isfinite(b).all()):
            out["has_nonfinite"] = True
            return out
    ac = np.ascontiguousarray(a)
    bc = np.ascontiguousarray(b)
    out["bitwise_equal"] = ac.tobytes() == bc.tobytes()
    val_diff = ac != bc
    out["n_diff_value_elements"] = int(np.sum(val_diff))
    out["value_equal"] = out["n_diff_value_elements"] == 0

    if ac.dtype == np.float64 and ac.size > 0:
        abits = ac.view(np.uint64)
        bbits = bc.view(np.uint64)
        bit_diff = abits != bbits
        out["n_diff_bits_elements"] = int(np.sum(bit_diff))
        out["sign_zero_only_diffs"] = int(np.sum(bit_diff & ~val_diff))
        abs_diff = np.abs(bc - ac)
        out["max_abs_diff"] = float(np.max(abs_diff))
        out["mean_abs_diff"] = float(np.mean(abs_diff))
        nz = ac != 0.0
        zero_mask = ~nz
        out["n_diff_at_zero_r2"] = int(np.sum(val_diff & zero_mask))
        if np.any(nz):
            out["max_rel_diff_nonzero_r2"] = float(np.max(abs_diff[nz] / np.abs(ac[nz])))
        else:
            out["max_rel_diff_nonzero_r2"] = None
    elif ac.dtype == np.float64 and ac.size == 0:
        out["n_diff_bits_elements"] = 0
        out["max_abs_diff"] = 0.0
        out["mean_abs_diff"] = 0.0
    else:
        out["n_diff_bits_elements"] = out["n_diff_value_elements"]
    return out


def compare_r2_r3(
    r2_dir: Path,
    r3_dir: Path,
    *,
    expected_pins: dict[str, Any],
    worktree_dir: Path | None = None,
    launcher_logs_glob: str | None = None,
    strict_all_checks: bool = False,
    allow_missing_r3: bool = True,
) -> dict[str, Any]:
    """Compare R2 and R3 paired strictly by model_id (never by directory listing order)."""
    r2_res = verify_single_run("R2", r2_dir, expected_pins=expected_pins, worktree_dir=worktree_dir)
    if allow_missing_r3 and (not r3_dir.exists() or not r3_dir.is_dir()):
        r3_res = verify_single_run("R3", r3_dir, expected_pins=expected_pins, worktree_dir=worktree_dir, launcher_logs_glob=launcher_logs_glob)
        return {
            "mode": "compare",
            "toolkit_version": tc.TOOLKIT_VERSION,
            "generated_at_utc": tc.utc_now_iso(),
            "overall_status": STATUS_INCOMPLETE,
            "r2_status": r2_res["overall_status"],
            "r3_status": r3_res["overall_status"],
            "compare_status": STATUS_INCOMPLETE,
            "checks": r2_res["checks"] + r3_res["checks"],
            "r2_summary": {k: v for k, v in r2_res.items() if k != "models"},
            "r3_summary": {k: v for k, v in r3_res.items() if k != "models"},
            "pairwise_models": [],
            "pairwise_summary": {
                "status": STATUS_INCOMPLETE,
                "reason": "R3 directory does not exist yet",
                "n_compared": 0,
                "n_pass": 0,
                "n_fail": 0,
                "n_incomplete": int(expected_pins.get("expected_total_models", tc.EXPECTED_TOTAL_MODELS)),
                "n_not_verified": 0,
            },
        }

    r3_res = verify_single_run(
        "R3",
        r3_dir,
        expected_pins=expected_pins,
        worktree_dir=worktree_dir,
        launcher_logs_glob=launcher_logs_glob,
    )

    expected_epochs = int(expected_pins.get("expected_epochs", tc.EXPECTED_EPOCHS))
    specs = tc.build_expected_specs_minimal(epochs=expected_epochs)
    expected_ids = sorted(s["model_id"] for s in specs)

    pairwise_rows: list[dict[str, Any]] = []
    checks: list[CheckResult] = []
    volatile_diffs_count = 0
    numerical_fail_count = 0
    param_fail_count = 0
    schedule_fail_count = 0
    incomplete_count = 0
    not_verified_count = 0
    pass_count = 0

    for mid in expected_ids:
        r2_rec = r2_res["models"].get(mid)
        r3_rec = r3_res["models"].get(mid)
        row: dict[str, Any] = {
            "model_id": mid,
            "status": STATUS_INCOMPLETE,
            "r2_present": r2_rec is not None,
            "r3_present": r3_rec is not None,
            "entity_ids_order_match": None,
            "params_match": None,
            "schedule_sha_match": None,
            "numerical_payload_sha_match": None,
            "raw_file_sha_match": None,
            "volatile_metadata_diff_keys": "",
            "param_diff_keys": "",
            "failure_reasons": "",
        }
        if r2_rec is None or r3_rec is None:
            incomplete_count += 1
            row["status"] = STATUS_INCOMPLETE
            row["failure_reasons"] = "missing_in_r2" if r2_rec is None else "missing_in_r3"
            pairwise_rows.append(row)
            continue

        reasons: list[str] = []
        not_ver: list[str] = []
        if r2_rec["not_verified_fields"]:
            not_ver.extend(f"r2:{x}" for x in r2_rec["not_verified_fields"])
        if r3_rec["not_verified_fields"]:
            not_ver.extend(f"r3:{x}" for x in r3_rec["not_verified_fields"])

        row["raw_file_sha_match"] = r2_rec["file_sha256"] == r3_rec["file_sha256"]
        if not r2_rec.get("schedule_sha256") or not r3_rec.get("schedule_sha256"):
            row["schedule_sha_match"] = None
            not_ver.append("missing_schedule_sha256")
        else:
            row["schedule_sha_match"] = r2_rec["schedule_sha256"] == r3_rec["schedule_sha256"]
            if not row["schedule_sha_match"]:
                schedule_fail_count += 1
                reasons.append("schedule_sha_mismatch")

        # Identify volatile metadata diffs cleanly
        vdiff: list[str] = []
        if r2_rec.get("created_at_utc") != r3_rec.get("created_at_utc"):
            vdiff.append("created_at_utc")
        if r2_rec.get("file_sha256") != r3_rec.get("file_sha256"):
            vdiff.append("file_sha256")
        if r2_rec.get("payload_sha256") != r3_rec.get("payload_sha256"):
            vdiff.append("payload_sha256")
        if r2_rec.get("receipt_body_sha256") != r3_rec.get("receipt_body_sha256"):
            vdiff.append("receipt_body_sha256")
        if vdiff:
            volatile_diffs_count += 1
        row["volatile_metadata_diff_keys"] = ";".join(vdiff)

        try:
            arr2 = tc.safe_load_npz(Path(r2_rec["ckpt_path"]))
            arr3 = tc.safe_load_npz(Path(r3_rec["ckpt_path"]))
        except Exception as exc:
            numerical_fail_count += 1
            row["status"] = STATUS_FAIL
            row["failure_reasons"] = f"npz_load_error:{exc}"
            pairwise_rows.append(row)
            continue

        # Invariant parameter comparison
        pdiff: list[str] = []
        for pk in tc.INVARIANT_NPZ_PARAM_KEYS:
            if pk not in arr2 or pk not in arr3:
                not_ver.append(f"missing_param:{pk}")
                continue
            if tc.canonical_json(tc.scalar_value(arr2[pk])) != tc.canonical_json(tc.scalar_value(arr3[pk])):
                pdiff.append(pk)
        row["param_diff_keys"] = ";".join(pdiff)
        row["params_match"] = len(pdiff) == 0 and not any(x.startswith("missing_param:") for x in not_ver)
        if pdiff:
            param_fail_count += 1
            reasons.append(f"param_diff:{','.join(pdiff)}")

        # entity_ids exact order & value
        if "entity_ids" not in arr2 or "entity_ids" not in arr3:
            row["entity_ids_order_match"] = None
            not_ver.append("missing_entity_ids")
        else:
            e2 = arr2["entity_ids"]
            e3 = arr3["entity_ids"]
            eid_ok = e2.shape == e3.shape and e2.dtype.kind == "U" and e3.dtype.kind == "U" and e2.tolist() == e3.tolist()
            row["entity_ids_order_match"] = eid_ok
            if not eid_ok:
                numerical_fail_count += 1
                reasons.append("entity_ids_order_or_value_mismatch")

        # Strict bitwise array comparison
        any_num_fail = False
        for key in tc.NUMERICAL_ARRAY_KEYS:
            if key not in arr2 or key not in arr3:
                not_ver.append(f"missing_array:{key}")
                row[f"{key}_bitwise_equal"] = None
                continue
            cmp = compare_array_exact(arr2[key], arr3[key])
            row[f"{key}_shape_match"] = cmp["shape_match"]
            row[f"{key}_dtype_match"] = cmp["dtype_match"]
            row[f"{key}_bitwise_equal"] = cmp["bitwise_equal"]
            row[f"{key}_n_diff_bits"] = cmp["n_diff_bits_elements"]
            row[f"{key}_n_diff_values"] = cmp["n_diff_value_elements"]
            row[f"{key}_sign_zero_only"] = cmp["sign_zero_only_diffs"]
            row[f"{key}_max_abs_diff"] = cmp["max_abs_diff"]
            row[f"{key}_mean_abs_diff"] = cmp["mean_abs_diff"]
            row[f"{key}_max_rel_diff_nz"] = cmp["max_rel_diff_nonzero_r2"]
            row[f"{key}_n_diff_zero_r2"] = cmp["n_diff_at_zero_r2"]
            if cmp["has_nonfinite"]:
                any_num_fail = True
                reasons.append(f"{key}_nonfinite")
            elif not cmp["shape_match"]:
                any_num_fail = True
                reasons.append(f"{key}_shape_mismatch")
            elif not cmp["dtype_match"]:
                any_num_fail = True
                reasons.append(f"{key}_dtype_mismatch")
            elif not cmp["bitwise_equal"]:
                any_num_fail = True
                reasons.append(f"{key}_bitwise_mismatch")

        if any_num_fail:
            numerical_fail_count += 1

        if all(k in arr2 and k in arr3 for k in ("entity_ids", *tc.NUMERICAL_ARRAY_KEYS)) and not any_num_fail and row["entity_ids_order_match"]:
            row["numerical_payload_sha_match"] = tc.numerical_payload_sha256(arr2) == tc.numerical_payload_sha256(arr3)
            if not row["numerical_payload_sha_match"]:
                reasons.append("numerical_payload_sha_mismatch")
        else:
            row["numerical_payload_sha_match"] = False if any_num_fail else None

        # Determine model pairwise status (fail-closed)
        if reasons or r2_rec["issues"] or r3_rec["issues"]:
            row["status"] = STATUS_FAIL
            if r2_rec["issues"]:
                reasons.extend(f"r2:{x}" for x in r2_rec["issues"])
            if r3_rec["issues"]:
                reasons.extend(f"r3:{x}" for x in r3_rec["issues"])
        elif not_ver:
            row["status"] = STATUS_NOT_VERIFIED
            not_verified_count += 1
        else:
            row["status"] = STATUS_PASS
            pass_count += 1
        row["failure_reasons"] = ";".join(reasons + [f"NOT_VERIFIED:{x}" for x in not_ver])
        pairwise_rows.append(row)

    n_fail = sum(1 for r in pairwise_rows if r["status"] == STATUS_FAIL)
    cmp_status = tc.aggregate_status([r["status"] for r in pairwise_rows])

    checks.append(
        CheckResult(
            "COMPARE.pairwise_168",
            "numerical_reproducibility",
            "R2_vs_R3",
            cmp_status,
            True,
            f"Paired by model_id: PASS={pass_count}, FAIL={n_fail}, INCOMPLETE={incomplete_count}, NOT_VERIFIED={not_verified_count}; volatile_meta_only_diffs={volatile_diffs_count}",
            {
                "n_compared": len(pairwise_rows) - incomplete_count,
                "n_pass": pass_count,
                "n_fail": n_fail,
                "n_incomplete": incomplete_count,
                "n_not_verified": not_verified_count,
                "numerical_fail_count": numerical_fail_count,
                "param_fail_count": param_fail_count,
                "schedule_fail_count": schedule_fail_count,
                "volatile_metadata_diff_models": volatile_diffs_count,
            },
        )
    )

    all_checks = r2_res["checks"] + r3_res["checks"] + [c.to_dict() for c in checks]
    if strict_all_checks:
        overall = tc.aggregate_status([c["status"] for c in all_checks])
    else:
        overall = tc.aggregate_status([c["status"] for c in all_checks if c["required"]])

    return {
        "mode": "compare",
        "toolkit_version": tc.TOOLKIT_VERSION,
        "generated_at_utc": tc.utc_now_iso(),
        "overall_status": overall,
        "r2_status": r2_res["overall_status"],
        "r3_status": r3_res["overall_status"],
        "compare_status": cmp_status,
        "strict_all_checks": strict_all_checks,
        "checks": all_checks,
        "r2_summary": {k: v for k, v in r2_res.items() if k != "models"},
        "r3_summary": {k: v for k, v in r3_res.items() if k != "models"},
        "pairwise_summary": checks[0].details,
        "pairwise_models": pairwise_rows,
    }


def _default_pins(cfg: dict[str, Any]) -> dict[str, Any]:
    ep = cfg.get("expected_pins", {})
    return {
        "git_commit": ep.get("git_commit", tc.EXPECTED_GIT_COMMIT),
        "manifest_sha256": ep.get("manifest_sha256", tc.EXPECTED_MANIFEST_SHA256),
        "plan_sha256": ep.get("plan_sha256", tc.EXPECTED_PLAN_SHA256),
        "protocol_sha256": ep.get("protocol_sha256", tc.EXPECTED_PROTOCOL_SHA256),
        "roles_sha256": ep.get("roles_sha256", tc.EXPECTED_ROLES_SHA256),
        "run_pin": ep.get("run_pin", tc.EXPECTED_RUN_PIN),
        "expected_epochs": ep.get("expected_epochs", tc.EXPECTED_EPOCHS),
        "expected_total_models": ep.get("expected_total_models", tc.EXPECTED_TOTAL_MODELS),
    }


def write_outputs(out_dir: Path, payload: dict[str, Any]) -> None:
    tc.check_safe_output_dir(out_dir)
    out_dir.mkdir(parents=True, exist_ok=False)
    tc.write_json_exclusive(out_dir / "verification_report.json", payload)
    check_rows = []
    for c in payload["checks"]:
        check_rows.append(
            {
                "check_id": c["check_id"],
                "category": c["category"],
                "scope": c["scope"],
                "status": c["status"],
                "required": c["required"],
                "summary": c["summary"],
            }
        )
    tc.write_csv_exclusive(out_dir / "verification_checks.csv", check_rows)
    if payload.get("pairwise_models") is not None:
        tc.write_csv_exclusive(out_dir / "pairwise_model_diff.csv", payload["pairwise_models"])
        failed = [r for r in payload["pairwise_models"] if r["status"] != STATUS_PASS]
        tc.write_csv_exclusive(
            out_dir / "failed_or_unverified_models.csv",
            failed,
            fieldnames=[
                "model_id",
                "status",
                "failure_reasons",
                "E_max_abs_diff",
                "R_max_abs_diff",
                "loss_history_max_abs_diff",
                "final_loss_max_abs_diff",
                "volatile_metadata_diff_keys",
            ],
        )


def main(argv: list[str] | None = None) -> int:
    parser = argparse.ArgumentParser(description="R2-R3 independent integrity & bitwise verifier (verification-only)")
    parser.add_argument("--config", type=Path, default=None, help="JSON config file")
    parser.add_argument("--mode", choices=("single", "compare"), default="compare")
    parser.add_argument("--r2-dir", type=Path, default=None)
    parser.add_argument("--r3-dir", type=Path, default=None)
    parser.add_argument("--run-dir", type=Path, default=None, help="Used when --mode single")
    parser.add_argument("--label", type=str, default="RUN", help="Label for --mode single")
    parser.add_argument("--worktree-dir", type=Path, default=None)
    parser.add_argument("--r3-logs-glob", type=str, default=None)
    parser.add_argument("--out-dir", type=Path, default=None)
    parser.add_argument("--allow-missing-r3", action="store_true")
    parser.add_argument("--strict-all-checks", action="store_true")
    parser.add_argument("--dry-run", action="store_true", help="Validate config & paths only; do not read checkpoints or write outputs")
    args = parser.parse_args(argv)

    cfg = tc.load_config(args.config)
    pins = _default_pins(cfg)
    wt = args.worktree_dir or (Path(cfg["worktree_dir"]) if cfg.get("worktree_dir") else None)
    logs_glob = args.r3_logs_glob or cfg.get("r3_launcher_logs_glob")
    strict_all = args.strict_all_checks or bool(cfg.get("mode_flags", {}).get("strict_all_checks", False))
    allow_missing = args.allow_missing_r3 or bool(cfg.get("mode_flags", {}).get("allow_missing_r3", False))

    if args.mode == "single":
        target = args.run_dir or args.r2_dir or (Path(cfg["r2_dir"]) if cfg.get("r2_dir") else None)
        if target is None:
            parser.error("--run-dir (or --r2-dir / config r2_dir) required for --mode single")
        tc.check_forbidden_input_path(target)
        if args.dry_run:
            if args.out_dir is not None:
                tc.check_safe_output_dir(args.out_dir)
            print(json.dumps({"dry_run": True, "mode": "single", "run_dir": str(target), "exists": target.exists(), "out_dir": str(args.out_dir) if args.out_dir else None}, indent=2))
            return 0
        res = verify_single_run(args.label, target, expected_pins=pins, worktree_dir=wt, launcher_logs_glob=logs_glob)
        payload = {
            "mode": "single",
            "toolkit_version": tc.TOOLKIT_VERSION,
            "generated_at_utc": tc.utc_now_iso(),
            "overall_status": tc.aggregate_status([c["status"] for c in res["checks"]]) if strict_all else res["overall_status"],
            "checks": res["checks"],
            "run_summary": {k: v for k, v in res.items() if k != "models"},
        }
    else:
        r2_dir = args.r2_dir or (Path(cfg["r2_dir"]) if cfg.get("r2_dir") else None)
        r3_dir = args.r3_dir or (Path(cfg["r3_dir"]) if cfg.get("r3_dir") else None)
        if r2_dir is None or r3_dir is None:
            parser.error("--r2-dir and --r3-dir (or config) required for --mode compare")
        tc.check_forbidden_input_path(r2_dir)
        tc.check_forbidden_input_path(r3_dir)
        if args.dry_run:
            if args.out_dir is not None:
                tc.check_safe_output_dir(args.out_dir)
            print(
                json.dumps(
                    {
                        "dry_run": True,
                        "mode": "compare",
                        "r2_dir": str(r2_dir),
                        "r2_exists": r2_dir.exists(),
                        "r3_dir": str(r3_dir),
                        "r3_exists": r3_dir.exists(),
                        "worktree_dir": str(wt) if wt else None,
                        "out_dir": str(args.out_dir) if args.out_dir else None,
                        "strict_all_checks": strict_all,
                        "allow_missing_r3": allow_missing,
                    },
                    indent=2,
                )
            )
            return 0
        payload = compare_r2_r3(
            r2_dir,
            r3_dir,
            expected_pins=pins,
            worktree_dir=wt,
            launcher_logs_glob=logs_glob,
            strict_all_checks=strict_all,
            allow_missing_r3=allow_missing,
        )

    if args.out_dir is not None:
        write_outputs(args.out_dir, payload)
    print(json.dumps({"overall_status": payload["overall_status"], "out_dir": str(args.out_dir) if args.out_dir else None}, indent=2))
    # Exit codes: 0=PASS, 1=FAIL, 2=INCOMPLETE, 3=NOT_VERIFIED
    return {"PASS": 0, "FAIL": 1, "INCOMPLETE": 2, "NOT_VERIFIED": 3}[payload["overall_status"]]


if __name__ == "__main__":
    sys.exit(main())
