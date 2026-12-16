"""Round 02A. Reconcile earlier evidence with A1. Never emit production claims or human approvals."""
from __future__ import annotations

import json
import os
import platform
import sys
from collections import Counter
from pathlib import Path

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
sys.path.insert(0, str(ROOT/"scripts"))
import audit_s49_a1_handoff as audit  # noqa: E402

R2 = ROOT/"outputs/m1_s49_a1_audit_20261212_r2/claims.jsonl"
ROUND = HERE.parent/"S49-ROUND02A-20261212"
QUEUE = ROOT/"outputs/m1_s49_b5_triage_20261213/queue.csv"
PINS = {
    R2: "a7433a40c5eb1511a3fdafa3bf1d87e3630ded3c795cf94df6d1a438dee9ebd4",
    ROUND/"proposals.jsonl": "05f0c4ad36ff6c47759f93ef1c81eda11e310c46385c454b94db838b948916d5",
    ROUND/"manifest.json": "ff3a3bc724b6a63cc26026bd3cf78eda9fe5e2dfb164dadab63e8bcfebef4f6d",
    QUEUE: "ced003140f23f06bc648817877058fefb45d39f102d1c0f2d23eab2558fb5bbb",
}
REVIEW = {1: "affiliation", 8: "direction_type_effective", 11: "regular_cycle"}
MORE = {4: "version_and_stage", 22: "office_and_cycle", 28: "role_and_tenure"}
check = audit.require


def recheck() -> list[dict]:
    for path, sha in PINS.items():
        check(audit.sha256_file(path) == sha, str(path))
    candidates = audit.rows(ROUND/"proposals.jsonl")
    queue, a1, _ = audit.check_inputs()
    original = audit.indexed(a1, 3126)
    ontology = audit.load_ontology_v2_rules(audit.ONTOLOGY)
    pending = [c for c in audit.rows(R2) if c["disposition"] == "REVIEW_REQUIRED"]
    articles = {c["body_variant_id"] for c in pending if not c.get("assertion_status")
                or "V5_ONTOLOGY_DISAGREEMENT" in c["reasons"]}
    selected = {c["claim_id"]: c for c in pending if c["body_variant_id"] in articles}
    check((len(pending), len(articles), len(selected)) == (1073, 21, 30), "Coverage")
    check([p["claim_id"] for p in candidates] == sorted(selected), "Case inventory")
    output = []
    for n, p in enumerate(candidates, 1):
        key = p["claim_id"]
        c = selected[key]
        aid = c["body_variant_id"]
        rec = original[aid]
        raw = rec["claims"][c["ordinal"]]
        body = (audit.WORKSPACE/queue[aid]["body_file"]).read_text(encoding="utf8")
        check(audit.sha256_text(body) == rec["body_text_sha256"] == p["body_text_sha256"], aid)
        check(p["case_id"] == f"02A-{n:02d}" and p["review_status"] == "PENDING_HUMAN_REVIEW" and
              c == p["r2"] == audit.assess(rec, c["ordinal"], body, ontology) and raw == p["original_claim"]
              and audit.sha256_json(raw) == c["claim_sha256"], key)
        x = p["excerpt"]
        start, end = x["start"], x["end"]
        check(0 <= start < end <= len(body) and body[start:end] == x["text"] and body.find(x["text"]) == start
              and body.find(x["text"], start+1) == -1 and audit.sha256_text(x["text"]) == x["sha256"], key)
        hits = body.casefold().count(raw["object"].casefold())
        row = dict(case_id=p["case_id"], claim_id=key, original_sha256=c["claim_sha256"], article=aid,
                   body_sha256=p["body_text_sha256"], source=p["source_id"], excerpt_sha256=x["sha256"],
                   start=start, end=end, excerpt_role=x["role"], object_literal_count=hits,
                   original_flags=c["reasons"], status="PENDING_HUMAN_REVIEW", applied=False)
        if n in REVIEW or n == 24:
            check(x["role"] == "PROPOSED_SPAN" and p["recommendation"] == "REVIEW_SPAN", key)
            candidate = dict(raw, evidence_quote=x["text"])
            grounded, error = audit.ground_claim_exact_span(candidate, body, p["body_text_sha256"])
            check(grounded and not error and not audit.validate_claim_ontology_v2(candidate, ontology)
                  and grounded["evidence_text_hash"] == x["sha256"], key)
            q7 = audit.claim_assertion(candidate, c["extractor_version"])
            check(q7[:3] == ("ASSERTED", False, False), key)
            row.update(suggested="REVIEW_SEMANTICS" if n in REVIEW else "REPAIR_QUOTE_ONLY",
                       basis=REVIEW.get(n, "case_only_employee"), proposed_q7=q7)
            if n == 24:
                check(raw["evidence_quote"][1:] == x["text"][1:] and
                      raw["evidence_quote"][0] == "t" and x["text"][0] == "T", key)
        else:
            check(x["role"] == "CONTEXT_ONLY", key)
            if n in MORE:
                check(p["recommendation"] == "NEED_EVIDENCE", key)
                row.update(suggested="NEED_EVIDENCE", basis=MORE[n])
                if n == 22:
                    sibling = rec["claims"][1]
                    check(sibling["relation_id"] == "works_at" and all(raw[k] == sibling[k]
                          for k in ("subject", "object")), "Sibling is not CEO evidence")
                    row["sibling_context_only"] = audit.sha256_json(sibling)
            else:
                check(p["recommendation"] == "QUARANTINE", key)
                if "ONTOLOGY_DOMAIN_RANGE_MISMATCH" in c["reasons"] or "SELF_LOOP_FORBIDDEN" in c["reasons"]:
                    basis = "type_or_loop"
                elif hits == 0:
                    basis = "missing_named_object_and_support"
                else:
                    check(n in (15, 16), "Unexpected context")
                    basis = "usage_does_not_establish_developer"
                row.update(suggested="QUARANTINE", basis=basis)
        output.append(row)
    check(Counter(r["suggested"] for r in output) ==
          {"REVIEW_SEMANTICS": 3, "REPAIR_QUOTE_ONLY": 1, "NEED_EVIDENCE": 3, "QUARANTINE": 23}, "Summary")
    return output


