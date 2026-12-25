"""Post-W8 Dev-only paired B1 and dual quantile calibration."""

from __future__ import annotations
import ctypes as ct
import hashlib
import itertools
import json
import os
import platform
import random
import subprocess
import sys
import time
from collections import Counter
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path
from typing import Any

HERE = Path(__file__).resolve().parent
ROOT = HERE.parents[1]
MEAS = ROOT / "research_notes/M2-B5-20261213/measurement"
sys.path.insert(0, str(MEAS))
import b1_contract as c  # noqa: E402
from b1_contract import a, check, sha256_file, sha256_json  # noqa: E402
import run_b1 as b1  # noqa: E402
import numpy as np  # noqa: E402

Row = dict[str, Any]
Key = tuple[str, str, str, int]
VERSION = "SED-QR-Dev-v1"
SO = Path.home() / ".cache/paired-qr-v1.so"
PAIRS = {"T01": "T02", "T02": "T03"}
KEYS = list(itertools.product(PAIRS, c.FAMILIES, c.REPS, range(16)))
OUT = ROOT / "outputs/sedqr_dev128_20261225_v1"


class Model(ct.Structure):
    _fields_ = [(k, ct.c_int) for k in ("ne", "nr", "m")] + [
        (k, ct.c_void_p) for k in ("t", "e", "r")
    ]


def train(
    graphs: list[Row], seed: int, domain: str
) -> list[tuple[np.ndarray, np.ndarray]]:
    check(
        sys.version_info[:2] == (3, 11)
        and a.LR == 0.01
        and a.MARGIN == 2
        and a.DIM == 64
        and a.EPOCHS == 400,
        "backend contract",
    )
    rng = a.SplitStream(seed, domain, [])
    states = np.array(
        [x.getstate()[1] for x in (rng.order, rng.side, rng.proposals)], dtype=np.uint32
    )
    check(states.shape == (3, 625), "MT state")
    data = []
    models = []
    vectors = {}

    def init(kind: str, names: list[str]) -> np.ndarray:
        key = (kind, tuple(names))
        if key not in vectors:
            vectors[key] = np.array(
                [a._id_vector(seed, domain, kind, v) for v in names]
            )
        return vectors[key].copy()

    for g in graphs:
        ent = {v: i for i, v in enumerate(g["entities"])}
        rel = {v: i for i, v in enumerate(sorted(g["relations"]))}
        edges = np.array(
            [(ent[h], rel[r], ent[t]) for h, r, t in g["triples"]], dtype=np.int32
        )
        e = init("entity", list(ent))
        r = init("relation", list(rel))
        check(
            e.shape == (len(ent), 64)
            and r.shape == (len(rel), 64)
            and e.dtype == r.dtype == np.float64,
            "init",
        )
        data.append((edges, e, r))
        models.append(
            Model(
                len(e),
                len(r),
                len(edges),
                edges.ctypes.data,
                e.ctypes.data,
                r.ctypes.data,
            )
        )
    lib = ct.CDLL(str(SO))
    lib.fit.argtypes = [ct.POINTER(Model), ct.c_int, ct.c_void_p]
    lib.fit.restype = ct.c_int
    rc = lib.fit((Model * len(models))(*models), len(models), states.ctypes.data)
    check(
        rc == 0 and all(np.isfinite(v).all() for _, e, r in data for v in (e, r)),
        f"paired backend {rc}",
    )
    return [(e, r) for _, e, r in data]


