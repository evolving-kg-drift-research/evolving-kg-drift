"""Read-only adapter for canonical Stage 4.18 production layout (e.g. m1_s418_production_20261214).

Never modifies, copies, or writes inside the M1 directory. Validates parity_report.json,
manifest.json artifact hashes, canonical_dataset_manifest.json metadata, and exact
Parquet row counts before returning SnapshotDataset objects.
"""

from __future__ import annotations

import json
from pathlib import Path
from typing import Any

import pyarrow.parquet as pq

from kge.contract import SnapshotDataset
from kg_pipeline.hashing import sha256_file

EXPECTED_SNAPSHOT_IDS = tuple(f"T{i:02d}" for i in range(1, 11))


def _load_json_dict(path: Path, label: str) -> dict[str, Any]:
    if not path.is_file():
        raise FileNotFoundError(f"Missing {label}: {path}")
    data = json.loads(path.read_text(encoding="utf-8"))
    if not isinstance(data, dict):
        raise ValueError(f"{label} must be a JSON object: {path}")
    return data


def validate_canonical_s418_layout(
    m1_dir: Path,
    *,
    expected_snapshot_ids: tuple[str, ...] = EXPECTED_SNAPSHOT_IDS,
    verify_hashes: bool = True,
) -> dict[str, Any]:
    """Fail-closed validation of canonical M1 Stage 4.18 directory layout and hashes."""
    if not m1_dir.is_dir():
        raise FileNotFoundError(f"Canonical M1 directory missing: {m1_dir}")

    manifest_path = m1_dir / "manifest.json"
    dataset_manifest_path = m1_dir / "canonical_dataset_manifest.json"
    parity_path = m1_dir / "parity_report.json"

    manifest = _load_json_dict(manifest_path, "manifest.json")
    dataset_manifest = _load_json_dict(dataset_manifest_path, "canonical_dataset_manifest.json")
    parity = _load_json_dict(parity_path, "parity_report.json")

    if parity.get("status") != "PASS":
        raise PermissionError(f"Canonical M1 parity_report status is not PASS: {parity.get('status')!r}")

    parity_snaps = parity.get("snapshots")
    if not isinstance(parity_snaps, list) or len(parity_snaps) != len(expected_snapshot_ids):
        raise PermissionError(
            f"Canonical M1 parity snapshot count mismatch: expected {len(expected_snapshot_ids)}"
        )
    bad_parity = [s.get("snapshot_id") for s in parity_snaps if s.get("status") != "PASS"]
    if bad_parity:
        raise PermissionError(f"Canonical M1 parity failed on snapshots: {bad_parity}")

    dm_snaps = dataset_manifest.get("snapshots")
    if not isinstance(dm_snaps, list) or len(dm_snaps) != len(expected_snapshot_ids):
        raise ValueError(
            f"canonical_dataset_manifest.json snapshot count mismatch: expected {len(expected_snapshot_ids)}"
        )
    got_sids = tuple(str(s.get("snapshot_id")) for s in dm_snaps)
    if got_sids != expected_snapshot_ids:
        raise ValueError(f"Snapshot ID sequence mismatch: got={got_sids} expected={expected_snapshot_ids}")

    manifest_hashes = manifest.get("artifacts", {}).get("hashes", {})
    dm_hashes = dataset_manifest.get("hashes", {})
    if not isinstance(manifest_hashes, dict) or not isinstance(dm_hashes, dict):
        raise ValueError("Missing artifact hash mappings in manifest.json or canonical_dataset_manifest.json")

    actual_dm_sha = sha256_file(dataset_manifest_path)
    actual_parity_sha = sha256_file(parity_path)
    bindings = manifest.get("bindings") or {}
    if verify_hashes:
        if manifest.get("git", {}).get("dirty_state") is not False:
            raise PermissionError(
                f"Canonical M1 manifest git.dirty_state must be False (got={manifest.get('git', {}).get('dirty_state')!r})"
            )
        bound_dataset_sha = bindings.get("dataset_sha256")
        if not bound_dataset_sha or bound_dataset_sha != actual_dm_sha:
            raise PermissionError(
                f"canonical_dataset_manifest.json SHA-256 mismatch vs bindings.dataset_sha256: "
                f"bound={bound_dataset_sha!r} actual={actual_dm_sha}"
            )
        if manifest_hashes.get("canonical_dataset_manifest.json") != actual_dm_sha:
            raise PermissionError(
                "canonical_dataset_manifest.json SHA-256 missing or mismatched in manifest.artifacts.hashes"
            )
        if manifest_hashes.get("parity_report.json") != actual_parity_sha:
            raise PermissionError(
                "parity_report.json SHA-256 missing or mismatched in manifest.artifacts.hashes"
            )
        s417_m = bindings.get("s417_manifest_sha256")
        s417_d = dataset_manifest.get("s417_manifest_sha256")
        if not s417_m or not s417_d or s417_m != s417_d:
            raise PermissionError(
                f"s417_manifest_sha256 missing or mismatched between manifest.json ({s417_m!r}) "
                f"and canonical_dataset_manifest.json ({s417_d!r})"
            )

    verified_files = 2 if verify_hashes else 0
    total_edges = 0
    cutoffs: dict[str, str] = {}
    edge_paths: dict[str, Path] = {}

    for entry in dm_snaps:
        sid = str(entry["snapshot_id"])
        rel_edges = str(entry["edges"])
        edge_path = m1_dir / rel_edges
        if not edge_path.is_file():
            raise FileNotFoundError(f"Missing canonical snapshot edges parquet: {edge_path}")

        if verify_hashes:
            expected_m = manifest_hashes.get(rel_edges)
            expected_d = dm_hashes.get(rel_edges)
            if not expected_m or not expected_d:
                raise PermissionError(f"Missing pinned hash for {rel_edges}")
            if expected_m != expected_d:
                raise PermissionError(f"Hash disagreement between manifest.json and canonical_dataset_manifest.json for {rel_edges}")
            actual = sha256_file(edge_path)
            if actual != expected_m:
                raise PermissionError(f"SHA-256 mismatch for {rel_edges}: expected={expected_m} actual={actual}")
            verified_files += 1

            rel_support = rel_edges.replace("snapshot_edges.parquet", "snapshot_edge_support.parquet")
            support_path = m1_dir / rel_support
            if rel_support in manifest_hashes:
                if not support_path.is_file():
                    raise FileNotFoundError(f"Missing canonical edge support parquet: {support_path}")
                exp_sup = manifest_hashes[rel_support]
                if sha256_file(support_path) != exp_sup:
                    raise PermissionError(f"SHA-256 mismatch for {rel_support}")
                verified_files += 1

        table = pq.read_table(edge_path, columns=["subject_id", "relation_id", "object_id"])
        expected_count = int(entry["edge_count"])
        if table.num_rows != expected_count:
            raise ValueError(
                f"Edge count mismatch for {sid}: parquet={table.num_rows} manifest={expected_count}"
            )
        total_edges += table.num_rows
        cutoffs[sid] = str(entry["cutoff"])
        edge_paths[sid] = edge_path

    if parity.get("edges") is not None and int(parity["edges"]) != total_edges:
        raise PermissionError(f"Parity total edges mismatch: parity={parity['edges']} actual={total_edges}")

    return {
        "m1_dir": str(m1_dir),
        "manifest_sha256": sha256_file(manifest_path),
        "canonical_dataset_manifest_sha256": sha256_file(dataset_manifest_path),
        "parity_report_sha256": sha256_file(parity_path),
        "dataset_sha256": manifest.get("bindings", {}).get("dataset_sha256") or manifest.get("inputs", {}).get("snapshot_hash"),
        "s417_manifest_sha256": manifest.get("bindings", {}).get("s417_manifest_sha256") or dataset_manifest.get("s417_manifest_sha256"),
        "snapshots_verified": len(edge_paths),
        "files_hash_verified": verified_files,
        "total_edges": total_edges,
        "cutoffs": cutoffs,
        "edge_paths": {k: str(v) for k, v in edge_paths.items()},
    }


