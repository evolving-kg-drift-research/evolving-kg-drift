"""Replay the owner's residual decisions. Default is read-only."""
from __future__ import annotations

import csv
import hashlib
import json
import sys
from collections import Counter
from datetime import datetime
from pathlib import Path

root = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "S49-RESIDUAL-402-REVIEW-20261213"))
import verify_submission as v  # noqa: E402

key = "s49_residual_402_20261213"
out = root / "outputs" / ("m1_" + key)
ledger = root / "decisions" / (key + ".jsonl")
log = ledger.with_name("decision_log.jsonl")
prefix = "c40136954676cbfefa0c19c84ea6dcf2c764a03778edde8857ebd42a111adb96"
provenance = "assisted_preaudit_human_approved"


def encode(obj: object) -> bytes:
    return json.dumps(obj, sort_keys=True, ensure_ascii=False, separators=(",", ":")).encode()


def sha(data: bytes) -> str:
    return hashlib.sha256(data).hexdigest()


def check(ok: bool, msg: str) -> None:
    if not ok:
        raise ValueError(msg)


def save(path: Path, data: bytes) -> None:
    with path.open("xb") as file:
        file.write(data)


def main() -> None:
    write = len(sys.argv) == 3 and sys.argv[1] == "--record"
    sub = Path(sys.argv[2]) if write else out / "submission.jsonl"
    raw = sub.read_bytes()
    check(sha(raw) == "256777b687484389610637851930c3a263cde15285c4ebc8a3a2c173df2bea1c", "submission")
    audit = v.verify_submission(sub)
    check(audit["cryptographic_and_schema_pass"] and audit["unique_claims"] == 402, "submission validation")
    old = log.read_bytes()
    if write:
        check(sha(old) == prefix and old.endswith(b"\n") and not ledger.exists(), "prefix")
        stamp = datetime.now().astimezone().isoformat()
    else:
        lines = old.splitlines(keepends=True)
        indices = [i for i, line in enumerate(lines) if line.strip() and json.loads(line).get("decision_id") == key]
        check(len(indices) == 1 and sha(b"".join(lines[:indices[0]])) == prefix, "log history")
        record = json.loads(lines[indices[0]])
        stamp = record["recorded_at_real"]
    queue = root / "outputs/m1_s49_b5_triage_20261213/queue.csv"
    with queue.open(encoding="utf-8-sig") as file:
        expected = Counter((r["claim_id"], r["claim_sha256"]) for r in csv.DictReader(file))
    a1 = root / "outputs/m1_s49_production_v5_a1_20261212/extracted_claims.jsonl"
    check(sha(a1.read_bytes()) == "662fb525ffdaa2bc8f46eda351c7015e64ffce51c4ad69c04950a95dc8ec9465", "A1")
    articles = {r["body_variant_id"]: r for r in v.load_jsonl(a1)}
    bodies = {r["body_variant_id"]: r["body_file"] for r in v.load_jsonl(v.S46_QUEUE)}
    check(sha(v.RESIDUAL_JSONL.read_bytes()) == "30edbdec7caaeee2170f224180bc1793d7af33c268a84475871e163d4a91f446", "packet")
    rows = []
    for n, (ref, envelope) in enumerate(zip(v.load_jsonl(v.RESIDUAL_JSONL), v.load_jsonl(sub), strict=True), 1):
        r = json.loads(envelope["payload"])
        aid = ref["article"]
        article = articles[aid]
        claim = article["claims"][int(ref["ordinal"])]
        body = (v.WORKSPACE / bodies[aid]).read_text(encoding="utf-8")
        check(r["sequence"] == n and r["claim_id"] == ref["claim_id"], "order")
        check(sha(encode(claim)) == ref["claim_sha256"] and claim == ref["claim"], "claim")
        check(sha(body.encode()) == article["body_text_sha256"] == ref["body_sha256"], "body")
        repair = r["action"] == "PROPOSE_SPAN"
        check(repair or r["action"] == "QUARANTINE", "open")
        did = f"{key}_{n:03}"
        row = dict(review_id=key, decision_id=did, recorded_at=stamp, reviewer="project_owner_via_chat",
                   provenance=provenance, submission_sequence=n, proposal_sha256=envelope["sha256"],
                   article=aid, source=ref["source"], group=ref["group"], claim_id=r["claim_id"],
                   ordinal=int(ref["ordinal"]), original_cache_key=article["cache_key"],
                   original_sha256=ref["claim_sha256"], body_sha256=ref["body_sha256"],
                   action="REPAIR_SPAN" if repair else "QUARANTINE", rationale=r["reason"])
        if repair:
            q, start, end = r["quote"], r["start"], r["end"]
            check(0 <= start < end <= len(body) and body[start:end] == q, "span")
            neg = n in {96, 162, 348}
            check(v.classify_q7_assertion(q)[0] == ("NEGATED" if neg or n in {379, 380} else "ASSERTED"), "Q7")
            version = "manual_review_a1_v1"
            c = dict(claim, claim_id=f"{aid}-R402-{n:03}-repair-v1", evidence_quote=q,
                     evidence_span_start=start, evidence_span_end=end, evidence_text_hash=sha(q.encode()),
                     assertion_status="NEGATED" if neg else "ASSERTED", is_negative=neg,
                     is_speculative=False, span_verified=True, extractor_version=version)
            replacement = dict(body_variant_id=aid, claims=[c], decision_id=did, extractor_version=version)
            row.update(start=start, end=end, excerpt_sha256=sha(q.encode()), replacement=replacement,
                       replacement_sha256=sha(encode(replacement)), q7_basis="ended_role_no_auto_retract" if neg
                       else "negation_scopes_human_identity_only" if n in {379, 380} else "affirmed")
        rows.append(row)
    prior = []
    pins = json.loads(v.MANIFEST_JSON.read_bytes())["source_hashes"]
    check(sha(queue.read_bytes()) == pins["queue_csv"], "queue")
    for name, pin in zip(("round02a", "round02a_final3", "struct_v1_641"),
                         ("partial_ledger", "final3_ledger", "struct_v1_ledger"), strict=True):
        path = ledger.with_name(f"s49_{name}_20261213.jsonl")
        check(sha(path.read_bytes()) == pins[pin], name)
        prior.extend(v.load_jsonl(path))
    check(len(expected) == 1073 and Counter((r["claim_id"], r["original_sha256"]) for r in prior + rows) == expected, "coverage")
    counts = Counter(r["action"] for r in rows)
    check(counts == {"QUARANTINE": 191, "REPAIR_SPAN": 211}, "counts")
    data = b"".join(encode(r) + b"\n" for r in rows)
    entry = dict(decision_id=key, status="APPROVED", approved_by="project_owner_via_chat",
                 recorded_at_real=stamp, provenance=provenance, prior_log_sha256=prefix,
                 scope="Stage 4.9 review only. No automatic retraction, no production gate approval.",
                 ledger=ledger.relative_to(root).as_posix(), ledger_sha256=sha(data),
                 submission_sha256=sha(raw), warnings=audit["warnings"], counts=counts,
                 negated=[96, 162, 348], asserted_release=[379, 380], remaining=0)
    if write:
        out.mkdir()
        save(out / "submission.jsonl", raw)
        save(ledger, data)
        check(log.read_bytes() == old, "concurrent update")
        with log.open("ab") as file:
            file.write(encode(entry) + b"\n")
    else:
        check(entry == record and data == ledger.read_bytes(), "decision replay")
    print(sha(data), counts, Counter(r["action"] for r in prior + rows))


if __name__ == "__main__":
    main()
