"""MAJ-01 remediation: build traceable manifest covering 9/9 sources and 19/19 artifacts.

Does not overwrite outputs/m2_ext_audit/20261222_1a4fb912/manifest.json or any
original evidence file. Writes the updated manifest to
outputs/m2_ext_audit/20261222_remediation/manifest.json with explicit lineage.
"""

from __future__ import annotations

import hashlib
import json
import platform
import re
import subprocess
from datetime import datetime, timezone
from pathlib import Path

import psutil

ORIG_CODE = Path("research_notes/M2-EXT-AUDIT/20261222_1a4fb912")
ORIG_OUT = Path("outputs/m2_ext_audit/20261222_1a4fb912")
REM_OUT = Path("outputs/m2_ext_audit/20261222_remediation")
E = Path("outputs/ext_20261221_v1")
B = Path("outputs/b1_dev_screen_20261215_v1")
EXT = ("WN18RR", "FACT", "RELATION")
INT = ("T01", "T02", "T05")
HEAD = "cf061293b92d2b5525f9273a83cc3cfa8afa4aaf"
SEEDS = [13, 37, 101]

ORIG_MANIFEST_SHA = "c71ea06104f3d0ba238ce793c7eb5a8969350a010fb0f84b4f6567ded43f15a1"
ORIG_REPORT_SHA = "27e11d25808229f60f4239689ea1993b53fb3949b97dcf4fb6535a12769b36ef"
ORIG_FREEZE_SHA = "56539eb07dd9b657d0eed38bece1e23ba563b7a96e03a8d459c3233fdca82701"
ORIG_SPLIT_SHA = "f60c20b5f6f91e7daf0624967a07cb58a085b61bd80a33a3fd3619b2d54701eb"
P1_CODE_SHA = "2b9e347b1ce7dfda77f725a8b99864aec184d6c4dee6b057fdadc6ad006c4067"
P1_JSON_SHA = "14abf0db5b8751fc716023a80783cc0638f2894fd56136b3ab0c22b3f7d5b49d"

SOURCE_FILES = (
    "audit.py",
    "parquet_check.py",
    "measure.py",
    "pilot.py",
    "protocol.md",
    "check_internal.py",
    "p1_check.py",
    "review.py",
    "manifest.py",
)

ARTIFACT_FILES = (
    "verified.json",
    "parquet.json",
    "p25.json",
    "internal_check.json",
    "p1_check.json",
    "roles.json",
    "freeze.json",
    "pilot.json",
    "absolute_mse.csv",
    "negative.csv",
    "evaluation.csv",
    "REPORT.md",
    "dev03.json",
    *(ds + ".npz" for ds in EXT + INT),
)

if not __debug__:
    raise RuntimeError("Assertions required")


def guard(path: Path) -> Path:
    p = Path(path)
    assert ".." not in p.parts and not re.search(
        r"T07(?!\d)|locked_test|D6-D10", str(p), re.I
    )
    for q in [p, *p.parents]:
        assert not q.is_symlink() and not (
            q.exists() and getattr(q.stat(), "st_file_attributes", 0) & 1024
        )
    return p


def digest(path: Path) -> str:
    with guard(path).open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def hj(value: object) -> str:
    payload = json.dumps(
        value, sort_keys=True, ensure_ascii=False, separators=(",", ":")
    ).encode("utf-8")
    return hashlib.sha256(payload).hexdigest()


def get(path: Path) -> dict:
    return json.loads(guard(path).read_bytes())


def put(path: Path, value: dict) -> None:
    guard(path).parent.mkdir(exist_ok=True, parents=True)
    with path.open("x", encoding="utf-8", newline="\n") as f:
        json.dump(value, f, ensure_ascii=False, sort_keys=True, allow_nan=False)
        f.write("\n")


