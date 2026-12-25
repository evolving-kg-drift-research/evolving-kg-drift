"""Independent NumPy replay and frozen P3.5a cross-check."""

from __future__ import annotations

import json
import math
import sys
from typing import Any

import experiment as e
import numpy as np
import reference as ref
import stress_run as s


def cpu(
    ent: dict[str, Any], g: int, size: int, seed: int, rep: int, blk: int, code: int
) -> np.ndarray:
    n = ent["n0"] + ent["n1"] + size
    x, b, mu, v, h, theta = [
        ent[k][0, :n]
        for k in ("x_logd", "bucket", "mu_base", "v_base", "h_arr", "theta_arr")
    ]
    k0 = (seed ^ (g * 2654435761) ^ 0x511C0000) & 0xFFFFFFFF
    k1 = ((rep * 2246822519) ^ (blk * 3266489917) ^ 0xB035A001) & 0xFFFFFFFF

    def draw(i: Any, j: Any, stream: int) -> tuple[Any, ...]:
        return e.philox4x32_10_np(i, j, stream, 0, k0, k1)

    def normal(i: Any, j: Any, stream: int) -> Any:
        return e.std_normal_single_np(*draw(i, j, stream)[:2])

    i = np.arange(n, dtype=np.uint32)
    j = np.arange(7, dtype=np.uint32)
    center = mu + math.sqrt(0.1 * ent["v0"]) * normal(0, 0, 0)
    rho = np.array([0.2, 0.35, 0.7])[b]
    vi = v * np.exp(0.55 * h - 0.55**2 / 2)
    sc = np.sqrt(vi * rho)
    se = np.sqrt(vi * (1 - rho))
    bg = normal(j + 1, 1, 0)
    eps = normal(i[:, None], j, 20)
    chi = sum(normal(i[:, None], j, 50 + k) ** 2 for k in range(5))
    dist = np.abs(theta - e.u01_open_np(draw(7, 1, 0)[3]))
    dist = np.minimum(dist, 1 - dist)
    width = e.draw_beta_15_25_np(7, 3, 0, 0, k0, k1)
    hit = (dist <= width / 2).astype(float)
    amp = abs(normal(0, 0, 61)) * math.sqrt(
        0.375 / (0.15 * math.sqrt(math.pi) * math.erf(0.5 / 0.15))
    )
    smooth = amp * np.exp(-0.5 * (dist / 0.15) ** 2)
    graded = (
        hit * (1 + int(3 * e.u01_open_np(draw(0, 0, 61)[2]))) * 0.5 / math.sqrt(7 / 6)
    )
    key = e.u01_open_np(draw(i, 99, 30)[0]) + i * 1e-15
    drifts = []
    for cfg in (70, code):
        ai, tmp = divmod(cfg - 1, 27)
        fi, pat = divmod(tmp, 3)
        add = np.zeros(n)
        for group in ((0, 1, 2), (2,), (0,))[pat]:
            ids = np.flatnonzero(b == group)
            ids = ids[np.argsort(key[ids])]
            count = max(1, round(len(ids) * s.old.FRACS[fi]))
            add[ids[:count]] = s.old.AMPS[ai]
        drifts.append(add)
    features = []
    for model in range(3):
        common = (
            bg
            if model == 0
            else np.sqrt(0.2) * bg - np.sqrt(0.8) * 0.03 / np.sqrt(0.03 * 0.97)
        )
        noise = eps if model != 2 else eps * np.sqrt(3 / chi)
        y = center[:, None] + sc[:, None] * common + se[:, None] * noise
        _, m, sd = ref._eb_smyth_all(y[:, :6].clip(e.LOG_L, e.LOG_U), x, b)
        for shock in ([None], [None, hit, smooth, graded], [None, hit])[model]:
            val = y[:, 6].copy()
            if shock is not None:
                val += shock * sc * np.sqrt(0.8 / (0.03 * 0.97))
            val = val.clip(e.LOG_L, e.LOG_U)
            for delta in drifts if shock is None else [0, *drifts]:
                z = (np.minimum(val + delta, e.LOG_U) - m) / sd
                features.append(ref.compute_18_features_np(z, sd, b))
    feat = np.stack(features)
    none = ref.cpu_block(ent, 0, blk, 0, 0, size, g, rep, seed)
    local = ref.cpu_block(ent, 0, blk, 3, 1, size, g, rep, seed)
    np.testing.assert_allclose(
        feat[:2], none["feats_all"].reshape(81, 18)[[69, code - 1]], rtol=0, atol=1e-10
    )
    np.testing.assert_allclose(feat[4], local["feats0"], rtol=0, atol=1e-10)
    return feat


