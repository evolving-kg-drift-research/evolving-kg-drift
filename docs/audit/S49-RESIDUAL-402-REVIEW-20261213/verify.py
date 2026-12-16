"""Independent read-only verifier for S49-RESIDUAL-402-v1 offline review pack."""

from __future__ import annotations

import json
import sys
import zipfile
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT / "src"))

from kg_pipeline.hashing import sha256_file  # noqa: E402

PACK_DIR = ROOT / "outputs/m1_s49_residual_402_review_20261213"
REM_REF = ROOT / "outputs/m1_s49_struct_v1_final_20261213/remaining_402.csv"


def require(ok: bool, msg: str) -> None:
    if not ok:
        raise ValueError(msg)


def verify(pack_dir: Path = PACK_DIR) -> dict[str, object]:
    manifest = json.loads((pack_dir / "manifest.json").read_text(encoding="utf-8"))
    for name, expected in manifest["artifacts"]["hashes"].items():
        require(sha256_file(pack_dir / name) == expected, f"Artifact hash mismatch: {name}")

    rows = [
        json.loads(ln)
        for ln in (pack_dir / "residual_402.jsonl").read_text(encoding="utf-8").splitlines()
        if ln.strip()
    ]
    require(len(rows) == 402, f"Expected 402 rows, got {len(rows)}")
    groups = Counter(r["group"] for r in rows)
    require(dict(groups) == {"exception": 6, "mixed": 31, "repeat": 192, "verbatim": 173}, "Group mismatch")
    require(sum(1 for r in rows if r["structural_valid"]) == 365, "Expected 365 structurally valid span claims")
    require(sum(1 for r in rows if not r["structural_valid"]) == 37, "Expected 37 structurally invalid mixed/exception")

    html = (pack_dir / "review_residual_402.html").read_text(encoding="utf-8")
    marker = '<script id="data" type="application/json">'
    i0 = html.index(marker) + len(marker)
    i1 = html.index("</script>", i0)
    embedded = json.loads(html[i0:i1])
    require(embedded["inputs"] == manifest["inputs"]["data_hash"], "Embedded HTML inputs digest mismatch")
    require(len(embedded["cases"]) == 402 and len(embedded["bodies"]) == manifest["counts"]["distinct_articles"], "HTML payload count mismatch")

    zip_path = pack_dir / "s49_residual_402_review_pack_20261213.zip"
    with zipfile.ZipFile(zip_path, "r") as zf:
        require(zf.testzip() is None, "Corrupt ZIP archive")
        require(
            sorted(zf.namelist())
            == ["README.md", "manifest.json", "residual_402.csv", "residual_402.jsonl", "review_residual_402.html"],
            "Unexpected ZIP member list",
        )

    out = {
        "distinct_articles": len(embedded["bodies"]),
        "groups": dict(groups),
        "inputs_sha256": embedded["inputs"],
        "residual_total": len(rows),
        "zip_sha256": sha256_file(zip_path),
    }
    print(json.dumps(out, sort_keys=True))
    return out


if __name__ == "__main__":
    verify(Path(sys.argv[1]) if len(sys.argv) > 1 else PACK_DIR)