def main() -> None:
    head = (
        subprocess.check_output(["git", "--no-optional-locks", "rev-parse", "HEAD"])
        .decode()
        .strip()
    )
    assert head == HEAD, f"Unexpected HEAD: {head}"

    # Verify original evidence bundle is untouched.
    assert digest(ORIG_OUT / "manifest.json") == ORIG_MANIFEST_SHA
    assert digest(ORIG_OUT / "REPORT.md") == ORIG_REPORT_SHA
    assert digest(ORIG_OUT / "freeze.json") == ORIG_FREEZE_SHA
    assert digest(ORIG_OUT / "roles.json") == ORIG_SPLIT_SHA
    assert digest(ORIG_CODE / "p1_check.py") == P1_CODE_SHA
    assert digest(ORIG_OUT / "p1_check.json") == P1_JSON_SHA

    orig_manifest = get(ORIG_OUT / "manifest.json")
    frozen = get(ORIG_OUT / "freeze.json")
    assert frozen["split_sha"] == ORIG_SPLIT_SHA
    assert get(ORIG_OUT / "pilot.json")["lock"] == ORIG_FREEZE_SHA

    p1_payload = get(ORIG_OUT / "p1_check.json")
    assert p1_payload["code"] == P1_CODE_SHA
    assert p1_payload["inputs"] == digest(ORIG_OUT / "verified.json")

    inputs = get(ORIG_OUT / "verified.json")["hashes"]
    parent = []
    for p in (E / "e3/manifest.json", B / "manifest.json"):
        assert digest(p) == inputs[p.as_posix()]
        parent.append(get(p)["inputs"])

    # Exhaustively cover 9/9 source files and 19/19 artifact files.
    actual_sources = {p.name for p in ORIG_CODE.iterdir() if p.is_file()}
    assert set(SOURCE_FILES) == actual_sources and len(SOURCE_FILES) == 9
    actual_artifacts = {
        p.name
        for p in ORIG_OUT.iterdir()
        if p.is_file() and p.name != "manifest.json"
    }
    assert set(ARTIFACT_FILES) == actual_artifacts and len(ARTIFACT_FILES) == 19

    code = {k: digest(ORIG_CODE / k) for k in SOURCE_FILES}
    artifacts = {k: digest(ORIG_OUT / k) for k in ARTIFACT_FILES}

    # Confirm all previously recorded hashes match byte-for-byte.
    for k, v in orig_manifest["config"]["source_hashes"].items():
        assert code[k] == v, f"Source hash mismatch for {k}"
    for k, v in orig_manifest["artifacts"]["hashes"].items():
        assert artifacts[k] == v, f"Artifact hash mismatch for {k}"

    cfg = dict(
        frozen=frozen["config_hash"],
        source_hashes=code,
        split=frozen["split_sha"],
        boot=4096,
        bootstrap_seed=20261222,
        KGE_seeds=SEEDS,
        certification=False,
    )
    config_hash = hj(cfg)
    lineage = {
        key: hj([m[key] for m in parent])
        for key in ("snapshot_hash", "entity_map_hash", "relation_map_hash")
    }
    lineage.update(config_hash=config_hash, data_hash=hj(inputs), query_hash=None)

    stamp = datetime.now(timezone.utc).isoformat()
    manifest = dict(
        experiment_id="m2_ext_audit_20261222_1a4fb912_maj01",
        protocol_version="research-only-p4-v1",
        git=dict(commit=HEAD, dirty_state=True),
        git_commit=HEAD,
        dirty_state=True,
        source_dir=ORIG_CODE.as_posix(),
        artifact_dir=ORIG_OUT.as_posix(),
        supersedes=dict(
            manifest_path=(ORIG_OUT / "manifest.json").as_posix(),
            manifest_sha256=ORIG_MANIFEST_SHA,
            previous_config_hash=orig_manifest["config_hash"],
            previous_output_hash=orig_manifest["output_hash"],
            added_source_hashes=["p1_check.py"],
            added_artifact_hashes=["p1_check.json"],
            reason="MAJ-01: include P1 verification script and output artifact in manifest hashes",
        ),
        config=cfg,
        config_hash=config_hash,
        inputs=lineage,
        seed=20261222,
        kge_seeds=SEEDS,
        environment=dict(
            python=platform.python_version(),
            os=platform.platform(),
            numpy=frozen["numpy"],
            WSL2=get(ORIG_OUT / "internal_check.json")["python"],
            pyarrow=get(ORIG_OUT / "parquet.json")["pyarrow"],
        ),
        hardware=dict(
            cpu=platform.processor(),
            ram=psutil.virtual_memory().total,
        ),
        access=dict(
            state="dev",
            timestamp=stamp,
            actor_or_runner="Antigravity gemini-4-neon high task_f067c8c668a7",
        ),
        artifacts=dict(hashes=artifacts),
        output_hash=hj(artifacts),
        certification=False,
        status="research observations, no production certification",
    )

    out_path = REM_OUT / "manifest.json"
    put(out_path, manifest)

    # Full 100% internal and on-disk hash verification.
    record = get(out_path)
    assert len(record["config"]["source_hashes"]) == 9
    assert len(record["artifacts"]["hashes"]) == 19
    assert all(
        digest(ORIG_CODE / k) == v
        for k, v in record["config"]["source_hashes"].items()
    )
    assert all(
        digest(ORIG_OUT / k) == v for k, v in record["artifacts"]["hashes"].items()
    )
    assert record["config_hash"] == hj(record["config"]) == record["inputs"]["config_hash"]
    assert record["output_hash"] == hj(record["artifacts"]["hashes"])
    assert record["inputs"]["data_hash"] == orig_manifest["inputs"]["data_hash"]
    assert record["inputs"]["snapshot_hash"] == orig_manifest["inputs"]["snapshot_hash"]
    assert record["inputs"]["entity_map_hash"] == orig_manifest["inputs"]["entity_map_hash"]
    assert record["inputs"]["relation_map_hash"] == orig_manifest["inputs"]["relation_map_hash"]

    print(
        json.dumps(
            dict(
                manifest_path=out_path.as_posix(),
                manifest_sha256=digest(out_path),
                source_count=len(record["config"]["source_hashes"]),
                artifact_count=len(record["artifacts"]["hashes"]),
                config_hash=record["config_hash"],
                output_hash=record["output_hash"],
                previous_config_hash=orig_manifest["config_hash"],
                previous_output_hash=orig_manifest["output_hash"],
            ),
            indent=2,
        )
    )


if __name__ == "__main__":
    main()
