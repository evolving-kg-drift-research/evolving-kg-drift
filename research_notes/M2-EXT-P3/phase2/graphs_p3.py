"""Deterministic P3-Edge graph builder and structural invariant verifier (Phase 0 r3).

Preserves the exact approved r3 construction from ctx_9d465f6ce4d4 (reviewed PASS
in ctx_b4b6d73cb745) with fail-closed SHA-256 and 9-tuple checks:
  - FACT 822: exploratory aggregate rewiring (no causal H1 threshold).
  - WN18RR 7320: primary H1 intervention graph.
  - WN18RR 1170: RAM-only sensitivity reference (excluded from 168-model matrix).
"""

from __future__ import annotations

import gc
import hashlib
import json
import random
import sys
from collections import Counter, defaultdict
from dataclasses import dataclass
from pathlib import Path
from typing import Any

import numpy as np
import pyarrow
import pyarrow.parquet as pq

Edge = tuple[str, str, str]

REPO_ROOT = Path(__file__).resolve().parents[3]
E_DIR = REPO_ROOT / "outputs/ext_20261221_v1"
O_DIR = REPO_ROOT / "outputs/m2_ext_p3"
ROLES_PATH = REPO_ROOT / "outputs/m2_ext_audit/20261222_1a4fb912/roles.json"

EXPECTED_VERSIONS = ("3.12.10", "2.5.5", "26.0.1")
EXPECTED_PHASE1_MANIFEST_SHA = (
    "4defef5608874ead02292ecee77224a20c467f981bfb0ec44f7f6d9c574a457e"
)
EXPECTED_R2_PROTOCOL_SHA = (
    "d67b5faf69f5865187cb2daebd1acf6cf85fcdb4a4e1af69864fc33b1fa11324"
)
EXPECTED_R2_INVENTORY_SHA = (
    "21277cd2bd8181de7b0db6975b8c00c33d168bdc960c707d8e63260a103d818d"
)
EXPECTED_R2_MANIFEST_SHA = (
    "1e8c0c2a2ff5cf46ce330cd8bb6a5e24f8ced32f82de97583a5efc8be5529806"
)
EXPECTED_ROLES_SHA = "f60c20b5f6f91e7daf0624967a07cb58a085b61bd80a33a3fd3619b2d54701eb"

EXPECTED_ROLE_COUNTS = {
    "FACT": [5192, 2689, 2631],
    "WN18RR": [20213, 10100, 10246],
}
EXPECTED_G0_HASHES = {
    "FACT": "dd6edc6458b8b508380cfb4c950ce9e9c8c0f6076bb0e8dad514e65cc2f5ed41",
    "WN18RR": "b708bec18cb6dedbd11e8821249eff264284d95e36dda8937df84fadaf010202",
}
EXPECTED_FACT_MID_HASH = (
    "416386e909d7aef0ad9729a180c3ed0d0b5d1f9f0d042d298f586d0607e98f44"
)

LOCKED_TUPLES: dict[str, tuple[int, ...]] = {
    "FACT_822": (671, 822, 1047, 268, 36, 429, 377, 653, 164),
    "WN18RR_1170": (472, 1170, 2340, 618, 12, 0, 1170, 2340, 618),
    "WN18RR_7320": (472, 7324, 9258, 2333, 30, 0, 7320, 9250, 2328),
}
LOCKED_HASHES: dict[str, str] = {
    "FACT_822": "7415bd8e2f4bffc9cd893a47cc72a4abd5e6d7c64103d956a642def797087bd8",
    "WN18RR_1170": "b59b4740f655f6cad94b2478edc8ed7a108e8b81e833710591d8d952ce657583",
    "WN18RR_7320": "3fcf774320dccb5f70aa3052309acbcedacf00aeb10fb1a59e297ffcdbaddfcd",
}
GRAPH_ROLES: dict[str, str] = {
    "FACT_822": "exploratory",
    "WN18RR_1170": "ram_only_sensitivity",
    "WN18RR_7320": "primary",
}
TUPLE_FIELDS = (
    "target_incident_edges",
    "net_replaced_triples",
    "affected_ids",
    "affected_eval_ids",
    "targets_changed_2hop",
    "self_loops_removed",
    "reciprocal_pairs_split",
    "d_gt_u_to_d_eq_u_ids",
    "d_gt_u_to_d_eq_u_eval_ids",
)


