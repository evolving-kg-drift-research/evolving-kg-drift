"""Outcome-blind feasibility checks. Loads no models, scores, QA panels or internal validation pair."""
from __future__ import annotations

import json
import os
import platform
import random
import sys
from collections import Counter
from pathlib import Path

import pyarrow.parquet as pq

from drift.crossfit import degree_bucket, merged_groups, stratified_folds
from kg_pipeline.hashing import get_git_info, sha256_file, sha256_json, utc_now_iso

ROOT = Path(__file__).resolve().parents[3]
HERE = Path(__file__).resolve().parent
BASE = ROOT/"outputs/m1_prod_dryrun_20261210"
PARENT = BASE/"stage_4_10_to_4_18_manifest.json"
SEED = 5131226
PAIRS = (("T01", "T02"), ("T02", "T03"), ("T05", "T06"))
EXPOSED = {a for a, _ in PAIRS}
EDGE = ("subject_id", "relation_id", "object_id")


def check(ok: bool, msg: str) -> None:
    if not ok:
        raise ValueError(msg)


def read(sid: str, files: dict[str, str], info: dict, *, full: bool) -> list[dict]:
    check(sid in {s for pair in PAIRS for s in pair} and (not full or sid in EXPOSED), "Snapshot scope")
    folder = BASE/"snapshots"/sid
    path = folder/"snapshot_edges.parquet"
    meta = json.loads((folder/"snapshot_manifest.yaml").read_bytes())
    h = sha256_file(path)
    check(h == path.with_suffix(".parquet.sha256").read_text().split()[0], "Bytes")
    check(meta["snapshot_id"] == info["snapshot_id"] == sid and meta["cutoff_utc"] == info["cutoff_utc"]
          and meta["edges_sha256"] == info["edges_sha256"] and
          sha256_json({k: v for k, v in meta.items() if k != "snapshot_manifest_hash"}) ==
          meta["snapshot_manifest_hash"], "Snapshot manifest")
    files[sid] = h
    rows = pq.read_table(path, columns=None if full else ["relation_id"]).to_pylist()
    check(len(rows) == info["edges"] and all(r["relation_id"] for r in rows), "Counts")
    if full:
        check(sha256_json(rows) == info["edges_sha256"] and all(r["snapshot_id"] == sid for r in rows),
              "Base rows")
    return rows


