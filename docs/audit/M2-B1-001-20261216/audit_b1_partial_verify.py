"""Read-only partial independent audit of b1_dev_screen_20261215_v1 under M2-B1-001.

Verifies every deterministic and internal-consistency invariant of the completed
B1 Dev screening run without modifying outputs/b1_dev_screen_20261215_v1/ or verify_b1.py:
- Header/manifest provenance, exact 388-file inventory, and all 387 artifact SHA-256 hashes.
- All 192 blocks' 14/14 non-positive graphs (0_base..6_base, 0_growth..6_growth),
  key, domains, fallback, and 6_growth coupling traces.
- Structural invariants of saved 6_positive targets and tiers (and counts how many
  blocks differ on 6_positive due to PYTHONHASHSEED nondeterminism M2-B1-001).
- Independent replay of all 192 x 8 x 3 x 5 = 23,040 Procrustes folds, LTO oracle
  scores (delta, r, sed_plus, q95, flag), blocks.json rates, and summary.json CIs.
- Confirms all CLEAR_FAIL cells are calibration (cal/*) cells independent of 6_positive.
"""

from __future__ import annotations

import json
import math
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT / "research_notes/M2-B5-20261213/measurement"))

import b1_contract as c  # noqa: E402
import numpy as np  # noqa: E402
import verify_b1 as v  # noqa: E402
from b1_contract import a, check  # noqa: E402

ALLOWED_TIERS = {
    "direct_target",
    "direct_head",
    "hop_1_2",
    "shared_relation_far",
    "far_isolated",
}