@dataclass(frozen=True)
class RewiredGraph:
    variant: str
    dataset: str
    role: str
    schedulable_in_main_168: bool
    entities: list[str]
    relations: dict[str, int]
    triples: list[Edge]
    g0_hash: str
    graph_hash: str
    audit_tuple: tuple[int, ...]
    protected_targets: frozenset[str]


def check_environment() -> tuple[str, str, str]:
    if not (__debug__ and sys.dont_write_bytecode):
        raise RuntimeError("Use python -B without -O")
    versions = (sys.version.split()[0], np.__version__, pyarrow.__version__)
    if versions != EXPECTED_VERSIONS:
        raise RuntimeError(f"Expected versions {EXPECTED_VERSIONS}, got {versions}")
    return versions


def sha256_file(path: Path) -> str:
    h = hashlib.sha256()
    with path.open("rb") as f:
        for block in iter(lambda: f.read(1048576), b""):
            h.update(block)
    return h.hexdigest()


def graph_hash(triples: set[Edge] | list[Edge]) -> str:
    payload = json.dumps(sorted(triples), ensure_ascii=False, separators=(",", ":"))
    return hashlib.sha256(payload.encode("utf-8")).hexdigest()


def _expected_role(hex_digest: str) -> int:
    return 0 if hex_digest[0] < "8" else 1 if hex_digest[0] < "c" else 2


def _undir_key(q: Edge) -> tuple[str, str]:
    return (q[0], q[2]) if q[0] <= q[2] else (q[2], q[0])


def _vertices(g: set[Edge] | list[Edge]) -> set[str]:
    return {v for q in g for v in _undir_key(q)}


def _touching(g: set[Edge], protected: set[str]) -> set[Edge]:
    return {q for q in g if q[0] in protected or q[2] in protected}


def _reciprocal_pairs(g: set[Edge]) -> set[Edge]:
    return {q for q in g if q[0] < q[2] and q[::-1] in g}


def _self_loops(g: set[Edge]) -> set[Edge]:
    return {q for q in g if q[0] == q[2]}


def _dyad_counts(g: set[Edge]) -> Counter[tuple[str, str]]:
    return Counter(map(_undir_key, g))


def _repeat_entities(g: set[Edge]) -> set[str]:
    return {v for z, n in _dyad_counts(g).items() if n > 1 or z[0] == z[1] for v in z}


def _swap(a: Edge, b: Edge) -> tuple[Edge, Edge]:
    if a[1] != b[1]:
        raise ValueError("Cross-relation swap forbidden")
    return (a[0], a[1], b[2]), (b[0], b[1], a[2])


def load_pins(repo_root: Path = REPO_ROOT) -> dict[str, str]:
    o_dir = repo_root / "outputs/m2_ext_p3"
    manifest_path = o_dir / "phase1_20261222/manifest.json"
    r2_proto = o_dir / "phase0_20261222_r2/protocol.md"
    if sha256_file(manifest_path) != EXPECTED_PHASE1_MANIFEST_SHA:
        raise ValueError("phase1 manifest SHA mismatch")
    if sha256_file(r2_proto) != EXPECTED_R2_PROTOCOL_SHA:
        raise ValueError("r2 protocol SHA mismatch")
    return dict(json.loads(manifest_path.read_bytes())["inputs"]["hashes"])


def _bind(path: Path, pins: dict[str, str], repo_root: Path = REPO_ROOT) -> Path:
    rel = path.resolve().relative_to(repo_root.resolve()).as_posix()
    expected = pins[rel]
    if sha256_file(path) != expected:
        raise ValueError(f"Pinned input SHA mismatch for {rel}")
    return path


