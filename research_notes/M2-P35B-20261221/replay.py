"""Independent NumPy replay of all six evaluations, plus first-pair compatibility."""

from __future__ import annotations

import json
import math
import sys
from pathlib import Path
from typing import Any

import audit as prior_cpu
import experiment as e
import numpy as np
import pairs_run as s
import reference as ref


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
    j = np.arange(12, dtype=np.uint32)
    center = mu + math.sqrt(0.1 * ent["v0"]) * normal(0, 0, 0)
    rho = np.array([0.2, 0.35, 0.7])[b]
    vi = v * np.exp(0.55 * h - 0.55**2 / 2)
    sc = np.sqrt(vi * rho)
    se = np.sqrt(vi * (1 - rho))
    bg = normal(j + 1, 1, 0)
    eps = normal(i[:, None], j, 20)
    chi = sum(normal(i[:, None], j, 50 + k) ** 2 for k in range(5))

    width = e.draw_beta_15_25_np(j[6:] + 1, 3, 0, 0, k0, k1)
    dist = np.abs(theta[:, None] - e.u01_open_np(draw(j[6:] + 1, 1, 0)[3]))
    dist = np.minimum(dist, 1 - dist)
    hit = (dist <= width / 2).astype(float)
    draws = draw(j[:6], 0, 61)
    amplitude = np.abs(e.std_normal_single_np(*draws[:2])) * math.sqrt(
        0.375 / (0.15 * math.sqrt(math.pi) * math.erf(0.5 / 0.15))
    )
    smooth = amplitude * np.exp(-0.5 * (dist / 0.15) ** 2)
    graded = hit * (1 + np.floor(3 * e.u01_open_np(draws[2]))) * 0.5 / math.sqrt(7 / 6)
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

    common = np.sqrt(0.2) * bg - np.sqrt(0.8) * 0.03 / np.sqrt(0.03 * 0.97)
    out = np.empty((6, 12, 18))
    for heavy in (False, True):
        noise = eps * np.sqrt(3 / chi) if heavy else eps
        y = center[:, None] + sc[:, None] * common + se[:, None] * noise
        _, m, sd = ref._eb_smyth_all(y[:, :6].clip(e.LOG_L, e.LOG_U), x, b)
        for idx, z in [(3, hit)] if heavy else enumerate([hit, smooth, graded]):
            vals = (y[:, 6:] + sc[:, None] * np.sqrt(0.8 / (0.03 * 0.97)) * z).clip(
                e.LOG_L, e.LOG_U
            )
            for pair in range(6):
                for task, delta in enumerate((0, *drifts)):
                    ze = (np.minimum(vals[:, pair] + delta, e.LOG_U) - m) / sd
                    out[pair, 3 * idx + task] = ref.compute_18_features_np(ze, sd, b)
    legacy = prior_cpu.cpu(ent, g, size, seed, rep, blk, code)
    np.testing.assert_allclose(
        out[0], legacy[[4, 5, 6, 7, 8, 9, 10, 11, 12, 15, 16, 17]], atol=1e-10, rtol=0
    )
    return out


def compare(x: np.ndarray, y: np.ndarray) -> float:
    np.testing.assert_allclose(x, y, atol=1e-10, rtol=0)
    return float(np.max(np.abs(x - y)))


def test() -> None:
    s.check_streams(s.TEST)
    mix = s.plan(s.TEST)
    err = 0.0
    with s.session() as gpu:
        for size in s.SIZES:
            for g in (0, 5):
                big = s.launch(
                    gpu, s.entities(g, 0, 16, s.TEST), g, size, s.TEST, 0, mix[:16, g]
                )
                halves = [
                    s.launch(
                        gpu,
                        s.entities(g, start, 8, s.TEST),
                        g,
                        size,
                        s.TEST,
                        start,
                        mix[start : start + 8, g],
                    )
                    for start in (0, 8)
                ]
                assert big.tobytes() == np.concatenate(halves).tobytes()
                for rep, blk in [(0, 0), (7, 15), (8, 37), (15, 47)]:
                    y = cpu(
                        s.entities(g, rep, 1, s.TEST),
                        g,
                        size,
                        s.TEST,
                        rep,
                        blk,
                        int(mix[rep, g, blk]),
                    )
                    err = max(err, compare(big[rep, blk], y))
    print("PASS 16 test blocks, 6 pairs each, byte parity 8/16, max", err, flush=True)
    with s.analyze.rbf_session() as gpu_rbf:
        s.analyze.self_test_gpu_rbf(gpu_rbf)


def chunks(token: str) -> list[Path]:
    reg = s.check(token)
    start = json.loads((s.RAW / "start.json").read_bytes())
    end = json.loads((s.RAW / "end.json").read_bytes())
    assert start["token"] == token and reg["registered"] < start["start"] < end["end"]
    paths = sorted(s.RAW.glob("chunk*.npz"))
    assert [p.name for p in paths] == [f"chunk{i:03}.npz" for i in range(0, 256, 16)]
    hashes = [
        json.loads(line) for line in (s.RAW / "receipts.jsonl").read_text().splitlines()
    ]
    assert hashes == [[p.name, s.sha(p)] for p in paths]
    return paths


def verify(token: str) -> None:
    schedule = s.plan(s.SEED)
    for half in np.split(schedule, 2):
        counts = np.bincount(half.ravel())
        assert len(counts) == 82 and counts[0] == 0 and set(counts[1:]) == {606, 607}
    err = 0.0
    checked = 0
    for idx, path in enumerate(chunks(token)):
        i = idx * s.BATCH
        with np.load(path, allow_pickle=False) as raw:
            np.testing.assert_array_equal(raw["mix"], schedule[i : i + 16])
            for size in s.SIZES:
                x = raw[str(size)]
                assert (
                    x.shape == (16, 8, 48, 6, 12, 18)
                    and x.dtype == np.float64
                    and np.isfinite(x).all()
                )
                assert ((x[..., 6:9] >= 0) & (x[..., 6:9] <= 1)).all()
                # The cross-sectional mean should never repeat identically across two shocks.
                assert (np.diff(np.sort(x[..., ::3, 12], axis=3), axis=3) > 0).all()
                for g in range(8):
                    j = (7 * idx + g) % 16
                    blk = (13 * idx + 7 * g) % 48
                    ent = s.entities(g, i + j, 1, s.SEED)
                    expected = cpu(
                        ent, g, size, s.SEED, i + j, blk, int(schedule[i + j, g, blk])
                    )
                    err = max(err, compare(x[j, g, blk], expected))
                    checked += 1
    assert checked == 256
    result = dict(
        token=token, cpu_blocks=checked, pairs=6 * checked, max_error=err, raw_chunks=16
    )
    s.write_json(s.OUT / "replay.json", result)
    print(result, flush=True)


if __name__ == "__main__":
    if sys.argv[1:] == ["test"]:
        test()
    else:
        verify(sys.argv[1])
