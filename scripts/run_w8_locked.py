"""Fail-closed W8 Locked Run CLI (docs/gates_and_freeze.md:77-85).

Enforces all W7 freeze prerequisites before touching locked evaluation artifacts:
1. data/manifests/w7_freeze.yaml must exist.
2. configs/protocol_v1.yaml protocol_version must NOT contain 'draft'.
3. Git tag 'protocol-v1-frozen' must exist and scripts/verify_w7.py (strict, no --ci) must pass.
4. Git working tree must be clean (no uncommitted edits).
5. M1 gate certificate must be PASS_READY_FOR_W7_FREEZE (or PASS_WITH_DESCRIPTIVE_G2 with explicit AMEND-2026-013 opt-in).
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

from kg_pipeline.canonical_m1_adapter import validate_and_resolve_s412_fact_versions
from kg_pipeline.hashing import sha256_file, sha256_json, utc_now_iso
from scripts.build_w7_freeze_manifest import canonical_panel_lock
from src.experiments.prod_m2_m3_m4 import _check_output_dir_clean, _resolve_repo_path, run_prod_m2_m3_m4


def assert_w8_locked_prerequisites(
    *,
    repo_root: Path,
    freeze_manifest_path: Path,
    cert_path: Path,
    m1_layout: str = "legacy",
    allow_descriptive_g2: bool = False,
    amendment_path: Path | None = None,
    m1_dir: Path | None = None,
    s412_dir: Path | None = None,
) -> dict[str, Any]:
    """Fail-closed check of all W7 freeze prerequisites before W8 locked execution."""
    if m1_layout not in ("legacy", "canonical_s418"):
        raise ValueError(f"Unsupported m1_layout: {m1_layout!r}")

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
    semantic = {k: v for k, v in cert.items() if k not in ("evaluated_at_utc", "certificate_sha256")}
    if (
        cert.get("mode") != "production"
        or cert.get("blockers")
        or cert.get("certificate_sha256") != sha256_json(semantic)
    ):
        raise PermissionError(
            f"W8 BLOCKED: M1 certificate failed integrity/mode/blocker check (status={cert.get('status')})"
        )

    cert_status = str(cert.get("status") or "")
    amendment_id: str | None = str(cert["amendment_id"]) if cert.get("amendment_id") else None
    sci_certified = cert.get("scientific_certified")
    if cert_status == "PASS_READY_FOR_W7_FREEZE" and sci_certified is True:
        pass
    elif cert_status == "PASS_WITH_DESCRIPTIVE_G2":
        if not allow_descriptive_g2:
            raise PermissionError(
                "W8 BLOCKED: M1 certificate is PASS_WITH_DESCRIPTIVE_G2; requires --allow-descriptive-g2."
            )
        if m1_layout != "canonical_s418" or cert.get("m1_layout") != "canonical_s418":
            raise PermissionError(
                "W8 BLOCKED: PASS_WITH_DESCRIPTIVE_G2 requires --m1-layout canonical_s418."
            )
        if amendment_id != "AMEND-2026-013":
            raise PermissionError(
                f"W8 BLOCKED: PASS_WITH_DESCRIPTIVE_G2 requires amendment_id='AMEND-2026-013' (got={amendment_id!r})."
            )
        if cert.get("g1_status") != "PASS":
            raise PermissionError(
                f"W8 BLOCKED: PASS_WITH_DESCRIPTIVE_G2 requires g1_status='PASS' (got={cert.get('g1_status')!r})."
            )
        if sci_certified is not False:
            raise PermissionError(
                "W8 BLOCKED: PASS_WITH_DESCRIPTIVE_G2 must declare scientific_certified=False."
            )
        am_path = amendment_path if amendment_path is not None else (repo_root / "amendments" / "AMEND-2026-013.yaml")
        if not am_path.is_file():
            raise PermissionError(f"W8 BLOCKED: missing amendment file: {am_path}")
        am_doc = yaml.safe_load(am_path.read_text(encoding="utf-8")) or {}
        if am_doc.get("amendment_id") != "AMEND-2026-013" or am_doc.get("status") != "APPROVED":
            raise PermissionError(
                f"W8 BLOCKED: AMEND-2026-013 is not APPROVED (status={am_doc.get('status')!r})."
            )
    else:
        raise PermissionError(
            f"W8 BLOCKED: M1 certificate is not PASS_READY_FOR_W7_FREEZE (status={cert_status})"
        )

    dirty = subprocess.check_output(["git", "status", "--porcelain"], cwd=repo_root, text=True).strip()
    if dirty:
        raise PermissionError("W8 BLOCKED: git working tree is dirty; commit/tag clean state before locked run.")

    freeze_tag = "protocol-v1-frozen"
    tag_out = subprocess.check_output(["git", "tag", "--list", freeze_tag], cwd=repo_root, text=True).strip()
    if tag_out != freeze_tag:
        raise PermissionError(f"W8 BLOCKED: required git tag {freeze_tag!r} does not exist.")

    w7_proc = subprocess.run(
        [sys.executable, "-B", str(repo_root / "scripts" / "verify_w7.py")],
        cwd=repo_root,
        capture_output=True,
        text=True,
    )
    if w7_proc.returncode != 0:
        raise PermissionError(f"W8 BLOCKED: verify_w7.py failed:\n{w7_proc.stdout}\n{w7_proc.stderr}")

    fv_meta: dict[str, Any] | None = None
    if m1_layout == "canonical_s418" and (s412_dir is None or m1_dir is None):
        raise PermissionError(
            "W8 BLOCKED: --m1-layout canonical_s418 requires both --m1-dir and --s412-dir."
        )
    if s412_dir is not None:
        if m1_layout != "canonical_s418" or m1_dir is None:
            raise PermissionError("W8 BLOCKED: --s412-dir requires --m1-layout canonical_s418 and --m1-dir.")
        fv_meta = validate_and_resolve_s412_fact_versions(m1_dir, s412_dir)

    commit = subprocess.check_output(["git", "rev-parse", "HEAD"], cwd=repo_root, text=True).strip()
    out: dict[str, Any] = {
        "protocol_version": pver,
        "freeze_tag": freeze_tag,
        "git_commit": commit,
        "freeze_manifest_sha256": sha256_file(freeze_manifest_path),
        "cert_sha256": sha256_file(cert_path),
        "m1_layout": m1_layout,
        "allow_descriptive_g2": allow_descriptive_g2,
        "cert_status": cert_status,
        "scientific_certified": sci_certified,
        "amendment_id": amendment_id,
    }
    if fv_meta is not None:
        out.update(
            {
                "s412_dir": str(s412_dir),
                "s412_manifest_sha256": fv_meta["s412_manifest_sha256"],
                "facts_sha256": fv_meta["fact_versions_sha256"],
                "s412_dirty_state": fv_meta["s412_dirty_state"],
                "m3_auditor_real_data_limit": fv_meta["m3_auditor_real_data_limit"],
            }
        )
    return out


def main() -> int:
    ap = argparse.ArgumentParser(description=__doc__)
    ap.add_argument("--repo-root", type=Path, default=Path("."))
    ap.add_argument("--m1-dir", type=Path, required=True)
    ap.add_argument("--cert-path", type=Path, required=True)
    ap.add_argument("--freeze-manifest", type=Path, default=Path("data/manifests/w7_freeze.yaml"))
    ap.add_argument("--config", type=Path, default=Path("configs/prod_m2_m3_m4_v1.yaml"))
    ap.add_argument("--out-dir", type=Path, required=True)
    ap.add_argument("--workers", type=int, default=8)
    ap.add_argument("--sensitivity-epochs", type=str, default="400")
    ap.add_argument("--m1-layout", choices=["legacy", "canonical_s418"], default="legacy")
    ap.add_argument("--allow-descriptive-g2", action="store_true", default=False)
    ap.add_argument("--s412-dir", type=Path, default=None)
    args = ap.parse_args()

    freeze_manifest_path = _resolve_repo_path(args.repo_root, args.freeze_manifest)
    config_path = _resolve_repo_path(args.repo_root, args.config)

    prereq = assert_w8_locked_prerequisites(
        repo_root=args.repo_root,
        freeze_manifest_path=freeze_manifest_path,
        cert_path=args.cert_path,
        m1_layout=args.m1_layout,
        allow_descriptive_g2=args.allow_descriptive_g2,
        m1_dir=args.m1_dir,
        s412_dir=args.s412_dir,
    )
    _check_output_dir_clean(args.out_dir)

    sens_eps = tuple(int(x.strip()) for x in args.sensitivity_epochs.split(",") if x.strip())
    resolved = yaml.safe_load(config_path.read_bytes())
    resolved["backbone"]["sensitivity_epochs"] = list(sens_eps)
    resolved["workers"] = args.workers
    if args.m1_layout == "canonical_s418":
        frozen = yaml.safe_load(freeze_manifest_path.read_bytes())
        actual = canonical_panel_lock(args.m1_dir)
        actual["m1_manifest_sha256"] = sha256_file(args.m1_dir / "manifest.json")
        actual["runner_config_sha256"] = sha256_file(config_path)
        for key, expected in actual.items():
            if frozen.get(key) != expected:
                raise PermissionError(f"W8 BLOCKED: {key} differs from W7")
        if args.allow_descriptive_g2:
            if sens_eps != (400,) or resolved["backbone"]["main_epochs"] != 400:
                raise PermissionError("W8 BLOCKED: AMEND-2026-013 permits only epoch 400")
            resolved["amendment_id"] = prereq["amendment_id"]
        prereq.update(actual)
    prereq.update(resolved_config=resolved, resolved_config_sha256=sha256_json(resolved))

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

    manifest = run_prod_m2_m3_m4(
        mode="production_certified",
        repo_root=args.repo_root,
        out_dir=args.out_dir,
        config_path=config_path,
        dryrun_dir=args.m1_dir,
        cert_path=args.cert_path,
        sensitivity_epochs=sens_eps,
        workers=args.workers,
        m1_layout=args.m1_layout,
        allow_descriptive_g2=args.allow_descriptive_g2,
        s412_dir=args.s412_dir,
    )
    print(f"W8_LOCKED_RUN_DONE experiment_id={manifest['experiment_id']} certified={manifest['scientific_certification']}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
