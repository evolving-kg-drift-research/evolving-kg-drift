"""Brief matched CUDA trials at separate block boundaries. Never control the live runner."""

from __future__ import annotations

from datetime import datetime
from time import perf_counter, sleep, time

from lab9 import OUT, ROOT, check, isolate, prepare, source, write


def gap(last: int) -> tuple[int, float]:
    log = ROOT / ".cache/p5/role48_gpu_fresh.log"
    error = log.with_suffix(".err")
    end = perf_counter() + 160
    while perf_counter() < end:
        check(error.stat().st_size == 0, "Fresh stderr")
        if (OUT / "manifest.json").exists():
            return 384, 0.0
        raw = log.read_bytes()
        encoding = "utf-16" if raw.startswith(b"\xff\xfe") else "utf-8-sig"
        lines = raw.decode(encoding, errors="ignore").splitlines()
        line = lines[-1].split() if lines else []
        if len(line) == 5 and line[2] == "CUDA":
            age = time() - datetime.fromisoformat(line[0]).timestamp()
            if int(line[1]) > last and 0 <= age < 0.14:
                return int(line[1]), age
        sleep(0.05)
    raise TimeoutError("No recent GPU Fresh boundary")


def inputs(data: tuple) -> tuple:
    import numpy as np
    from gpu5 import a, digest
    from sampling7 import pair_windows

    blocks = [prepare(data, i) for i in range(2)]
    expected = []
    batches = []
    for specs, edges, tables in blocks:
        slots = [[], []]
        reference = []
        for j, (seed, domain, graphs, nrs) in enumerate(specs):
            for arm, x in pair_windows(graphs, seed, domain, 1, 1):
                slots[arm].append(x)
            for arm, (n, triples) in enumerate(graphs):
                m = a.TransEModel(
                    {str(i): i for i in range(n)},
                    {str(i): i for i in range(nrs[arm])},
                    a.TransEConfig(
                        seed=seed,
                        dimension=64,
                        learning_rate=0.01,
                        margin=2.0,
                        epochs=1,
                        batch_size=1,
                    ),
                )
                e, r = tables[arm]
                m.entity_embeddings = e[j].tolist()
                m.relation_embeddings = r[j].tolist()
                loss = m.train_epoch(
                    triples, a.SplitStream(seed, domain, list(range(n))), set(triples)
                )
                reference.append(
                    [
                        digest(m.entity_embeddings),
                        digest(m.relation_embeddings),
                        digest([loss]),
                    ]
                )
        expected.extend(reference)
        batches.append((tables, [np.stack(rows) for rows in slots]))
    check(blocks[0][1] == blocks[1][1], "shape")
    both = [
        [
            (
                np.concatenate([b[0][arm][0] for b in batches]),
                np.concatenate([b[0][arm][1] for b in batches]),
            )
            for arm in range(2)
        ],
        [np.concatenate([b[1][i] for b in batches]) for i in range(2)],
    ]
    return {21: batches, 42: [both]}, blocks[0][1], expected


def run() -> None:
    isolate()
    from gpu5 import a, digest
    from resident7 import resident_session

    packs, edges, expected = inputs(source())
    check(len(expected) == 84, "reference")
    print("A1 reference", a.sha256_json(expected), flush=True)
    rows = []
    last = 0
    with resident_session() as ws:
        for size in (42, 21, 21, 42, 42, 21, 21, 42):
            step, age = gap(last)
            last = step
            start = perf_counter()
            outputs = []
            for tables, slots in packs[size]:
                stream = ((i, i, 1, [(slice(0, size), s)]) for i, s in enumerate(slots))
                outputs.append(
                    ws.train_overlapped(
                        tables, stream, epochs=1, width=1, edges_per_arm=edges
                    )
                )
            elapsed = perf_counter() - start
            hashes = [
                [digest(x[j]) for x in arm]
                for out, _ in outputs
                for j in range(size)
                for arm in out
            ]
            check(hashes == expected, "CUDA vs Python FP64")
            check(
                all(stats["slot_h2d_transfers"] == 2 for _, stats in outputs),
                "window count",
            )
            rows.append(
                dict(
                    size=size,
                    elapsed_s=elapsed,
                    boundary=step,
                    age_s=age,
                    sha=a.sha256_json(hashes),
                    stats=[s for _, s in outputs],
                )
            )
            print(step, size, age, elapsed, flush=True)
    write(
        "batch.json", dict(epochs=1, width=1, reference=expected, warmups=2, runs=rows)
    )


if __name__ == "__main__":
    run()
