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


def canonical_panel_lock(m1_dir: Path) -> dict[str, Any]:
    """AMEND-2026-013 inventory before any drift, support or ranking outcomes."""
    from evaluation.n1_panel import cap_per_head, eligible_paths
    from kg_pipeline.canonical_m1_adapter import load_canonical_s418_snapshots
    from kg_pipeline.hashing import sha256_json

    snapshots = load_canonical_s418_snapshots(m1_dir)
    ids = sorted(snapshots)
    seen = set(snapshots[ids[0]].entities)
    primary, secondary = {}, {}
    rows = []
    for a, b in zip(ids, ids[1:]):
        tid = f"{a}->{b}"
        targets = set(snapshots[b].entities)
        primary[tid] = sorted(seen & targets)
        secondary[tid] = sorted(targets)
        triples = sorted((t.subject_id, t.relation_id, t.object_id) for t in snapshots[a].triples)
        paths = eligible_paths(triples, snapshots[a].entities, hops=(2, 3))
        for hop in (2, 3):
            for path in cap_per_head(paths[hop], 5, salt="prod-m4-v1"):
                if path[0] in targets and path[-1] in targets:
                    rows.append((tid, "|".join(path)))
    if not rows or len(rows) != len(set(rows)):
        raise ValueError("Missing or duplicate canonical query-transition pairs")
    qids = sorted({qid for _, qid in rows})
    return {
        "query_hash": sha256_json(qids),
        "primary_panel": {
            "rule": "eligible_paths(hops=(2,3), cap_per_head=5, salt='prod-m4-v1')",
            "unique_ids": len(qids),
            "query_transition_count": len(rows),
            "query_transition_sha256": sha256_json(sorted(rows)),
            "stage": "target_endpoints_present_before_complete_support",
        },
        "candidate_universe_hashes": {"primary": sha256_json(primary), "secondary": sha256_json(secondary)},
    }