def load_canonical_s418_snapshots(
    m1_dir: Path,
    *,
    expected_snapshot_ids: tuple[str, ...] = EXPECTED_SNAPSHOT_IDS,
    verify_hashes: bool = True,
) -> dict[str, SnapshotDataset]:
    """Load canonical T01..T10 SnapshotDataset mapping strictly read-only."""
    info = validate_canonical_s418_layout(
        m1_dir,
        expected_snapshot_ids=expected_snapshot_ids,
        verify_hashes=verify_hashes,
    )
    datasets: dict[str, SnapshotDataset] = {}
    for sid, ep_str in sorted(info["edge_paths"].items()):
        rows = pq.read_table(Path(ep_str), columns=["subject_id", "relation_id", "object_id"]).to_pylist()
        triples = sorted((str(r["subject_id"]), str(r["relation_id"]), str(r["object_id"])) for r in rows)
        datasets[sid] = SnapshotDataset.create(sid, triples)
    return datasets


def load_canonical_s418_cutoffs(m1_dir: Path) -> dict[str, str]:
    """Return {snapshot_id: cutoff_iso} from canonical_dataset_manifest.json."""
    dm = _load_json_dict(m1_dir / "canonical_dataset_manifest.json", "canonical_dataset_manifest.json")
    out: dict[str, str] = {}
    for entry in dm.get("snapshots", []):
        sid = entry.get("snapshot_id")
        cutoff = entry.get("cutoff")
        if sid and cutoff:
            out[str(sid)] = str(cutoff)
    return out