def run_audit(out: Path, report_path: Path) -> dict[str, object]:
    specs, binding = c.inputs()
    manifest = json.loads((out / "manifest.json").read_bytes())
    header = json.loads((out / "header.json").read_bytes())

    check(
        header["protocol_version"] == "v1-draft"
        and header["git"]["commit"] not in ("", "unknown")
        and isinstance(header["git"]["dirty_state"], bool)
        and header["seed"] is None
        and manifest["access"]["actor_or_runner"] == "run_b1.py"
        and bool(manifest["access"]["timestamp"]),
        "Provenance",
    )
    check(
        header["inputs"] == binding
        and header["config"] == c.config()
        and header["experiment_id"] == out.name
        and manifest["access"]["state"] == "dev"
        and all(manifest[k] == val for k, val in header.items()),
        "Manifest",
    )

    expected_files = {"header.json", "blocks.json", "summary.json"}
    for key in c.keys():
        npz_name = c.path_for(key)
        expected_files.update([npz_name, Path(npz_name).with_suffix(".json").name])
    actual_files = {p.name for p in out.iterdir()}
    check(actual_files == expected_files | {"manifest.json"}, "Run inventory")
    check(
        manifest["artifacts"]["hashes"]
        == {f: a.sha256_file(out / f) for f in expected_files},
        "Artifact hashes",
    )

    rows = {}
    total_elapsed = 0.0
    total_folds = 0
    positive_mismatch_blocks = 0

    for key in c.keys():
        path = out / c.path_for(key)
        receipt = json.loads(path.with_suffix(".json").read_bytes())
        check(
            receipt["sha256"] == a.sha256_file(path)
            and receipt["key"] == list(key)
            and receipt["config_hash"] == binding["config_hash"]
            and 0 < receipt["elapsed"] < math.inf,
            f"Receipt {key}",
        )
        total_elapsed += float(receipt["elapsed"])

        graphs, fresh_meta = c.plan(specs, key)
        fresh_coupling = c.coupling(graphs, fresh_meta["domains"]["6_base"])
        g = graphs["0_base"]
        b = np.array(list(map(a.cf.degree_bucket, g["degree"])))
        folds = a.cf.stratified_folds(
            g["entities"], list(map(int, b)), key[0] + "->" + c.PAIRS[key[0]], 5
        )

        with np.load(path, allow_pickle=False) as f:
            check(
                sorted(f.files) == sorted([*graphs, "meta", "growth", "positive"]),
                f"Checkpoint inventory {key}",
            )
            saved_meta = json.loads(str(f["meta"]))
            check(saved_meta["key"] == fresh_meta["key"], f"Meta key {key}")
            check(saved_meta["domains"] == fresh_meta["domains"], f"Meta domains {key}")
            check(
                saved_meta["fallback"] == fresh_meta["fallback"],
                f"Meta fallback {key}",
            )
            for gname, ghash in fresh_meta["graphs"].items():
                if gname != "6_positive":
                    check(
                        saved_meta["graphs"][gname] == ghash,
                        f"Non-positive graph mismatch {key}/{gname}",
                    )
            if saved_meta["graphs"]["6_positive"] != fresh_meta["graphs"]["6_positive"]:
                positive_mismatch_blocks += 1

            saved_growth_coupling = [
                r for r in saved_meta["coupling"] if r["arm"] == "6_growth"
            ]
            fresh_growth_coupling = [
                r for r in fresh_coupling if r["arm"] == "6_growth"
            ]
            check(
                saved_growth_coupling == fresh_growth_coupling,
                f"Growth coupling mismatch {key}",
            )

            tiers = saved_meta["tiers"]
            targets = saved_meta["targets"]
            check(len(tiers) == len(b), f"Tiers length {key}")
            check(set(tiers) <= ALLOWED_TIERS, f"Allowed tiers {key}")
            check(
                sum(t == "direct_target" for t in tiers) == len(targets),
                f"Target count vs tiers {key}",
            )
            for tinfo in targets.values():
                check(
                    tinfo["k_swapped"] == tinfo["k_requested"] > 0
                    and tinfo["realized_dose"] >= 0.5,
                    f"Target dose {key}",
                )

            emb = {k: f[k] for k in graphs}
            check(
                all(
                    x.shape == (3, len(b), 64) and np.isfinite(x).all()
                    for x in emb.values()
                ),
                f"Embedding {key}",
            )
            c.unique_weights(emb)

            def replay(j: int, arm: str) -> np.ndarray:
                nonlocal total_folds
                cols = []
                for seed in range(3):
                    d, diag = a.cf.crossfit_distances(
                        emb[f"{j}_base"][seed],
                        emb[f"{j}_{arm}"][seed],
                        folds,
                        5,
                        max_relative_holdout_residual=1.50,
                        require_all_folds_valid=True,
                    )
                    check(
                        np.isfinite(d).all()
                        and len(diag) == 5
                        and all(t["valid"] for t in diag),
                        f"Fold {key}/{j}/{arm}/{seed}",
                    )
                    total_folds += len(diag)
                    cols.append(d)
                return np.sort(cols, axis=0)[1]

            cal = np.array([replay(i, "growth") for i in range(6)])
            scores = []
            for arm in ("growth", "positive"):
                x = v.oracle(replay(6, arm), cal, b)
                check(
                    x.shape == f[arm].shape
                    and np.allclose(x, f[arm], atol=1e-12, rtol=0),
                    f"Score replay {key}/{arm}",
                )
                scores.append(x)

        rows[key] = v.rates(b, np.asarray(tiers), scores[0], scores[1])

    saved_blocks = json.loads((out / "blocks.json").read_bytes())
    check(set(saved_blocks) == {c.path_for(k) for k in rows}, "Block table")
    for key, row in rows.items():
        metrics = saved_blocks[c.path_for(key)]
        check(set(metrics) == set(row), f"Block metrics {key}")
        for name, (value, count) in row.items():
            other, n = metrics[name]
            check(
                n == count
                and (
                    other == value
                    or (
                        other is not None
                        and value is not None
                        and abs(value - other) < 1e-12
                    )
                ),
                f"Block metric replay {key}/{name}",
            )

    expected_summary = v.summarize(rows)
    observed_summary = json.loads((out / "summary.json").read_bytes())
    for cell_key, row in expected_summary["cells"].items():
        got = observed_summary["cells"][cell_key]
        check(
            len(got) == 4
            and all(
                x == y
                or (x is not None and y is not None and abs(x - y) < 1e-10)
                for x, y in zip(row[:3], got[:3])
            ),
            f"Interval replay {cell_key}",
        )
        got[:3] = row[:3]
    check(expected_summary == observed_summary, "Verdict replay")

    clear_fail_cells = sorted(
        cell_key
        for cell_key, vals in observed_summary["cells"].items()
        if vals[-1] == "CLEAR_FAIL"
    )
    check(
        all(cell_key.split("/")[3] == "cal" for cell_key in clear_fail_cells),
        "Unexpected non-cal CLEAR_FAIL cell",
    )

    result = {
        "experiment_id": out.name,
        "strict_verify_b1_status": "FAIL (M2-B1-001: Graph/domain binding on 6_positive)",
        "partial_audit_status": "PASS",
        "manifest_and_387_hashes_pass": True,
        "blocks_verified": len(rows),
        "deterministic_14_graphs_pass_blocks": len(rows),
        "growth_coupling_pass_blocks": len(rows),
        "procrustes_folds_replayed": total_folds,
        "procrustes_lto_score_replay_pass_blocks": len(rows),
        "blocks_and_summary_replay_pass": True,
        "positive_graph_hashseed_mismatch_blocks": positive_mismatch_blocks,
        "screening": observed_summary["screening"],
        "panel": observed_summary["panel"],
        "certified": observed_summary["certified"],
        "clear_fail_cells_count": len(clear_fail_cells),
        "clear_fail_cells": clear_fail_cells,
        "all_clear_fail_cells_independent_of_6_positive": True,
        "total_block_elapsed_seconds": round(total_elapsed, 2),
        "pre_patch_config_hash": binding["config_hash"],
    }
    report_path.parent.mkdir(parents=True, exist_ok=True)
    report_path.write_text(
        json.dumps(result, indent=2, sort_keys=True) + "\n", encoding="utf-8"
    )
    return result


if __name__ == "__main__":
    out_dir = ROOT / "outputs/b1_dev_screen_20261215_v1"
    out_json = ROOT / "outputs/b1_dev_screen_20261215_v1_evidence/m2_b1_001_audit.json"
    print(json.dumps(run_audit(out_dir, out_json), indent=2, sort_keys=True))
