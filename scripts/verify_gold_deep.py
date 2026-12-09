"""Verify the finalized adjudicated gold annotations against locked bodies and relations."""

from __future__ import annotations

import csv
import json
from pathlib import Path
import yaml

from kg_pipeline.x1_capture import verified_body
from kg_pipeline.x1_scoring import read_gold

ROOT = Path(__file__).resolve().parents[1]
SAMPLE = ROOT / "outputs/x1_reextraction_pilot/20261118T054022Z_c4f94cf0"
sample = json.load(open(SAMPLE / "sample_manifest.json", encoding="utf-8"))
bodies = {row["item_id"]: verified_body(SAMPLE, "gold", row) for row in sample["gold"]}
ontology = yaml.safe_load(open(ROOT / "config/ontology.yaml", encoding="utf-8"))
relations = set(ontology["relations"])

gold_path = SAMPLE / "gold_adjudicated.csv"
gold = read_gold(gold_path, set(bodies), relations, bodies=bodies)
print(f"read_gold PASSED successfully. Total articles: {len(gold)}")

with open(gold_path, encoding="utf-8-sig") as f:
    rows = list(csv.DictReader(f))

print(f"Total rows in CSV: {len(rows)}")
for i, r in enumerate(rows):
    aid = r["article_id"]
    body = bodies[aid]
    if r["note"] == "NO_FACT":
        continue
    if r["subject"] not in body:
        raise ValueError(f"Row {i}: subject '{r['subject']}' NOT in body")
    if r["object"] not in body:
        raise ValueError(f"Row {i}: object '{r['object']}' NOT in body")
    if r["evidence_text"] not in body:
        raise ValueError(f"Row {i}: evidence_text NOT in body")

print("All rows verified strictly against source bodies!")
