"""Build the finalized adjudicated gold annotations for X1 pilot."""

from __future__ import annotations

import csv
import json
from pathlib import Path
import sys
import yaml

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT / "src"))

from kg_pipeline.x1_capture import verified_body  # noqa: E402
from kg_pipeline.x1_scoring import canonical_key, read_gold  # noqa: E402
from kg_pipeline.hashing import sha256_file  # noqa: E402

SAMPLE = ROOT / "outputs/x1_reextraction_pilot/20261118T054022Z_c4f94cf0"
sample = json.load(open(SAMPLE / "sample_manifest.json", encoding="utf-8"))
bodies = {row["item_id"]: verified_body(SAMPLE, "gold", row) for row in sample["gold"]}
file_to_item = {row["file"].split("/")[-1].replace(".txt", ""): row["item_id"] for row in sample["gold"]}
item_to_file = {row["item_id"]: row["file"].split("/")[-1].replace(".txt", "") for row in sample["gold"]}

ontology = yaml.safe_load(open(ROOT / "config/ontology.yaml", encoding="utf-8"))
relations = set(ontology["relations"])

r1 = list(csv.DictReader(open("D:/Downloads/gold_annotator_1.csv", encoding="utf-8-sig")))
r2 = list(csv.DictReader(open("D:/Downloads/X1_labels_2_independent_20261122.csv", encoding="utf-8-sig")))

by_art1 = {}
for r in r1:
    by_art1.setdefault(r["article_id"], []).append(r)

by_art2 = {}
for r in r2:
    by_art2.setdefault(r["article_id"], []).append(r)

adjudicated_rows: list[dict[str, str]] = []

# Discrepant files:
# G01, G03, G07, G12, G14, G15, G16, G23, G27, G29, G32, G33, G34, G39, G40, G41, G49, G50
discrepant_files = {
    "G01", "G03", "G07", "G12", "G14", "G15", "G16", "G23", "G27",
    "G29", "G32", "G33", "G34", "G39", "G40", "G41", "G49", "G50"
}

def make_no_fact(item_id: str) -> dict[str, str]:
    return {
        "article_id": item_id,
        "subject": "",
        "relation": "",
        "object": "",
        "evidence_text": "",
        "is_speculative": "",
        "is_negative": "",
        "note": "NO_FACT"
    }