def main() -> None:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--m1-dir", type=Path, required=True)
    ap.add_argument("--m2-m4-dir", type=Path, required=True)
    ap.add_argument("--m1-layout", choices=["legacy", "canonical_s418"], default="legacy")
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
    m24_manifest_path = args.m2_m4_dir / "prod_m2_m3_m4_manifest.json"
    panel_path = args.m2_m4_dir / "m4_qa_panel.parquet"
    drift_path = args.m2_m4_dir / "m2_entity_drift.parquet"

    if args.m1_layout == "canonical_s418":
        m1_manifest_path = args.m1_dir / "manifest.json"
        dm_path = args.m1_dir / "canonical_dataset_manifest.json"
        if not m1_manifest_path.is_file():
            raise FileNotFoundError(f"Missing canonical M1 manifest: {m1_manifest_path}")
        if not dm_path.is_file():
            raise FileNotFoundError(f"Missing canonical_dataset_manifest.json: {dm_path}")
        m1_data = json.loads(m1_manifest_path.read_text(encoding="utf-8"))
        dm_data = json.loads(dm_path.read_text(encoding="utf-8"))
        bindings = m1_data.get("bindings") or {}
        inputs = m1_data.get("inputs") or {}
        if bindings.get("dataset_sha256"):
            snap_manifest_hash = str(bindings["dataset_sha256"])
            snap_hash_source = "manifest.json:bindings.dataset_sha256"
        elif inputs.get("snapshot_hash"):
            snap_manifest_hash = str(inputs["snapshot_hash"])
            snap_hash_source = "manifest.json:inputs.snapshot_hash"
        else:
            snap_manifest_hash = _sha256_file(dm_path)
            snap_hash_source = "canonical_dataset_manifest.json:sha256"

        if bindings.get("s417_manifest_sha256"):
            data_hash = str(bindings["s417_manifest_sha256"])
            data_hash_source = "manifest.json:bindings.s417_manifest_sha256"
        elif dm_data.get("s417_manifest_sha256"):
            data_hash = str(dm_data["s417_manifest_sha256"])
            data_hash_source = "canonical_dataset_manifest.json:s417_manifest_sha256"
        else:
            data_hash = _sha256_file(m1_manifest_path)
            data_hash_source = "manifest.json:sha256"
    else:
        m1_manifest_path = args.m1_dir / "stage_4_10_to_4_18_manifest.json"
        fv_path = args.m1_dir / "fact_versions.parquet"
        m1_data = json.loads(m1_manifest_path.read_text(encoding="utf-8"))
        snap_manifest_hash = str(m1_data.get("boundary_sha256", "MISSING"))
        snap_hash_source = "stage_4_10_to_4_18_manifest.json:boundary_sha256"
        data_hash = _sha256_file(fv_path) if fv_path.is_file() else "MISSING"
        data_hash_source = "fact_versions.parquet:sha256"

    commit, dirty = _git_info()
    m24_data = json.loads(m24_manifest_path.read_text(encoding="utf-8"))

    stats_path = ROOT / "configs/statistics.yaml"
    stats_wcb: dict[str, Any] = {}
    if stats_path.is_file():
        stats_doc = yaml.safe_load(stats_path.read_text(encoding="utf-8")) or {}
        if isinstance(stats_doc.get("wcb"), dict):
            stats_wcb = stats_doc["wcb"]

    def _as_int(val: Any) -> int | None:
        return val if isinstance(val, int) and not isinstance(val, bool) else None

    m24_seed = _as_int(m24_data.get("seed"))
    stats_seed = _as_int(stats_wcb.get("seed"))
    if m24_seed is not None and stats_seed is not None and m24_seed != stats_seed:
        raise ValueError(f"wcb.seed mismatch: prod_manifest={m24_seed} vs statistics.yaml={stats_seed}")
    wcb_seed = m24_seed if m24_seed is not None else stats_seed
    if wcb_seed is None:
        raise ValueError("Cannot determine frozen integer wcb.seed from prod_m2_m3_m4_manifest.json or configs/statistics.yaml")

    m24_draws = _as_int(m24_data.get("wcb_draws_used"))
    stats_draws = _as_int(stats_wcb.get("draws"))
    if m24_draws is not None and stats_draws is not None and m24_draws != stats_draws:
        raise ValueError(f"wcb.draws mismatch: prod_manifest={m24_draws} vs statistics.yaml={stats_draws}")
    wcb_draws = m24_draws if m24_draws is not None else stats_draws
    if wcb_draws is None:
        raise ValueError("Cannot determine frozen integer wcb.draws from prod_m2_m3_m4_manifest.json or configs/statistics.yaml")

    draft = {
        "protocol_version": str(protocol.get("protocol_version", "v1-draft")),
        "protocol_sha256": _sha256_file(protocol_path),
        "git_commit": commit,
        "dirty_state": dirty,
        "m1_layout": args.m1_layout,
        "source_hashes": {
            "proposal_sha256": protocol.get("sources", {}).get("proposal_sha256") or sources_lock.get("proposal_sha256"),
            "execution_plan_sha256": protocol.get("sources", {}).get("execution_plan_sha256") or sources_lock.get("execution_plan_sha256"),
            "patch_sha256": protocol.get("sources", {}).get("patch_sha256") or sources_lock.get("patch_sha256"),
        },
        "data_hash": data_hash,
        "data_hash_source": data_hash_source,
        "snapshot_manifest_hash": snap_manifest_hash,
        "snapshot_manifest_hash_source": snap_hash_source,
        "query_hash": _sha256_file(panel_path) if panel_path.is_file() else "MISSING",
        "candidate_universe_hashes": {
            "primary": hashlib.sha256(f"seen_at_t1|{snap_manifest_hash}".encode()).hexdigest(),
            "secondary": hashlib.sha256(f"open_world|{snap_manifest_hash}".encode()).hexdigest(),
        },
        "pseudo_hash": _sha256_file(drift_path) if drift_path.is_file() else "MISSING",
        "wcb": {"seed": wcb_seed, "draws": wcb_draws},
        "locked_access_state": "UNTOUCHED_BEFORE_W8",
        "dry_run": {
            "completed": True,
            "run_id": str(args.m2_m4_dir.name),
            "manifest_sha256": _sha256_file(m24_manifest_path),
        },
        "unresolved_config_placeholders": placeholders_by_file,
    }

    if args.m1_layout == "canonical_s418":
        if not panel_path.is_file() or not drift_path.is_file():
            raise FileNotFoundError("W7 requires both Dev Parquet artifacts")
        draft["dry_run"].update(
            panel_parquet_sha256=draft["query_hash"], git=m24_data.get("git"),
            epochs=m24_data.get("epochs_used"), query_hash=m24_data.get("inputs", {}).get("query_hash"),
        )
        draft.update(canonical_panel_lock(args.m1_dir))
        if draft["primary_panel"]["rule"] != protocol["snapshots"]["m4_primary_panel_rule"]:
            raise ValueError("W7 panel rule differs from the frozen protocol")
        draft["m1_manifest_sha256"] = _sha256_file(m1_manifest_path)
        draft["runner_config_sha256"] = _sha256_file(ROOT / "configs/prod_m2_m3_m4_v1.yaml")
        draft["pseudo_hash_source"] = "Dev m2_entity_drift.parquet including pseudo_drift_sym_sed"

    args.out_yaml.parent.mkdir(parents=True, exist_ok=True)
    args.out_yaml.write_text(yaml.safe_dump(draft, sort_keys=False, allow_unicode=True), encoding="utf-8")
    total_ph = sum(len(v) for v in placeholders_by_file.values())
    print(f"W7_DRAFT_OK out={args.out_yaml} unresolved_placeholders={total_ph} files={len(placeholders_by_file)}")


if __name__ == "__main__":
    main()
