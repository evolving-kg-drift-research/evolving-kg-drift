"""D19 pilot projection and pre-registered S413-V2-A frame. No upstream writes."""

from __future__ import annotations

import json
from collections import Counter, defaultdict
from pathlib import Path
from typing import Any

import pyarrow.parquet as pq
from temporal.evidence_time import parse_aware
from temporal.schema import ContractError

from . import stage413_audit as v1
from .hashing import sha256_file, sha256_json, sha256_text
from .stage410_production import TABLES

PACK = "S413-V2-A"
OUT = v1.OUTPUTS / "m1_s413_v2_blind_20261214"
LOG = v1.ROOT / "decisions/decision_log.jsonl"
V1_SAMPLE = v1.OUTPUTS / "m1_s413_post412_blind_20261214/sample.json"
TEMP = v1.OUTPUTS / "m1_s410_production_20261213/claims_temporal.parquet"
D19 = "s413_d19_core_8rel_v2a_20261214"
EXPECTED = dict(
    developed_by=3001,
    released_by=915,
    works_at=1991,
    partners_with=448,
    integrated_into=351,
    invested_in=233,
    acquired_by=75,
    based_on=38,
)
ALLOCATION = {
    r: 12 if r in ("developed_by", "released_by", "works_at") else 10 for r in EXPECTED
}
Row = dict[str, Any]


def require(ok: bool, msg: str) -> None:
    if not ok:
        raise ContractError(msg)


def in_core(relation: str) -> bool:
    """D19 applies after 3B-1. Never expand the effective population."""
    if relation in EXPECTED:
        return True
    if relation in ("succeeded_by", "version_of", "is_CEO_of"):
        return False
    raise ContractError(f"Unknown relation: {relation}")


def draw_ids(
    frame: dict[str, list[str]], allocation: dict[str, int], salt: str
) -> list[str]:
    ids = [i for group in frame.values() for i in group]
    require(
        bool(salt) and frame.keys() == allocation.keys() and len(ids) == len(set(ids)),
        "Invalid frame",
    )
    selected = []
    for rel, n in allocation.items():
        require(0 < n <= len(frame[rel]), f"Insufficient frame: {rel}")
        selected.extend(
            sorted(frame[rel], key=lambda i: (sha256_text(f"{salt}|draw|{i}"), i))[:n]
        )
    return sorted(selected, key=lambda i: (sha256_text(f"{salt}|order|{i}"), i))


def read(path: Path) -> list[Row]:
    return pq.read_table(path).to_pylist()


def exclusions(
    temporal: list[Row], lineage: list[Row]
) -> tuple[set[str], set[str], set[str]]:
    gold = json.loads(v1.GOLD50_PATH.read_bytes())["articles"]
    previous = {
        x["body_variant_id"]
        for p in (v1.WORKS_AT_DEV_PATH, v1.R3_BLIND_PATH, V1_SAMPLE)
        for x in json.loads(p.read_bytes())
    }
    by_raw: dict[str, set[str]] = defaultdict(set)
    urls: dict[str, set[str]] = defaultdict(set)
    hashes: dict[str, str] = {}
    for directory in (TABLES, v1.ROOT / "data/evolving_kg_downstream_v3_1/tables"):
        for x in read(directory / "body_variants.parquet"):
            hashes[x["body_variant_id"]] = x["body_text_sha256"]
        for x in read(directory / "source_versions.parquet"):
            if x["canonical_or_final_url"]:
                by_raw[x["raw_blob_sha256"]].add(x["canonical_or_final_url"])
        for x in read(directory / "document_memberships.parquet"):
            urls[x["body_variant_id"]].update(by_raw[x["raw_blob_sha256"]])
    for x in temporal + lineage:
        bv = x["body_variant_id"]
        hashes[bv] = x["body_sha256"]
        if x["source_url"]:
            urls[bv].add(x["source_url"])
    gold_ids = set()
    for x in gold:
        i = x["article_id"]
        if i.startswith("tuoitre_v2:"):
            urls[i].update(by_raw[i.split(":")[1]])
            hashes[i] = x["text_sha256"]
        require(hashes[i] == x["text_sha256"] and bool(urls[i]), f"Unmapped gold: {i}")
        gold_ids.add(i)
    blocked = previous | gold_ids
    require(
        len(gold_ids) == 50
        and len(previous) == 306
        and all(urls[i] and hashes[i] for i in blocked),
        "Missing source",
    )
    banned = set().union(*(urls[i] for i in blocked))
    require(
        len(set().union(*(urls[i] for i in gold_ids))) == 69 and len(banned) == 396,
        "URL manifest mismatch",
    )
    excluded_hashes = {hashes[i] for i in blocked}
    blocked.update(
        i for i, h in hashes.items() if h in excluded_hashes or urls[i] & banned
    )
    return blocked, excluded_hashes, banned


