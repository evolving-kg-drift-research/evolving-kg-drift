"""Fail-closed W8 Locked Run CLI (docs/gates_and_freeze.md:77-85).

Enforces all W7 freeze prerequisites before touching locked evaluation artifacts:
1. data/manifests/w7_freeze.yaml must exist.
2. configs/protocol_v1.yaml protocol_version must NOT contain 'draft'.
3. scripts/verify_w7.py --ci must pass with zero errors.
4. Git working tree must be clean (no uncommitted edits).
5. B1b-GateCert certificate must be PASS_READY_FOR_W7_FREEZE (mode='production').
6. Appends an immutable record to out_dir/w8_access_log.jsonl BEFORE computing metrics.
"""

from __future__ import annotations

import argparse
import json
import subprocess
import sys
from pathlib import Path
from typing import Any

import yaml

from kg_pipeline.hashing import sha256_file, utc_now_iso
from src.experiments.prod_m2_m3_m4 import run_prod_m2_m3_m4


def assert_w8_locked_prerequisites(
    *,
    repo_root: Path,
    freeze_manifest_path: Path,
    cert_path: Path,
) -> dict[str, Any]:
    """Fail-closed check of all W7 freeze prerequisites before W8 locked execution."""
    if not freeze_manifest_path.is_file():
        raise PermissionError(f"W8 BLOCKED: missing W7 freeze manifest: {freeze_manifest_path}")

    proto_path = repo_root / "configs" / "protocol_v1.yaml"
    if not proto_path.is_file():
        raise PermissionError(f"W8 BLOCKED: missing protocol_v1.yaml: {proto_path}")
    proto = yaml.safe_load(proto_path.read_text(encoding="utf-8")) or {}
    pver = str(proto.get("protocol_version") or "")
    if not pver or "draft" in pver.lower():
        raise PermissionError(f"W8 BLOCKED: protocol_version is still draft ({pver!r}); freeze W7 first.")

    if not cert_path.is_file():
        raise PermissionError(f"W8 BLOCKED: missing production M1 gate certificate: {cert_path}")
    cert = json.loads(cert_path.read_text(encoding="utf-8"))
    if cert.get("status") != "PASS_READY_FOR_W7_FREEZE" or cert.get("scientific_certified") is not True:
        raise PermissionError(
            f"W8 BLOCKED: M1 certificate is not PASS_READY_FOR_W7_FREEZE (status={cert.get('status')})"
        )

    dirty = subprocess.check_output(["git", "status", "--porcelain"], cwd=repo_root, text=True).strip()
    if dirty:
        raise PermissionError("W8 BLOCKED: git working tree is dirty; commit/tag clean state before locked run.")

    w7_proc = subprocess.run(
        [sys.executable, str(repo_root / "scripts" / "verify_w7.py"), "--ci"],
        cwd=repo_root,
        capture_output=True,
        text=True,
    )
    if w7_proc.returncode != 0:
        raise PermissionError(f"W8 BLOCKED: verify_w7.py --ci failed:\n{w7_proc.stdout}\n{w7_proc.stderr}")

    commit = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=repo_root, text=True).strip()
    return {
        "protocol_version": pver,
        "git_commit": commit,
        "freeze_manifest_sha256": sha256_file(freeze_manifest_path),
        "cert_sha256": sha256_file(cert_path),
    }


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--repo-root", type=Path, default=Path("."))
    ap.add_argument("--m1-dir", type=Path, required=True)
    ap.add_argument("--cert-path", type=Path, required=True)
    ap.add_argument("--freeze-manifest", type=Path, default=Path("data/manifests/w7_freeze.yaml"))
    ap.add_argument("--config", type=Path, default=Path("configs/prod_m2_m3_m4_v1.yaml"))
    ap.add_argument("--out-dir", type=Path, required=True)
    ap.add_argument("--workers", type=int, default=8)
    ap.add_argument("--sensitivity-epochs", type=str, default="300,400,500")
    args = ap.parse_args()

    prereq = assert_w8_locked_prerequisites(
        repo_root=args.repo_root,
        freeze_manifest_path=args.freeze_manifest,
        cert_path=args.cert_path,
    )

    args.out_dir.mkdir(parents=True, exist_ok=True)
    access_log = args.out_dir / "w8_access_log.jsonl"
    with access_log.open("a", encoding="utf-8") as fh:
        fh.write(
            json.dumps(
                {
                    "event": "W8_LOCKED_RUN_START",
                    "timestamp_utc": utc_now_iso(),
                    "m1_dir": str(args.m1_dir),
                    **prereq,
                },
                ensure_ascii=False,
            )
            + "\n"
        )

    sens_eps = tuple(int(x.strip()) for x in args.sensitivity_epochs.split(",") if x.strip())
    manifest = run_prod_m2_m3_m4(
        mode="production_certified",
        repo_root=args.repo_root,
        out_dir=args.out_dir,
        config_path=args.config,
        dryrun_dir=args.m1_dir,
        cert_path=args.cert_path,
        sensitivity_epochs=sens_eps,
        workers=args.workers,
    )
    print(f"W8_LOCKED_RUN_DONE experiment_id={manifest['experiment_id']} certified={manifest['scientific_certification']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
