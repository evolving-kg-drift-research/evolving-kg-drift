"""Independent read-only verifier for GPU.7.3 (8/8 contexts + cross-Python parity)."""

from __future__ import annotations

import hashlib
import json
import sys
from typing import Any

import numpy as np

from verify_gpu5 import HERE, canonical, check, file_digest

ROOT = HERE.parents[1]
RUN = ROOT / "outputs/role48_dev_20261220_v1"
REGHASH = "46649f96e9aeea56e2fecd529d7ee04dd623deca93a81ae5b0a600311355782c"
ARCHIVED_T01 = (
    "T01_degree_A_0",
    "T01_degree_B_0",
    "T01_random_A_0",
    "T01_random_B_0",
)
T02_BLOCKS = (
    "T02_degree_A_0",
    "T02_degree_B_0",
    "T02_random_A_0",
    "T02_random_B_0",
)
EIGHT_BLOCKS = ARCHIVED_T01 + T02_BLOCKS
SEEDS = [13, 37, 101]


def _load_archived_block(block: str, header: dict[str, Any]) -> dict[str, list[str]]:
    receipt = json.loads((RUN / f"{block}.json").read_bytes())
    npz_path = RUN / f"{block}.npz"
    check(
        file_digest(npz_path) == receipt["sha256"]
        and receipt["config_hash"] == header["inputs"]["config_hash"],
        f"archived integrity {block}",
    )
    out: dict[str, list[str]] = {}
    with np.load(npz_path, allow_pickle=False) as raw:
        meta = json.loads(str(raw["meta"]))
        check(canonical(meta) == header["schedule"][block], f"schedule {block}")
        for job in receipt["jobs"]:
            label, s = job["label"], job["seed"]
            arr = raw[label]
            out[f"{label}-{s}"] = [
                job["entities"],
                job["relations"],
                hashlib.sha256(arr[SEEDS.index(s)].tobytes()).hexdigest(),
            ]
    check(len(out) == 42, f"archived coverage {block}")
    return out