def build_frame() -> tuple[dict[str, list[str]], dict[str, Row], Row]:
    manifest = json.loads((v1.S412_DIR / "manifest.json").read_bytes())
    for name, digest in manifest["artifacts"]["hashes"].items():
        require(sha256_file(v1.S412_DIR / name) == digest, name)
    temporal = read(TEMP)
    clocks = {x["claim_id"]: x for x in temporal}
    lineage = read(v1.S412_DIR / "fact_version_lineage.parquet")
    lin = {x["fact_version_id"]: x for x in lineage}
    facts = read(v1.S412_DIR / "fact_versions.parquet")
    require(
        len(lin)
        == len(lineage)
        == len(facts)
        == len({x["fact_version_id"] for x in facts})
        == 10783
        and len(clocks) == len(temporal),
        "Duplicate IDs",
    )
    blocked, excluded, banned = exclusions(temporal, lineage)
    twins = set()
    for line in v1.TWINS_PATH.read_bytes().splitlines():
        pair = json.loads(line)
        ids = {pair["left_body_variant_id"], pair["right_body_variant_id"]}
        if ids & blocked:
            twins.update(ids)
    frame: dict[str, list[str]] = defaultdict(list)
    core = {}
    edges = set()
    for x in facts:
        i = x["fact_version_id"]
        link = lin[i]
        if not link["is_effective_3b1_projectable"] or not in_core(x["relation_id"]):
            continue
        t = clocks[link["claim_id"]]
        require(
            t["temporal_eligible"]
            and parse_aware(x["evidence_observed_at"]) is not None
            and all(
                x[k] == t[k]
                for k in (
                    "evidence_observed_at",
                    "valid_from",
                    "valid_to",
                    "assertion_status",
                )
            )
            and all(
                t[k] == link[k]
                for k in (
                    "body_variant_id",
                    "body_sha256",
                    "source_url",
                    "source_version_id",
                )
            )
            and x["source_url"] == link["source_url"]
            and bool(x["source_url"]),
            i,
        )
        core[i] = {
            **x,
            "claim_id": link["claim_id"],
            "body_variant_id": link["body_variant_id"],
            "body_sha256": link["body_sha256"],
        }
        edges.add((x["subject_id"], x["relation_id"], x["object_id"]))
        if (
            link["body_variant_id"] in blocked
            or link["body_sha256"] in excluded
            or x["source_url"] in banned
        ):
            continue
        require(link["body_variant_id"] not in twins, "Near-duplicate leakage")
        frame[x["relation_id"]].append(i)
    require(
        len(core) == 8851
        and len(edges) == 4978
        and {r: len(ids) for r, ids in frame.items()} == EXPECTED,
        "D19 population mismatch",
    )
    return (
        {r: sorted(ids) for r, ids in frame.items()},
        core,
        dict(
            core_counts=Counter(x["relation_id"] for x in core.values()),
            edges=len(edges),
            excluded_urls=sorted(banned),
            excluded_hashes=sorted(excluded),
            near_duplicate_overlap=0,
        ),
    )


GOLD_REPORT = v1.OUTPUTS / "s49_gold50_v20_eval/gold50_v20_eval_report_v5.json"
GOLD_PREDS = GOLD_REPORT.with_name("gold50_v20_predictions_v5.jsonl")
S411 = v1.OUTPUTS / "m1_s411_production_20261214"
V1_VERDICT = (
    v1.OUTPUTS / "m1_s413_post412_result_20261214/s413_post412_101_adjudicated.jsonl"
)