def inputs() -> tuple[Row, Row]:
    check(sha256_file(a.DRYRUN_MANIFEST) == a.EXPECTED_DRYRUN_MANIFEST_SHA, "Dev hash")
    m = json.loads(a.DRYRUN_MANIFEST.read_bytes())
    check(m["mode"] == "dev_dryrun" and c.SEEDS == (13, 37, 101), "Dev only")
    graphs = {}
    hashes = {}
    for sid in ("T01", "T02", "T03"):
        (info,) = [s for s in m["snapshots"] if s["snapshot_id"] == sid]
        graphs[sid], hashes[sid] = a.load_verified_snapshot(sid, info)
    specs = {}
    for left, right in PAIRS.items():
        g, h = graphs[left], graphs[right]
        before, after = [Counter(r for _, r, _ in obj["triples"]) for obj in (g, h)]
        counts = {r: after[r] - before[r] for r in sorted(before.keys() | after.keys())}
        n = len(h["entities"]) - len(g["entities"])
        check(
            n >= 2
            and min(counts.values()) >= 0
            and max(counts.values()) <= n * (n - 1)
            and 2 * sum(counts.values()) >= n,
            "growth",
        )
        specs[left] = (g, n, counts)
    files = [
        HERE / "sedqr.py",
        HERE / "paired.c",
        HERE / "plan.json",
        ROOT / "amendments/AMEND-2026-014.yaml",
        *[
            MEAS / f
            for f in (
                "b1_contract.py",
                "run_a1_screening.py",
                "run_b1.py",
                "step3/methods.py",
                "planning/controls.py",
            )
        ],
        *[
            ROOT / f
            for f in (
                "src/drift/crossfit.py",
                "src/kge/model.py",
                "src/kge/math_utils.py",
                "configs/kge.yaml",
                "configs/protocol_v1.yaml",
            )
        ],
    ]
    binding = dict(
        data_hash=sha256_file(a.DRYRUN_MANIFEST),
        snapshot_hash=sha256_json(hashes),
        snapshot_files=hashes,
        query_hash=None,
        entity_map_hash=sha256_json({s: g["entities"] for s, g in graphs.items()}),
        relation_map_hash=sha256_json({s: g["relations"] for s, g in graphs.items()}),
        code={p.relative_to(ROOT).as_posix(): sha256_file(p) for p in files},
        backend=sha256_file(SO),
    )
    binding["config_hash"] = sha256_json(binding)
    return specs, binding


def rewire(g: Row, ids: list[str], domain: str) -> tuple[Row, list[int]]:
    ranked = sorted(
        ids, key=lambda e: hashlib.sha256(f"pos-ctrl|{domain}|{e}".encode()).digest()
    )
    targets = set(ranked[: max(2, round(0.1 * len(ids)))])
    rng = random.Random(sha256_json([domain, "rewire"]))
    old = set(g["triples"])
    seen = set()
    touched = set()
    edges = []
    for h, r, t in sorted(old):
        edge = (h, r, t)
        if h in targets or t in targets:
            for _ in range(16):
                v = rng.choice(g["entities"])
                alt = (h, r, v) if h in targets else (v, r, t)
                if alt[0] != alt[2] and alt not in old and alt not in seen:
                    edge = alt
                    touched.update([h, t, v])
                    break
            check(edge != (h, r, t), "rewire collision")
        seen.add(edge)
        edges.append(edge)
    check(len(seen) == len(g["triples"]) and targets <= touched, "dose")
    # Keep the full mapping, including isolated endpoints, and the W8 edge traversal order.
    deg = Counter(e for h, _, t in edges for e in (h, t))
    return dict(g, triples=edges, degree=[deg[e] for e in g["entities"]]), [
        1 if i in targets else -1 if i in touched else 0 for i in ids
    ]


def plan(specs: Row, key: Key) -> tuple[list[list[Row]], Row]:
    sid, fam, rep, k = key
    base, n, counts = specs[sid]
    ids = base["entities"]
    groups = []
    meta = dict(key=list(key), domains=[], masks=[], hashes=[], fallback=[])
    for j in range(7):
        domain = sha256_json([VERSION, *key, "cal" if j < 6 else "eval", j])
        growth, _, fallback = a.build_synthetic_extension_graph(
            base,
            n,
            counts,
            skew=fam == "degree",
            ext_domain="topology/" + domain,
            prefix="B1_" + domain,
        )
        rw, mask = rewire(growth, ids, domain)
        groups.append([base, growth, rw])
        meta["domains"].append(domain)
        meta["masks"].append(mask)
        meta["fallback"].append(fallback)
        if j == 6:
            swap, info = a.build_50pct_intervention_graph(
                base, growth, counts, tid=f"{VERSION}/{sid}/{rep}", family=fam, block=k
            )
            groups[j].append(swap)
            meta["tiers"] = [info["tier_by_entity"][e] for e in ids]
            meta["targets"] = info["targets"]
        meta["hashes"].append([sha256_json(g["triples"]) for g in groups[j]])
    check(
        len(set(meta["domains"])) == 7
        and len(set(v for h in meta["hashes"] for v in h[1:])) == 15,
        "reused graph",
    )
    return groups, meta


