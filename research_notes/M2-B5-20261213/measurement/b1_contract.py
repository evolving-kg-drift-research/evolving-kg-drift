"""B1 Dev stage 1 only. Immutable schedule, verified inputs and paired training plans."""

from __future__ import annotations

import json
import os
from collections import Counter
from itertools import product
from pathlib import Path
from typing import Any, Iterator

for name in ("OPENBLAS_NUM_THREADS", "MKL_NUM_THREADS", "OMP_NUM_THREADS"):
    os.environ[name] = "1"

import run_a1_screening as a  # noqa: E402
from kg_pipeline.hashing import sha256_file, sha256_json  # noqa: E402

Row = dict[str, Any]
Key = tuple[str, str, str, int]
HERE = Path(__file__).resolve().parent
PAIRS = {"T01": "T02", "T02": "T03", "T05": "T06"}
FAMILIES = ("random", "degree")
REPS = ("A", "B")
VERSION = "B1-DEV-screen-1"
SEEDS = (13, 37, 101)


def check(ok: bool, msg: str) -> None:
    if not ok:
        raise ValueError(msg)


def keys() -> Iterator[Key]:
    yield from product(PAIRS, FAMILIES, REPS, range(16))


def domain(key: Key, j: int) -> str:
    return sha256_json([VERSION, *key, "cal" if j < 6 else "eval", j])


def config() -> Row:
    return dict(
        version=VERSION,
        trains=8640,
        seeds=list(SEEDS),
        epochs=400,
        dimension=64,
        folds=5,
        support=50,
        epsilon=1e-4,
        mad_floor=1e-12,
        blocks=16,
        cal=6,
        dose=0.5,
        pairs=PAIRS,
        families=list(FAMILIES),
        replicas=list(REPS),
        coupling="ID + slot streams",
        columns=["delta", "r", "sed_plus", "q95", "flag"],
        panel="NOT_EVALUATED",
        certified=False,
    )


def inputs() -> tuple[Row, Row]:
    check(
        sha256_file(a.DRYRUN_MANIFEST) == a.EXPECTED_DRYRUN_MANIFEST_SHA, "Dev manifest"
    )
    check(
        (a.SEEDS, a.DIM, a.EPOCHS, a.FOLDS, a.SUPPORT_MIN, a.MAD_EPS, a.MAD_THRESH)
        == (SEEDS, 64, 400, 5, 50, 1e-4, 1e-12),
        "A1 constants",
    )
    m = json.loads(a.DRYRUN_MANIFEST.read_bytes())
    check(m["mode"] == "dev_dryrun", "Dev only")
    snapshots = {}
    hashes = {}
    for sid in sorted(set(PAIRS) | set(PAIRS.values())):
        (info,) = [s for s in m["snapshots"] if s["snapshot_id"] == sid]
        snapshots[sid], hashes[sid] = a.load_verified_snapshot(sid, info)
    specs = {}
    for left, right in PAIRS.items():
        g, h = snapshots[left], snapshots[right]
        before, after = [Counter(r for _, r, _ in x["triples"]) for x in (g, h)]
        counts = {r: after[r] - before[r] for r in sorted(before.keys() | after.keys())}
        n = len(h["entities"]) - len(g["entities"])
        check(
            n >= 2
            and min(counts.values()) >= 0
            and max(counts.values()) <= n * (n - 1)
            and 2 * sum(counts.values()) >= n,
            "INFEASIBLE",
        )
        specs[left] = (g, n, counts)
    files = [
        HERE / f
        for f in (
            "b1_contract.py",
            "run_b1.py",
            "verify_b1.py",
            "run_a1_screening.py",
            "verify_a1_screening.py",
            "planning/controls.py",
            "step3/methods.py",
            "../D6-D10.md",
        )
    ]
    files.extend(
        a.ROOT / f
        for f in (
            "src/drift/crossfit.py",
            "src/kge/model.py",
            "src/kge/math_utils.py",
            "configs/protocol_v1.yaml",
            "configs/kge.yaml",
            "amendments/AMEND-2026-008.yaml",
        )
    )
    binding = dict(
        data_hash=a.EXPECTED_DRYRUN_MANIFEST_SHA,
        snapshot_hash=sha256_json(hashes),
        snapshot_files=hashes,
        query_hash=None,
        entity_map_hash=sha256_json({k: g["entities"] for k, g in snapshots.items()}),
        relation_map_hash=sha256_json(
            {k: g["relations"] for k, g in snapshots.items()}
        ),
        code={
            f.resolve().relative_to(a.ROOT).as_posix(): sha256_file(f) for f in files
        },
    )
    binding["config_hash"] = sha256_json([config(), binding])
    return specs, binding