def load_roles(
    pins: dict[str, str], repo_root: Path = REPO_ROOT
) -> dict[str, Any]:
    rp = repo_root / "outputs/m2_ext_audit/20261222_1a4fb912/roles.json"
    if sha256_file(rp) != EXPECTED_ROLES_SHA:
        raise ValueError("roles.json SHA mismatch")
    roles = json.loads(_bind(rp, pins, repo_root).read_bytes())
    mapping = roles["role_by_hash"]
    if roles["label"] != ["fit", "cal", "eval"]:
        raise ValueError("Unexpected roles label")
    if roles["block_roles"] != [0] * 8 + [1] * 4 + [2] * 4:
        raise ValueError("Unexpected block_roles")
    if len(mapping) != 55343:
        raise ValueError(f"Expected 55343 role hashes, got {len(mapping)}")
    for h, v in mapping.items():
        if len(h) != 64 or bytes.fromhex(h).hex() != h or v != _expected_role(h):
            raise ValueError(f"Invalid role entry for hash {h}")
    return roles


def load_dataset(
    ds: str,
    pins: dict[str, str],
    roles: dict[str, Any],
    repo_root: Path = REPO_ROOT,
) -> tuple[set[Edge], list[str], dict[str, int], set[str], set[str], str]:
    if ds not in ("FACT", "WN18RR"):
        raise ValueError(f"Unsupported dataset for P3: {ds}")
    e_dir = repo_root / "outputs/ext_20261221_v1"
    root = e_dir / "e1" / ds
    ids = json.loads(_bind(root / "entities.json", pins, repo_root).read_bytes())
    rm = json.loads(_bind(root / "relations.json", pins, repo_root).read_bytes())
    if ids != sorted(set(ids)) or rm != dict(zip(sorted(rm), range(len(rm)))):
        raise ValueError(f"Malformed entity/relation ordering in {ds}")
    mapping = roles["role_by_hash"]
    hs = {v: hashlib.sha256(v.encode("utf-8")).hexdigest() for v in ids}
    if len(set(hs.values())) != len(ids):
        raise ValueError(f"Hash collision in {ds}")
    if not all(mapping[h] == _expected_role(h) for h in hs.values()):
        raise ValueError(f"Role mismatch in {ds}")
    counts = [sum(mapping[h] == i for h in hs.values()) for i in range(3)]
    if counts != roles["counts"][ds] or counts != EXPECTED_ROLE_COUNTS[ds]:
        raise ValueError(f"Role count mismatch in {ds}: {counts}")
    ev = {v for v, h in hs.items() if mapping[h] == 2}
    table = pq.read_table(
        _bind(root / "edges.parquet", pins, repo_root), use_threads=False
    )
    triples = set(
        zip(
            *(
                table[col].to_pylist()
                for col in ("subject_id", "relation_id", "object_id")
            )
        )
    )
    expected_rows = 37214 if ds == "FACT" else 86835
    if len(triples) != table.num_rows or table.num_rows != expected_rows:
        raise ValueError(f"Row count mismatch in {ds}")
    if _vertices(triples) != set(ids) or {q[1] for q in triples} != set(rm):
        raise ValueError(f"Graph vocabulary mismatch in {ds}")

    protected: set[str] = set()
    for i in range(0, 16, 2):
        rec_a = json.loads(
            _bind(e_dir / "e3" / f"{ds}-{i:02}_base-0.receipt", pins, repo_root).read_bytes()
        )
        rec_b = json.loads(
            _bind(e_dir / "e3" / f"{ds}-{i:02}_growth-0.receipt", pins, repo_root).read_bytes()
        )
        a_t, b_t = rec_a["targets"], rec_b["targets"]
        if a_t != b_t or roles["block_roles"][i] != roles["block_roles"][i + 1]:
            raise ValueError(f"Receipt target mismatch in {ds} block pair {i}")
        for j in (i, i + 1):
            for family in ("random", "degree"):
                q = a_t[str(j)][family]
                if len(q) != 12:
                    raise ValueError(f"Expected 12 targets for {ds} b{j} {family}")
                if roles["block_roles"][j] == 2:
                    protected.update(q)
    expected_p = (95, 25) if ds == "FACT" else (96, 23)
    if not protected.issubset(ids) or (len(protected), len(protected & ev)) != expected_p:
        raise ValueError(f"Protected target count mismatch in {ds}")
    g0_h = graph_hash(triples)
    if g0_h != EXPECTED_G0_HASHES[ds]:
        raise ValueError(f"G0 hash mismatch in {ds}: {g0_h}")
    return triples, ids, rm, protected, ev, g0_h


