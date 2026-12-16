"""Isolated Stage 4.10. Readiness never calls temporal normalization or writes its outputs."""

from __future__ import annotations

import argparse
from concurrent.futures import ThreadPoolExecutor
import json
import os
from collections import Counter, defaultdict
from collections.abc import Iterator
from datetime import datetime, timezone
from pathlib import Path
from platform import platform, processor, python_version
from typing import Any

import pyarrow.parquet as pq

from temporal.evidence_time import (
    BASIS_WAYBACK,
    _LD_RE,
    extract_publisher_published_at,
    parse_aware,
)

from .hashing import get_git_info, sha256_file, sha256_json, sha256_text
from .inventory import (
    CANONICAL_REVIEW,
    V31_REVIEW_SHA256,
    WAYBACK_CAPTURE_ADAPTER_VERSION,
    evaluate_wayback_memento_capture,
)
from .stage_4_10_to_4_18_prod import (
    APPROVED_SOURCES,
    claim_assertion,
    claim_lineage,
    ground_claim_exact_span,
    load_ontology_v2_rules,
    validate_claim_ontology_v2,
)
from .stage410_handoff import POLICY, _clock, _index
from .temporal_normalization import (
    run_stage410_temporal_normalization,
    verify_stage410_artifacts,
)

Row = dict[str, Any]
ROOT = Path(__file__).resolve().parents[2]
OUTPUTS = ROOT / "outputs"
H = OUTPUTS / "m1_s49_verified_handoff_20261213"
Q = OUTPUTS / "m1_s46_production_20261209/stage46_include_queue_3126.jsonl"
WS = OUTPUTS / "m1_s44_parser_v3_preexec_01/workspace"
TABLES = WS / "runs/m1_s44_parser_v3_02/tables"
BODY = OUTPUTS / "m1_s45_expansion_full_20261208/workspace"
WAVES = ("s43_expansion_20261207", "s43_expansion_wave2_20261207")
SALT = "s410-works-at-v1"
ONTOLOGY = ROOT / "config/ontology.yaml"


def require(ok: bool, label: str) -> None:
    if not ok:
        raise ValueError(label)


def lines(path: Path) -> list[Row]:
    return [json.loads(line) for line in path.read_bytes().splitlines() if line.strip()]


def checked(path: Path, digest: str) -> None:
    require(sha256_file(path) == digest, f"Hash mismatch: {path}")


def dump(path: Path, data: Any) -> None:
    with path.open("x", encoding="utf8", newline="\n") as f:
        json.dump(
            data, f, ensure_ascii=False, sort_keys=True, indent=2, allow_nan=False
        )
        f.write("\n")