def compare(observed: np.ndarray, expected: np.ndarray) -> float:
    np.testing.assert_allclose(observed, expected, rtol=0, atol=1e-10)
    return float(np.abs(observed - expected).max())


def test() -> None:
    mix = s.plan(s.TEST)
    worst = 0.0
    with s.session() as gpu:
        for g in (0, 5):
            for size in s.SIZES:
                large = s.launch(
                    gpu, s.entities(g, 0, 16, s.TEST), g, size, s.TEST, 0, mix[:16, g]
                )
                small = np.concatenate(
                    [
                        s.launch(
                            gpu,
                            s.entities(g, j, 8, s.TEST),
                            g,
                            size,
                            s.TEST,
                            j,
                            mix[j : j + 8, g],
                        )
                        for j in (0, 8)
                    ]
                )
                assert small.tobytes() == large.tobytes()
                for j, blk in ((0, 0), (7, 17), (8, 31), (15, 47)):
                    expected = cpu(
                        s.entities(g, j, 1, s.TEST),
                        g,
                        size,
                        s.TEST,
                        j,
                        blk,
                        int(mix[j, g, blk]),
                    )
                    worst = max(worst, compare(large[j, blk], expected))
    print("PASS batch 8 vs 16, CPU 16 blocks, max error", worst)


def chunks(token: str) -> list[s.Path]:
    reg = s.check(token)
    raw = s.RAW
    start = json.loads((raw / "start.json").read_bytes())
    end = json.loads((raw / "end.json").read_bytes())
    assert start["token"] == token and reg["registered"] < start["start"] < end["end"]
    paths = sorted(raw.glob("chunk*.npz"))
    assert [p.name for p in paths] == [f"chunk{i:03}.npz" for i in range(0, 256, 16)]
    hashes = [json.loads(x) for x in (raw / "receipts.jsonl").read_text().splitlines()]
    assert hashes == [[p.name, s.sha(p)] for p in paths]
    return paths


def verify(token: str) -> None:
    schedule = s.plan(s.SEED)
    worst = 0.0
    count = 0
    for idx, path in enumerate(chunks(token)):
        i = idx * s.BATCH
        with np.load(path, allow_pickle=False) as raw:
            np.testing.assert_array_equal(raw["mix"], schedule[i : i + s.BATCH])
            for size in s.SIZES:
                a = raw[str(size)]
                assert (
                    a.shape == (16, 8, 48, 18, 18)
                    and a.dtype == np.float64
                    and np.isfinite(a).all()
                )
                assert ((a[..., 6:9] >= 0) & (a[..., 6:9] <= 1)).all()
                for g in range(8):
                    j = (idx * 7 + g) % 16
                    b = (idx * 13 + g * 7) % 48
                    ent = s.entities(g, i + j, 1, s.SEED)
                    expected = cpu(
                        ent, g, size, s.SEED, i + j, b, int(schedule[i + j, g, b])
                    )
                    worst = max(worst, compare(a[j, g, b], expected))
                    count += 1
    assert count == 256
    result = dict(cpu_blocks=count, abs_error=worst, raw_chunks=16, token=token)
    s.write_json(s.OUT / "replay.json", result)
    print(result)


if __name__ == "__main__":
    if sys.argv[1:] == ["test"]:
        test()
    else:
        verify(sys.argv[1])
