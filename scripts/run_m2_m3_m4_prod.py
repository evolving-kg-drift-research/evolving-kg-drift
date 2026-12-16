"""CLI entrypoint for unified M2 -> M3 -> M4 Production & Dry-Run pipeline (AMEND-2026-007)."""

from __future__ import annotations

import argparse
from pathlib import Path

from src.experiments.prod_m2_m3_m4 import run_prod_m2_m3_m4


def main() -> None:
    parser = argparse.ArgumentParser(description="Run unified M2 -> M3 -> M4 pipeline (AMEND-2026-007)")
    parser.add_argument("--mode", choices=["dev_dryrun", "production_certified", "production"], default="dev_dryrun")
    parser.add_argument("--repo-root", type=Path, default=Path("."))
    parser.add_argument("--run-id", type=str, default=None)
    parser.add_argument("--dryrun-dir", type=Path, default=None)
    parser.add_argument("--cert-path", type=Path, default=None)
    parser.add_argument("--config", type=Path, default=Path("configs/prod_m2_m3_m4_v1.yaml"))
    parser.add_argument("--out-dir", type=Path, required=True)
    parser.add_argument("--epochs", type=int, default=None)
    parser.add_argument("--sensitivity-epochs", type=str, default=None, help="Comma-separated e.g. 300,400,500")
    parser.add_argument("--workers", type=int, default=None)
    parser.add_argument("--bootstrap-draws", type=int, default=None)
    parser.add_argument("--max-queries-per-head", type=int, default=None)
    args = parser.parse_args()

    sens_eps = (
        tuple(int(x.strip()) for x in args.sensitivity_epochs.split(",") if x.strip())
        if args.sensitivity_epochs
        else None
    )

    manifest = run_prod_m2_m3_m4(
        mode=args.mode,
        repo_root=args.repo_root,
        out_dir=args.out_dir,
        config_path=args.config,
        run_id=args.run_id,
        dryrun_dir=args.dryrun_dir,
        cert_path=args.cert_path,
        epochs_override=args.epochs,
        sensitivity_epochs=sens_eps,
        workers=args.workers,
        wcb_draws_override=args.bootstrap_draws,
        max_queries_per_head_override=args.max_queries_per_head,
    )
    m4 = manifest["m4_summary"]
    g3_ok = sum(1 for t in manifest["m2_g3_transitions"] if t["all_folds_valid"])
    print(
        f"M2_M3_M4_DONE mode={manifest['mode']} certified={manifest['scientific_certification']} "
        f"workers={manifest['workers_used']} g3_5of5={g3_ok}/{len(manifest['m2_g3_transitions'])} "
        f"m4_panel_obs={m4['panel_obs']} h1_status={m4['H1_primary_sed_plus']['status']} "
        f"loto_runs={len(m4['H1_LOTO'])} m3_audited={manifest['m3_semantic_auditor']['audited_and_validated']}"
    )


if __name__ == "__main__":
    main()