def source_index(queue: dict[str, Row], hashes: dict[str, str]) -> dict[str, list[Row]]:
    def table(name: str) -> list[Row]:
        p = TABLES / (name + ".parquet")
        hashes[name] = sha256_file(p)
        return pq.read_table(p).to_pylist()

    review = WS / CANONICAL_REVIEW
    checked(review, V31_REVIEW_SHA256)
    excluded = set(
        pq.read_table(review, columns=["acquisition_event_id"]).column(0).to_pylist()
    )
    rets = table("retrievals")
    retrievals = {r["retrieval_id"]: r for r in rets}
    require(len(retrievals) == len(rets), "Duplicate retrieval")
    bodies = {
        r["body_variant_id"]: r["body_text_sha256"] for r in table("body_variants")
    }
    paths = {
        r["content_hash_sha256"]: r["raw_blob_path"]
        for r in table("raw_source_versions")
    }
    index = defaultdict(list)
    logs = {}
    for m in table("document_memberships"):
        aid = m["body_variant_id"]
        if aid not in queue:
            continue
        q = queue[aid]
        require(
            m["strict_input_eligible"] is True
            and q["cohort"] == "existing_s45"
            and bodies[aid] == q["body_text_sha256"],
            aid,
        )
        for rid in json.loads(m["retrieval_ids_json"]):
            r = retrievals[rid]
            raw = r["raw_blob_sha256"]
            require(
                r["strict_source_input_eligible"] is True
                and raw == m["raw_blob_sha256"]
                and q["source_id"] == r["source_id"],
                rid,
            )
            path = WS / r["evidence_path"]
            if path not in logs:
                checked(path, r["evidence_file_sha256"])
                logs[path] = path.read_bytes().splitlines()
            loc = r["evidence_locator"]
            require(loc.startswith("line:") and int(loc[5:]) > 0, rid)
            event = json.loads(logs[path][int(loc[5:]) - 1])
            require(sha256_json(event) == r["evidence_record_sha256"], rid)
            archive = r["archive_datetime"]
            adapter = None
            if archive:
                stamp, meta = evaluate_wayback_memento_capture(
                    event,
                    evidence_path=r["evidence_path"],
                    evidence_locator=loc,
                    reclassified=excluded,
                    missing_review=False,
                )
                require(
                    stamp == archive
                    and bool(meta)
                    and meta["adapter_version"] == WAYBACK_CAPTURE_ADAPTER_VERSION,
                    rid,
                )
                adapter = meta["adapter_version"]
            index[aid].append(
                dict(
                    retrieval_id=rid,
                    raw_blob_sha256=raw,
                    raw_html_path=(WS / paths[raw]).relative_to(ROOT).as_posix(),
                    archive_datetime=archive,
                    adapter_version=adapter,
                    source_url=event["url"],
                    retrieved_at_real=r["retrieved_at_real"],
                    evidence_record_sha256=r["evidence_record_sha256"],
                    evidence_path=r["evidence_path"],
                    evidence_locator=loc,
                )
            )
    for wave in WAVES:
        ws = OUTPUTS / wave / "workspace"
        att = ws / "attempts.jsonl"
        hashes[wave] = sha256_file(att)
        lookup = {
            (q["body_text_sha256"], q["source_id"]): aid
            for aid, q in queue.items()
            if q["cohort"] == wave
        }
        for i, a in enumerate(lines(att), 1):
            aid = lookup.get((a.get("body_text_sha256"), a["source_id"]))
            if aid is None:
                continue
            require(a["parser_pass"] is True and a["http_status"] == 200, aid)
            raw = a["raw_blob_sha256"]
            index[aid].append(
                dict(
                    retrieval_id=a["attempt_id"],
                    raw_blob_sha256=raw,
                    raw_html_path=(ws / "raw_blobs" / (raw + ".bin"))
                    .relative_to(ROOT)
                    .as_posix(),
                    source_url=a["url"],
                    retrieved_at_real=a["retrieved_at_real"],
                    evidence_path=att.relative_to(ROOT).as_posix(),
                    evidence_locator=f"line:{i}",
                    evidence_record_sha256=sha256_json(a),
                )
            )
    require(
        set(index) == set(queue),
        f"Missing source links: {len(queue.keys() - index.keys())}",
    )
    return index


def publisher_date(html: bytes) -> tuple[datetime, str, str] | None:
    """Tolerate only literal CR/LF in non-temporal NewsArticle text. Never edit HTML."""
    strict = extract_publisher_published_at(html)
    if strict:
        return strict
    blocks = [b for b in _LD_RE.findall(html) if b'"datePublished"' in b]
    if len(blocks) != 1:
        return None

    def unique(pairs: list[tuple[str, Any]]) -> Row:
        if len(dict(pairs)) != len(pairs):
            raise ValueError("Duplicate JSON-LD key")
        return dict(pairs)

    try:
        doc = json.loads(
            blocks[0].decode("utf8"), strict=False, object_pairs_hook=unique
        )
    except ValueError:
        return None
    if not isinstance(doc, dict) or doc.get("@type") != "NewsArticle":
        return None
    # Ignore CR/LF in these text fields only when checking for control characters.
    changed = False
    for name in ("headline", "description", "keywords"):
        value = doc.get(name)
        if isinstance(value, str) and ("\n" in value or "\r" in value):
            doc[name] = value.replace("\n", "").replace("\r", "")
            changed = True
    if not changed or any(ord(c) < 32 for field in _strings(doc) for c in field):
        return None
    raw = doc.get("datePublished")
    stamp = parse_aware(raw) if isinstance(raw, str) else None
    if stamp is None or blocks[0].count(b'"datePublished"') != 1:
        return None
    return stamp, raw, "newsarticle_text_crlf_v1"


