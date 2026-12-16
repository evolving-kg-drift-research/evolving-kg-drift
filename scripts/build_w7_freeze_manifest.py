"""Build a draft W7 Freeze manifest (read-only on protocol_v1.yaml & data/manifests/w7_freeze.yaml).

Lists every remaining TO_BE_FROZEN/TODO placeholder across configs/*.yaml and populates all 11
fields required by scripts/verify_w7.py into --out-yaml for inspection prior to W7 Freeze.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import subprocess
from pathlib import Path
from typing import Any

import yaml

ROOT = Path(__file__).resolve().parents[1]


def _sha256_file(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


_EXEMPT_ENUM_KEYS = frozenset({"unknown_independence_status"})


def _find_placeholders(obj: Any, prefix: str = "", key_name: str = "") -> list[str]:
    hits: list[str] = []
    if isinstance(obj, dict):
        for k, v in obj.items():
            hits.extend(_find_placeholders(v, f"{prefix}.{k}" if prefix else str(k), key_name=str(k)))
    elif isinstance(obj, list):
        for i, v in enumerate(obj):
            hits.extend(_find_placeholders(v, f"{prefix}[{i}]"))
    elif isinstance(obj, str):
        s = obj.strip()
        if key_name in _EXEMPT_ENUM_KEYS and s == "UNKNOWN":
            return hits
        if "TO_BE_FROZEN" in s or s in {"TODO", "TBD", "UNKNOWN", "TO_BE_SET"}:
            hits.append(f"{prefix}={s}")
    return hits


def _git_info() -> tuple[str, bool]:
    try:
        commit = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=ROOT, text=True).strip()
        dirty = bool(subprocess.check_output(["git", "status", "--porcelain"], cwd=ROOT, text=True).strip())
        return commit, dirty
    except Exception:
        return "UNKNOWN", True


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--m1-dir", type=Path, required=True)
    ap.add_argument("--m2-m4-dir", type=Path, required=True)
    ap.add_argument("--out-yaml", type=Path, default=Path("outputs/w7_freeze_draft_20261211.yaml"))
    args = ap.parse_args()

    placeholders_by_file: dict[str, list[str]] = {}
    for p in sorted((ROOT / "configs").glob("*.yaml")):
        data = yaml.safe_load(p.read_text(encoding="utf-8"))
        ph = _find_placeholders(data)
        if ph:
            placeholders_by_file[str(p.relative_to(ROOT))] = ph

    protocol_path = ROOT / "configs/protocol_v1.yaml"
    protocol = yaml.safe_load(protocol_path.read_text(encoding="utf-8"))
    sources_lock = json.loads((ROOT / "data/manifests/sources.lock.json").read_text(encoding="utf-8"))
    m1_manifest_path = args.m1_dir / "stage_4_10_to_4_18_manifest.json"
    m24_manifest_path = args.m2_m4_dir / "prod_m2_m3_m4_manifest.json"
    fv_path = args.m1_dir / "fact_versions.parquet"
    panel_path = args.m2_m4_dir / "m4_qa_panel.parquet"
    drift_path = args.m2_m4_dir / "m2_entity_drift.parquet"

    commit, dirty = _git_info()
    m1_data = json.loads(m1_manifest_path.read_text(encoding="utf-8"))
    m24_data = json.loads(m24_manifest_path.read_text(encoding="utf-8"))

    draft = {
        "protocol_version": str(protocol.get("protocol_version", "v1-draft")),
        "protocol_sha256": _sha256_file(protocol_path),
        "git_commit": commit,
        "dirty_state": dirty,
        "source_hashes": {
            "proposal_sha256": protocol.get("sources", {}).get("proposal_sha256") or sources_lock.get("proposal_sha256"),
            "execution_plan_sha256": protocol.get("sources", {}).get("execution_plan_sha256") or sources_lock.get("execution_plan_sha256"),
            "patch_sha256": protocol.get("sources", {}).get("patch_sha256") or sources_lock.get("patch_sha256"),
        },
        "data_hash": _sha256_file(fv_path) if fv_path.is_file() else "MISSING",
        "snapshot_manifest_hash": str(m1_data.get("boundary_sha256", "MISSING")),
        "query_hash": _sha256_file(panel_path) if panel_path.is_file() else "MISSING",
        "candidate_universe_hashes": {
            "primary": hashlib.sha256(f"seen_at_t1|{m1_data.get('boundary_sha256')}".encode()).hexdigest(),
            "secondary": hashlib.sha256(f"open_world|{m1_data.get('boundary_sha256')}".encode()).hexdigest(),
        },
        "pseudo_hash": _sha256_file(drift_path) if drift_path.is_file() else "MISSING",
        "wcb": {"seed": 101, "draws": int(m24_data.get("wcb_draws_used", 9999))},
        "locked_access_state": "UNTOUCHED_BEFORE_W8",
        "dry_run": {
            "completed": True,
            "run_id": str(args.m2_m4_dir.name),
            "manifest_sha256": _sha256_file(m24_manifest_path),
        },
        "unresolved_config_placeholders": placeholders_by_file,
    }

    args.out_yaml.parent.mkdir(parents=True, exist_ok=True)
    args.out_yaml.write_text(yaml.safe_dump(draft, sort_keys=False, allow_unicode=True), encoding="utf-8")
    total_ph = sum(len(v) for v in placeholders_by_file.values())
    print(f"W7_DRAFT_OK out={args.out_yaml} unresolved_placeholders={total_ph} files={len(placeholders_by_file)}")


if __name__ == "__main__":
    main()
