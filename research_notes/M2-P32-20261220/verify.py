"""Verify the registered run from raw block outputs before writing any analysis."""

from __future__ import annotations

import csv
import ctypes
import json
import platform
import subprocess
import sys
from pathlib import Path
from typing import Any

import numpy as np
import reference
import run as r
from results import wilson_check

RAW = r.OUT / "raw"
DEST = r.OUT / "analysis"
LABELS = ("null", "sens25", "sens40", "auc25", "auc40")
DEGREES = ("low", "mid", "hub")


def ram_bytes() -> int:
    buf = (ctypes.c_uint64 * 8)()
    buf[0] = ctypes.sizeof(buf)
    if not ctypes.windll.kernel32.GlobalMemoryStatusEx(ctypes.byref(buf)):
        raise ctypes.WinError()
    return int(buf[1])


def summarize(a: np.ndarray, f: np.ndarray, size: int) -> dict[str, np.ndarray]:
    # [rep, condition, context, block, method, degree, metric]
    assert a.shape == (r.BATCH, 5, 8, 48, 47) and a.dtype == np.float64
    assert f.shape == (r.BATCH, 5, 8, 48, 3, size) and f.dtype == np.uint8
    assert np.isfinite(a).all() and f.max() <= 1
    stats = a[..., :45].reshape(*a.shape[:-1], 3, 3, 5)
    n = r.base.N.copy()
    n[:, 2] = size
    counts = n[None, None, :, None, None, :, None]
    assert (
        (stats >= 0)
        & (
            stats
            <= np.concatenate(
                [
                    np.broadcast_to(counts, (*stats.shape[:-1], 3)),
                    np.ones_like(stats[..., 3:]),
                ],
                axis=-1,
            )
        )
    ).all()
    assert (np.diff(stats[..., :3], axis=-1) >= 0).all()
    assert (stats[..., :3] % 1 == 0).all()
    assert ((a[..., 45] >= 0) & (a[..., 45] <= 6) & (a[..., 45] % 1 == 0)).all()
    np.testing.assert_array_equal(a[:, 0:4:2, ..., 45], a[:, 1:4:2, ..., 45])
    np.testing.assert_array_equal(f.sum(axis=-1), stats[..., 2, 0])
    unweighted = a[..., 45] == 0
    np.testing.assert_array_equal(a[unweighted, 15:30], a[unweighted, 30:45])
    np.testing.assert_array_equal(f[unweighted, 1, :], f[unweighted, 2, :])
    for i in (0, 2):
        assert (stats[:, i + 1, ..., :3] >= stats[:, i, ..., :3]).all()
    # [rep, condition, context, method, block, degree]
    ok, bad, invalid = wilson_check(
        stats[..., 0].swapaxes(3, 4), n[None, None, :, None, :]
    )
    axes = (2, 4)
    first, second = np.split(f, 2, axis=3)
    mse = ((first.mean(3) - 0.05) * (second.mean(3) - 0.05)).mean((2, 4)) * 1e4
    result = dict(
        all_ok=ok.all(axes),
        any_fail=bad.any(axes),
        inside=ok.sum(axes),
        invalid=invalid.sum(axes),
        mse=mse,
    )
    rates = stats.copy()
    rates[..., :3] /= counts
    means = rates.mean((2, 3))
    for j, deg in enumerate(DEGREES):
        for k, label in enumerate(LABELS):
            result[f"{label}_{deg}"] = means[..., j, k]
    reduced = np.zeros_like(mse)
    reduced[..., 2] = a[..., 45].mean((2, 3)) / 6
    result["fraction_reduced"] = reduced
    result["clipped"] = np.broadcast_to(a[..., 46].sum((2, 3))[..., None], mse.shape)
    return result


def table(name: str, rows: list[dict[str, Any]]) -> None:
    with (DEST / name).open("x", encoding="utf8", newline="") as stream:
        writer = csv.DictWriter(stream, fieldnames=list(rows[0]))
        writer.writeheader()
        writer.writerows(rows)


def aggregate(records: dict[tuple[str, int], dict[str, np.ndarray]]) -> None:
    trials = []
    summary = []
    effects = []
    for (scene, size), data in records.items():
        spec = dict(scene=scene, size=size)
        for i, arm in enumerate(r.ARMS):
            for j, method in enumerate(r.METHODS):
                for rep in range(r.REPS):
                    trials.append(
                        dict(
                            **spec,
                            arm=arm,
                            method=method,
                            rep=rep,
                            **{key: float(val[rep, i, j]) for key, val in data.items()},
                        )
                    )
        for key, val in data.items():
            a = val.astype(float)
            for arm, v in zip(r.ARMS, a.transpose(1, 0, 2)):
                for label, arr in contrasts(v):
                    summary.append(
                        dict(**spec, arm=arm, method=label, metric=key, **estimate(arr))
                    )
            if key == "null_hub":
                for label, v in (
                    ("cal", a[:, 2] - a[:, 0]),
                    ("eval", a[:, 1] - a[:, 0]),
                    ("interaction", a[:, 3] - a[:, 2] - a[:, 1] + a[:, 0]),
                ):
                    for method, arr in contrasts(v):
                        effects.append(
                            dict(**spec, effect=label, method=method, **estimate(arr))
                        )
    assert len(trials) * 24 == 276480
    table("trials.csv", trials)
    table("summary.csv", summary)
    table("effects.csv", effects)