def _strings(obj: Any) -> Iterator[str]:
    if isinstance(obj, str):
        yield obj
    elif isinstance(obj, (dict, list)):
        for item in obj:
            yield from _strings(item)
            if isinstance(obj, dict):
                yield from _strings(obj[item])


def inspect_sources(aid: str, q: Row, body: str, links: list[Row]) -> list[Row]:
    require(
        q["source_id"] in APPROVED_SOURCES
        and sha256_text(body) == q["body_text_sha256"],
        aid,
    )
    versions = []
    for link in links:
        require(
            bool(link["source_url"]) and bool(parse_aware(link["retrieved_at_real"])),
            aid,
        )
        sv = dict(
            link,
            body_variant_id=aid,
            source_version_id=sha256_json(
                [aid, link["retrieval_id"], link["raw_blob_sha256"]]
            ),
            source_id=q["source_id"],
            body_sha256=q["body_text_sha256"],
            clean_text=body,
        )
        clock = _clock(
            {**sv, "raw_html_path": str(ROOT / link["raw_html_path"])},
            {"decision": "INCLUDE"},
            publisher_parser=publisher_date,
        )
        require(clock["html_scanned"] is True, aid)
        versions.append(dict(sv, clock=clock))
    return versions


def prepare() -> tuple[list[Row], list[Row], dict]:
    checked(Q, "86ca04a3c416271958b10cdbd8adcfb2f5eb6aaf1588b10332e18b73a89af60f")
    manifest = H / "handoff_manifest.json"
    checked(
        manifest, "580cf1e7178950f9382c6f0fb7de76b1b6a124ecfc64494742392fbe699b35d7"
    )
    for name, digest in json.loads(manifest.read_bytes())["outputs"].items():
        checked(H / name, digest)
    articles = _index(lines(H / "extracted_claims_verified.jsonl"))
    queue = _index(lines(Q))
    require(len(queue) == 3126 and queue.keys() == articles.keys(), "4.6/4.9 coverage")
    hashes = {
        "queue": sha256_file(Q),
        "handoff": sha256_file(manifest),
        "ontology": sha256_file(ONTOLOGY),
    }
    links = source_index(queue, hashes)
    require(
        sha256_json(hashes)
        == "e284061e093745093858642a4b60cede9b2cc550ef33efaa715dc0882512506c",
        "Source index differs from the reviewed Stage 4.10 readiness inputs",
    )
    rules = load_ontology_v2_rules(ONTOLOGY)
    versions, claims = [], []

    def load(aid: str) -> tuple[str, str, list[Row]]:
        q = queue[aid]
        body = (BODY / q["body_file"]).read_text(encoding="utf8")
        return aid, body, inspect_sources(aid, q, body, links[aid])

    with ThreadPoolExecutor(max_workers=6) as pool:
        loaded = list(pool.map(load, sorted(queue)))
    for aid, body, group in loaded:
        q = queue[aid]
        a = articles[aid]
        require(
            a["body_text_sha256"] == q["body_text_sha256"]
            and a.get("source_id", q["source_id"]) == q["source_id"],
            aid,
        )
        versions.extend(group)
        for i, item in enumerate(a["claims"]):
            origin = claim_lineage(a, i, item)
            grounded, err = ground_claim_exact_span(item, body, a["body_text_sha256"])
            require(
                bool(grounded)
                and not err
                and not validate_claim_ontology_v2(item, rules)
                and item["span_verified"] is True
                and item["strict_ontology_valid"] is True,
                f"{origin}: {err}",
            )
            status, neg, spec, rule = claim_assertion(item, origin["extractor_version"])
            claims.append(
                dict(
                    grounded,
                    **origin,
                    body_variant_id=aid,
                    source_id=q["source_id"],
                    is_negative=neg,
                    is_speculative=spec,
                    assertion_status=status,
                    q7_rule=rule,
                    valid_from_inferred=item.get("valid_from_inferred", False),
                )
            )
    require(
        len({c["claim_id"] for c in claims}) == len(claims) == 11209, "claim coverage"
    )
    require(
        len({s["source_version_id"] for s in versions}) == len(versions),
        "Duplicate version",
    )
    return claims, versions, hashes


