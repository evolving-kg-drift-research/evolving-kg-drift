"""Build a local human review aid. No writes to the decision log or production inputs."""
from __future__ import annotations

import csv
import hashlib
import json
import os
import platform
import sys
from collections import Counter
from pathlib import Path

from kg_pipeline.hashing import get_git_info, utc_now_iso
from verify import HERE, LEDGER, QUEUE, ROOT, a, require, verify

SEED = 49131226
STRUCTURE = {"domain": 459, "loop": 77, "both": 105}
HTML = HERE/"review.html"


def build(out: Path) -> None:
    verify()
    commit, dirty = get_git_info(ROOT)
    require(commit != "unknown", "git")
    closed = {r["claim_id"] for r in a.rows(LEDGER)}
    with QUEUE.open(encoding="utf8") as f:
        rows = [r for r in csv.DictReader(f) if r["claim_id"] not in closed]
    articles, records, _ = a.check_inputs()
    index = a.indexed(records, 3126)
    rules = a.load_ontology_v2_rules(a.ONTOLOGY)
    groups = Counter(r["group"] for r in rows)
    require(groups == {**STRUCTURE, "02A": 3, "mixed": 31, "exception": 6, "repeat": 192, "verbatim": 173}, "counts")
    selected = {}
    for g in STRUCTURE:
        ids = {r["article"] for r in rows if r["group"] == g}
        selected[g] = set(sorted(ids, key=lambda i: (hashlib.sha256(f"{SEED}/{g}/{i}".encode()).digest(), i))[:59])
        require(len(selected[g]) == 59, g)
    bodies, cases, sources = {}, [], {}
    for r in rows:
        aid, cid, g = r["article"], r["claim_id"], r["group"]
        rec = index[aid]
        text = (a.WORKSPACE/articles[aid]["body_file"]).read_text(encoding="utf8")
        sources[aid] = a.sha256_text(text)
        require(sources[aid] == rec["body_text_sha256"], aid)
        n = int(r["ordinal"])
        claim = rec["claims"][n]
        assessed = a.assess(rec, n, text, rules)
        require(assessed["claim_id"] == cid and assessed["claim_sha256"] == r["claim_sha256"] and
                "|".join(assessed["reasons"]) == r["reasons"] and assessed["disposition"] == r["disposition"], cid)
        r["body_sha256"] = sources[aid]
        if g in STRUCTURE:
            require((aid in selected[g]) == (r["review_sample"] == "1"), cid)
        if g in ("repeat", "verbatim") or (g in STRUCTURE and aid in selected[g]):
            bodies[aid] = text
            cases.append(dict(**r, claim=claim))
    structural = [r for r in rows if r["group"] in STRUCTURE]
    sample = [r for r in structural if r["review_sample"] == "1"]
    require(len(sample) == 225 and len(cases) == 590, "sample")
    config = dict(seed=SEED, articles_per_group=59, code={p.relative_to(ROOT).as_posix(): a.sha256_file(p)
                  for p in (Path(__file__), HTML, HERE/"verify.py", ROOT/"scripts/audit_s49_a1_handoff.py", a.ONTOLOGY)})
    data = dict(queue=a.sha256_file(QUEUE), decisions=a.sha256_file(LEDGER), articles=a.sha256_json(sources))
    payload = dict(cases=cases, bodies=bodies, version="s49_review_1", inputs=a.sha256_json(data))
    content = HTML.read_text(encoding="utf8").replace("__PAYLOAD__", json.dumps(payload, ensure_ascii=False)
                                                    .replace("<", "\\u003c"))
    out.mkdir(parents=True, exist_ok=False)
    for filename, values in (("remaining", rows), ("structural", structural), ("sample", sample)):
        with (out/(filename+".csv")).open("x", encoding="utf8", newline="") as f:
            w = csv.DictWriter(f, fieldnames=list(values[0]))
            w.writeheader()
            w.writerows(values)
    with (out/"review.html").open("x", encoding="utf8", newline="") as f:
        f.write(content)
    manifest = dict(experiment_id=out.name, protocol_version="v1-draft", seed=SEED, scientific_certification=False,
                    git=dict(commit=commit, dirty_state=dirty), config=config, groups=groups, source_hashes=data,
                    sample_articles=len({r["article"] for r in sample}), sample_claims=len(sample),
                    inputs=dict(data_hash=payload["inputs"], config_hash=a.sha256_json(config),
                                query_hash=None, snapshot_hash=None, entity_map_hash=None, relation_map_hash=None),
                    environment=dict(python=platform.python_version(), os=platform.platform()),
                    hardware=dict(cpu=platform.machine(), ram=os.sysconf("SC_PAGE_SIZE")*os.sysconf("SC_PHYS_PAGES")),
                    artifacts=dict(hashes={p.name: a.sha256_file(p) for p in sorted(out.iterdir())}),
                    access=dict(state="dev", timestamp=utc_now_iso(), actor_or_runner=Path(__file__).name))
    with (out/"manifest.json").open("x") as f:
        json.dump(manifest, f, indent=2)
    print(groups, "sample articles", manifest["sample_articles"], "cases", len(cases))


if __name__ == "__main__":
    build(Path(sys.argv[1]))