def audit_rewire(
    base: set[Edge],
    rewired: set[Edge],
    protected: set[str],
    eval_ids: set[str],
    expected_tuple: tuple[int, ...],
    expected_hash: str,
) -> tuple[tuple[int, ...], str]:
    removed = base - rewired
    added = rewired - base
    if len(base) != len(rewired):
        raise ValueError("Edge count changed")
    if _touching(base, protected) != _touching(rewired, protected):
        raise ValueError("Protected target-incident edge changed")
    if not (_self_loops(rewired) <= _self_loops(base)):
        raise ValueError("New self-loop created")
    if not (_reciprocal_pairs(rewired) <= _reciprocal_pairs(base)):
        raise ValueError("New reciprocal pair created")
    for pos in (0, 2):
        if Counter((q[pos], q[1]) for q in removed) != Counter(
            (q[pos], q[1]) for q in added
        ):
            raise ValueError(f"Degree per relation changed at pos={pos}")
    a_counts = _dyad_counts(base)
    b_counts = _dyad_counts(rewired)
    if not all(not a_counts[_undir_key(q)] and b_counts[_undir_key(q)] == 1 for q in added):
        raise ValueError("Added edge reuses existing G0 dyad or creates multi-edge")

    def neighbors(edges: set[Edge]) -> dict[str, set[str]]:
        adj: dict[str, set[str]] = defaultdict(set)
        for u, _, v in edges:
            adj[u].add(v)
            adj[v].add(u)
        return adj

    def two_hop(adj: dict[str, set[str]], v: str) -> set[str]:
        if not adj[v]:
            return set()
        return set().union(*(adj[x] for x in adj[v])) - adj[v] - {v}

    adj_l, adj_r = neighbors(base), neighbors(rewired)
    if not all(adj_l[v] == adj_r[v] for v in protected):
        raise ValueError("1-hop neighborhood of protected target changed")

    affected = _vertices(removed)
    resolved = _repeat_entities(base) - _repeat_entities(rewired)
    if affected != _vertices(added) or (affected & protected):
        raise ValueError("Affected vertex invariant violated")
    if not (_repeat_entities(rewired) <= _repeat_entities(base)):
        raise ValueError("New repeat entity created")

    got_tuple = (
        len(_touching(base, protected)),
        len(removed),
        len(affected),
        len(affected & eval_ids),
        sum(two_hop(adj_l, v) != two_hop(adj_r, v) for v in protected),
        len(_self_loops(base) - _self_loops(rewired)),
        len(_reciprocal_pairs(base) - _reciprocal_pairs(rewired)),
        len(resolved),
        len(resolved & eval_ids),
    )
    got_hash = graph_hash(rewired)
    if got_tuple != expected_tuple:
        raise ValueError(f"Audit tuple mismatch: got={got_tuple}, expected={expected_tuple}")
    if got_hash != expected_hash:
        raise ValueError(f"Graph hash mismatch: got={got_hash}, expected={expected_hash}")
    return got_tuple, got_hash