def analyze(a: str, b: str, info: dict, files: dict[str, str]) -> dict:
    rows = read(a, files, info[a], full=True)
    before = Counter(r["relation_id"] for r in rows)
    after = Counter(r["relation_id"] for r in read(b, files, info[b], full=False))
    dv, de = (info[b][k]-info[a][k] for k in ("nodes", "edges"))
    delta = {r: after[r]-before[r] for r in sorted(set(before) | set(after))}
    check(sum(delta.values()) == de, "Relation totals")
    triples = [tuple(r[k] for k in EDGE) for r in rows]
    degree = Counter(i for h, _, t in triples for i in (h, t))
    check(len(degree) == info[a]["nodes"] and len(set(triples)) == len(triples)
          and all(i for edge in triples for i in edge), "Inventory")
    incoming = Counter(t for h, r, t in triples if h != t and delta[r] > 0)
    legacy = Counter(t for h, r, t in triples if h != t and r in {"works_at", "developed_by"} and delta[r] > 0)
    entities = sorted(degree)
    buckets = [degree_bucket(degree[i]) for i in entities]
    folds = stratified_folds(entities, buckets, a+"->"+b, 5)
    counts = Counter(buckets)
    groups = merged_groups(counts, 50)
    strata = []
    for k in range(3):
        ids = [i for i in entities if degree_bucket(degree[i]) == k]
        n = len(ids)
        check(n > 0, "Missing stratum")
        strata.append(dict(bucket=k, n=n, same_degree_band_peers=n-1, reference_ids=sum(counts[j] for j in groups[k])-1,
                           half_tail_legacy=sum(2*legacy[i] >= degree[i] for i in ids),
                           half_tail_all=sum(2*incoming[i] >= degree[i] for i in ids),
                           odd_degree=sum(degree[i] % 2 for i in ids),
                           dose_alias=sum((degree[i]+1)//2 == (degree[i]+3)//4 for i in ids),
                           max_degree=max(degree[i] for i in ids)))
    return dict(pair=[a, b], new_nodes=dv, new_edges=de, by_relation=delta,
                count_bounds=dv >= 2 and 2*de >= dv and all(0 <= v <= dv*(dv-1) for v in delta.values()),
                min_fit=min(int((folds != f).sum()) for f in range(5)), strata=strata)


def construct(n: int, delta: dict[str, int], skew: bool, label: str) -> dict:
    """Existence witnesses only. Anonymous integer vertices have no real-world type or identity."""
    labels = [r for r, count in delta.items() for _ in range(count)]
    check(n > 1 and 2*len(labels) >= n and all(0 <= v <= n*(n-1) for v in delta.values()), "INFEASIBLE")
    rng = random.Random(sha256_json([SEED, label, skew]))
    rng.shuffle(labels)
    ids = list(range(n))
    rng.shuffle(ids)
    if n % 2:
        ids.append(ids[0])
    edges = [(h, r, t) for h, t, r in zip(ids[::2], ids[1::2], labels)]
    weights = [1/(j+1)**.9 for j in range(n)] if skew else None
    for r in labels[len(edges):]:
        for _ in range(1000):
            h, t = rng.choices(ids[:n], weights=weights, k=2)
            if h != t and (h, r, t) not in edges:
                edges.append((h, r, t))
                break
        else:
            raise ValueError("Construction exhausted, not proof of infeasibility")
    degree = Counter(x for h, _, t in edges for x in (h, t))
    check(set(degree) == set(range(n)) and len(edges) == len(set(edges)) == sum(delta.values())
          and all(h != t for h, _, t in edges) and Counter(r for _, r, _ in edges) == Counter(delta),
          "Bad witness")
    gini = sum((2*i-n-1)*v for i, v in enumerate(sorted(degree.values()), 1))/(n*2*len(edges))
    return dict(label=label, skew=skew, gini=gini, maximum=max(degree.values()), sha256=sha256_json(edges))


def wilson_counts(n: int) -> list[int]:
    """Invert both score tests at 95%. Diagnostic assuming independent Bernoulli calls only."""
    z = 1.95996398454
    return [k for k in range(1, n) if k/n-.02 >= z*(.02*.98/n)**.5 and .09-k/n >= z*(.09*.91/n)**.5]


def inspect() -> tuple[list[dict], dict]:
    check(sha256_file(PARENT) == "965d86b4b4286e9b5858df16a4c83a11454dbe03b8dd2a56eaf107d90fbea588", "Parent")
    parent = json.loads(PARENT.read_bytes())
    check(parent["mode"] == "dev_dryrun", "Dev only")
    info = {s["snapshot_id"]: s for s in parent["snapshots"] if s["snapshot_id"] in {n for p in PAIRS for n in p}}
    files: dict[str, str] = {}
    results = []
    for a, b in PAIRS:
        check(info[a]["cutoff_utc"] < info[b]["cutoff_utc"], "Timeline")
        item = analyze(a, b, info, files)
        check(item["count_bounds"], "INFEASIBLE")
        item["witnesses"] = [construct(item["new_nodes"], item["by_relation"], skew, f"{a}-{b}/{j}")
                             for skew in (False, True) for j in range(4)]
        check(len({w["sha256"] for w in item["witnesses"]}) == 8, "Repeated witness")
        results.append(item)
    return results, files


def run(out: Path) -> None:
    results, files = inspect()
    n = next(i for i in range(1, 1001) if wilson_counts(i))
    payload = dict(transitions=results, iid_wilson_min=n, iid_wilson_hits=wilson_counts(n))
    hashes = {p.relative_to(ROOT).as_posix(): sha256_file(p) for p in
              (Path(__file__), ROOT/"src/drift/crossfit.py", ROOT/"src/kg_pipeline/hashing.py",
               ROOT/"configs/prod_m2_m3_m4_v1.yaml", ROOT/"configs/protocol_v1.yaml", HERE.parent/"D6-D10.md")}
    commit, dirty = get_git_info(ROOT)
    check(commit != "unknown", "Git")
    out.mkdir(exist_ok=False, parents=True)
    path = out/"feasibility.json"
    with path.open("x") as f:
        json.dump(payload, f, indent=2, allow_nan=False)
    manifest = dict(experiment_id=out.name, protocol_version="v1-draft", seed=SEED, scientific_certification=False,
                    git=dict(commit=commit, dirty_state=dirty), code=hashes,
                    inputs=dict(data_hash=sha256_file(PARENT), files=files, snapshot_hash=sha256_json(files),
                                entity_map_hash=None, relation_map_hash=None, query_hash=None, config_hash=sha256_json(hashes)),
                    environment=dict(python=platform.python_version(), os=platform.platform()),
                    hardware=dict(cpu=platform.machine(), ram=os.sysconf("SC_PAGE_SIZE")*os.sysconf("SC_PHYS_PAGES")),
                    artifacts=dict(hashes={path.name: sha256_file(path)}),
                    access=dict(state="dev", actor_or_runner=Path(__file__).name, timestamp=utc_now_iso()))
    with (out/"manifest.json").open("x") as f:
        json.dump(manifest, f, indent=2)
    print("Dev structural feasibility only", len(results), n, wilson_counts(n))


if __name__ == "__main__":
    run(Path(sys.argv[1]))
