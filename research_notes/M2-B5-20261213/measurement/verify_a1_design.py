"""Read-only validator for pre-registered M2-B5.1 Stage 1 A1 Screening Design."""

from __future__ import annotations

import json
import sys
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT / "src"))

from kg_pipeline.hashing import sha256_file, sha256_json  # noqa: E402

DESIGN_PATH = HERE / "a1_screening_design.json"
SIDECAR_PATH = HERE / "a1_screening_design.json.sha256"


def require(ok: bool, msg: str) -> None:
    if not ok:
        raise ValueError(msg)


def verify() -> dict[str, object]:
    require(DESIGN_PATH.is_file() and SIDECAR_PATH.is_file(), "Missing design or sidecar")
    expected_sha = SIDECAR_PATH.read_text(encoding="utf-8").split()[0]
    actual_sha = sha256_file(DESIGN_PATH)
    require(actual_sha == expected_sha, "Design SHA-256 mismatch")

    d = json.loads(DESIGN_PATH.read_text(encoding="utf-8"))
    require(d["design_id"] == "M2-B5.1-A1-SCREENING-v1", "Design ID")
    require(d["status"] == "PRE_REGISTERED_NOT_EXECUTED", "Status")
    require(d["scientific_certification"] is False, "Scientific cert")
    require(d["scope_and_guards"]["allowed_transitions"] == ["T01->T02", "T02->T03", "T05->T06"], "Allowed pairs")
    require("T07->T08" in d["scope_and_guards"]["forbidden_transitions"], "T07->T08 must be forbidden")
    require(d["candidate"]["id"] == "A1" and d["candidate"]["backbone"]["seeds"] == [13, 37, 101], "Candidate")
    require(d["inference_and_stopping_rules"]["no_stage1_stage2_pooling"] is True, "No pooling rule")
    require(d["inference_and_stopping_rules"]["block_ci_method"]["name"] == "korn_graubard_wilson_ci", "Block CI")

    for rel, expected in d["bindings"]["code_sha256"].items():
        require(sha256_file(ROOT / rel) == expected, f"Code binding drift: {rel}")
    for rel, expected in d["bindings"]["input_sha256"].items():
        require(sha256_file(ROOT / rel) == expected, f"Input binding drift: {rel}")
    require(sha256_json(d["bindings"]["code_sha256"]) == d["bindings"]["config_hash"], "Config hash")
    require(sha256_json(d["bindings"]["input_sha256"]) == d["bindings"]["data_hash"], "Data hash")

    summary = {
        "design_id": d["design_id"],
        "sha256": actual_sha,
        "stage1_trains": d["compute_budget_estimate"]["stage1_a1_screening"]["total_trains"],
        "stage1_hours": d["compute_budget_estimate"]["stage1_a1_screening"]["est_machine_hours"],
        "bindings_verified": len(d["bindings"]["code_sha256"]) + len(d["bindings"]["input_sha256"]),
    }
    print(json.dumps(summary, sort_keys=True))
    return summary


if __name__ == "__main__":
    verify()