def build_fact_822(
    pins: dict[str, str], roles: dict[str, Any], repo_root: Path = REPO_ROOT
) -> tuple[RewiredGraph, RewiredGraph, dict[str, Any]]:
    s, ids, rm, p, ev, g0_h = load_dataset("FACT", pins, roles, repo_root)
    if (len(_self_loops(s)), len(_reciprocal_pairs(s))) != (431, 385):
        raise ValueError("FACT G0 self-loop/reciprocal count mismatch")
    rng = random.Random(20261222)
    by: dict[str, set[Edge]] = defaultdict(set)
    for q in s:
        by[q[1]].add(q)
    occ = _dyad_counts(s)

    def replace(
        local: set[Edge],
        old: list[Edge] | set[Edge],
        new: list[Edge] | tuple[Edge, ...],
        c: Counter[tuple[str, str]],
    ) -> None:
        if not (set(old) <= local) or _touching(set(old), p) or _touching(set(new), p):
            raise ValueError("Invalid replace set")
        if len(set(map(_undir_key, new))) != len(old) or len(old) != len(new):
            raise ValueError("Duplicate dyad or length mismatch in replace")
        if not all(x[0] != x[2] and not c[_undir_key(x)] for x in new):
            raise ValueError("Self-loop or occupied dyad in replace")
        local.difference_update(old)
        local.update(new)
        c.subtract(map(_undir_key, old))
        c.update(map(_undir_key, new))

    cycles: list[int] = []
    singles = 0
    for r, g in sorted(by.items()):
        vs = sorted(q[0] for q in _self_loops(g) - _touching(g, p))
        if len(vs) >= 3:
            for _ in range(200):
                w = vs.copy()
                rng.shuffle(w)
                new_edges = list(zip(w, [r] * len(w), w[1:] + w[:1]))
                if all(not occ[_undir_key(x)] for x in new_edges):
                    break
            else:
                raise ValueError(f"Cycle failed for relation {r}")
            replace(g, _self_loops(g) - _touching(g, p), new_edges, occ)
            cycles.append(len(w))
        elif vs:
            if len(vs) != 1:
                raise ValueError(f"Unsupported K=2 self-loop group in relation {r}")
            a = (vs[0], r, vs[0])
            for b in sorted(g - _touching(g, p)):
                if b[::-1] in g or vs[0] in _undir_key(b):
                    continue
                new_pair = _swap(a, b)
                if not any(occ[_undir_key(x)] for x in new_pair):
                    break
            else:
                raise ValueError(f"Singleton self-loop failed for relation {r}")
            replace(g, [a, b], new_pair, occ)
            singles += 1

    mid = set.union(*by.values())
    if cycles != [9, 13, 118, 150, 4, 124, 8] or singles != 3:
        raise ValueError("FACT cycle/singleton stats mismatch")
    if len(s - mid) != 432 or len(mid - s) != 432:
        raise ValueError("FACT mid delta count mismatch")
    if graph_hash(mid) != EXPECTED_FACT_MID_HASH:
        raise ValueError("FACT mid hash mismatch")
    if +occ != _dyad_counts(mid) or min(occ.values()) < 0:
        raise ValueError("FACT mid occupancy invariant failed")

    def moves(g: set[Edge], c: Counter[tuple[str, str]], dfs: bool):
        todo = sorted(_reciprocal_pairs(g) - _touching(g, p))
        for a in (todo[:1] if dfs else todo):
            for b in sorted(g - _touching(g, p), key=lambda e: (e[::-1] not in g, e)):
                if len(_vertices([a, b])) != 4:
                    continue
                new_pair = _swap(a, b)
                if all(not c[_undir_key(x)] for x in new_pair):
                    yield a, b, new_pair

    def search(g: set[Edge], c: Counter[tuple[str, str]]):
        if not (_reciprocal_pairs(g) - _touching(g, p)):
            return []
        for a, b, new_pair in moves(g, c, True):
            u, v = g.copy(), c.copy()
            replace(u, [a, b], new_pair, v)
            tail = search(u, v)
            if tail is not None:
                return [(a, b, new_pair)] + tail
        return None

    active = sorted(by)
    r_dfs = active.pop(26)
    if not r_dfs.startswith("/base/localfood/seasonal_month"):
        raise ValueError(f"Unexpected DFS relation at index 26: {r_dfs}")
    seen: dict[Edge, int] = {}
    stats: Counter[tuple[str, int]] = Counter()
    reuse: list[tuple[int, int]] = []

    def step(a: Edge, b: Edge, new_pair: tuple[Edge, Edge], mode: str) -> None:
        g = by[a[1]]
        stats[mode, 1 + int(b[::-1] in g)] += 1
        i = sum(stats.values())
        for q in (a, b):
            if q not in s:
                reuse.append((seen[q], i))
        for q in new_pair:
            seen[q] = i
        replace(g, [a, b], new_pair, occ)

    dfs_plan = search(by[r_dfs], occ)
    if dfs_plan is None:
        raise ValueError("FACT DFS plan failed")
    for a, b, new_pair in dfs_plan:
        step(a, b, new_pair, "dfs")
    for r in active:
        g = by[r]
        while _reciprocal_pairs(g) - _touching(g, p):
            a, b, new_pair = next(moves(g, occ, False))
            step(a, b, new_pair, "greedy")

    out = set.union(*by.values())
    if +occ != _dyad_counts(out) or min(occ.values()) < 0:
        raise ValueError("FACT final occupancy invariant failed")
    if _reciprocal_pairs(out) != _reciprocal_pairs(_touching(s, p)):
        raise ValueError("FACT remaining reciprocal pairs mismatch")
    if _self_loops(out) != _self_loops(_touching(s, p)):
        raise ValueError("FACT remaining self-loops mismatch")
    expected_stats = {("dfs", 1): 3, ("dfs", 2): 1, ("greedy", 1): 12, ("greedy", 2): 180}
    if dict(stats) != expected_stats:
        raise ValueError(f"FACT swap stats mismatch: {dict(stats)}")
    gross = sum(cycles) + 2 * singles + 2 * sum(stats.values())
    if gross != 824 or reuse != [(122, 124), (185, 193)] or gross - len(reuse) != len(s - out):
        raise ValueError("FACT gross/reuse invariant mismatch")

    got_tuple, got_hash = audit_rewire(
        s, out, p, ev, LOCKED_TUPLES["FACT_822"], LOCKED_HASHES["FACT_822"]
    )
    g0 = RewiredGraph(
        variant="FACT_G0",
        dataset="FACT",
        role="exploratory",
        schedulable_in_main_168=True,
        entities=ids,
        relations=rm,
        triples=sorted(s),
        g0_hash=g0_h,
        graph_hash=g0_h,
        audit_tuple=(),
        protected_targets=frozenset(p),
    )
    rewired = RewiredGraph(
        variant="FACT_822",
        dataset="FACT",
        role=GRAPH_ROLES["FACT_822"],
        schedulable_in_main_168=True,
        entities=ids,
        relations=rm,
        triples=sorted(out),
        g0_hash=g0_h,
        graph_hash=got_hash,
        audit_tuple=got_tuple,
        protected_targets=frozenset(p),
    )
    diag = {
        "cycles": cycles,
        "singles": singles,
        "mid_hash": EXPECTED_FACT_MID_HASH,
        "swap_stats": {f"{m}_{k}": v for (m, k), v in sorted(stats.items())},
        "gross": gross,
        "reuse": reuse,
    }
    return g0, rewired, diag


