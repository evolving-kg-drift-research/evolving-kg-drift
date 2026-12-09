"""Package all Stage 4.6 & Stage 4.9 human review packs into separate, ready-to-share ZIP archives.

Outputs under outputs/review_packs_20261208/:
- 01_fnr_blind_sample_200.zip        (4 blind HTML files, 200 stratified non-Tier-1 articles)
- 02a_tier1_vnexpress_1763.zip       (36 blind HTML files, 1,763 Tier-1 VnExpress articles)
- 02b_tier1_tuoitre_907.zip          (19 blind HTML files, 907 Tier-1 Tuoi Tre articles)
- 02c_tier1_genk_1804.zip            (37 blind HTML files, 1,804 Tier-1 GenK articles)
- 02d_tier1_vietnamnet_891.zip       (18 blind HTML files, 891 Tier-1 VietNamNet articles)
- 03_gold50_ontology_v20_migration.zip (64 manual relabel rows + 50 developed_by checklist + 104 auto rows)
- MANIFEST.json & SHA256SUMS.txt
"""

from __future__ import annotations

import hashlib
import json
from pathlib import Path
import zipfile

from stage46_adjudication_html import build_queue_blind

ROOT = Path(__file__).resolve().parents[1]
FULL_WS = ROOT / "outputs/m1_s45_expansion_full_20261208/workspace"
MERGED_QUEUE = FULL_WS / "merged_body_queue.jsonl"
FNR_QUEUE = FULL_WS / "fnr_sample_200_blind.jsonl"
FNR_HTML_DIR = ROOT / "outputs/m1_s45_expansion_full_20261208/fnr_200_blind_html"
GOLD_DIR = ROOT / "outputs/s49_gold_v20_migration"
OUT_DIR = ROOT / "outputs/review_packs_20261208"

README_HTML = """HUONG DAN CHAM PHIEU MU (STAGE 4.6)
===================================
1. Giai nen file ZIP nay vao 1 thu muc tren may tinh.
2. Mo tung file `batch_XXX.html` bang trinh duyet Chrome hoac Edge (khong can cai Python hay ket noi mang).
3. Nhap ma nguoi review (vi du: R01, R02, R03...) o thanh tren cung.
4. Doc toan van bai bao, tich "Toi da doc toan bai", chon dap an Cau 1 & Cau 2, boi den doan trich dan bam "Them doan dang boi den lam trich dan", roi bam "Chot bai nay".
5. Khi xong 1 lo (hoac tam nghi), bam "Xuat ket qua (JSON)" de tai file `phan_xu_s46_blind_batch_XXX.json` va gui lai cho chu du an.
LUU Y: Giu kin cac file HTML trong nhom noi bo (khong day len GitHub public).
"""

README_GOLD = """HUONG DAN CHUYEN TAP GOLD 50 BAI SANG ONTOLOGY 2.0 (STAGE 4.9)
==============================================================
1. `gold_v20_auto_exact_1to1.csv`: 104 dong (7 quan he EXACT_1_TO_1 + 7 NO_FACT) da chuyen tu dong — chi de doi chieu.
2. `gold_v20_manual_relabel_queue.csv`: 64 dong (is_CEO_of: 24, released_by: 23, integrated_into: 17) can nguoi dien them cac cot thuoc tinh bat buoc cua Ontology 2.0.
3. `gold_v20_developed_by_reread_50.jsonl`: danh sach 50 bai gold can doc lai toan van de gan quan he moi `developed_by`.
"""


def _zip_dir(zip_path: Path, files: list[tuple[Path, str]], readme_text: str) -> dict[str, object]:
    with zipfile.ZipFile(zip_path, "w", compression=zipfile.ZIP_DEFLATED, compresslevel=6) as zf:
        zf.writestr("README_HUONG_DAN.txt", readme_text)
        for src, arcname in files:
            zf.write(src, arcname)
    sha = hashlib.sha256(zip_path.read_bytes()).hexdigest()
    return {
        "file": zip_path.name,
        "bytes": zip_path.stat().st_size,
        "mb": round(zip_path.stat().st_size / (1024 * 1024), 2),
        "sha256": sha,
        "file_count": len(files) + 1,
    }


def main() -> int:
    OUT_DIR.mkdir(parents=True, exist_ok=True)
    staging = OUT_DIR / "_staging_html"
    staging.mkdir(parents=True, exist_ok=True)

    packs: list[dict[str, object]] = []

    # 1. Pack 01: FNR blind sample n=200
    fnr_files = [(p, f"html/{p.name}") for p in sorted(FNR_HTML_DIR.glob("batch_*.html"))]
    fnr_files.append((FNR_QUEUE, FNR_QUEUE.name))
    p1 = _zip_dir(OUT_DIR / "01_fnr_blind_sample_200.zip", fnr_files, README_HTML)
    p1["articles"] = 200
    p1["purpose"] = "blind_fnr_validation_non_tier1"
    packs.append(p1)

    # 2. Pack 02a..02d: Full Tier-1 review (5,365 articles split by source)
    all_rows = [json.loads(line) for line in MERGED_QUEUE.read_text(encoding="utf-8").splitlines() if line.strip()]
    source_specs = [
        ("02a_tier1_vnexpress_1763.zip", "vnexpress_sohoa"),
        ("02b_tier1_tuoitre_907.zip", "tuoitre_congnghe"),
        ("02c_tier1_genk_1804.zip", "genk_ai_tech"),
        ("02d_tier1_vietnamnet_891.zip", "vietnamnet_congnghe"),
    ]
    for zip_name, sid in source_specs:
        src_rows = [r for r in all_rows if r.get("tier1_matched") and r.get("source_id") == sid]
        q_path = staging / f"queue_tier1_{sid}.jsonl"
        q_path.write_text("\n".join(json.dumps(r, ensure_ascii=False) for r in src_rows) + "\n", encoding="utf-8")
        html_out = staging / f"html_{sid}"
        batches = build_queue_blind(q_path, workspace=FULL_WS, out_dir=html_out, chunk_size=50)
        zfiles = [(p, f"html/{p.name}") for p in batches]
        zfiles.append((q_path, q_path.name))
        info = _zip_dir(OUT_DIR / zip_name, zfiles, README_HTML)
        info["articles"] = len(src_rows)
        info["html_batches"] = len(batches)
        info["source_id"] = sid
        info["purpose"] = "full_tier1_human_review"
        packs.append(info)

    # 3. Pack 03: Gold-50 Ontology 2.0 migration
    gold_files = [
        (GOLD_DIR / name, name)
        for name in (
            "gold_v20_auto_exact_1to1.csv",
            "gold_v20_manual_relabel_queue.csv",
            "gold_v20_developed_by_reread_50.jsonl",
            "migration_summary.json",
        )
        if (GOLD_DIR / name).is_file()
    ]
    p3 = _zip_dir(OUT_DIR / "03_gold50_ontology_v20_migration.zip", gold_files, README_GOLD)
    p3["articles"] = 50
    p3["purpose"] = "gold50_ontology_v20_migration"
    packs.append(p3)

    manifest = {"packs": packs}
    (OUT_DIR / "MANIFEST.json").write_text(json.dumps(manifest, ensure_ascii=False, indent=2), encoding="utf-8")
    sums = "\n".join(f"{p['sha256']}  {p['file']}" for p in packs) + "\n"
    (OUT_DIR / "SHA256SUMS.txt").write_text(sums, encoding="utf-8")
    print(json.dumps(manifest, ensure_ascii=False, indent=2))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
