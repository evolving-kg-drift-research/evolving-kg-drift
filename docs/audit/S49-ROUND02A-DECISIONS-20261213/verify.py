"""Read-only verification of the partial ROUND02A ledger. Original R2 and proposals are historical."""
from __future__ import annotations

import csv
import hashlib
import json
import sys
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT/"scripts"))
import audit_s49_a1_handoff as a  # noqa: E402

QUEUE = ROOT/"outputs/m1_s49_b5_triage_20261213/queue.csv"
PROPOSALS = HERE.parent/"S49-ROUND02A-20261212/proposals.jsonl"
LEDGER = ROOT/"decisions/s49_round02a_20261213.jsonl"
require = a.require


def verify() -> None:
    log = (ROOT/"decisions/decision_log.jsonl").read_bytes().splitlines(keepends=True)
    i, = [j for j, row in enumerate(log)
          if row.strip() and json.loads(row).get("decision_id") == "s49_round02a_partial_20261213"]
    policy = json.loads(log[i])
    require(hashlib.sha256(b"".join(log[:i])).hexdigest() == policy["prefix_sha256"] ==
            "8cd85932cafa3e746f6ff1ec7978bf6764e70ee023eb23fa4dd39ede9aa03cdb", "Prefix")
    require(a.sha256_file(LEDGER) == policy["ledger_sha256"] ==
            "cb5c91e144ac7616f74fcfc0e6043411cedc4a472b1869847904da71076b61fb", "Ledger")
    require(a.sha256_file(PROPOSALS) == "05f0c4ad36ff6c47759f93ef1c81eda11e310c46385c454b94db838b948916d5"
            and a.sha256_file(QUEUE) == "ced003140f23f06bc648817877058fefb45d39f102d1c0f2d23eab2558fb5bbb", "Input")
    with QUEUE.open(encoding="utf8") as f:
        queue = {r["claim_id"]: r for r in csv.DictReader(f)}
    proposals = {r["case_id"]: r for r in a.rows(PROPOSALS)}
    articles, records, _ = a.check_inputs()
    by_id = a.indexed(records, 3126)
    rules = a.load_ontology_v2_rules(a.ONTOLOGY)
    reviewed = a.rows(LEDGER)
    require(len({r["decision_id"] for r in reviewed}) == len({r["claim_id"] for r in reviewed})
            == len(reviewed) == 27 and len(queue) == 1073, "Counts")
    require(set(proposals)-{r["case_id"] for r in reviewed} == set(policy["pending"]) ==
            {"02A-01", "02A-08", "02A-11"}, "Pending")
    for row in reviewed:
        p = proposals[row["case_id"]]
        cid, aid = row["claim_id"], row["article"]
        raw = by_id[aid]["claims"][row["ordinal"]]
        body = (a.WORKSPACE/articles[aid]["body_file"]).read_text(encoding="utf8")
        require(cid == p["claim_id"] and row["review_id"] == policy["decision_id"] and
                row["proposal_sha256"] == a.sha256_file(PROPOSALS) and
                a.sha256_json(raw) == row["original_sha256"] == queue[cid]["claim_sha256"] and
                a.sha256_text(body) == row["body_sha256"] == p["body_text_sha256"] and
                by_id[aid]["cache_key"] == row["original_cache_key"], cid)
        excerpt = body[row["start"]:row["end"]]
        require(excerpt == p["excerpt"]["text"] and a.sha256_text(excerpt) == row["excerpt_sha256"], cid)
        if row["case_id"] != "02A-24":
            require(row["action"] == "QUARANTINE" and row["case_id"] in policy["quarantined"]
                    and "replacement" not in row and row["excerpt_role"] == "CONTEXT_ONLY", cid)
            if row["case_id"] in ("02A-04", "02A-22", "02A-28"):
                require(row["reason"] == "INSUFFICIENT_SOURCE_EVIDENCE_IN_LOCKED_ARTICLE", cid)
            continue
        rec = row["replacement"]
        claim, = rec["claims"]
        require(row["action"] == "REPAIR_QUOTE_ONLY" and a.sha256_json(rec) == row["replacement_sha256"]
                and rec["decision_id"] == row["decision_id"] and rec["body_variant_id"] == aid
                and not rec.get("cache_key") and claim["claim_id"] != cid, cid)
        require(excerpt == claim["evidence_quote"] == "T"+raw["evidence_quote"][1:]
                and raw["evidence_quote"][0] == "t" and [row["start"], row["end"]] == [624, 692]
                and all(raw[k] == claim[k] for k in ("subject", "object", "subject_type", "object_type",
                                                     "relation_id", "attributes")), cid)
        candidate = dict(rec, body_text_sha256=row["body_sha256"])
        require(a.assess(candidate, 0, body, rules)["disposition"] == "CHECKED" and
                a.claim_assertion(claim, a.MANUAL)[:3] == ("ASSERTED", False, False), cid)
    remaining = set(queue)-{r["claim_id"] for r in reviewed}
    require(len(remaining) == 1046 and sum(queue[k]["group"] == "02A" for k in remaining) == 3, "Residual")
    print(Counter(r["action"] for r in reviewed), len(remaining), "at this revision. No production change.")


if __name__ == "__main__":
    verify()