def build_wn_graphs(
    pins: dict[str, str], roles: dict[str, Any], repo_root: Path = REPO_ROOT
) -> tuple[RewiredGraph, RewiredGraph, RewiredGraph, dict[str, Any]]:
    s, ids, rm, p, ev, g0_h = load_dataset("WN18RR", pins, roles, repo_root)
    a = _dyad_counts(s)
    dy = _reciprocal_pairs(s)
    if (
        len(dy) != 14829
        or len(_self_loops(s)) != 7
        or len((_repeat_entities(s) & ev) - p) != 3971
    ):
        raise ValueError("WN18RR G0 counts mismatch")

    g = s.copy()
    used = set(a)
    hit: set[str] = set()
    d = Counter(v for q in s for v in _undir_key(q))
    u = Counter(v for z in a for v in set(z))
    opts = sorted(
        q
        for q in dy - _touching(dy, p)
        if q[1] == "_derivationally_related_form"
        and a[_undir_key(q)] == 2
        and all(d[v] - u[v] == 1 for v in _undir_key(q))
    )
    for q, b in zip(opts[::2], opts[1::2]):
        vs = _vertices([q, b])
        if (vs & hit) or len(vs) != 4:
            continue
        new_pair = _swap(q, b)
        if used.intersection(map(_undir_key, new_pair)):
            continue
        g.difference_update([q, b])
        g.update(new_pair)
        hit.update(vs)
        used.update(map(_undir_key, new_pair))
    base_split = dy - _reciprocal_pairs(g)
    if len(opts) != 1175 or len(base_split) != 1170 or len(hit) != 4 * 585:
        raise ValueError("WN18RR 1170 counts mismatch")
    t_1170, h_1170 = audit_rewire(
        s, g, p, ev, LOCKED_TUPLES["WN18RR_1170"], LOCKED_HASHES["WN18RR_1170"]
    )
    wn_1170_triples = sorted(g)
    initial = g - s

    bad = (
        _vertices(
            {
                q
                for q in s
                if q[0] == q[2]
                or (a[_undir_key(q)] > 1 and (q[::-1] not in s or a[_undir_key(q)] != 2))
            }
        )
        | p
    )
    while True:
        prev_n = len(bad)
        bad.update(_vertices(_touching(dy, bad)))
        if len(bad) == prev_n:
            break
    target = dy - _touching(dy, bad)
    if len(target) != 7320 or not (base_split <= target):
        raise ValueError("WN18RR 7320 target set mismatch")

    rng = random.Random(20261222)
    excluded = bad | _repeat_entities(s)
    moves: list[tuple[Edge, Edge]] = []

    def attempt(q: Edge, b: Edge) -> bool:
        if len(_vertices([q, b])) < 4:
            return False
        for v in (b, b[::-1]) if b[::-1] in g else (b,):
            new_pair = _swap(q, v)
            if used.intersection(map(_undir_key, new_pair)):
                continue
            if not ({q, v} <= g) or (_vertices([q, v]) & p):
                raise ValueError("WN18RR swap violated graph or target lock")
            g.difference_update([q, v])
            g.update(new_pair)
            used.update(map(_undir_key, new_pair))
            moves.append((q, v))
            return True
        return False

    runs: list[int] = []
    for r in sorted({q[1] for q in target}):
        qs = sorted(q for q in target - base_split if q[1] == r)
        for run in range(200):
            rng.shuffle(qs)
            pos = len(moves)
            if all(attempt(qs[i], qs[i + 1]) for i in range(0, len(qs) - 1, 2)):
                break
            while len(moves) > pos:
                q, b = moves.pop()
                new_pair = _swap(q, b)
                g.difference_update(new_pair)
                g.update([q, b])
                used.difference_update(map(_undir_key, new_pair))
        else:
            raise ValueError(f"WN18RR pairing failed for relation {r}")
        if len(qs) % 2:
            for donor in sorted(
                v
                for v in s
                if v[1] == r and v[::-1] not in s and not set(_undir_key(v)) & excluded
            ):
                if attempt(qs[-1], donor):
                    break
            else:
                raise ValueError(f"WN18RR donor failed for relation {r}")
            runs.append(run)

    if (_repeat_entities(g) & _vertices(s - g)) or (dy - _reciprocal_pairs(g)) != target:
        raise ValueError("WN18RR 7320 resolution invariant failed")
    if not (initial <= g):
        raise ValueError("WN18RR 1170 subset invariant failed")
    if runs != [1, 8, 0, 0] or len(moves) != 3077 or 2 * (585 + len(moves)) != len(s - g):
        raise ValueError("WN18RR 7320 swap count mismatch")

    t_7320, h_7320 = audit_rewire(
        s, g, p, ev, LOCKED_TUPLES["WN18RR_7320"], LOCKED_HASHES["WN18RR_7320"]
    )
    g0 = RewiredGraph(
        variant="WN18RR_G0",
        dataset="WN18RR",
        role="primary",
        schedulable_in_main_168=True,
        entities=ids,
        relations=rm,
        triples=sorted(s),
        g0_hash=g0_h,
        graph_hash=g0_h,
        audit_tuple=(),
        protected_targets=frozenset(p),
    )
    g1170 = RewiredGraph(
        variant="WN18RR_1170",
        dataset="WN18RR",
        role=GRAPH_ROLES["WN18RR_1170"],
        schedulable_in_main_168=False,
        entities=ids,
        relations=rm,
        triples=wn_1170_triples,
        g0_hash=g0_h,
        graph_hash=h_1170,
        audit_tuple=t_1170,
        protected_targets=frozenset(p),
    )
    g7320 = RewiredGraph(
        variant="WN18RR_7320",
        dataset="WN18RR",
        role=GRAPH_ROLES["WN18RR_7320"],
        schedulable_in_main_168=True,
        entities=ids,
        relations=rm,
        triples=sorted(g),
        g0_hash=g0_h,
        graph_hash=h_7320,
        audit_tuple=t_7320,
        protected_targets=frozenset(p),
    )
    diag = {"base_swaps": 585, "extra_swaps": len(moves), "runs": runs}
    return g0, g1170, g7320, diag