def validate() -> dict[str, Any]:
    reg = RUN / "registration.json"
    check(file_digest(reg) == REGHASH, "registration hash")
    header = json.loads(reg.read_bytes())
    b = header["inputs"]
    for rel, expected in b["code"].items():
        check(file_digest(ROOT / rel) == expected, f"locked code {rel}")
    base = ROOT / "outputs/m1_prod_dryrun_20261210"
    check(
        file_digest(base / "stage_4_10_to_4_18_manifest.json")
        == "965d86b4b4286e9b5858df16a4c83a11454dbe03b8dd2a56eaf107d90fbea588",
        "dryrun manifest",
    )
    for sid in ("T01", "T02", "T03"):
        check(
            file_digest(base / "snapshots" / sid / "snapshot_edges.parquet")
            == b["snapshot_files"][sid],
            f"snapshot {sid}",
        )

    # Verify archived T01_degree_A_0 against dev7-cuda.json (completing 8/8 coverage)
    dev7 = json.loads((HERE / "dev7-cuda.json").read_bytes())
    ref_t01_da = _load_archived_block("T01_degree_A_0", header)
    check(dev7["final"] == ref_t01_da, "dev7 T01_degree_A_0 mismatch")

    # Verify dev73-cuda.json
    d73_path = HERE / "dev73-cuda.json"
    d73 = json.loads(d73_path.read_bytes())
    for name, expected in d73["code"].items():
        check(file_digest(HERE / name) == expected, f"code hash {name}")
    check(d73["config_hash"] == canonical(d73["config"]), "config hash")
    check(d73["inputs"]["registration"] == REGHASH, "d73 registration")

    for block in ARCHIVED_T01[1:]:
        blk = d73["blocks"][block]
        ref = _load_archived_block(block, header)
        check(blk["plan_sha256"] == header["schedule"][block], f"plan {block}")
        check(blk["final"] == ref, f"42/42 archived mismatch {block}")
        check(canonical(blk["final"]) == blk["final_sha256"], f"final sha {block}")
        check(
            canonical(blk["loss_trace"]) == blk["loss_trace_sha256"],
            f"loss sha {block}",
        )
        st = blk["stats"]
        check(
            st["weight_h2d_transfers"] == 4
            and st["weight_dtoh_transfers"] == 4
            and st["slot_h2d_transfers"] == 80
            and st["loss_dtoh_transfers"] == 2
            and st["capacity"] > 0
            and st["pinned_capacity"] > 0
            and len({w["pid"] for w in blk["worker_stats"]}) == 3,
            f"invariants {block}",
        )

    for block in T02_BLOCKS:
        blk = d73["blocks"][block]
        nb = d73["numba_checks"][block]
        py_chk = d73["python_checks"][block]
        check(blk["plan_sha256"] == header["schedule"][block], f"plan {block}")
        check(canonical(blk["final"]) == blk["final_sha256"], f"final sha {block}")
        check(
            canonical(blk["loss_trace"]) == blk["loss_trace_sha256"],
            f"loss sha {block}",
        )
        check(
            nb["matched_final"] == 42
            and nb["matched_loss"] == 1680
            and nb["final_sha256"] == blk["final_sha256"]
            and nb["loss_trace_sha256"] == blk["loss_trace_sha256"]
            and len(nb["workers"]) == 2,
            f"numba parity {block}",
        )
        check(set(py_chk) == {"0_base-13", "6_growth-101"}, f"python probes {block}")
        for mkey, entry in py_chk.items():
            check(entry == blk["final"][mkey], f"python mismatch {block} {mkey}")
        st = blk["stats"]
        check(
            st["weight_h2d_transfers"] == 4
            and st["weight_dtoh_transfers"] == 4
            and st["slot_h2d_transfers"] == 80
            and st["loss_dtoh_transfers"] == 2
            and st["capacity"] > 0
            and st["pinned_capacity"] > 0
            and len({w["pid"] for w in blk["worker_stats"]}) == 3,
            f"invariants {block}",
        )

    # Verify cross-Python parity (3.12.10 vs 3.12.14 vs archived 3.12.16)
    p10_path = HERE / "dev73-py31210.json"
    p14_path = HERE / "dev73-py31214.json"
    p10 = json.loads(p10_path.read_bytes())
    p14 = json.loads(p14_path.read_bytes())
    check(p10["python"] == "3.12.10", f"expected 3.12.10 got {p10['python']}")
    check(p14["python"] == "3.12.14", f"expected 3.12.14 got {p14['python']}")
    for name, expected in p10["code"].items():
        check(file_digest(HERE / name) == expected == p14["code"][name], f"pyver code {name}")
    check(p10["golden"] == p14["golden"], "cross-python GOLDEN mismatch")
    check(
        p10["schedules"] == p14["schedules"]
        and all(p10["schedules"][k] == header["schedule"][k] for k in EIGHT_BLOCKS),
        "cross-python schedule mismatch",
    )
    check(p10["init_hashes"] == p14["init_hashes"], "cross-python init mismatch")
    check(p10["python_models"] == p14["python_models"], "cross-python pure-Python mismatch")

    ref_t01_ra = _load_archived_block("T01_random_A_0", header)
    for blk in ("T01_random_A_0", "T02_degree_A_0"):
        check(
            p10["cuda_blocks"][blk]["final"] == p14["cuda_blocks"][blk]["final"],
            f"cross-python CUDA final mismatch {blk}",
        )
        check(
            p10["cuda_blocks"][blk]["loss_trace"]
            == p14["cuda_blocks"][blk]["loss_trace"],
            f"cross-python CUDA loss mismatch {blk}",
        )
        check(
            p10["cuda_blocks"][blk]["final"] == d73["blocks"][blk]["final"]
            and p10["cuda_blocks"][blk]["loss_trace"]
            == d73["blocks"][blk]["loss_trace"],
            f"cross-python vs d73 mismatch {blk}",
        )
    check(
        p10["cuda_blocks"]["T01_random_A_0"]["final"] == ref_t01_ra,
        "3.12.10 vs archived 3.12.16 mismatch",
    )
    check(
        p14["cuda_blocks"]["T01_random_A_0"]["final"] == ref_t01_ra,
        "3.12.14 vs archived 3.12.16 mismatch",
    )

    print("[PASS] GPU.7.3 audit: 8/8 ROLE48 contexts bit-exact", flush=True)
    print(
        f"  3.12.10 <-> 3.12.14 <-> archived 3.12.16: PASS "
        f"(T01_random_A_0 final={p10['cuda_blocks']['T01_random_A_0']['final_sha256'][:16]}..., "
        f"T02_degree_A_0 final={p10['cuda_blocks']['T02_degree_A_0']['final_sha256'][:16]}...)",
        flush=True,
    )
    for block in ARCHIVED_T01[1:] + T02_BLOCKS:
        blk = d73["blocks"][block]
        st = blk["stats"]
        print(
            f"  {block}: wall={blk['wall_s']:.2f}s vram={st['capacity']} "
            f"pinned={st['pinned_capacity']} final={blk['final_sha256'][:16]}...",
            flush=True,
        )

    artifacts = {
        p.name: file_digest(p)
        for p in (
            d73_path,
            p10_path,
            p14_path,
            HERE / "dev7-cuda.json",
            HERE / "verify_gpu73.py",
        )
    }
    return dict(
        experiment_id="gpu73-8contexts-cross-python",
        protocol_version="v1-draft",
        git=d73["git"],
        inputs=dict(
            registration=REGHASH,
            data_hash=d73["inputs"]["manifest"],
            snapshot_hash=canonical(d73["inputs"]["snapshots"]),
            config_hash=d73["config_hash"],
            code=d73["code"],
        ),
        training_seeds=SEEDS,
        contexts=list(EIGHT_BLOCKS),
        python_versions=dict(
            primary=p10["python"],
            secondary=p14["python"],
            archived_role48="3.12.16",
        ),
        environment=dict(
            python=d73["python"],
            numpy=d73["numpy"],
            pyarrow=d73["pyarrow"],
            os=d73["os"],
            cuda="NVRTC 12.9.86",
            driver="621.14",
        ),
        hardware=dict(cpu="Intel Core i5-12450H", ram="16 GB", gpu="RTX 2050"),
        artifacts=dict(hashes=artifacts),
        block_final_sha256={
            "T01_degree_A_0": dev7["final_sha256"],
            **{b_name: d73["blocks"][b_name]["final_sha256"] for b_name in d73["blocks"]},
        },
        block_loss_sha256={
            "T01_degree_A_0": dev7["loss_trace_sha256"],
            **{
                b_name: d73["blocks"][b_name]["loss_trace_sha256"]
                for b_name in d73["blocks"]
            },
        },
        access=dict(
            actor_or_runner="gpu73.py",
            state="dev",
            timestamp=d73["start"],
        ),
    )


def main() -> None:
    args = sys.argv[1:]
    if args and args != ["--create"]:
        raise ValueError(f"Unexpected arguments: {args}")
    manifest = validate()
    target = HERE / "dev73-manifest.json"
    if args == ["--create"]:
        with target.open("x", encoding="utf8") as f:
            json.dump(manifest, f, indent=2)
    check(json.loads(target.read_bytes()) == manifest, "manifest mismatch")


if __name__ == "__main__":
    main()
