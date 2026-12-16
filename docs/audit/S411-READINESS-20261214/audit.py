"""Read-only role screening. No adjudication writes."""

from __future__ import annotations
import json
import platform
import os
from collections import Counter
from pathlib import Path
from datetime import datetime, timezone

import pyarrow.parquet as pq

from kg_pipeline.role_scope import screen, VERSION, RELATIONS
from kg_pipeline.hashing import sha256_file, sha256_json, get_git_info

root = Path(__file__).resolve().parents[3]
out = root / "outputs/m1_s411_r2_20261214_v3"
inputs = {
    "raw": root
    / "outputs/m1_s49_verified_handoff_20261213/extracted_claims_verified.jsonl",
    "time": root / "outputs/m1_s410_production_20261213/claims_temporal.parquet",
    "dev": root
    / "outputs/m1_works_at_review_20261214/works_at_codex_assisted_146.jsonl",
    "d11": root / "decisions/s411_d11_review14_20261214.jsonl",
}
pins = [
    "eb06110e22758d1488d211ff1bb0fdf47af7a49abf3d3cd67cf96459979f930f",
    "2b781ab406f4e93051cafafa9c4c9a5b9e90389329ee6af6c183d43968a8a984",
    "4878dee6c5ec80d58faeb3655a2819686b2e87dedaf8b399af69c015de161b8f",
    "9adc69af732a03b4fa6520d65adcfaa59a4a60476495524d0e5d802f7abfe05b",
]


def main() -> None:
    hashes = {k: sha256_file(p) for k, p in inputs.items()}
    if list(hashes.values()) != pins:
        raise ValueError("Input mismatch")
    raw = [
        (a["body_variant_id"], c)
        for a in map(json.loads, inputs["raw"].read_bytes().splitlines())
        for c in a["claims"]
    ]
    times = pq.read_table(inputs["time"]).to_pylist()
    byid = {r["claim_id"]: r for r in times}
    if not len(raw) == len(times) == len(byid) == 11209 or set(byid) != {
        c["claim_id"] for _, c in raw
    }:
        raise ValueError("Coverage")
    dev = [
        json.loads(json.loads(x)["payload"])
        for x in inputs["dev"].read_bytes().splitlines()
    ]
    labels = {r["claim_id"]: r["action"] for r in dev}
    for r in map(json.loads, inputs["d11"].read_bytes().splitlines()):
        if labels[r["claim_id"]] != "REVIEW":
            raise ValueError("decision mismatch")
        labels[r["claim_id"]] = r["action"]
    rows = []
    for aid, c in raw:
        cid = c["claim_id"]
        t = byid[cid]
        if t["body_variant_id"] != aid:
            raise ValueError(cid)
        if c["relation_id"] in RELATIONS:
            rows.append(
                dict(
                    claim_id=cid,
                    article=aid,
                    relation=c["relation_id"],
                    q7=t["assertion_status"],
                    development=labels.get(cid),
                    **screen(c, t),
                )
            )
    if len(rows) != 4365 or sum(bool(r["development"]) for r in rows) != 146:
        raise ValueError("scope")
    stats = {"relations": Counter(c["relation_id"] for _, c in raw)}
    for rel in sorted(RELATIONS):
        group = [r for r in rows if r["relation"] == rel]
        stats[rel] = dict(
            n=len(group),
            tenure=Counter(r["tenure"] or "missing" for r in group),
            former_q7=Counter(r["q7"] for r in group if r["structural_former"]),
            gates=Counter(r["reason"] for r in group),
            object_absent=sum(r["object_absent_in_quote"] for r in group),
            extra_pending=sum(r["tier"] > 0 for r in group),
        )
    stats["dev"] = Counter(
        f"{r['development']} tier{r['tier']}" for r in rows if r["development"]
    )
    print(json.dumps(stats))
    out.mkdir(exist_ok=False)
    with (out / "audit.jsonl").open("x") as f:
        for r in rows:
            print(json.dumps(r, sort_keys=True), file=f)
    (out / "summary.json").write_text(json.dumps(stats, indent=2, sort_keys=True))
    code = {
        p.name: sha256_file(p)
        for p in (Path(__file__), root / "src/kg_pipeline/role_scope.py")
    }
    commit, dirty = get_git_info(root)
    meta = dict(
        experiment_id=out.name,
        protocol_version="v1-draft",
        role_version=VERSION,
        git=dict(commit=commit, dirty_state=dirty),
        inputs=dict(
            files=hashes,
            data_hash=sha256_json(hashes),
            config_hash=sha256_json(code),
            snapshot_hash=None,
            query_hash=None,
            entity_map_hash=None,
            relation_map_hash=None,
        ),
        code=code,
        seed=None,
        environment=dict(python=platform.python_version(), os=platform.platform()),
        hardware=dict(
            cpu=os.cpu_count(),
            ram=os.sysconf("SC_PAGE_SIZE") * os.sysconf("SC_PHYS_PAGES"),
        ),
        artifacts=dict(hashes={p.name: sha256_file(p) for p in out.iterdir()}),
        access=dict(
            state="dev",
            timestamp=datetime.now(timezone.utc).isoformat(),
            actor_or_runner="R2",
        ),
        scientific_certification=False,
    )
    (out / "manifest.json").write_text(json.dumps(meta, indent=2))


if __name__ == "__main__":
    main()