def run(folder: Path) -> None:
    result = recheck()
    files = {p.relative_to(ROOT).as_posix(): h for p, h in PINS.items()}
    code = {p.relative_to(ROOT).as_posix(): audit.sha256_file(p) for p in
            [Path(__file__), Path(audit.__file__), audit.ONTOLOGY, ROOT/"src/kg_pipeline/stage_4_10_to_4_18_prod.py"]}
    commit, dirty = audit.get_git_info(ROOT)
    check(commit != "unknown", "Git")
    folder.mkdir(exist_ok=False, parents=True)
    path = folder/"checks.jsonl"
    with path.open("x", encoding="utf8", newline="\n") as f:
        for row in result:
            f.write(audit.canonical_json(row)+"\n")
    report = dict(experiment_id=folder.name, protocol_version="v1-draft", scientific_certification=False,
                  git=dict(commit=commit, dirty_state=dirty), code=code, seed=None,
                  inputs=dict(files=files, data_hash=audit.sha256_json(files), config_hash=audit.sha256_json(code),
                              snapshot_hash=None, entity_map_hash=None, relation_map_hash=None, query_hash=None),
                  environment=dict(python=platform.python_version(), os=platform.platform()),
                  hardware=dict(cpu=platform.machine(), ram=os.sysconf("SC_PAGE_SIZE")*os.sysconf("SC_PHYS_PAGES")),
                  artifacts=dict(hashes={path.name: audit.sha256_file(path)}),
                  access=dict(state="dev", actor_or_runner=Path(__file__).name, timestamp=audit.utc_now_iso()))
    with (folder/"manifest.json").open("x") as f:
        json.dump(report, f, indent=2)
    print(Counter(r["basis"] for r in result))


if __name__ == "__main__":
    run(Path(sys.argv[1]))