# Process all 50 gold articles sorted by item_id
for row_meta in sample["gold"]:
    item_id = row_meta["item_id"]
    g_file = item_to_file[item_id]

    if g_file not in discrepant_files:
        # Use Annotator 2 rows for agreed articles (clean single-sentence evidence texts)
        rows = by_art2[item_id]
        for r in rows:
            adjudicated_rows.append({
                "article_id": item_id,
                "subject": r["subject"],
                "relation": r["relation"],
                "object": r["object"],
                "evidence_text": r["evidence_text"],
                "is_speculative": r["is_speculative"],
                "is_negative": r["is_negative"],
                "note": r["note"]
            })
        continue

    # Now handle the 18 discrepant articles explicitly
    if g_file == "G01":
        # Accept: Sam Altman is_CEO_of OpenAI (common), ChatGPT released_by OpenAI (common),
        # Jim Cramer works_at CNBC (Ann1: explicit role as CNBC show host)
        # Reject: passing benchmark ranking mentions & cross-sentence pronoun inferences
        c1_map = {(canonical_key(r["subject"]), r["relation"], canonical_key(r["object"])): r for r in by_art1[item_id]}
        c2_map = {(canonical_key(r["subject"]), r["relation"], canonical_key(r["object"])): r for r in by_art2[item_id]}
        # common
        adjudicated_rows.append(c2_map[("sam altman", "is_CEO_of", "openai")])
        adjudicated_rows.append(c2_map[("chatgpt", "released_by", "openai")])
        adjudicated_rows.append({
            "article_id": item_id,
            "subject": "Jim Cramer",
            "relation": "works_at",
            "object": "CNBC",
            "evidence_text": "Jim Cramer, người dẫn chương trình Mad Money của CNBC , nhận định sau thời gian bùng nổ, công ty sở hữu ChatGPT đang có dấu hiệu \"đi ngang\".",
            "is_speculative": "false",
            "is_negative": "false",
            "note": "Vai trò dẫn chương trình truyền hình của đài CNBC"
        })

    elif g_file == "G03":
        # Common 6 + Mustafa Suleyman works_at Microsoft (Ann2) + Mustafa Suleyman works_at DeepMind (Ann2)
        # + Alexandr Wang works_at Meta (Ann1)
        c1_map = {(canonical_key(r["subject"]), r["relation"], canonical_key(r["object"])): r for r in by_art1[item_id]}
        c2_map = {(canonical_key(r["subject"]), r["relation"], canonical_key(r["object"])): r for r in by_art2[item_id]}
        adjudicated_rows.append(c2_map[("alexandr wang", "works_at", "scale ai")])
        adjudicated_rows.append(c2_map[("deepmind", "acquired_by", "google")])
        adjudicated_rows.append(c2_map[("mark zuckerberg", "is_CEO_of", "meta")])
        adjudicated_rows.append(c2_map[("mustafa suleyman", "works_at", "google")])
        adjudicated_rows.append(c2_map[("mustafa suleyman", "works_at", "inflection")])
        adjudicated_rows.append(c2_map[("mustafa suleyman", "works_at", "microsoft ai")])
        adjudicated_rows.append(c2_map[("mustafa suleyman", "works_at", "microsoft")])
        adjudicated_rows.append(c2_map[("mustafa suleyman", "works_at", "deepmind")])
        adjudicated_rows.append({
            "article_id": item_id,
            "subject": "Alexandr Wang",
            "relation": "works_at",
            "object": "Meta",
            "evidence_text": "Thông báo thành lập MAI được đưa ra bốn tháng sau khi phòng thí nghiệm Siêu trí tuệ Meta (MSL) ra mắt, do Alexandr Wang , nhà sáng lập Scale AI, đứng đầu.",
            "is_speculative": "false",
            "is_negative": "false",
            "note": "Đứng đầu bộ phận MSL của Meta"
        })

    elif g_file == "G07":
        # Adjudicated: Ann2's 8 grounded claims
        # Z Fold7 released_by Samsung
        # Z Flip7 released_by Samsung
        # Z Flip FE released_by Samsung
        # Z Flip FE version_of Z Flip
        # Samsung partners_with Google
        # Gemini integrated_into Galaxy Z
        # Armor FlexHinge integrated_into Z Fold
        # Armor FlexHinge integrated_into Z Flip
        for r in by_art2[item_id]:
            adjudicated_rows.append({
                "article_id": item_id,
                "subject": r["subject"],
                "relation": r["relation"],
                "object": r["object"],
                "evidence_text": r["evidence_text"],
                "is_speculative": r["is_speculative"],
                "is_negative": r["is_negative"],
                "note": r["note"]
            })

    elif g_file == "G12":
        # Common 8 + Brockman works_at OpenAI (Ann2)
        for r in by_art2[item_id]:
            adjudicated_rows.append({
                "article_id": item_id,
                "subject": r["subject"],
                "relation": r["relation"],
                "object": r["object"],
                "evidence_text": r["evidence_text"],
                "is_speculative": r["is_speculative"],
                "is_negative": r["is_negative"],
                "note": r["note"]
            })

    elif g_file == "G14":
        # NO_FACT (Ann2)
        adjudicated_rows.append(make_no_fact(item_id))

    elif g_file == "G15":
        # Common 10 + Zhang Guojun works_at Bệnh viện Nhi đồng Bắc Kinh (Ann1) + Lip-Bu Tan works_at Walden International (Ann2)
        c1_map = {(canonical_key(r["subject"]), r["relation"], canonical_key(r["object"])): r for r in by_art1[item_id]}
        c2_map = {(canonical_key(r["subject"]), r["relation"], canonical_key(r["object"])): r for r in by_art2[item_id]}
        for k in [
            ("alex zhavoronkov", "is_CEO_of", "insilico medicine"),
            ("focus 1", "released_by", "brainco"),
            ("focusxin", "released_by", "brainco"),
            ("han bicheng", "is_CEO_of", "brainco"),
            ("idg capital", "invested_in", "brainco"),
            ("lip bu tan", "is_CEO_of", "intel"),
            ("nyx he", "works_at", "brainco"),
            ("paul triolo", "works_at", "dga albright stonebridge"),
            ("thomas tsao", "works_at", "gobi partners"),
            ("walden international", "invested_in", "brainco"),
            ("lip bu tan", "works_at", "walden international"),
        ]:
            adjudicated_rows.append(c2_map[k])
        adjudicated_rows.append({
            "article_id": item_id,
            "subject": "Zhang Guojun",
            "relation": "works_at",
            "object": "Bệnh viện Nhi đồng Bắc Kinh",
            "evidence_text": "Thiết bị được ông Zhang Guojun, nguyên bí thư đảng ủy Bệnh viện Nhi đồng Bắc Kinh, đánh giá có tiềm năng trở thành thiết bị y khoa chuyên dụng, cung cấp phương pháp can thiệp mới cho những vấn đề khó giải quyết bằng thuốc.",
            "is_speculative": "false",
            "is_negative": "false",
            "note": "Nguyên bí thư đảng ủy Bệnh viện Nhi đồng Bắc Kinh"
        })

    elif g_file == "G16":
        # 4 common + 2 forum co-organizer partnerships from Ann2
        for r in by_art2[item_id]:
            adjudicated_rows.append({
                "article_id": item_id,
                "subject": r["subject"],
                "relation": r["relation"],
                "object": r["object"],
                "evidence_text": r["evidence_text"],
                "is_speculative": r["is_speculative"],
                "is_negative": r["is_negative"],
                "note": r["note"]
            })

    elif g_file == "G23":
        # Trần Minh Hùng works_at Đoàn luật sư TP.HCM (common)
        # Đào Lê Hòa An works_at Hội đồng tư vấn chính sách, pháp luật về thanh thiếu nhi (Ann1 core name with Ann2 clean evidence text)
        for r in by_art2[item_id]:
            if r["subject"] == "Trần Minh Hùng":
                adjudicated_rows.append(r)
            elif r["subject"] == "Đào Lê Hòa An":
                adjudicated_rows.append({
                    "article_id": item_id,
                    "subject": "Đào Lê Hòa An",
                    "relation": "works_at",
                    "object": "Hội đồng tư vấn chính sách, pháp luật về thanh thiếu nhi",
                    "evidence_text": r["evidence_text"],
                    "is_speculative": "false",
                    "is_negative": "false",
                    "note": "Thành viên Hội đồng tư vấn chính sách, pháp luật về thanh thiếu nhi"
                })

    elif g_file == "G27":
        # Parsa Tajik works_at xAI (common)
        # Grok Imagine released_by xAI (common)
        # Spicy Mode released_by xAI (Ann2)
        for r in by_art2[item_id]:
            adjudicated_rows.append({
                "article_id": item_id,
                "subject": r["subject"],
                "relation": r["relation"],
                "object": r["object"],
                "evidence_text": r["evidence_text"],
                "is_speculative": r["is_speculative"],
                "is_negative": r["is_negative"],
                "note": r["note"]
            })

    elif g_file == "G29":
        # NO_FACT (Ann2)
        adjudicated_rows.append(make_no_fact(item_id))

    elif g_file == "G32":
        # Brett Adcock is_CEO_of Figure AI (common/Ann2)
        for r in by_art2[item_id]:
            adjudicated_rows.append({
                "article_id": item_id,
                "subject": r["subject"],
                "relation": r["relation"],
                "object": r["object"],
                "evidence_text": r["evidence_text"],
                "is_speculative": r["is_speculative"],
                "is_negative": r["is_negative"],
                "note": r["note"]
            })

    elif g_file == "G33":
        # Tim Cook is_CEO_of Apple (common)
        # Ben Bajarin is_CEO_of Creative Strategies (common)
        for r in by_art2[item_id]:
            adjudicated_rows.append({
                "article_id": item_id,
                "subject": r["subject"],
                "relation": r["relation"],
                "object": r["object"],
                "evidence_text": r["evidence_text"],
                "is_speculative": r["is_speculative"],
                "is_negative": r["is_negative"],
                "note": r["note"]
            })

    elif g_file == "G34":
        # 6 common facts (Ann2)
        c2_map = {(canonical_key(r["subject"]), r["relation"], canonical_key(r["object"])): r for r in by_art2[item_id]}
        for k in [
            ("fitroom", "released_by", "silverai"),
            ("laura nguyễn", "works_at", "genai fund"),
            ("nano banana", "integrated_into", "gemini"),
            ("nano banana", "released_by", "google"),
            ("sora", "released_by", "openai"),
            ("steve jobs", "works_at", "apple"),
        ]:
            adjudicated_rows.append(c2_map[k])

    elif g_file == "G39":
        # 6 common facts (Ann2)
        for r in by_art2[item_id]:
            adjudicated_rows.append({
                "article_id": item_id,
                "subject": r["subject"],
                "relation": r["relation"],
                "object": r["object"],
                "evidence_text": r["evidence_text"],
                "is_speculative": r["is_speculative"],
                "is_negative": r["is_negative"],
                "note": r["note"]
            })

    elif g_file == "G40":
        # Ann2's 6 structural relations adhering to guideline model naming
        for r in by_art2[item_id]:
            adjudicated_rows.append({
                "article_id": item_id,
                "subject": r["subject"],
                "relation": r["relation"],
                "object": r["object"],
                "evidence_text": r["evidence_text"],
                "is_speculative": r["is_speculative"],
                "is_negative": r["is_negative"],
                "note": r["note"]
            })

    elif g_file == "G41":
        # Chế độ Copilot released_by Microsoft (Ann2)
        # Chế độ Copilot integrated_into Edge (Ann2)
        # Copilot integrated_into Edge (Ann1)
        c1_map = {(canonical_key(r["subject"]), r["relation"], canonical_key(r["object"])): r for r in by_art1[item_id]}
        c2_map = {(canonical_key(r["subject"]), r["relation"], canonical_key(r["object"])): r for r in by_art2[item_id]}
        adjudicated_rows.append(c2_map[("chế độ copilot", "released_by", "microsoft")])
        adjudicated_rows.append(c2_map[("chế độ copilot", "integrated_into", "edge")])
        adjudicated_rows.append({
            "article_id": item_id,
            "subject": "Copilot",
            "relation": "integrated_into",
            "object": "Edge",
            "evidence_text": "Copilot xuất hiện trên thanh địa chỉ trong trình duyệt Edge.",
            "is_speculative": "false",
            "is_negative": "false",
            "note": "Copilot xuất hiện trên thanh địa chỉ trong trình duyệt Edge"
        })

    elif g_file == "G49":
        # 6 common facts + OneAI released_by Misa (Ann2)
        for r in by_art2[item_id]:
            adjudicated_rows.append({
                "article_id": item_id,
                "subject": r["subject"],
                "relation": r["relation"],
                "object": r["object"],
                "evidence_text": r["evidence_text"],
                "is_speculative": r["is_speculative"],
                "is_negative": r["is_negative"],
                "note": r["note"]
            })

    elif g_file == "G50":
        # 3 common + AI Ultra released_by Google (Ann2) + 2.5 Pro Deep Think integrated_into Gemini (Ann2)
        for r in by_art2[item_id]:
            adjudicated_rows.append({
                "article_id": item_id,
                "subject": r["subject"],
                "relation": r["relation"],
                "object": r["object"],
                "evidence_text": r["evidence_text"],
                "is_speculative": r["is_speculative"],
                "is_negative": r["is_negative"],
                "note": r["note"]
            })

