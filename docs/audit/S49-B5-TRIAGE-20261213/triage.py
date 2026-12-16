"""Read-only planning inventory. No disposition is written back to M1."""
from __future__ import annotations

import csv
import hashlib
import json
import os
import platform
import sys
from collections import Counter, defaultdict
from pathlib import Path

from kg_pipeline.hashing import get_git_info, utc_now_iso

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[2]
CLAIMS = ROOT/"outputs/m1_s49_a1_audit_20261212_r2/claims.jsonl"
REVIEW = HERE.parent/"S49-ROUND02A-20261212/proposals.jsonl"
HASHES = {CLAIMS: "a7433a40c5eb1511a3fdafa3bf1d87e3630ded3c795cf94df6d1a438dee9ebd4",
          REVIEW: "05f0c4ad36ff6c47759f93ef1c81eda11e310c46385c454b94db838b948916d5"}
DOMAIN, LOOP = "ONTOLOGY_DOMAIN_RANGE_MISMATCH", "SELF_LOOP_FORBIDDEN"
SPAN = {"AMBIGUOUS_SPAN", "SPAN_NOT_VERBATIM"}
SEED = 49131226
CAP = 59


def digest(p: Path) -> str:
    return hashlib.sha256(p.read_bytes()).hexdigest()


def require(ok: bool, reason: str) -> None:
    if not ok:
        raise ValueError(reason)


def route(reasons: set[str]) -> str:
    if reasons == {DOMAIN}:
        return "domain"
    if reasons == {LOOP}:
        return "loop"
    if reasons == {DOMAIN, LOOP}:
        return "both"
    if reasons == {"AMBIGUOUS_SPAN"}:
        return "repeat"
    if reasons == {"SPAN_NOT_VERBATIM"}:
        return "verbatim"
    if reasons & SPAN and reasons & {DOMAIN, LOOP} and reasons <= SPAN | {DOMAIN, LOOP}:
        return "mixed"
    if len(reasons) == 1 and reasons <= {"EMPTY_ENTITY_NAME", "INVALID_ONTOLOGY_RELATION",
                                        "MISSING_REQUIRED_ATTRIBUTE"}:
        return "exception"
    raise ValueError(f"Unmapped reasons {sorted(reasons)}")


def build() -> list[dict]:
    for p, h in HASHES.items():
        require(digest(p) == h, str(p))
    all_rows = [json.loads(line) for line in CLAIMS.read_bytes().splitlines()]
    proposals = [json.loads(line) for line in REVIEW.read_bytes().splitlines()]
    review = {p["claim_id"]: p for p in proposals}
    require(len(review) == len(proposals) == 30 and all(p["review_status"] == "PENDING_HUMAN_REVIEW"
                                                       for p in proposals), "02A")
    require(len(all_rows) == len({c["claim_id"] for c in all_rows}) == 12067, "Inventory")
    flagged = [c for c in all_rows if c["disposition"] == "REVIEW_REQUIRED"]
    ids = {c["body_variant_id"] for c in flagged if not c.get("assertion_status")
           or "V5_ONTOLOGY_DISAGREEMENT" in c["reasons"]}
    require(len(ids) == 21 and set(review) == {c["claim_id"] for c in flagged if c["body_variant_id"] in ids},
            "02A article coverage")
    groups: dict[str, set[str]] = defaultdict(set)
    result = []
    for c in flagged:
        key, article = c["claim_id"], c["body_variant_id"]
        if key in review:
            require(review[key]["r2"] == c, "Changed review")
            group = "02A"
        else:
            group = route(set(c["reasons"]))
        groups[group].add(article)
        result.append(dict(group=group, article=article, claim_id=key, claim_sha256=c["claim_sha256"],
                           ordinal=c["ordinal"], case_id=review[key]["case_id"] if key in review else "",
                           reasons="|".join(sorted(c["reasons"])), disposition=c["disposition"]))
    require(Counter(row["group"] for row in result) == {
        "02A": 30, "domain": 459, "loop": 77, "both": 105, "repeat": 192,
        "verbatim": 173, "mixed": 31, "exception": 6} and len(set.union(*groups.values())) == 692, "Coverage")
    checks = {}
    for g, articles in groups.items():
        order = sorted(articles, key=lambda a: (hashlib.sha256(f"{SEED}/{g}/{a}".encode()).digest(), a))
        checks[g] = set(order[:CAP]) if g in {"domain", "loop", "both"} else articles
    for row in result:
        row["review_sample"] = int(row["article"] in checks[row["group"]])
    return sorted(result, key=lambda row: (row["group"], row["article"], row["ordinal"]))


def run(out: Path) -> None:
    rows = build()
    commit, dirty = get_git_info(ROOT)
    require(commit != "unknown", "Git")
    out.mkdir(exist_ok=False, parents=True)
    p = out/"queue.csv"
    with p.open("x", newline="", encoding="utf8") as f:
        w = csv.DictWriter(f, fieldnames=list(rows[0]))
        w.writeheader()
        w.writerows(rows)
    config = {"code": digest(Path(__file__)), "seed": SEED, "sample_cap_articles_per_rule": CAP}
    report = dict(experiment_id=out.name, protocol_version="v1-draft", seed=SEED, scientific_certification=False,
                  git=dict(commit=commit, dirty_state=dirty), config=config,
                  inputs=dict(data_hash=digest(CLAIMS), round02a=digest(REVIEW), query_hash=None, snapshot_hash=None,
                              entity_map_hash=None, relation_map_hash=None,
                              config_hash=hashlib.sha256(json.dumps(config, sort_keys=True).encode()).hexdigest()),
                  environment=dict(python=platform.python_version(), os=platform.platform()),
                  hardware=dict(cpu=platform.machine(), ram=os.sysconf("SC_PAGE_SIZE")*os.sysconf("SC_PHYS_PAGES")),
                  artifacts=dict(hashes={p.name: digest(p)}),
                  access=dict(state="dev", timestamp=utc_now_iso(), actor_or_runner=Path(__file__).name))
    with (out/"manifest.json").open("x") as f:
        json.dump(report, f, indent=2)


if __name__ == "__main__":
    run(Path(sys.argv[1]))