def candidates(claims: list[Row], flags: list[Row]) -> tuple[list[Row], list[Row]]:
    lookup = {c["claim_id"]: c for c in claims if c["relation_id"] == "works_at"}
    strata = defaultdict(list)
    population = []
    for f in flags:
        c = lookup[f["claim_id"]]
        require(
            all(
                f[k] == c[k]
                for k in ("subject", "object", "body_variant_id", "evidence_quote")
            ),
            c["claim_id"],
        )
        stratum = "+".join(sorted(f["categories"]))
        row = dict(
            f,
            stratum=stratum,
            source_id=c["source_id"],
            assertion_status=c["assertion_status"],
            start=c["evidence_span_start"],
            end=c["evidence_span_end"],
            quote_sha256=c["evidence_text_hash"],
        )
        population.append(row)
        if c["assertion_status"] == "ASSERTED":
            strata[stratum].append(row)
    require(len({r["claim_id"] for r in population}) == len(flags), "Duplicate flag")
    sample = []
    for key, group in sorted(strata.items()):
        for r in sorted(group, key=lambda x: sha256_json([SALT, key, x["claim_id"]]))[
            :59
        ]:
            sample.append(
                dict(
                    r,
                    stratum_size=len(group),
                    selection_fraction=min(59, len(group)) / len(group),
                )
            )
    return population, sample


def preferred(versions: list[Row]) -> list[Row]:
    eligible = [s for s in versions if s["clock"]["temporal_eligible"]]
    tier1 = [s for s in eligible if s["clock"]["evidence_time_basis"] == BASIS_WAYBACK]
    return sorted(
        tier1 or eligible,
        key=lambda s: (
            parse_aware(s["clock"]["evidence_observed_at"]),
            s["retrieval_id"],
        ),
    )


def normalize(out: Path, claims: list[Row], versions: list[Row]) -> Row:
    """Internal last step. Only entered after the full readiness checks or in synthetic tests."""
    by_article = defaultdict(list)
    for sv in versions:
        by_article[sv["body_variant_id"]].append(sv)
    proofs, paths = [], []
    (out / "proofs").mkdir()
    for group in by_article.values():
        for sv in preferred(group):
            clock = sv["clock"]
            proof = {
                k: sv[k]
                for k in (
                    "source_version_id",
                    "body_sha256",
                    "retrieval_id",
                    "raw_blob_sha256",
                    "evidence_record_sha256",
                    "evidence_path",
                    "evidence_locator",
                    "raw_html_path",
                )
            }
            proof.update(
                original_url=sv["source_url"],
                basis=clock["evidence_time_basis"],
                observed_at=clock["evidence_observed_at"],
            )
            pid = sha256_json(proof)
            path = out / "proofs" / (pid + ".json")
            dump(path, proof)
            proofs.append(
                dict(
                    proof,
                    proof_id=pid,
                    proof_path=str(path),
                    proof_sha256=sha256_file(path),
                )
            )
    for c in claims:
        group = by_article[c["body_variant_id"]]
        require(bool(group), c["claim_id"])
        for sv in group:
            paths.append(
                dict(
                    claim_id=c["claim_id"],
                    provenance_id=sha256_json([c["claim_id"], sv["source_version_id"]]),
                    **{
                        k: sv[k]
                        for k in (
                            "retrieval_id",
                            "source_version_id",
                            "source_url",
                            "raw_blob_sha256",
                        )
                    },
                )
            )
    run_stage410_temporal_normalization(
        out,
        run_id=out.name,
        claims=claims,
        claim_provenance=paths,
        source_versions=versions,
        observation_proofs=proofs,
        temporal_policy=POLICY,
    )
    check = verify_stage410_artifacts(out, claims=claims, source_versions=versions)
    require(
        check["status"] == "PASS" and check["input_claim_count"] == len(claims),
        "Stage 4.10 verification",
    )
    winners = {
        s["source_version_id"]: s
        for group in by_article.values()
        for s in preferred(group)[:1]
    }
    for row in pq.read_table(out / "claims_temporal.parquet").to_pylist():
        if row["temporal_eligible"]:
            sv = winners[row["source_version_id"]]
            require(
                parse_aware(row["evidence_observed_at"])
                == parse_aware(sv["clock"]["evidence_observed_at"])
                and row["evidence_time_basis"] == sv["clock"]["evidence_time_basis"],
                row["claim_id"],
            )
        else:
            require(not preferred(by_article[row["body_variant_id"]]), row["claim_id"])
    return check


