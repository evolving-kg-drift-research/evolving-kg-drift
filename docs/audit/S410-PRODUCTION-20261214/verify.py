"""Independent, read-only Stage 4.10 artifact audit. No imports from the pipeline."""

from __future__ import annotations

import ast
import csv
import hashlib
import json
from collections import Counter, defaultdict
from concurrent.futures import ThreadPoolExecutor
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pyarrow.parquet as pq

ROOT = Path(__file__).resolve().parents[3]
OUT = ROOT / "outputs/m1_s410_production_20261213"
READY = ROOT / "outputs/m1_s410_readiness_20261213_v2"
HANDOFF = (
    ROOT / "outputs/m1_s49_verified_handoff_20261213/extracted_claims_verified.jsonl"
)


def check(ok: bool, label: str) -> None:
    if not ok:
        raise ValueError(label)


def digest(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def canon(obj: object) -> str:
    return digest(
        json.dumps(
            obj, sort_keys=True, ensure_ascii=False, separators=(",", ":")
        ).encode()
    )


def time(value: str) -> datetime:
    dt = datetime.fromisoformat(value.replace("Z", "+00:00"))
    check(dt.utcoffset() is not None, value)
    return dt


def proof(path: Path) -> tuple[str, tuple[dict, str]]:
    data = path.read_bytes()
    p = json.loads(data)
    check(canon(p) == path.stem, path.name)
    return path.stem, (p, digest(data))


def main() -> None:
    def read(name: str) -> dict:
        return json.loads((OUT / name).read_bytes())

    m = read("manifest.json")
    tm = read("temporal_normalization_manifest.json")
    check(
        m["mode"] == "production"
        and tm["stage"] == "4.10"
        and tm["run_id"] == OUT.name,
        "run",
    )
    check(
        canon(
            {
                k: v
                for k, v in tm.items()
                if k not in {"created_at_real", "semantic_sha256"}
            }
        )
        == tm["semantic_sha256"],
        "semantic hash",
    )
    check(
        m["config"] == json.loads((READY / "manifest.json").read_bytes())["config"],
        "config drift",
    )
    for name, h in m["artifacts"]["hashes"].items():
        check(digest((OUT / name).read_bytes()) == h, name)
    for name, a in tm["artifacts"].items():
        check(
            a["row_count"] == 11209 and m["artifacts"]["hashes"][name] == a["sha256"],
            name,
        )
    check(
        digest(HANDOFF.read_bytes())
        == "eb06110e22758d1488d211ff1bb0fdf47af7a49abf3d3cd67cf96459979f930f",
        "handoff",
    )
    articles = list(map(json.loads, HANDOFF.read_bytes().splitlines()))
    claims = {c["claim_id"]: (a, c) for a in articles for c in a["claims"]}
    check(
        len(articles) == 3126
        and len(claims) == 11209 == sum(len(a["claims"]) for a in articles),
        "source counts",
    )
    check(
        digest((OUT / "source_audit.json").read_bytes())
        == "23a7c11b003e555572c77917599441b059ed90db6b21230b223447176b59271f",
        "readiness audit",
    )
    groups = defaultdict(list)
    for s in read("source_audit.json"):
        groups[s["body_variant_id"]].append(s)
    check(set(groups) == {a["body_variant_id"] for a in articles}, "article coverage")
    winners, expected_proofs = {}, set()
    mixed = 0
    with ThreadPoolExecutor(8) as pool:
        proofs = dict(pool.map(proof, (OUT / "proofs").glob("*.json")))
    by_version = {p["source_version_id"]: pid for pid, (p, _) in proofs.items()}
    for aid, rows in groups.items():
        arch = [s for s in rows if s.get("archive_datetime")]
        mixed += int(0 < len(arch) < len(rows))
        field = (
            "wayback_archive_datetime" if arch else "publisher_declared_published_at"
        )
        conf = 0.96 if arch else 0.75
        for s in arch or rows:
            clock = s["clock"]
            dt = time(s.get("archive_datetime") or clock["published_at_declared"])
            check(
                dt <= time(s["retrieved_at_real"])
                and dt == time(clock["evidence_observed_at"]),
                aid,
            )
            local = dt.astimezone(timezone(timedelta(hours=7)))
            check(
                time(clock["atomic_cutoff_utc"])
                == local.replace(hour=23, minute=59, second=59, microsecond=999999),
                aid,
            )
            pid = by_version[s["source_version_id"]]
            expected_proofs.add(pid)
            p = proofs[pid][0]
            check(
                all(
                    p[k] == s[k]
                    for k in (
                        "body_sha256",
                        "retrieval_id",
                        "raw_blob_sha256",
                        "evidence_path",
                        "evidence_locator",
                        "evidence_record_sha256",
                        "raw_html_path",
                    )
                )
                and p["original_url"] == s["source_url"]
                and p["basis"] == field
                and time(p["observed_at"]) == dt,
                pid,
            )
        best = min(
            arch or rows,
            key=lambda s: (time(s["clock"]["evidence_observed_at"]), s["retrieval_id"]),
        )
        winners[aid] = (best, field, conf, len(arch or rows))
    check(mixed == 40 and expected_proofs == set(proofs), "tier selection")

    def indexed(rows: list[dict]) -> dict:
        result = {r["claim_id"]: r for r in rows}
        check(result.keys() == claims.keys() and len(rows) == 11209, "1:1")
        return result

    ct = indexed(pq.read_table(OUT / "claims_temporal.parquet").to_pylist())
    et = indexed(pq.read_table(OUT / "evidence_time_provenance.parquet").to_pylist())
    with (OUT / "temporal_extraction_audit.csv").open(encoding="utf8", newline="") as f:
        audit = indexed(list(csv.DictReader(f)))
    rules = ROOT / "src/kg_pipeline/stage_4_10_to_4_18_prod.py"
    check(digest(rules.read_bytes()) == m["config"]["code"][rules.name], "Q7 version")
    patterns = {
        n.targets[0].id: ast.literal_eval(n.value)
        for n in ast.parse(rules.read_bytes()).body
        if isinstance(n, ast.Assign)
        and isinstance(n.targets[0], ast.Name)
        and n.targets[0].id in ("Q7_NEGATED_PATTERNS", "Q7_SPECULATIVE_PATTERNS")
    }
    special = 0
    for cid, (a, c) in claims.items():
        aid = a["body_variant_id"]
        s, field, conf, n = winners[aid]
        t, e, r = ct[cid], et[cid], audit[cid]
        special += int(s["clock"]["publisher_parser"] == "newsarticle_text_crlf_v1")
        pid = by_version[s["source_version_id"]]
        check(
            t["body_variant_id"] == aid
            and t["source_url"] == s["source_url"]
            and t["body_sha256"] == a["body_text_sha256"] == s["body_sha256"],
            cid,
        )
        check(
            t["temporal_eligible"] is True
            and e["temporal_eligible"] is True
            and r["temporal_eligible"] == "true",
            cid,
        )
        check(
            t["evidence_time_confidence"] == e["confidence"] == conf
            and float(r["evidence_time_confidence"]) == conf,
            cid,
        )
        check(
            t["evidence_time_basis"] == e["basis"] == r["evidence_time_basis"] == field,
            cid,
        )
        check(
            time(t["evidence_observed_at"])
            == time(e["observed_at"])
            == time(r["evidence_observed_at"])
            == time(proofs[pid][0]["observed_at"]),
            cid,
        )
        check(
            t["temporal_reason_code"]
            == e["reason_code"]
            == r["temporal_reason_code"]
            == "VERIFIED_OBSERVATION_TIME",
            cid,
        )
        check(t["run_id"] == e["run_id"] == r["run_id"] == OUT.name, cid)
        check(
            t["provenance_id"]
            == e["winning_provenance_id"]
            == canon([cid, s["source_version_id"]]),
            cid,
        )
        check(
            t["proof_ref"] == e["proof_path"] == f"outputs/{OUT.name}/proofs/{pid}.json"
            and e["proof_sha256"] == proofs[pid][1]
            and e["proof_id"] == pid,
            cid,
        )
        check(
            e["candidate_provenance_count"] == len(groups[aid])
            and e["verified_candidate_count"] == n,
            cid,
        )
        for k in ("body_sha256", "retrieval_id", "source_version_id"):
            check(s[k] == t[k] == e[k], cid)
        for k in (
            "temporal_policy_sha256",
            "input_claims_sha256",
            "temporal_rule_version",
        ):
            check(
                t[k]
                == r[k]
                == e[k.removeprefix("temporal_")]
                == tm["rule_version" if k == "temporal_rule_version" else k],
                cid,
            )
        for k in (
            "winning_provenance_id",
            "source_version_id",
            "retrieval_id",
            "proof_id",
            "proof_path",
            "proof_sha256",
            "body_sha256",
            "candidate_provenance_count",
            "verified_candidate_count",
        ):
            check(str(e[k]) == r[k], cid)
        if "assertion_status" in c:
            check(c["assertion_status"] == t["assertion_status"], cid)
            neg, spec = c["is_negative"], c["is_speculative"]
        else:
            quote = c["evidence_quote"].lower()
            neg = any(x in quote for x in patterns["Q7_NEGATED_PATTERNS"])
            spec = any(x in quote for x in patterns["Q7_SPECULATIVE_PATTERNS"])
        check(type(neg) is bool and type(spec) is bool and not (neg and spec), cid)
        check(
            t["assertion_status"]
            == ("NEGATED" if neg else "HEDGED" if spec else "ASSERTED"),
            cid,
        )
        check(
            t["valid_from"] is None
            and t["valid_to"] is None
            and t["valid_from_inferred"] is False,
            cid,
        )
    check(special == 87, "parser scope")
    print(
        json.dumps(
            dict(
                run_id=OUT.name,
                articles=len(groups),
                articles_without_claims=sum(not a["claims"] for a in articles),
                claims=len(claims),
                mixed=mixed,
                proofs=len(proofs),
                special_claims=special,
                assertions=Counter(r["assertion_status"] for r in ct.values()),
                basis=Counter(r["evidence_time_basis"] for r in ct.values()),
                verified=True,
            )
        )
    )


if __name__ == "__main__":
    main()