def validate_and_resolve_s412_fact_versions(m1_dir: Path, s412_dir: Path) -> dict[str, Any]:
    """Fail-closed double-layer hash pin for upstream S412 fact_versions.parquet (read-only).

    Checks:
    1. s418 manifest.json git.dirty_state is False.
    2. sha256(s412/manifest.json) == s418 bindings.s412_manifest_sha256.
    3. sha256(s412/fact_versions.parquet) == s418 bindings.facts_sha256
       AND == s412 artifacts.hashes['fact_versions.parquet'].
    4. fact_versions.parquet has >0 rows and zero null/blank evidence_observed_at values.
    Preserves s412 git.dirty_state disclosure and summarizes real-data M3 label limits.
    """
    s418_manifest = _load_json_dict(m1_dir / "manifest.json", "s418 manifest.json")
    if s418_manifest.get("git", {}).get("dirty_state") is not False:
        raise PermissionError(
            f"Canonical M1 manifest git.dirty_state must be False (got={s418_manifest.get('git', {}).get('dirty_state')!r})"
        )

    s418_bindings = s418_manifest.get("bindings") or {}
    expected_s412_manifest_sha = s418_bindings.get("s412_manifest_sha256")
    expected_facts_sha = s418_bindings.get("facts_sha256")
    if not expected_s412_manifest_sha or not expected_facts_sha:
        raise PermissionError("s418 manifest.json missing bindings.s412_manifest_sha256 or bindings.facts_sha256")

    s412_manifest_path = s412_dir / "manifest.json"
    s412_manifest = _load_json_dict(s412_manifest_path, "s412 manifest.json")
    actual_s412_manifest_sha = sha256_file(s412_manifest_path)
    if actual_s412_manifest_sha != expected_s412_manifest_sha:
        raise PermissionError(
            f"s412/manifest.json SHA-256 mismatch vs s418 bindings.s412_manifest_sha256: "
            f"expected={expected_s412_manifest_sha} actual={actual_s412_manifest_sha}"
        )

    s412_pinned_fv_sha = (s412_manifest.get("artifacts") or {}).get("hashes", {}).get("fact_versions.parquet")
    if not s412_pinned_fv_sha:
        raise PermissionError("s412 manifest.json missing artifacts.hashes['fact_versions.parquet']")

    fv_path = s412_dir / "fact_versions.parquet"
    if not fv_path.is_file():
        raise FileNotFoundError(f"Missing S412 fact_versions.parquet: {fv_path}")
    actual_fv_sha = sha256_file(fv_path)
    if actual_fv_sha != expected_facts_sha or actual_fv_sha != s412_pinned_fv_sha:
        raise PermissionError(
            f"fact_versions.parquet SHA-256 mismatch: actual={actual_fv_sha} "
            f"s418_binding={expected_facts_sha} s412_manifest={s412_pinned_fv_sha}"
        )

    table = pq.read_table(fv_path)
    if table.num_rows <= 0:
        raise ValueError(f"fact_versions.parquet is empty: {fv_path}")
    if "evidence_observed_at" not in table.column_names:
        raise ValueError(f"fact_versions.parquet missing required column 'evidence_observed_at': {fv_path}")

    obs_vals = table["evidence_observed_at"].to_pylist()
    null_obs = sum(1 for v in obs_vals if v is None or not str(v).strip())
    if null_obs > 0:
        raise ValueError(f"fact_versions.parquet has {null_obs} null/blank evidence_observed_at rows")

    def _counts(col: str) -> dict[str, int]:
        if col not in table.column_names:
            return {}
        out: dict[str, int] = {}
        for v in table[col].to_pylist():
            k = "NULL" if v is None or not str(v).strip() else str(v).strip().upper()
            out[k] = out.get(k, 0) + 1
        return out

    def _non_null(col: str) -> int:
        if col not in table.column_names:
            return 0
        return sum(1 for v in table[col].to_pylist() if v is not None and str(v).strip() != "")

    rev_counts = _counts("revision_type")
    status_counts = _counts("assertion_status")
    non_null_valid_to = _non_null("valid_to")
    non_null_supersedes = _non_null("supersedes_version_id")
    has_replace_or_decay = (
        rev_counts.get("RETRACT", 0) > 0
        or rev_counts.get("SUPERSEDE", 0) > 0
        or rev_counts.get("REPLACE", 0) > 0
        or status_counts.get("NEGATED", 0) > 0
        or non_null_valid_to > 0
        or non_null_supersedes > 0
    )
    return {
        "fact_versions_path": str(fv_path),
        "fact_versions_sha256": actual_fv_sha,
        "s412_manifest_sha256": actual_s412_manifest_sha,
        "s412_dirty_state": bool(s412_manifest.get("git", {}).get("dirty_state", True)),
        "s418_dirty_state": False,
        "corroboration_model": (s412_manifest.get("config") or {}).get("corroboration_model"),
        "row_count": int(table.num_rows),
        "null_evidence_observed_at": 0,
        "revision_type_counts": rev_counts,
        "assertion_status_counts": status_counts,
        "non_null_valid_to": int(non_null_valid_to),
        "non_null_supersedes_version_id": int(non_null_supersedes),
        "m3_auditor_real_data_limit": (
            "MULTI_LABEL_AVAILABLE" if has_replace_or_decay else "RETAIN_OR_ABSTAIN_ONLY_NO_REPLACE_DECAY"
        ),
    }