def audit(
    core: dict[str, Row],
) -> tuple[Row, dict[str, str], dict[str, tuple[str, str]]]:
    mentions = v1.load_mentions_by_claim_id(
        [json.loads(line) for line in v1.S49_HANDOFF.read_bytes().splitlines()]
    )
    queue = {
        x["body_variant_id"]: v1.BODY_DIR / x["body_file"]
        for x in map(json.loads, v1.S46_QUEUE.read_bytes().splitlines())
    }
    bodies: dict[str, str] = {}
    gold = json.loads(v1.GOLD50_PATH.read_bytes())["articles"]
    gold_hashes = {a["text_sha256"] for a in gold}
    production: dict[str, dict[tuple[str, str, str], set[str | None]]] = defaultdict(
        lambda: defaultdict(set)
    )
    for i, x in core.items():
        bv = x["body_variant_id"]
        if bv not in bodies:
            bodies[bv] = queue[bv].read_text(encoding="utf-8")
            require(sha256_text(bodies[bv]) == x["body_sha256"], bv)
        start, end = x["evidence_span_start"], x["evidence_span_end"]
        text = bodies[bv]
        require(
            0 <= start < end <= len(text)
            and sha256_text(text[start:end]) == x["evidence_text_hash"],
            i,
        )
        sub, obj = mentions[x["claim_id"]]
        if x["body_sha256"] in gold_hashes:
            production[x["body_sha256"]][(norm(sub), x["relation_id"], norm(obj))].add(
                x["event_stage_normalized"]
            )
    report = json.loads(GOLD_REPORT.read_bytes())
    require(
        report["http_200_count"] == len(gold) == 50
        and report["prompt_version"] == "v5",
        "Gold report",
    )
    coverage = {
        x["body_text_sha256"]
        for x in map(json.loads, v1.S46_QUEUE.read_bytes().splitlines())
    }
    stats: Row = {}
    predictions = {
        x["code"]: {
            (norm(p["subject"]), p["relation"], norm(p["object"]))
            for p in x["predictions"]
        }
        for x in map(json.loads, GOLD_PREDS.read_bytes().splitlines())
    }
    disagreements = []
    v5_overlap = 0
    v5_total = 0
    for mode in ("strict", "relaxed"):
        by_rel = report["per_relation_" + mode]
        tp = sum(x["tp"] for r, x in by_rel.items() if r in EXPECTED)
        fn = sum(x["fn"] for r, x in by_rel.items() if r in EXPECTED)
        stats["V5_" + mode] = dict(
            tp=tp,
            fn=fn,
            recall=tp / (tp + fn),
            by_relation={r: by_rel.get(r) for r in EXPECTED},
        )
    total, matched, covered, agreed, compared = Counter(), Counter(), Counter(), 0, 0
    for article in gold:
        digest = article["text_sha256"]
        keys = {
            (norm(f["subject"]), f["relation"], norm(f["object"])): f["attributes"]
            for f in article["facts"]
            if f["relation"] in EXPECTED
        }
        hits = len(predictions[article["code"]].intersection(keys))
        v5_total += hits
        if digest in coverage:
            v5_overlap += hits
        for key, attrs in keys.items():
            rel = key[1]
            total[rel] += 1
            if digest in coverage:
                covered[rel] += 1
            if key in production.get(digest, {}):
                matched[rel] += 1
                if "event_stage" in attrs:
                    compared += 1
                    agreed += production[digest][key] == {attrs["event_stage"]}
                    if production[digest][key] != {attrs["event_stage"]}:
                        disagreements.append(
                            dict(
                                article=article["code"],
                                triple=key,
                                gold=attrs["event_stage"],
                                projected=sorted(production[digest][key]),
                            )
                        )
    require(v5_total == stats["V5_strict"]["tp"], "V5 recall mismatch")
    require(
        total.total() == stats["V5_strict"]["tp"] + stats["V5_strict"]["fn"],
        "Gold denominator",
    )
    stats["D19_exact_text_hash_strict"] = dict(
        gold=total,
        covered=covered,
        matched=matched,
        covered_articles=len(gold_hashes & coverage),
        v5_matches_on_covered_gold=v5_overlap,
        event_stage_disagreements=disagreements,
        covered_recall=matched.total() / covered.total(),
        all_gold_retrieval_yield=matched.total() / total.total(),
        event_stage_agreement=[agreed, compared],
    )
    pending = {
        json.loads(line)["claim_id"]
        for line in (S411 / "pending_review_claims.jsonl").read_bytes().splitlines()
    }
    require(
        len(pending) == 190
        and not pending.intersection(x["claim_id"] for x in core.values()),
        "Pending leakage",
    )
    merges, frag = v1.audit_entity_linking(
        read(v1.S412_DIR / "entity_mapping_versions.parquet"), list(core.values())
    )
    require(len(merges) == 44, "Mapping drift")
    clocks = {t["claim_id"]: t for t in read(TEMP)}
    proofs = {}
    for row in core.values():
        clock = clocks[row["claim_id"]]
        pid = Path(clock["proof_ref"]).stem
        if pid not in proofs:
            proof = json.loads((TEMP.parent / "proofs" / (pid + ".json")).read_bytes())
            require(sha256_json(proof) == pid, "Clock proof hash")
            proofs[pid] = proof
        proof = proofs[pid]
        require(
            proof["observed_at"] == row["evidence_observed_at"]
            and proof["original_url"] == row["source_url"]
            and proof["body_sha256"] == row["body_sha256"]
            and proof["basis"] == clock["evidence_time_basis"],
            pid,
        )
    return (
        dict(
            gold=stats,
            clock_proofs=len(proofs),
            clock_proofs_hash=sha256_json(sorted(proofs)),
            merge_clusters=len(merges),
            fragmentation_candidates=frag["candidate_fragmentation_pairs_top_entities"],
            temporal_lineage_matches=len(core),
            exact_spans=len(core),
            pending_excluded=len(pending),
            upstream_decisions=json.loads((S411 / "summary.json").read_bytes())[
                "counts_option2_primary"
            ],
            source_copying=v1.audit_source_copying(
                [
                    x
                    for x in read(v1.S412_DIR / "fact_version_lineage.parquet")
                    if x["fact_version_id"] in core
                ],
                [json.loads(line) for line in v1.TWINS_PATH.read_bytes().splitlines()],
            ),
        ),
        bodies,
        mentions,
    )