def run(out: Path, *, production: bool = False) -> Row:
    if out.exists():
        raise FileExistsError(out)
    claims, versions, hashes = prepare()
    flags = json.loads((H / "works_at_checked_audit.json").read_bytes())[
        "flagged_candidates"
    ]
    population, sample = candidates(claims, flags)
    require(len(population) == 873, "flag coverage")
    by_article = defaultdict(list)
    for s in versions:
        by_article[s["body_variant_id"]].append(s)
    basis = {
        aid: preferred(v)[0]["clock"]["evidence_time_basis"]
        if preferred(v)
        else "TIME_BASIS_UNVERIFIED"
        for aid, v in by_article.items()
    }
    summary = dict(
        stage="4.10",
        mode="production" if production else "readiness",
        articles=len(basis),
        claims=len(claims),
        retrieval_links=len(versions),
        raw_html_unique=len({s["raw_blob_sha256"] for s in versions}),
        article_basis=Counter(basis.values()),
        claim_basis=Counter(basis[c["body_variant_id"]] for c in claims),
        modified_after_publication=Counter(
            str(s["clock"]["modified_after_publication"]) for s in versions
        ),
        q7=Counter(r["assertion_status"] for r in population),
        asserted_strata=Counter(
            r["stratum"] for r in population if r["assertion_status"] == "ASSERTED"
        ),
        sample=Counter(r["stratum"] for r in sample),
        sample_articles=len({r["body_variant_id"] for r in sample}),
    )
    out.mkdir(parents=True, exist_ok=False)
    dump(
        out / "source_audit.json",
        [{k: v for k, v in s.items() if k != "clean_text"} for s in versions],
    )
    if production:
        summary["verification"] = normalize(out, claims, versions)
    else:
        dump(out / "works_at_frame.json", population)
        dump(out / "works_at_sample.json", sample)
    dump(out / "summary.json", summary)
    commit, dirty = get_git_info(ROOT)
    cfg = dict(
        policy=POLICY,
        sample_salt=SALT,
        cap=59,
        code={
            p.name: sha256_file(p)
            for p in [
                Path(__file__),
                Path(__file__).with_name("stage410_handoff.py"),
                Path(__file__).with_name("temporal_normalization.py"),
                Path(__file__).with_name("stage_4_10_to_4_18_prod.py"),
                ROOT / "src/temporal/evidence_time.py",
            ]
        },
    )
    dump(
        out / "manifest.json",
        dict(
            experiment_id=out.name,
            protocol_version="v1-draft",
            git=dict(commit=commit, dirty_state=dirty),
            inputs=dict(
                files=hashes,
                data_hash=sha256_json(hashes),
                config_hash=sha256_json(cfg),
                snapshot_hash=None,
                entity_map_hash=None,
                relation_map_hash=None,
                query_hash=None,
            ),
            config=cfg,
            seed=None,
            environment=dict(os=platform(), python=python_version()),
            hardware=dict(
                cpu=processor() or os.cpu_count(),
                ram=os.sysconf("SC_PAGE_SIZE") * os.sysconf("SC_PHYS_PAGES")
                if hasattr(os, "sysconf")
                else None,
            ),
            artifacts=dict(
                hashes={p.name: sha256_file(p) for p in out.iterdir() if p.is_file()}
            ),
            access=dict(
                state="dev",
                timestamp=datetime.now(timezone.utc).isoformat(),
                actor_or_runner="stage410_production",
            ),
            mode=summary["mode"],
            scientific_certification=False,
        ),
    )
    return summary


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--out-dir", required=True, type=Path)
    parser.add_argument("--execute-approved-stage410", action="store_true")
    args = parser.parse_args()
    print(json.dumps(run(args.out_dir, production=args.execute_approved_stage410)))