out_path = SAMPLE / "gold_adjudicated.csv"
fieldnames = ["article_id", "subject", "relation", "object", "evidence_text", "is_speculative", "is_negative", "note"]
with open(out_path, "w", encoding="utf-8-sig", newline="") as f:
    writer = csv.DictWriter(f, fieldnames=fieldnames)
    writer.writeheader()
    for row in adjudicated_rows:
        writer.writerow(row)

print(f"Wrote {len(adjudicated_rows)} rows to {out_path}")

# Validate with read_gold
gold_loaded = read_gold(out_path, set(bodies), relations, bodies=bodies)
print(f"read_gold successfully loaded {len(gold_loaded)} articles!")

# Compute stats
total_claims = len(adjudicated_rows)
no_fact_count = sum(1 for r in adjudicated_rows if r["note"] == "NO_FACT")
speculative_count = sum(1 for r in adjudicated_rows if r["is_speculative"].lower() == "true")
negative_count = sum(1 for r in adjudicated_rows if r["is_negative"].lower() == "true")
asserted_count = sum(1 for r in adjudicated_rows if r["is_speculative"].lower() == "false" and r["is_negative"].lower() == "false")

print(f"Total rows: {total_claims}")
print(f"NO_FACT articles: {no_fact_count}")
print(f"Asserted claims: {asserted_count}")
print(f"Speculative claims: {speculative_count}")
print(f"Negative claims: {negative_count}")
print(f"SHA-256: {sha256_file(out_path)}")
