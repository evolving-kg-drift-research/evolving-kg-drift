"""Repeat the approved 4.10 only, in an isolated CWD retaining the same logical relative path."""

from __future__ import annotations

import hashlib
import json
import os
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parents[3]
OUT = Path("outputs/m1_s410_production_20261213")


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def main() -> None:
    original = ROOT / OUT
    before = json.loads(
        (original / "temporal_normalization_manifest.json").read_bytes()
    )
    if (
        before["verified_claim_count"] != 11209
        or not (original / "manifest.json").is_file()
    ):
        raise ValueError("Incomplete primary run")
    with tempfile.TemporaryDirectory(prefix="verify410-") as tmp:
        dest = Path(tmp) / OUT
        subprocess.run(
            [
                sys.executable,
                "-m",
                "kg_pipeline.stage410_production",
                "--out-dir",
                OUT.as_posix(),
                "--execute-approved-stage410",
            ],
            check=True,
            cwd=tmp,
            env=dict(os.environ, PYTHONPATH=str(ROOT / "src")),
        )
        after = json.loads((dest / "temporal_normalization_manifest.json").read_bytes())
        files = [*before["artifacts"], "source_audit.json", "summary.json"]
        hashes = {name: sha(dest / name) for name in files}
        if (
            any(sha(original / name) != h for name, h in hashes.items())
            or before["semantic_sha256"] != after["semantic_sha256"]
        ):
            raise ValueError("Rebuild mismatch")

        def tree(folder: Path) -> dict[str, str]:
            return {p.name: sha(p) for p in (folder / "proofs").glob("*.json")}

        proofs = tree(dest)
        if not proofs or tree(original) != proofs:
            raise ValueError("Proof mismatch")
        print(
            json.dumps(
                dict(
                    run_id=OUT.name,
                    exact_match=True,
                    hashes=hashes,
                    proofs=len(proofs),
                    proof_tree_sha256=hashlib.sha256(
                        json.dumps(proofs, sort_keys=True).encode()
                    ).hexdigest(),
                    semantic_sha256=after["semantic_sha256"],
                    replay_created_at=after["created_at_real"],
                )
            )
        )


if __name__ == "__main__":
    main()