def qr(cal: np.ndarray, d: np.ndarray, mask: np.ndarray) -> np.ndarray:
    """B2.2 QR on included observations, omitting all rows of the held-out IDs."""
    check(
        cal.shape == mask.shape == (6, len(d))
        and np.isfinite(cal).all()
        and (cal >= 0).all(),
        "QR input",
    )
    b = np.digitize(d, [3, 6])
    x = np.log1p(d)
    X = np.column_stack(
        (
            np.ones(len(d)),
            x,
            np.maximum(x - np.log(4), 0),
            np.maximum(x - np.log(7), 0),
            b == 1,
            b == 2,
        )
    )
    folds = np.empty(len(d), dtype=int)
    for k in range(3):
        ix = np.flatnonzero(b == k)
        keys = [hashlib.sha256(f"B22-qr-{i}".encode()).hexdigest() for i in ix]
        folds[ix[np.argsort(keys)]] = np.arange(len(ix)) % 5
    pred = np.empty(len(d))
    penalty = np.diag([0] + [0.001] * 5)
    for fold in range(5):
        ix, j = np.nonzero(mask.T & (folds != fold)[:, None])
        check(len(np.unique(ix)) >= 50, "QR support")
        A = X[ix]
        z = np.log(cal[j, ix] + 1e-6)
        beta = np.zeros(6)
        beta[0] = np.quantile(z, 0.95)

        def loss(v: np.ndarray) -> float:
            r = z - A @ v
            return float(
                (0.95 * r + 0.01 * np.logaddexp(0, -r / 0.01)).mean()
                + 0.5 * v @ penalty @ v
            )

        for _ in range(60):
            p = 1 / (1 + np.exp(np.clip((z - A @ beta) / 0.01, -700, 700)))
            grad = A.T @ (p - 0.95) / len(z) + penalty @ beta
            if abs(grad).max() < 1e-8:
                break
            H = A.T @ ((p * (1 - p) / 0.01)[:, None] * A) / len(z) + penalty
            step = np.linalg.solve(H, grad)
            rate = 1.0
            while loss(beta - rate * step) > loss(beta) - 1e-4 * rate * (grad @ step):
                rate *= 0.5
                check(rate > 1e-12, "QR step")
            beta -= rate * step
        else:
            raise ValueError("QR convergence")
        pred[folds == fold] = X[folds == fold] @ beta
    q = np.exp(pred) - 1e-6
    check(np.isfinite(q).all() and (q >= 0).all(), "QR extrapolation")
    return q


def flags(
    delta: np.ndarray,
    m: np.ndarray,
    scale: np.ndarray,
    q: np.ndarray,
    q0: np.ndarray,
    qu: np.ndarray,
) -> tuple[np.ndarray, np.ndarray]:
    t = np.maximum(q0, qu)
    check((t > m).all() and (scale > 0).all(), "unavailable scale")
    sed = np.maximum(delta - m, 0) / scale
    star = np.maximum(delta - m, 0) / (t - m)
    return np.column_stack(
        (sed >= 2, delta > q, delta > q0, delta > t)
    ), np.column_stack((sed, sed, sed, star))


def score(raw: Row, meta: Row, base: Row) -> Row:
    d = np.array(base["degree"])
    b = np.digitize(d, [3, 6])
    sid = meta["key"][0]
    folds = a.cf.stratified_folds(
        base["entities"], b.tolist(), sid + "->" + PAIRS[sid], 5
    )

    def dist(j: int, arm: int) -> np.ndarray:
        return b1.distance(raw[f"x{j}_0"], raw[f"x{j}_{arm}"], folds)

    cal = np.stack([dist(j, 1) for j in range(6)])
    rew = np.stack([dist(j, 2) for j in range(6)])
    mask = np.array(meta["masks"][:6]) == 0
    q0 = qr(cal, d, np.ones_like(mask))
    qu = qr(rew, d, mask)
    # Use the B1 reference without any evaluation observations.
    mapping = a.cf.merged_groups(
        {int(k): int((b == k).sum()) for k in np.unique(b)}, 50
    )
    groups = np.array([min(mapping[int(k)]) for k in b])
    m, scale, q = np.empty((3, len(d)))
    for i in range(len(d)):
        ix = np.flatnonzero((groups == groups[i]) & (np.arange(len(d)) != i))
        check(len(ix) >= 50, "LTO support")
        ref = cal[:, ix].ravel()
        m[i] = np.median(ref)
        mad = np.median(abs(ref - m[i]))
        check(mad >= 1e-12, "MAD")
        scale[i] = 1.4826 * mad + 1e-4
        q[i] = np.quantile(ref, 0.95, method="inverted_cdf")
    result = dict(d=d, cal=cal, rew=rew, q0=q0, qu=qu, q=q, m=m, scale=scale)
    for k, arm in enumerate(("growth", "rw", "swap"), 1):
        delta = dist(6, k)
        f, v = flags(delta, m, scale, q, q0, qu)
        result[arm + "_delta"] = delta
        result[arm + "_flags"] = f
        result[arm + "_scores"] = v
    return result


