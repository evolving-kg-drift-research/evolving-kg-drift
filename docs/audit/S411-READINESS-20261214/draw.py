from __future__ import annotations
import json
import hashlib
from pathlib import Path
from collections import Counter
from datetime import datetime, timezone

ROOT = Path(__file__).resolve().parents[3]
OUTPUTS = ROOT / "outputs"
D = OUTPUTS / "m1_s410_readiness_20261213_v2"
A = OUTPUTS / "m1_s411_r2_20261214_v3"
P = OUTPUTS / "m1_s411_r3_blind_20261214"
LOCK = Path(__file__).with_name("r3_lock.json")
RULE = ROOT / "src/kg_pipeline/role_scope.py"


def sha(b: bytes) -> str:
    return hashlib.sha256(b).hexdigest()


def hashed(s: str) -> str:
    return sha(s.encode())


def require(ok: bool) -> None:
    if not ok:
        raise ValueError("Invalid input or insufficient independent articles. Stop.")


def save(path: Path, obj: object) -> None:
    with path.open("x", encoding="utf8") as f:
        json.dump(obj, f, ensure_ascii=False, sort_keys=True, indent=2)


def main() -> None:
    frames = D / "works_at_frame.json"
    dev = D / "works_at_sample.json"
    audit = A / "audit.jsonl"
    handoff = OUTPUTS / "m1_s49_verified_handoff_20261213/extracted_claims_verified.jsonl"
    queue = OUTPUTS / "m1_s46_production_20261209/stage46_include_queue_3126.jsonl"
    template = ROOT / "docs/audit/S410-PRODUCTION-20261214/works_at.html"
    files = [RULE, Path(__file__), frames, dev, audit, handoff, queue, template]
    hashes = {p.name: sha(p.read_bytes()) for p in files}
    manifest = json.loads((A / "manifest.json").read_bytes())
    require(
        hashes[RULE.name]
        == "b5c72b53a004807a16fde0899d0d6e7724a980e191de54ab52d599372611832c"
    )
    require(hashes[audit.name] == manifest["artifacts"]["hashes"][audit.name])
    require(hashes[handoff.name] == manifest["inputs"]["files"]["raw"])
    require(
        hashes[dev.name]
        == "ca23f0d1b77bb5c272dc9e7d5e15d4fc49f24df11e41dbe9f10bc8f4026b0db0"
    )
    require(
        hashes[frames.name]
        == "48bd44886d2bbffa396ee4c97d2efab6a26d8e005dc6954a4bee5dbd0de04d9d"
    )
    require(not P.exists())
    save(
        LOCK,
        dict(
            rule="role_scope_local_v3",
            files=hashes,
            locked_at=datetime.now(timezone.utc).isoformat(),
            design="D13 36 tier2 first then 36 eligible tier0. Round robin inside, outside, CEO. Unique article. V5 only.",
            salt="s411-r3-v1|",
            ordering="s411-r3-display-v1|",
            pass_threshold=None,
            production=False,
        ),
    )
    excluded = {r["body_variant_id"] for r in json.loads(dev.read_bytes())}
    frame = {r["claim_id"] for r in json.loads(frames.read_bytes())}
    require(len(excluded) == 134 and len(frame) == 873)
    claims = {
        c["claim_id"]: c
        for a in map(json.loads, handoff.read_bytes().splitlines())
        for c in a["claims"]
        if not c.get("extractor_version")
    }
    pool = {}
    for r in map(json.loads, audit.read_bytes().splitlines()):
        cid = r["claim_id"]
        if (
            cid not in claims
            or r["article"] in excluded
            or r["q7"] != "ASSERTED"
            or r["tier"] == 1
            or r["option1_role_gate"] != "CONTINUE_C6"
        ):
            continue
        h = 2 if r["relation"] == "is_CEO_of" else int(cid not in frame)
        pool.setdefault((r["tier"], h), []).append(cid)
    for g in pool.values():
        g.sort(key=lambda cid: hashed("s411-r3-v1|" + cid), reverse=True)
    used = set(excluded)
    chosen = {}
    for tier in (2, 0):
        n = 0
        while n < 36:
            initial = n
            for h in range(3):
                g = pool.get((tier, h), [])
                while g:
                    cid = g.pop()
                    aid = cid.split("__c")[0]
                    if aid in used:
                        continue
                    used.add(aid)
                    chosen[cid] = (tier, h, aid)
                    n += 1
                    break
                if n == 36:
                    break
            require(n > initial)
    lookup = {
        a["body_variant_id"]: a
        for a in map(json.loads, queue.read_bytes().splitlines())
    }
    rows = []
    texts = {}
    for cid in sorted(chosen, key=lambda c: hashed("s411-r3-display-v1|" + c)):
        c = claims[cid]
        aid = chosen[cid][2]
        a = lookup[aid]
        text = (
            OUTPUTS / "m1_s45_expansion_full_20261208/workspace" / a["body_file"]
        ).read_text(encoding="utf8")
        quote = c["evidence_quote"]
        start = text.index(quote)
        require(
            hashed(text) == a["body_text_sha256"] and text.find(quote, start + 1) < 0
        )
        texts[aid] = text
        rows.append(
            dict(
                claim_id=cid,
                body_variant_id=aid,
                source_id=a["source_id"],
                subject=c["subject"],
                object=c["object"],
                relation=c["relation_id"],
                start=start,
                end=start + len(quote),
                quote_sha256=hashed(quote),
                evidence_quote=quote,
            )
        )
    require(len(rows) == len(texts) == 72)
    P.mkdir()
    save(P / "sample.json", rows)
    sample_hash = sha((P / "sample.json").read_bytes())
    payload = json.dumps(
        dict(rows=rows, text=texts, hash=sample_hash), ensure_ascii=False
    ).replace("<", "\\u003c")
    html = (
        template.read_text(encoding="utf8")
        .replace("146", "72")
        .replace("work72-", "r3blind-")
        .replace("works_at", "R3")
        .replace("works-at-", "r3-")
    )
    html = (
        html.replace(
            "r.subject+' → '+r.object", "r.subject+' → '+r.relation+' → '+r.object"
        )
        .replace("Vai trò trong quá khứ", "Vai trò trong quá khứ")
        .replace(
            '<option value="REVIEW">',
            '<option value="ACTIVE_TENURE_NOT_ESTABLISHED">Chưa xác lập vai trò hiện hành</option><option value="REVIEW">',
        )
        .replace(
            "'PAST_ROLE','REVIEW'",
            "'PAST_ROLE','ACTIVE_TENURE_NOT_ESTABLISHED','REVIEW'",
        )
    )
    (P / "review.html").write_text(html.replace("__PACK__", payload), encoding="utf8")
    counts = Counter(f"{t}-{h}" for t, h, _ in chosen.values())
    save(
        P / "receipt.json",
        dict(
            sample_sha256=sample_hash,
            html_sha256=sha((P / "review.html").read_bytes()),
            lock_sha256=sha(LOCK.read_bytes()),
            counts=counts,
            articles=72,
            dev_overlap=0,
            git=manifest["git"],
        ),
    )
    print(counts, sample_hash)


if __name__ == "__main__":
    main()
