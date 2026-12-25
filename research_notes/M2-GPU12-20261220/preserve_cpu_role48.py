"""Read-only preservation audit for stopped CPU ROLE48 archive."""

from __future__ import annotations

import statistics  # noqa: F401  # load stdlib before repo src/statistics

import json
import sys
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
ROLE_DIR = ROOT / "research_notes/M2-ROLE48-20261220"
M_DIR = ROOT / "research_notes/M2-B5-20261213/measurement"
for _p in (str(HERE), str(M_DIR), str(ROLE_DIR)):
    if _p not in sys.path:
        sys.path.insert(0, _p)

import run as role  # noqa: E402
from b1_contract import a, check, sha256_file, sha256_json  # noqa: E402

CPU_OUT = ROOT / "outputs/role48_dev_20261220_v1"
EXPECTED_PIN = "46649f96e9aeea56e2fecd529d7ee04dd623deca93a81ae5b0a600311355782c"
ERR_LOG = ROOT / ".cache/p5/role48.err"
DEST = HERE / "cpu_role48_preservation.json"


def main() -> None:
    check(not DEST.exists(), "preservation receipt already exists")
    reg_path = CPU_OUT / "registration.json"
    check(sha256_file(reg_path) == EXPECTED_PIN, "registration pin mismatch")
    header = json.loads(reg_path.read_bytes())
    binding = header["inputs"]
    specs, live_binding = role.bind()
    for field in (
        "code",
        "data_hash",
        "entity_map_hash",
        "relation_map_hash",
        "query_hash",
        "snapshot_files",
        "snapshot_hash",
    ):
        check(
            live_binding[field] == binding[field],
            f"locked CPU ROLE48 {field} changed",
        )
    check(ERR_LOG.is_file() and ERR_LOG.stat().st_size == 0, "role48.err is non-empty")

    reserved = {"registration.json", "started.json", "manifest.json"}
    block_npz = {p.stem for p in CPU_OUT.glob("*.npz")}
    block_json = {p.stem for p in CPU_OUT.glob("*.json") if p.name not in reserved}
    only_npz = sorted(block_npz - block_json)
    only_json = sorted(block_json - block_npz)
    check(not only_npz and not only_json, f"orphan files npz={only_npz} json={only_json}")

    all_keys = role.keys()
    all_names = [role.name(k) for k in all_keys]
    count = 0
    for bname in all_names:
        if bname in block_npz:
            count += 1
        else:
            break
    check(set(all_names[:count]) == block_npz, "non-contiguous completed blocks")

    blocks: list[dict[str, Any]] = []
    inventory_hashes: dict[str, str] = {}
    for idx, key in enumerate(all_keys[:count]):
        bname = role.name(key)
        npz_path = CPU_OUT / f"{bname}.npz"
        json_path = CPU_OUT / f"{bname}.json"
        receipt = role.verify(CPU_OUT, key, binding)
        _, meta = role.jobs(specs, key)
        check(sha256_json(meta) == header["schedule"][bname], f"schedule {bname}")
        check(
            [[x["label"], x["seed"]] for x in receipt["jobs"]] == meta["order"],
            f"order {bname}",
        )
        nh = sha256_file(npz_path)
        jh = sha256_file(json_path)
        blocks.append(dict(index=idx, block=bname, npz_sha256=nh, json_sha256=jh))
        inventory_hashes[f"{bname}.npz"] = nh
        inventory_hashes[f"{bname}.json"] = jh

    record = dict(
        archive=CPU_OUT.relative_to(ROOT).as_posix(),
        registration_sha256=EXPECTED_PIN,
        started_sha256=sha256_file(CPU_OUT / "started.json"),
        error_log_bytes=0,
        orphan_npz=[],
        orphan_json=[],
        completed_blocks=count,
        completed_trains=42 * count,
        total_blocks=384,
        first_block=blocks[0]["block"] if blocks else None,
        last_completed_block=blocks[-1]["block"] if blocks else None,
        inventory_sha256=sha256_json(inventory_hashes),
        blocks=blocks,
        verified_at=a.utc_now_iso(),
    )
    with DEST.open("x", encoding="utf8", newline="\n") as f:
        json.dump(record, f, indent=2, sort_keys=True)
    print(
        json.dumps(
            dict(
                completed_blocks=count,
                completed_trains=42 * count,
                last_completed_block=record["last_completed_block"],
                inventory_sha256=record["inventory_sha256"],
                receipt_sha256=sha256_file(DEST),
            )
        )
    )


if __name__ == "__main__":
    main()
