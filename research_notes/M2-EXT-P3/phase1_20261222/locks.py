"""Run at repo root, with -B and explicit thread limits."""

from __future__ import annotations

import hashlib
import json
import os
import re
import sys
from pathlib import Path

P = Path("outputs/m2_ext_p3/phase0_20261222_r2")
OUT = P.parent / "phase1_20261222"
S = Path("research_notes/M2-EXT-P3/phase1_20261222")
E = Path("outputs/ext_20261221_v1")
A = Path("outputs/m2_ext_audit/20261222_1a4fb912")
R = A.parent / "20261222_remediation"
DATA = ("WN18RR", "FACT", "RELATION")
SEED = 20261222
B = 4096
LOCK = {
    "inventory.json": "21277cd2bd8181de7b0db6975b8c00c33d168bdc960c707d8e63260a103d818d",
    "protocol.md": "d67b5faf69f5865187cb2daebd1acf6cf85fcdb4a4e1af69864fc33b1fa11324",
    "manifest.json": "1e8c0c2a2ff5cf46ce330cd8bb6a5e24f8ced32f82de97583a5efc8be5529806",
}

if (
    not __debug__
    or not sys.dont_write_bytecode
    or os.getenv("CUDA_VISIBLE_DEVICES")
    or any(os.getenv(k) != "1" for k in ["OMP_NUM_THREADS", "OPENBLAS_NUM_THREADS"])
):
    raise RuntimeError("Use -B, no -O, CPU only, single thread")


def sha(path: Path) -> str:
    with path.open("rb") as stream:
        return hashlib.file_digest(stream, "sha256").hexdigest()


def read(path: Path) -> dict:
    return json.loads(path.read_bytes())


def put(name: str, data: object) -> None:
    with (OUT / name).open("x", encoding="utf-8", newline="\n") as stream:
        json.dump(
            data,
            stream,
            ensure_ascii=False,
            sort_keys=True,
            allow_nan=False,
            indent=1,
            default=lambda x: x.tolist(),
        )


def verify() -> dict:
    result = {}

    def check(path: Path, h: str) -> None:
        assert sha(path) == h, path
        result[path.as_posix()] = h

    for name, h in LOCK.items():
        check(P / name, h)
    refs = read(P / "manifest.json")["reference_sources"]["files"]
    inv = read(P / "inventory.json")
    table = re.findall(
        r"\| \x60([^\x60]+)\x60 \| \x60([0-9a-f]{64})\x60 \|",
        (P / "protocol.md").read_text("utf-8"),
    )
    assert len(table) == 22
    for path, h in table:
        check(Path(path), h)
    hashes = read(E / "e3/manifest.json")["artifacts"]["hashes"]
    for ds in DATA:
        records = inv["e3_checkpoints"][ds]
        assert len(records) == 16
        for record in records:
            file = Path(record["path"])
            assert (
                file.parent == E / "e3" and file.stat().st_size == record["size_bytes"]
            )
            for ext, key in [(".npz", "sha256"), (".receipt", "receipt_sha256")]:
                path = file.with_suffix(ext)
                assert hashes[path.name] == record[key]
                check(path, record[key])
    assert len(result) == 121
    for path in [
        R / "manifest.json",
        R / "REPORT_ADDENDUM.md",
        Path("research_notes/M2-EXT-AUDIT/20261222_remediation/pilot_bucket.py"),
        Path("research_notes/M2-EXT-AUDIT/20261222_1a4fb912/parquet_check.py"),
        Path("research_notes/M2-EXT-AUDIT/20261222_1a4fb912/measure.py"),
        Path("research_notes/M2-B5-20261213/measurement/run_a1_screening.py"),
        Path("configs/schemas/experiment_manifest.schema.yaml"),
    ]:
        check(path, refs.get(path.as_posix(), {}).get("sha256", sha(path)))
    print("PASS r2 3/3, input 22/22, E3 48 NPZ + 48 receipt", flush=True)
    return result


if __name__ == "__main__":
    verify()