def verify_budget(repo_root: Path = REPO_ROOT) -> dict[str, Any]:
    inv_path = repo_root / "outputs/m2_ext_p3/phase0_20261222_r2/inventory.json"
    if sha256_file(inv_path) != EXPECTED_R2_INVENTORY_SHA:
        raise ValueError("r2 inventory SHA mismatch")
    jobs = json.loads(inv_path.read_bytes())["e3_checkpoints"]["WN18RR"]
    extra = 2 * 3 * 4
    if len(jobs) != 16 or extra != 24:
        raise ValueError("Unexpected E3 WN18RR checkpoint count")
    summary: dict[str, Any] = {"extra_models_optional_1170": extra, "batches": {}}
    for n in (12, 24):
        batch = [q for q in jobs if q["models"] == n]
        if len(batch) != 8:
            raise ValueError(f"Expected 8 batches of {n} models")
        for q in batch:
            receipt = repo_root / Path(q["path"]).with_suffix(".receipt")
            if sha256_file(receipt) != q["receipt_sha256"]:
                raise ValueError(f"Receipt SHA mismatch: {receipt}")
            if json.loads(receipt.read_bytes())["seconds"] != q["seconds"]:
                raise ValueError(f"Receipt seconds mismatch: {receipt}")
            if not (q["epochs"] == 400 and q["seconds"] > 0 and q["size_bytes"] > 0):
                raise ValueError(f"Invalid E3 checkpoint metadata: {q}")
        sec_per_model = sum(q["seconds"] for q in batch) / (n * len(batch))
        gb_extra = sum(q["size_bytes"] for q in batch) * extra / (n * len(batch) * 1e9)
        summary["batches"][str(n)] = {
            "seconds_per_model": sec_per_model,
            "optional_24_minutes": sec_per_model * extra / 60.0,
            "optional_24_gb": gb_extra,
        }
    return summary