def plan(specs: Row, key: Key) -> tuple[Row, Row]:
    left, fam, rep, block = key
    g, n, counts = specs[left]
    graphs = {}
    domains = {}
    fallback = []
    for j in range(7):
        d = domain(key, j)
        ext, _, count = a.build_synthetic_extension_graph(
            g,
            n,
            counts,
            skew=fam == "degree",
            ext_domain="topology/" + d,
            prefix="B1_" + d,
        )
        fallback.append(count)
        for arm, obj in (("base", g), ("growth", ext)):
            graphs[f"{j}_{arm}"] = obj
            domains[f"{j}_{arm}"] = d
    pos, meta = a.build_50pct_intervention_graph(
        g,
        graphs["6_growth"],
        counts,
        tid=f"{VERSION}/{left}/{rep}",
        family=fam,
        block=block,
    )
    graphs["6_positive"] = pos
    domains["6_positive"] = domain(key, 6)
    check(len(set(domains.values())) == 7, "RNG reuse")
    return graphs, dict(
        key=list(key),
        domains=domains,
        fallback=fallback,
        targets=meta["targets"],
        tiers=[meta["tier_by_entity"][e] for e in g["entities"]],
        graphs={k: sha256_json(v["triples"]) for k, v in graphs.items()},
    )


def path_for(key: Key) -> str:
    return "_".join(map(str, key)) + ".npz"


def first_epoch(g: Row, seed: int, d: str) -> dict:
    """Replay the slot draws in TransEModel.train_epoch without parameter updates."""
    ids = g["entities"]
    rng = a.SplitStream(seed, d, list(range(len(ids))))
    edges = list(g["triples"])
    pos = set(edges)
    rng.shuffle(edges)
    trace = {}
    for i, (h, r, t) in enumerate(edges):
        head = rng.random() < 0.5
        accepted = None
        for attempt in range(1, 101):
            x = ids[rng.randint(0, len(ids) - 1)]
            if ((x, r, t) if head else (h, r, x)) not in pos:
                accepted = x
                break
        trace[h, r, t] = (i, head, accepted, attempt)
    return trace


def coupling(graphs: Row, domain_id: str) -> list[Row]:
    """Describe actual coupling of common edges in epoch one of evaluation."""
    output = []
    for seed in SEEDS:
        left = first_epoch(graphs["6_base"], seed, domain_id)
        for arm in ("6_growth", "6_positive"):
            right = first_epoch(graphs[arm], seed, domain_id)
            shared = [k for k in left if k in right]
            check(bool(shared), "No shared edges")
            ranks = {k: i for i, k in enumerate(k for k in right if k in left)}
            n = len(shared)
            output.append(
                dict(
                    seed=seed,
                    arm=arm,
                    shared=n,
                    same_side=sum(left[k][1] == right[k][1] for k in shared),
                    same_negative_id=sum(
                        left[k][2] is not None and left[k][2] == right[k][2]
                        for k in shared
                    ),
                    mean_absolute_rank_change=sum(
                        abs(i - ranks[k]) for i, k in enumerate(shared)
                    )
                    / n,
                    retries=[sum(t[k][3] - 1 for k in shared) for t in (left, right)],
                    skipped=[
                        sum(t[k][2] is None for k in shared) for t in (left, right)
                    ],
                )
            )
    return output


def unique_weights(emb: Row) -> None:
    import hashlib

    seen = set()
    for matrix in emb.values():
        for row in matrix:
            h = hashlib.sha256(row.tobytes()).digest()
            check(h not in seen, "Repeated checkpoint")
            seen.add(h)
