"""Seal M2-EXT-P3 Phase 0 r3 manifest without modifying r2 or forbidden paths."""

from __future__ import annotations

import hashlib
import json
import sys
from datetime import datetime, timezone
from pathlib import Path
from typing import Any

REPO_ROOT = Path(__file__).resolve().parents[3]
PHASE2_DIR = REPO_ROOT / "research_notes/M2-EXT-P3/phase2"
if str(PHASE2_DIR) not in sys.path:
    sys.path.insert(0, str(PHASE2_DIR))

import graphs_p3  # noqa: E402

R2_DIR = REPO_ROOT / "outputs/m2_ext_p3/phase0_20261222_r2"
R3_OUT_DIR = REPO_ROOT / "outputs/m2_ext_p3/phase0_20261223_r3"
R3_TRACKED_DIR = REPO_ROOT / "research_notes/M2-EXT-P3/phase0_r3"

PINNED_TRACKED_AND_SHARED = {
    "src/drift/crossfit.py": "9c30e73e549ebb0a25a0aeea0fa092784ddf33451bd59a9df00452044eb9dbbd",
    "src/kge/math_utils.py": "8cc3d76add670a69cf464918f7ca95d32fb88136be0c2fbb770b2a6809efc485",
    "src/kge/model.py": "d7da25763b14c717e777e9396df88ed626071c20f4385b5574338546bdf60308",
    "src/kg_pipeline/hashing.py": "6145d9d74d3a17bf20d8e35f2eccb6f982f7f4dd936036f8b88441270eb7259b",
    "research_notes/M2-B5-20261213/measurement/run_a1_screening.py": "cf39978215d16e8f1e70c00841cf61b048195288ae12668017c8da79081161ae",
    "research_notes/M2-EXT-20261221/engine.py": "515b77cfd5abdc61f0ae5d6472bdc3ac50cbbe5499e7c16f90064fad4eaccd6e",
    "research_notes/M2-GPU12-20261220/device.py": "0bff11417d832d68aefe86ce53cdd3ec981182986dbf4e17a1cbfafbffee4d40",
    "research_notes/M2-GPU12-20261220/transe.cu": "94add7341ca16a6faf2572d315c5328a736cdaf02f36401b204b0d666b7dfbc5",
}


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for block in iter(lambda: f.read(1048576), b""):
            h.update(block)
    return h.hexdigest()


def file_entry(path: Path) -> dict[str, Any]:
    return {
        "sha256": sha256_file(path),
        "size_bytes": path.stat().st_size,
    }


def write_json_atomic(path: Path, payload: dict[str, Any]) -> None:
    tmp = path.with_suffix(path.suffix + ".tmp")
    raw = json.dumps(payload, ensure_ascii=False, sort_keys=True, indent=2, allow_nan=False) + "\n"
    with tmp.open("w", encoding="utf-8", newline="\n") as f:
        f.write(raw)
        f.flush()
    tmp.replace(path)


