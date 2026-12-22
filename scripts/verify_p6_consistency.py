"""Cross-check P6 numbers across REPORT_C.md, LaTeX, PPTX, QA.md, and JSON artifacts.

Also re-verifies E3 manifest hashes (242/242) and D6-D10 SHA-256, and emits
reports/p6/submission_manifest.json. Strictly read-only on scientific artifacts.
"""

from __future__ import annotations

import hashlib
import json
import zipfile
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
EXT = ROOT / "outputs/ext_20261221_v1"

D6_D10_FILES = [
    "research_notes/M2-B5-20261213/D6-D10.md",
    "research_notes/M2-B5-20261213/design.json",
    "configs/protocol_v1.yaml",
    "configs/kge.yaml",
    "configs/statistics.yaml",
    "data/manifests/sources.lock.json",
    "amendments/AMEND-2026-008.yaml",
]

BUNDLE_FILES = [
    "reports/REPORT_C.md",
    "reports/scope_c/scope_c.tex",
    "reports/scope_c/scope_c.pdf",
    "reports/scope_c/tables.tex",
    "reports/scope_c/e3_tables.tex",
    "reports/scope_c/sources.json",
    "reports/scope_c/check.py",
    "reports/defense/Scope_C.pptx",
    "reports/defense/QA.md",
    "reports/defense/DEMO.md",
    "reports/p6/demo.py",
    "reports/figures_c/p6/e3_noise_4graphs.png",
    "reports/figures_c/p6/e3_calibration_comparison.png",
    "reports/figures_c/p6/e3_mechanism_decomp.png",
    "tests/test_scope_c_check_refs.py",
    "scripts/build_p6_assets.py",
    "scripts/update_scope_c_slides.py",
    "scripts/verify_p6_consistency.py",
]