def estimate(x: np.ndarray) -> dict[str, float]:
    assert x.shape == (r.REPS,) and np.isfinite(x).all()
    return dict(mean=float(x.mean()), mcse=float(x.std(ddof=1) / np.sqrt(r.REPS)))


def contrasts(x: np.ndarray) -> list[tuple[str, np.ndarray]]:
    return [
        *zip(r.METHODS, x.T),
        ("weight-smyth", x[:, 2] - x[:, 1]),
        ("weight-group", x[:, 2] - x[:, 0]),
        ("smyth-group", x[:, 1] - x[:, 0]),
    ]


def verify(token: str) -> None:
    reg = r.check(token)
    start = json.loads((RAW / "start.json").read_bytes())
    end = json.loads((RAW / "end.json").read_bytes())
    assert (
        start["registration"] == token
        and reg["registered"] < start["start"] < end["end"]
    )
    lines = (RAW / "receipts.jsonl").read_text().splitlines()
    receipts = dict(json.loads(line) for line in lines)
    expected = {
        f"{scene}_{i:03}.npz" for scene in r.SCENES for i in range(0, r.REPS, r.BATCH)
    }
    assert len(lines) == len(expected) and set(receipts) == expected == {
        p.name for p in RAW.glob("*.npz")
    }
    records = {}
    checks = 0
    for scene, name in enumerate(r.SCENES, 3):
        pieces = {size: [] for size in r.SIZES}
        for start_id in range(0, r.REPS, r.BATCH):
            file = RAW / f"{name}_{start_id:03}.npz"
            assert r.sha(file) == receipts[file.name]
            idx = start_id // r.BATCH
            rep = start_id + (idx * 7 + scene) % r.BATCH
            g = idx % 8
            block = (idx * 13 + scene) % 48
            ent = r.entities(g, rep, 1, r.SEED)
            with np.load(file, allow_pickle=False) as pack:
                for size in r.SIZES:
                    a, f = pack[f"stats{size}"], pack[f"flags{size}"]
                    for arm in range(5):
                        cpu, h = reference.cpu(
                            ent, size, scene, arm, g, rep, block, r.SEED
                        )
                        np.testing.assert_array_equal(
                            a[rep - start_id, arm, g, block], cpu
                        )
                        np.testing.assert_array_equal(
                            f[rep - start_id, arm, g, block], h
                        )
                        checks += 1
                    pieces[size].append(summarize(a, f, size))
        for size, chunks in pieces.items():
            records[name, size] = {
                key: np.concatenate([c[key] for c in chunks]) for key in chunks[0]
            }
        print("verified", name, flush=True)
    assert checks == 240
    ram = ram_bytes()
    driver = subprocess.check_output(
        ["nvidia-smi", "--query-gpu=driver_version", "--format=csv,noheader"], text=True
    ).strip()
    assert r.inputs() == reg["config"]["hashes"]
    DEST.mkdir()
    aggregate(records)
    paths = [r.REG, *RAW.iterdir(), *DEST.iterdir()]
    manifest = dict(
        experiment_id="p32_20261220",
        protocol_version="v1-draft",
        git=reg["git"],
        seed=r.SEED,
        inputs=dict(
            config_hash=token,
            data_hash=r.sha(
                Path("research_notes/M2-ROLE48-deep-20261220/mechanisms.csv")
            ),
            snapshot_hash=None,
            query_hash=None,
            entity_map_hash=None,
            relation_map_hash=None,
            hashes=r.inputs(),
        ),
        environment=dict(
            python=platform.python_version(),
            os=platform.platform(),
            numpy=np.__version__,
            cuda=reg["config"]["hardware"]["nvrtc_version"],
            driver=driver,
        ),
        hardware=dict(
            cpu=platform.processor(),
            ram=ram,
            gpu=reg["config"]["hardware"]["name"],
            peak_vram=end["peak_vram"],
            elapsed_seconds=end["elapsed_seconds"],
        ),
        artifacts=dict(hashes={p.as_posix(): r.sha(p) for p in sorted(paths)}),
        access=dict(state="dev", timestamp=r.now(), actor_or_runner="P3.2-RTX2050"),
        verification=dict(
            cpu_blocks=checks,
            cell_decisions=276480,
            kg_trainings=0,
            d6_d10_unchanged=True,
            synthetic_only=True,
        ),
    )
    r.write(DEST / "manifest.json", manifest)
    print(
        "PASS",
        checks,
        "CPU blocks, 276480 Wilson decisions",
        r.sha(DEST / "manifest.json"),
    )


if __name__ == "__main__":
    verify(sys.argv[1])