def verify_and_build_manifest() -> dict[str, Any]:
    versions = graphs_p3.check_environment()
    # 1. Verify r2 untouched
    r2_expected = {
        "protocol.md": graphs_p3.EXPECTED_R2_PROTOCOL_SHA,
        "inventory.json": graphs_p3.EXPECTED_R2_INVENTORY_SHA,
        "manifest.json": graphs_p3.EXPECTED_R2_MANIFEST_SHA,
    }
    r2_entries: dict[str, Any] = {}
    for name, exp_sha in r2_expected.items():
        p = R2_DIR / name
        got = sha256_file(p)
        if got != exp_sha:
            raise ValueError(f"r2 artifact modified: {name} got={got} exp={exp_sha}")
        r2_entries[p.relative_to(REPO_ROOT).as_posix()] = file_entry(p)

    # 2. Verify pinned code files
    code_entries: dict[str, Any] = {}
    for rel, exp_sha in sorted(PINNED_TRACKED_AND_SHARED.items()):
        p = REPO_ROOT / rel
        got = sha256_file(p)
        if got != exp_sha:
            raise ValueError(f"Pinned code SHA mismatch: {rel} got={got} exp={exp_sha}")
        code_entries[rel] = file_entry(p)

    # Record .gitattributes worktree delta transparently (read-only)
    r2_manifest = json.loads((R2_DIR / "manifest.json").read_bytes())
    r2_gitattr_sha = r2_manifest["reference_sources"]["files"][".gitattributes"]["sha256"]
    wt_gitattr_sha = sha256_file(REPO_ROOT / ".gitattributes")

    # 3. Verify all untracked inputs used in r3
    pins = graphs_p3.load_pins(REPO_ROOT)
    untracked_entries: dict[str, Any] = {
        "outputs/m2_ext_p3/phase1_20261222/manifest.json": file_entry(
            REPO_ROOT / "outputs/m2_ext_p3/phase1_20261222/manifest.json"
        ),
        "outputs/m2_ext_audit/20261222_1a4fb912/roles.json": file_entry(
            REPO_ROOT / "outputs/m2_ext_audit/20261222_1a4fb912/roles.json"
        ),
    }
    for ds in ("FACT", "WN18RR"):
        for fname in ("edges.parquet", "entities.json", "relations.json"):
            rel = f"outputs/ext_20261221_v1/e1/{ds}/{fname}"
            p = REPO_ROOT / rel
            if sha256_file(p) != pins[rel]:
                raise ValueError(f"Untracked input SHA mismatch: {rel}")
            untracked_entries[rel] = file_entry(p)
        for i in range(0, 16, 2):
            for kind in ("base", "growth"):
                rel = f"outputs/ext_20261221_v1/e3/{ds}-{i:02}_{kind}-0.receipt"
                p = REPO_ROOT / rel
                if sha256_file(p) != pins[rel]:
                    raise ValueError(f"E3 receipt SHA mismatch: {rel}")
                untracked_entries[rel] = file_entry(p)

    # 4. Run full graphs_p3 verification
    verification = graphs_p3.verify_all(REPO_ROOT)

    # 5. Record r3 protocol & graphs_p3.py
    proto_path = R3_OUT_DIR / "protocol.md"
    if not proto_path.is_file():
        raise FileNotFoundError(f"Missing approved r3 protocol: {proto_path}")
    graphs_path = PHASE2_DIR / "graphs_p3.py"

    # Mirror approved protocol to tracked folder without changing a single byte
    R3_TRACKED_DIR.mkdir(parents=True, exist_ok=True)
    proto_bytes = proto_path.read_bytes()
    tracked_proto = R3_TRACKED_DIR / "protocol.md"
    if not tracked_proto.exists() or tracked_proto.read_bytes() != proto_bytes:
        tracked_proto.write_bytes(proto_bytes)

    manifest: dict[str, Any] = {
        "schema_version": "m2-ext-p3-phase0-manifest-v3",
        "protocol_version": "m2-ext-p3-phase0-prereg-v3",
        "experiment_id": "m2_ext_p3_phase0_20261223_r3",
        "sealed_at_utc": datetime.now(timezone.utc).isoformat(),
        "status": "approved_r3_sealed_pending_independent_impl_review_before_pilot",
        "owner_approval": {
            "item": 28,
            "events": ["e498", "e533", "e572"],
            "design_source": "ctx_9d465f6ce4d4 (superseding corresponding sections of ctx_e7abb752232f)",
            "design_review": "ctx_b4b6d73cb745 (PASS)",
            "main_matrix_models": 168,
            "wn18rr_1170_policy": "ram_only_sensitivity_excluded_from_168",
            "fact_822_policy": "exploratory_aggregate_no_causal_h1_threshold",
        },
        "environment": {
            "pythonpath": ".cache/p2-deps",
            "python": versions[0],
            "numpy": versions[1],
            "pyarrow": versions[2],
            "flags": ["-B", "no -O"],
            "cuda_visible_devices_during_seal": "",
        },
        "artifacts": {
            "outputs/m2_ext_p3/phase0_20261223_r3/protocol.md": file_entry(proto_path),
            "research_notes/M2-EXT-P3/phase0_r3/protocol.md": file_entry(tracked_proto),
            "research_notes/M2-EXT-P3/phase2/graphs_p3.py": file_entry(graphs_path),
        },
        "supersedes_r2_preserved_intact": r2_entries,
        "pinned_code": code_entries,
        "untracked_inputs_pinned": untracked_entries,
        "worktree_delta_notes": {
            ".gitattributes": {
                "r2_original_repo_dirty_sha256": r2_gitattr_sha,
                "worktree_clean_sha256": wt_gitattr_sha,
                "matches_r2_dirty_copy": r2_gitattr_sha == wt_gitattr_sha,
                "note": "Original repo dirty .gitattributes left untouched; worktree uses clean branch copy.",
            }
        },
        "verified_graphs_and_budget": verification,
        "matrix_contract": {
            "datasets": {"WN18RR": "primary", "FACT": "exploratory"},
            "blocks": [0, 1, 2, 3],
            "seeds": [13, 37, 101],
            "seed_pairs": [[13, 37], [37, 101], [101, 13]],
            "arms": [
                "P3-Base",
                "P3-Init",
                "P3-Neg",
                "P3-Batch",
                "P3-FullRetrain",
                "P3-Edge-Base",
                "P3-Edge-Retrain",
            ],
            "neg_mode": "edge_keyed",
            "dim": 64,
            "epochs_full": 400,
            "epochs_pilot": 20,
            "dtype": "float64",
            "model": "TransE-L2",
            "total_models": 168,
        },
        "safety_flags": {
            "certification": False,
            "pilot_executed": False,
            "gpu_executed": False,
            "training_executed": False,
            "forbidden_paths_touched": False,
            "r2_modified": False,
            "independent_review_required_before_pilot": True,
        },
    }
    return manifest


def main() -> None:
    manifest = verify_and_build_manifest()
    write_json_atomic(R3_OUT_DIR / "manifest.json", manifest)
    write_json_atomic(R3_TRACKED_DIR / "manifest.json", manifest)
    print(
        json.dumps(
            {
                "manifest_out_sha256": sha256_file(R3_OUT_DIR / "manifest.json"),
                "manifest_tracked_sha256": sha256_file(R3_TRACKED_DIR / "manifest.json"),
                "protocol_sha256": manifest["artifacts"][
                    "outputs/m2_ext_p3/phase0_20261223_r3/protocol.md"
                ]["sha256"],
                "untracked_inputs_count": len(manifest["untracked_inputs_pinned"]),
            },
            sort_keys=True,
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