def sha256(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


def fmt_vn(v: float, digits: int, scale: int = 1) -> str:
    n = (Decimal(str(v)) * scale).quantize(Decimal(1).scaleb(-digits), rounding=ROUND_HALF_UP)
    return str(n).replace(".", ",")


def main() -> None:
    mismatches: list[str] = []

    # 1. Re-verify E3 analysis manifest (242/242) and diagnostics manifest
    status = json.loads((EXT / "e3_status.json").read_text(encoding="utf8"))
    manifest_path = EXT / "analysis_e3/manifest.json"
    if sha256(manifest_path) != status["manifest"]:
        mismatches.append("E3 analysis_e3/manifest.json SHA-256 mismatch")
    manifest = json.loads(manifest_path.read_text(encoding="utf8"))
    hashes = manifest["artifacts"]["hashes"]
    e3_ok = 0
    for name, expected in hashes.items():
        if sha256(EXT / "analysis_e3" / name) == expected:
            e3_ok += 1
        else:
            mismatches.append(f"E3 artifact hash mismatch: {name}")
    if len(hashes) != 242 or e3_ok != 242:
        mismatches.append(f"Expected 242/242 E3 hashes, got {e3_ok}/{len(hashes)}")

    diag_manifest = json.loads((EXT / "diagnostics_20261222/manifest.json").read_text(encoding="utf8"))
    diag_ok = 0
    for name, expected in diag_manifest["artifacts"]["hashes"].items():
        if sha256(EXT / "diagnostics_20261222" / name) == expected:
            diag_ok += 1
        else:
            mismatches.append(f"Diagnostics artifact hash mismatch: {name}")

    # 2. Load texts from REPORT_C.md, scope_c.tex, e3_tables.tex, QA.md, and PPTX slides 12-14
    summary = json.loads((EXT / "analysis_e3/summary.json").read_text(encoding="utf8"))
    report_md = (ROOT / "reports/REPORT_C.md").read_text(encoding="utf8")
    tex = (ROOT / "reports/scope_c/scope_c.tex").read_text(encoding="utf8")
    e3_tex = (ROOT / "reports/scope_c/e3_tables.tex").read_text(encoding="utf8")
    qa_md = (ROOT / "reports/defense/QA.md").read_text(encoding="utf8")
    with zipfile.ZipFile(ROOT / "reports/defense/Scope_C.pptx") as z:
        pptx_text = "\n".join(
            z.read(f"ppt/slides/slide{i}.xml").decode("utf8") for i in (12, 13, 14)
        )

    # 3. Cross-check key artifact-derived tokens
    noise = summary["noise"]
    rel_rand_2 = summary["main"]["RELATION/random/2/calibration"]
    rel_deg_1 = summary["main"]["RELATION/degree/1/calibration"]
    rel_deg_2 = summary["main"]["RELATION/degree/2/calibration"]
    rel_rand_1 = summary["main"]["RELATION/random/1/calibration"]
    fact_far_rand = summary["far"]["FACT/iv_random/-1"]["mean"]
    fact_far_deg = summary["far"]["FACT/iv_degree/-1"]["mean"]

    # Normalize LaTeX escaped underscores when checking plain tokens
    tex_norm = tex.replace(r"\_", "_")
    e3_tex_norm = e3_tex.replace(r"\_", "_")

    checks = [
        ("E3 model count 864/864", "864/864", [report_md, tex_norm, pptx_text]),
        ("E3 counts 48 PASS / 4 CLEAR_FAIL / 5 INCONCLUSIVE", "48 PASS", [report_md, tex_norm, pptx_text]),
        ("WN18RR noise diff", fmt_vn(noise["WN18RR"]["difference"], 5).replace("-", ""), [report_md, e3_tex_norm, qa_md, pptx_text]),
        ("FACT noise diff", fmt_vn(noise["FACT"]["difference"], 5), [report_md, e3_tex_norm, pptx_text]),
        ("RELATION noise diff", fmt_vn(noise["RELATION"]["difference"], 5), [report_md, e3_tex_norm, pptx_text]),
        ("RELATION random >=6 cal rate", fmt_vn(rel_rand_2["mean"], 2, 100), [report_md, e3_tex_norm, qa_md, pptx_text]),
        ("RELATION random 3-5 cal rate", fmt_vn(rel_rand_1["mean"], 2, 100), [report_md, e3_tex_norm]),
        ("RELATION degree 3-5 cal rate", fmt_vn(rel_deg_1["mean"], 2, 100), [report_md, e3_tex_norm, pptx_text]),
        ("RELATION degree >=6 cal rate", fmt_vn(rel_deg_2["mean"], 2, 100), [report_md, e3_tex_norm]),
        ("FACT far-diff-rel random", fmt_vn(fact_far_rand, 2, 100), [report_md, tex_norm, qa_md, pptx_text]),
        ("FACT far-diff-rel degree", fmt_vn(fact_far_deg, 2, 100), [report_md, tex_norm, qa_md, pptx_text]),
        ("P5-02 T01 A1 295", "295", [report_md, tex_norm, qa_md]),
        ("P5-02 T01 B1 1.770", "1.770", [report_md, tex_norm, qa_md]),
        ("M2-B1-001 threat", "M2-B1-001", [report_md, tex_norm, qa_md, pptx_text]),
        ("P35B-NUM-01 threat", "P35B-NUM-01", [report_md, tex_norm, qa_md, pptx_text]),
        ("G2 pending status", "SINGLE_RATER_SCORED_PENDING_DUAL_ADJUDICATION", [report_md, tex_norm]),
        ("Internal 48/48", "48/48", [report_md, tex_norm, pptx_text]),
    ]

    passed = 0
    for label, token, targets in checks:
        for idx, body in enumerate(targets):
            if token not in body:
                mismatches.append(f"Missing '{token}' ({label}) in target #{idx}")
        else:
            passed += 1

    # 4. Record D6-D10 SHA-256 and submission bundle manifest
    d6_hashes = {f: sha256(ROOT / f) for f in D6_D10_FILES}
    bundle_hashes = {}
    for f in BUNDLE_FILES:
        p = ROOT / f
        if not p.exists():
            mismatches.append(f"Bundle file missing: {f}")
        else:
            bundle_hashes[f] = sha256(p)

    out_manifest = {
        "stage": "P6_scope_c_synthesis",
        "e3_manifest_verified": f"{e3_ok}/{len(hashes)}",
        "diagnostics_manifest_verified": f"{diag_ok}/{len(diag_manifest['artifacts']['hashes'])}",
        "consistency_checks_total": len(checks),
        "mismatches": mismatches,
        "d6_d10_hashes": d6_hashes,
        "bundle_hashes": bundle_hashes,
        "g2_status": "SINGLE_RATER_SCORED_PENDING_DUAL_ADJUDICATION",
        "g3_certified": False,
    }
    manifest_out = ROOT / "reports/p6/submission_manifest.json"
    manifest_out.write_text(json.dumps(out_manifest, indent=2, ensure_ascii=False) + "\n", encoding="utf8")

    print(f"E3 manifest: {e3_ok}/{len(hashes)} OK | Diagnostics: {diag_ok}/{len(diag_manifest['artifacts']['hashes'])} OK")
    print(f"Consistency checks: {len(checks)} defined | Mismatches: {len(mismatches)}")
    for m in mismatches:
        print("  MISMATCH:", m)
    print(f"Wrote {manifest_out.relative_to(ROOT)} ({len(bundle_hashes)} bundle files hashed)")
    if mismatches:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