def name(key: Key) -> str:
    return "_".join(map(str, key))


def save(path: Path, row: Row) -> None:
    with path.open("x", encoding="utf8") as f:
        json.dump(row, f, sort_keys=True, allow_nan=False, indent=2)


def block(task: tuple[Key, str, Row]) -> str:
    key, pin, specs = task
    groups, meta = plan(specs, key)
    check(sha256_json(meta) == pin, "changed plan")
    base = groups[0][0]
    raw = {}
    for j, graphs in enumerate(groups):
        weights = [train(graphs, s, meta["domains"][j]) for s in c.SEEDS]
        for k, g in enumerate(graphs):
            idx = {v: i for i, v in enumerate(g["entities"])}
            old = [idx[v] for v in base["entities"]]
            raw[f"x{j}_{k}"] = np.stack([w[k][0][old] for w in weights])
    c.unique_weights(raw)
    path = OUT / (name(key) + ".npz")
    with path.open("xb") as f:
        np.savez(f, **raw, meta=np.array(json.dumps(meta, sort_keys=True)))
    digest = sha256_file(path)
    save(path.with_suffix(".json"), dict(sha256=digest, plan=pin))
    return name(key)


def setup() -> tuple[Row, Row]:
    specs, binding = inputs()
    pins = {}
    domains = set()
    for key in KEYS:
        _, meta = plan(specs, key)
        pins[name(key)] = sha256_json(meta)
        domains.update(meta["domains"])
    check(len(domains) == 128 * 7, "domain overlap")
    binding["plans"] = pins
    return specs, binding


def main() -> None:
    mode = sys.argv[1]
    specs, binding = setup()
    pin = sha256_json(binding)
    if mode == "preflight":
        print(pin, flush=True)
        return
    check(mode in ("run", "resume") and sys.argv[2] == pin, "binding mismatch")

    def git(*args: str) -> str:
        return subprocess.check_output(["git.exe", *args], text=True).strip()

    header = dict(
        experiment_id=OUT.name,
        protocol_version=VERSION,
        inputs=binding,
        git=dict(
            commit=git("rev-parse", "HEAD"),
            dirty_state=bool(git("status", "--porcelain")),
        ),
        seed=None,
        seeds=list(c.SEEDS),
        environment=dict(
            python=platform.python_version(),
            os=platform.platform(),
            numpy=np.__version__,
        ),
        hardware=dict(
            cpu=platform.machine(),
            ram=os.sysconf("SC_PAGE_SIZE") * os.sysconf("SC_PHYS_PAGES"),
            workers=8,
        ),
        access=dict(state="dev", actor_or_runner="sedqr.py"),
        scientific_certification=False,
    )
    if mode == "run":
        OUT.mkdir(exist_ok=False)
        header["access"]["timestamp"] = a.utc_now_iso()
        save(OUT / "header.json", header)
    else:
        saved = json.loads((OUT / "header.json").read_bytes())
        header["access"]["timestamp"] = saved["access"]["timestamp"]
        check(
            saved == header and not (OUT / "manifest.json").exists(), "resume binding"
        )
    tasks = []
    for key in KEYS:
        p = OUT / (name(key) + ".npz")
        h = binding["plans"][name(key)]
        if p.exists():
            check(
                json.loads(p.with_suffix(".json").read_bytes())
                == dict(plan=h, sha256=sha256_file(p)),
                "resume file",
            )
        else:
            tasks.append((key, h, specs))
    t = time.monotonic()
    with ProcessPoolExecutor(max_workers=8) as pool:
        for i, done in enumerate(pool.map(block, tasks), 1):
            print(i, len(tasks), done, round(time.monotonic() - t, 1), flush=True)
    check(inputs()[1]["config_hash"] == binding["config_hash"], "input changes")
    artifacts = {
        p.name: sha256_file(p) for p in OUT.iterdir() if p.suffix in (".json", ".npz")
    }
    check(len(artifacts) == 257, "block inventory")
    save(
        OUT / "manifest.json",
        dict(
            header,
            schema_version="experiment_manifest_v1",
            artifacts=dict(hashes=artifacts),
            trains=8448,
            completed=a.utc_now_iso(),
        ),
    )


if __name__ == "__main__":
    main()