def norm(name: str) -> str:
    return " ".join(name.casefold().split())


def render(
    frame: dict[str, list[str]],
    core: dict[str, Row],
    bodies: dict[str, str],
    mentions: dict[str, tuple[str, str]],
) -> tuple[list[Row], str]:
    lock = json.loads(LOG.read_bytes().splitlines()[103])
    path = OUT / "frame_manifest.json"
    require(
        lock["decision_id"] == D19 and lock["frame_sha256"] == sha256_file(path),
        "Lock mismatch",
    )
    manifest = json.loads(path.read_bytes())
    require(
        manifest["frame"] == frame
        and manifest["allocation"] == ALLOCATION
        and manifest["salt"] == lock["salt"]
        and manifest["core_hash"] == sha256_json(core),
        "Frame changed",
    )
    for name, digest in manifest["input_hashes"].items():
        require(sha256_file(v1.ROOT / name) == digest, name)
    rows = []
    texts = {}
    for i in draw_ids(frame, ALLOCATION, lock["salt"]):
        x = core[i]
        bv = x["body_variant_id"]
        texts[bv] = bodies[bv]
        sub, obj = mentions[x["claim_id"]]
        start, end = x["evidence_span_start"], x["evidence_span_end"]
        rows.append(
            dict(
                fact_version_id=i,
                claim_id=x["claim_id"],
                body_variant_id=bv,
                source_id=x["source_id"],
                source_url=x["source_url"],
                subject=sub,
                relation=x["relation_id"],
                object=obj,
                event_stage=x["event_stage"],
                org_role=x["org_role"],
                start=start,
                end=end,
                quote_sha256=x["evidence_text_hash"],
                evidence_quote=bodies[bv][start:end],
            )
        )
    return rows, v1._render_review_html(rows, texts, sha256_json(rows), pack_id=PACK)