def verify_all(repo_root: Path = REPO_ROOT) -> dict[str, Any]:
    versions = check_environment()
    pins = load_pins(repo_root)
    roles = load_roles(pins, repo_root)
    budget = verify_budget(repo_root)
    fact_g0, fact_822, fact_diag = build_fact_822(pins, roles, repo_root)
    gc.collect()
    wn_g0, wn_1170, wn_7320, wn_diag = build_wn_graphs(pins, roles, repo_root)
    return {
        "versions": list(versions),
        "budget": budget,
        "graphs": {
            "FACT_G0": fact_g0.graph_hash,
            "FACT_822": {"hash": fact_822.graph_hash, "tuple": list(fact_822.audit_tuple), "role": fact_822.role},
            "WN18RR_G0": wn_g0.graph_hash,
            "WN18RR_1170": {"hash": wn_1170.graph_hash, "tuple": list(wn_1170.audit_tuple), "role": wn_1170.role},
            "WN18RR_7320": {"hash": wn_7320.graph_hash, "tuple": list(wn_7320.audit_tuple), "role": wn_7320.role},
        },
        "fact_diag": fact_diag,
        "wn_diag": wn_diag,
    }


if __name__ == "__main__":
    print(json.dumps(verify_all(), sort_keys=True, indent=2))
